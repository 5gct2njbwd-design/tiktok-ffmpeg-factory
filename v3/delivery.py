"""Measure the encoded movie and deliver only after every check has passed."""

import json
from pathlib import Path
import subprocess
import sys
import cv2 as cv
from PIL import Image, ImageChops, ImageStat
from common import run, save, digest, FPS
from montage import frames
from quality import inspect, require
from .manifest import ROOT

TEMPLATE = ROOT / "template-lmdh-v2"


def cover(ep, media, work):
    src, record = media[ep.cover_shot]
    if record["media"] == "video":
        image = next(frames(src, record, 1))
        src = work / "background.png"
        require(cv.imwrite(str(src), image), "image de couverture")
    for line in (TEMPLATE / "fonts" / "SHA256SUMS").read_text().splitlines():
        sha, name = line.split()
        require(digest(TEMPLATE / "fonts" / name) == sha, "police " + name)
    master, profile = work / "cover.jpg", work / "profile.jpg"
    run(
        sys.executable,
        TEMPLATE / "render_cover.py",
        src,
        master,
        "--profile",
        profile,
        "--bounds",
        work / "bounds.json",
        "--title",
        ep.cover_title,
        "--bridge",
        ep.cover_bridge,
        "--impact",
        ep.cover_impact,
        "--footer",
        ep.cover_footer,
    )
    bounds = json.loads((work / "bounds.json").read_text())
    require(
        set(bounds) == {"brand", "title"}
        and all(
            110 <= x < r <= 970 and 385 <= y < b <= 1535
            for x, y, r, b in bounds.values()
        ),
        "zone sûre 860 × 1150",
    )
    with Image.open(master) as full, Image.open(profile) as grid:
        require(
            full.size == (1080, 1920) and grid.size == (1080, 1440),
            "formats couverture",
        )
        diff = ImageChops.difference(full.crop((0, 240, 1080, 1680)), grid)
        require(max(ImageStat.Stat(diff).mean) < 1, "aperçu 3:4 non centré")
    return dict(
        template="Cinematic Edition V2",
        source=record["id"],
        bounds=bounds,
        master=[1080, 1920],
        profile=[1080, 1440],
    )


def verify(path, tl, sheet, stats):
    short = stats.get("format") == "short"
    flex = stats.get("flex_timing", False)
    low,high = (56,65.05) if flex and not short else (30,55.05) if flex else (35,45.05) if short else (61,75.05)
    q = inspect(path, tl, sheet, short=short, flex_timing=flex)
    wpm_low,wpm_high = (145,235) if flex else (165,195) if short else (170,185)
    require(
        low <= q["duration"] <= high and wpm_low <= stats["words"] * 60 / q["duration"] <= wpm_high,
        "durée ou débit hors phase 1",
    )
    probe = json.loads(
        run(
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_name,profile,width,height,avg_frame_rate,pix_fmt,sample_rate,nb_frames,duration",
            "-of",
            "json",
            path,
        )
    )
    result = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-xerror",
            "-i",
            str(path),
            "-vf",
            "blackdetect=d=0.1:pix_th=0.05",
            "-af",
            "silencedetect=n=-55dB:d=0.4",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        check=True,
        text=True,
        timeout=240,
    )
    defects = [line.strip() for line in result.stderr.splitlines()
               if "black_start:" in line or "silence_start:" in line]
    require(not defects, "noir ou silence : " + " | ".join(defects)[:800])
    require(
        q["max_anchor_delta_ms"] <= round(500 / FPS, 1),
        "décalage supérieur à une demi-image",
    )
    q.update(
        stats,
        atempo=1,
        pitch_shift=0,
        black_intervals_100ms=0,
        silent_intervals_400ms=0,
    )
    q.setdefault("narrator", "Supertonic 3 · M5 (D)")
    return q, probe


def deliver(ep, work, media, tl, stats, art, out):
    q, probe = verify(work / "film.mp4", tl, work / "sheet.jpg", stats)
    if ep.editorial:
        require(tl[0]["start"] == tl[0]["dissolve_frames"] == 0, "fondu initial")
        require(tl[0]["cues"][0]["first"] == 0, "sous-titres tardifs")
        video = cv.VideoCapture(str(work / "film.mp4"))
        try:
            ok, frame = video.read()
            require(ok and frame[0:1050].std() >= 5, "première image vide")
        finally:
            video.release()
    q["speed"] = None if q.get("voice_provider") == "gemini" else ep.speed
    records = [r for _, r in media]
    voice_credit = "Voix D · Supertone Supertonic 3 M5 · https://huggingface.co/Supertone/supertonic-3/blob/main/LICENSE"
    if q.get("voice_provider") == "gemini":
        from .cloud_narration import CREDIT
        voice_credit = CREDIT
    lines = [
        ep.title,
        voice_credit,
        "Musique originale · Les Marges de l’Histoire",
        "",
        "Sources documentaires",
    ]
    lines.extend(f"{fact.claim} {fact.url}" for fact in ep.facts)
    lines += [
        "",
        "Images recadrées et animées. Couverture issue du plan "
        + str(ep.cover_shot + 1)
        + ".",
    ]
    for i, r in enumerate(records, 1):
        info = [
            r["origin"],
            r["provider"],
            r["credit"],
            r["license"],
            r.get("license_url"),
            r.get("page"),
        ]
        lines.append(f"Plan {i:02} · " + " · ".join(dict.fromkeys(filter(None, info))))
    (work / "sources.txt").write_text("\n".join(lines) + "\n")
    (work / "description.txt").write_text(ep.description + "\n")
    save(
        work / "qa.json",
        dict(
            id=ep.id,
            quality=q,
            ffprobe=probe,
            cover=art,
            manifest=ep.model_dump(mode="json", exclude_none=True),
            shots=records,
            timeline=tl,
            limits=[
                "Repères de parole automatiques. Les mots sans repère ne déclenchent pas de coupe.",
                "Vérification éditoriale des faits et droits déclarée dans le manifeste.",
            ],
        ),
    )
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, suffix in [
        ("sheet.jpg", ".jpg"),
        ("cover.jpg", "-cover.jpg"),
        ("profile.jpg", "-profile.jpg"),
        ("description.txt", "-description.txt"),
        ("sources.txt", "-sources.txt"),
        ("qa.json", "-qa.json"),
        ("film.mp4", ".mp4"),
    ]:
        (work / name).replace(out / (ep.id + suffix))
    print(ep.id, q)
