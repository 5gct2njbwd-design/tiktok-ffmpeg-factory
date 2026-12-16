#!/usr/bin/env python3
import argparse, json, os, re, subprocess, sys, tempfile, shutil, math
from pathlib import Path
import requests

PEXELS_API = "https://api.pexels.com/videos/search"
W, H = 1080, 1920
FPS = 30

def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        raise RuntimeError(f"Commande échouée: {' '.join(map(str, cmd))}\n{p.stderr[-3500:]}")
    return p

def safe_id(s):
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", s).strip("-")
    return s[:50] or "video"

def download_pexels(query, dest, api_key, used_ids):
    if not api_key:
        raise RuntimeError("PEXELS_API_KEY missing: ajoute le secret dans GitHub Settings > Secrets and variables > Actions.")
    headers = {"Authorization": api_key}
    params = {"query": query, "per_page": 12, "orientation": "portrait"}
    r = requests.get(PEXELS_API, headers=headers, params=params, timeout=30)
    r.raise_for_status()
    videos = r.json().get("videos", [])
    videos.sort(key=lambda v: (v.get("id") in used_ids, abs((v.get("width", 0) / max(v.get("height", 1), 1)) - 0.5625)))
    for v in videos:
        if v.get("id") in used_ids:
            continue
        candidates = sorted(v.get("video_files", []), key=lambda f: (f.get("width", 0) < 720, abs(f.get("width", 0)-1080)))
        for f in candidates:
            link = f.get("link")
            if not link:
                continue
            try:
                with requests.get(link, stream=True, timeout=60) as resp:
                    resp.raise_for_status()
                    with open(dest, "wb") as out:
                        for chunk in resp.iter_content(1024 * 1024):
                            if chunk:
                                out.write(chunk)
                if Path(dest).stat().st_size > 100_000:
                    used_ids.add(v.get("id"))
                    return {"pexels_video_id": v.get("id"), "page": v.get("url"), "photographer": v.get("user", {}).get("name")}
            except Exception:
                Path(dest).unlink(missing_ok=True)
    return None

def synthesize(text, model, wav):
    # Piper reads text from stdin and writes a WAV file.
    cmd = ["piper", "--model", str(model), "--output_file", str(wav)]
    p = subprocess.run(cmd, input=text, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0 or not Path(wav).exists():
        raise RuntimeError("Piper TTS failed: " + p.stderr[-2000:])

def duration_of(path):
    p = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)])
    return float(p.stdout.strip())

