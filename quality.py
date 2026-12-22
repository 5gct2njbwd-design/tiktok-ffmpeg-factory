"""Measure the delivered MP4, not just encoder settings."""

import json
import re
import subprocess
from fractions import Fraction

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw

from common import FPS, H, W, digest, run
from montage import font
from narration import RATE, STEP


def require(condition, message):
    if not condition:
        raise ValueError("Contrôle : " + message)


def streams(path, total, *, excerpt=False, short=False, flex_timing=False):
    meta = json.loads(
        run(
            "ffprobe",
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            path,
        )
    )
    require(len(meta["streams"]) == 2, "deux pistes attendues")
    v, a = meta["streams"]
    require(
        (v["width"], v["height"], v["codec_name"], v["pix_fmt"])
        == (W, H, "h264", "yuv420p"),
        "format vidéo",
    )
    require(
        Fraction(v["avg_frame_rate"]) == FPS and Fraction(v["r_frame_rate"]) == FPS,
        "cadence",
    )
    require(a["codec_name"] == "aac" and int(a["sample_rate"]) == 48000, "format audio")
    require(abs(float(a["duration"]) - total / FPS) < 0.05, "décalage de durée audio")
    seconds = float(meta["format"]["duration"])
    low, high = (15, 20) if excerpt else ((56,65.05) if flex_timing and not short else (30,55.05) if flex_timing else (35,45.05) if short else (60, 90.001))
    require(low <= seconds <= high and abs(seconds - total / FPS) < 0.05, "durée")
    require(int(v.get("nb_frames", 0)) == total, "nombre d’images")
    require(v.get("sample_aspect_ratio", "1:1") in ("1:1", "N/A"), "pixels non carrés")
    with path.open("rb") as f:
        header = f.read(4096)
    require(b"moov" in header and b"ftyp" in header, "MP4 faststart")
    return dict(
        duration=seconds,
        video="H.264 yuv420p",
        width=W,
        height=H,
        fps=FPS,
        audio="AAC 48 kHz",
        frames=total,
        bytes=path.stat().st_size,
        sha256=digest(path),
    )


def audio(path):
    p = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "info",
            "-nostdin",
            "-i",
            path,
            "-vn",
            "-af",
            "loudnorm=I=-16:LRA=7:TP=-2:print_format=json",
            "-f",
            "null",
            "-",
        ],
        check=True,
        capture_output=True,
        timeout=240,
    )
    data = json.loads(re.search(rb'\{[^{}]*"input_i"[^{}]*\}', p.stderr)[0])
    lufs, peak = float(data["input_i"]), float(data["input_tp"])
    require(-19 <= lufs <= -13 and peak <= -0.5, f"audio {lufs} LUFS, {peak} dBTP")
    return dict(lufs=lufs, peak_dbtp=peak)


def check_cues(timeline, *, flex_timing=False):
    errors = []
    count = 0
    for shot in timeline:
        lo, hi = (30, 210) if flex_timing else (60, 150)
        require(lo <= shot["frames"] <= hi, "rythme")
        words = []
        prev = -1
        for cue in shot["cues"]:
            require(
                prev < cue["first"] < shot["frames"] and 1 <= len(cue["lines"]) <= 2,
                "événements simultanés ou trop longs",
            )
            prev = cue["first"]
            for line in cue["lines"]:
                require(font(cue["size"]).getlength(" ".join(line)) <= 817, "largeur")
                words += line
            err = abs(cue["first"] * STEP - cue["anchor_sample"]) / RATE
            require(err < 0.105, "synchronisation")
            errors.append(err)
            count += 1
        require(words == shot["words"], "texte manquant ou dupliqué")
    return dict(cues=count, max_anchor_delta_ms=round(max(errors) * 1000, 1))


def inspect(path, timeline, sheet, *, excerpt=False, short=False, flex_timing=False):
    total = sum(t["frames"] for t in timeline)
    report = streams(path, total, excerpt=excerpt, short=short, flex_timing=flex_timing)
    report.update(audio(path))
    report.update(check_cues(timeline, flex_timing=flex_timing))
    columns = 5
    board = Image.new(
        "RGB",
        (columns * 288, ((len(timeline) + columns - 1) // columns) * 548),
        "#101116",
    )
    draw = ImageDraw.Draw(board)
    cap = cv.VideoCapture(str(path), cv.CAP_FFMPEG, [cv.CAP_PROP_N_THREADS, 2])
    motion = []
    try:
        for i, shot in enumerate(timeline):
            n = shot["frames"]
            samples = {}
            checks = set()
            cues = shot["cues"]
            for cue, end in zip(
                cues, [c["first"] for c in cues[1:]] + [n], strict=True
            ):
                checks.add((cue["first"] + end) // 2)
            for j in range(n):
                require(cap.grab(), f"image absente au plan {i + 1}")
                if j not in {n // 4, n // 2, n * 3 // 4} and j not in checks:
                    continue
                ok, img = cap.retrieve()
                require(ok, "décodage")
                if j in checks:
                    b, g, r = cv.split(img[1140:1445, 55:935])
                    require(
                        np.count_nonzero((r > 195) & (g > 162) & (b < 108)) > 200,
                        f"accent absent, plan {i + 1}",
                    )
                region = img[350:1130, 60:970]
                samples[j] = cv.resize(region, (100, 96), interpolation=cv.INTER_AREA)
                if j == n // 2:
                    require(samples[j].std() > 4, f"fond uni au plan {i + 1}")
                    thumb = cv.resize(img, (288, 512), interpolation=cv.INTER_AREA)
                    x, y = i % columns * 288, i // columns * 548
                    board.paste(Image.fromarray(thumb[:, :, ::-1]), (x, y))
                    sec = (shot["start"] + j) / FPS
                    draw.text(
                        (x + 10, y + 517),
                        f"{i + 1:02}     {int(sec // 60):02}:{sec % 60:04.1f}",
                        font=font(17),
                        fill="#f7cf35",
                    )
            diff = float(cv.absdiff(samples[n // 4], samples[n * 3 // 4]).mean())
            threshold = .04 if (shot.get("direction") or {}).get("route") else .4
            require(diff > threshold, f"plan figé {i + 1}")
            motion.append(round(diff, 2))
        require(not cap.grab(), "images excédentaires")
    finally:
        cap.release()
    board.save(sheet, quality=92)
    return dict(report, shots=len(timeline), motion_mean_abs=motion)