def srt_time(seconds):
    ms = int(max(0, seconds) * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def make_srt(text, duration, path):
    # Timed caption chunks, word-balanced across the audio duration.
    words = text.split()
    if not words:
        Path(path).write_text("", encoding="utf-8")
        return
    chunks, current = [], []
    for word in words:
        current.append(word)
        if len(current) >= 7 or word.endswith((".", "!", "?", "…", ",")):
            chunks.append(" ".join(current)); current = []
    if current:
        chunks.append(" ".join(current))
    weights = [max(1, len(c.split())) for c in chunks]
    total = sum(weights)
    t = 0.0
    lines = []
    for i, (chunk, weight) in enumerate(zip(chunks, weights), 1):
        end = duration if i == len(chunks) else t + duration * weight / total
        lines += [str(i), f"{srt_time(t)} --> {srt_time(end)}", chunk, ""]
        t = end
    Path(path).write_text("\n".join(lines), encoding="utf-8")

def render_scene(source, out, seconds, is_image=False):
    if is_image:
        vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},zoompan=z='min(zoom+0.0008,1.08)':d=1:s={W}x{H}:fps={FPS},format=yuv420p"
        cmd = ["ffmpeg", "-y", "-loop", "1", "-i", str(source), "-t", f"{seconds:.3f}", "-vf", vf, "-an", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", str(out)]
    else:
        vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1,format=yuv420p"
        cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", str(source), "-t", f"{seconds:.3f}", "-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-r", str(FPS), str(out)]
    run(cmd)

def make_fallback_card(out, seconds, caption, index):
    # Creates a plain branded fallback card if Pexels has no matching footage.
    text = caption.replace(":", r"\:").replace("'", r"\'").replace("%", r"\%")
    draw = f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:text='{text}':fontcolor=white:fontsize=64:line_spacing=18:x=(w-text_w)/2:y=(h-text_h)/2:box=1:boxcolor=black@0.35:boxborderw=40"
    cmd = ["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x101827:s={W}x{H}:d={seconds:.3f}:r={FPS}", "-vf", draw, "-an", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(out)]
    run(cmd)

def render_video(video, output_dir, model, api_key, used_ids):
    vid = safe_id(video["id"])
    narration = video["voiceover"].strip()
    scenes = video.get("scenes", [])
    if not narration or not scenes:
        raise ValueError(f"{vid}: voiceover et scenes sont obligatoires")
    work = Path(tempfile.mkdtemp(prefix=f"{vid}_"))
    try:
        wav = work / "voice.wav"
        synthesize(narration, model, wav)
        total_duration = duration_of(wav)
        # Distribute narration time by scene count, with a little extra time for early scene changes.
        weights = [max(1, len(str(s.get("caption", "")).split()) + 5) for s in scenes]
        total_weight = sum(weights)
        durations = [total_duration * x / total_weight for x in weights]
        # Ensure scenes are not too short; redistribute if possible.
        durations = [max(2.5, d) for d in durations]
        scale = total_duration / sum(durations)
        durations = [d * scale for d in durations]

        segment_files = []
        pexels_records = []
        for i, (scene, seconds) in enumerate(zip(scenes, durations), 1):
            clip = work / f"clip_{i:02}.mp4"
            query = scene.get("visual_query", video.get("title", "cinematic background"))
            info = download_pexels(query, work / f"raw_{i:02}.mp4", api_key, used_ids)
            if info:
                render_scene(work / f"raw_{i:02}.mp4", clip, seconds)
                pexels_records.append(info)
            else:
                make_fallback_card(clip, seconds, scene.get("caption") or query, i)
                pexels_records.append({"fallback": True, "query": query})
            segment_files.append(clip)

        concat = work / "concat.txt"
        concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in segment_files), encoding="utf-8")
        silent = work / "silent.mp4"
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat), "-c", "copy", str(silent)])

        srt = work / "captions.srt"
        make_srt(narration, total_duration, srt)
        final = output_dir / f"{vid}.mp4"
        # Escape path for ffmpeg subtitles filter.
        srt_filter_path = str(srt).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
        style = "FontName=DejaVu Sans,FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H80000000,BorderStyle=1,Outline=3,Shadow=1,Alignment=2,MarginV=150"
        vf = f"subtitles='{srt_filter_path}':force_style='{style}'"
        run(["ffmpeg", "-y", "-i", str(silent), "-i", str(wav), "-vf", vf, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", "-pix_fmt", "yuv420p", str(final)])
        (output_dir / f"{vid}_sources.json").write_text(json.dumps({"title": video.get("title"), "pexels": pexels_records}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"OK: {final} ({total_duration:.1f}s)")
    finally:
        shutil.rmtree(work, ignore_errors=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="batch.json")
    parser.add_argument("--output", default="output")
    parser.add_argument("--model", default="models/fr_FR-siwis-medium.onnx")
    args = parser.parse_args()
    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    videos = data.get("videos", [])
    if not videos:
        raise SystemExit("Aucune vidéo dans batch.json")
    out = Path(args.output); out.mkdir(parents=True, exist_ok=True)
    api_key = os.environ.get("PEXELS_API_KEY")
    model = Path(args.model)
    if not model.exists():
        raise SystemExit(f"Modèle Piper absent : {model}")
    used_ids = set()
    errors = []
    for video in videos:
        try:
            render_video(video, out, model, api_key, used_ids)
        except Exception as e:
            errors.append(f"{video.get('id', '?')}: {e}")
            print("ERREUR:", errors[-1], file=sys.stderr)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        raise SystemExit(f"{len(errors)} vidéo(s) en erreur sur {len(videos)}")
if __name__ == "__main__":
    main()
