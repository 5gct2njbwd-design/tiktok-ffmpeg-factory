"""Episode-specific sources, animated shaft and closing figures."""

import json
from pathlib import Path
from functools import lru_cache

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw
from common import digest, FPS
from montage import font, layer, stamp, GOLD
from narration import RATE, score, write_wave
from quality import require

ROOT = Path(__file__).parent
PANELS = ["tunnel", "portrait", "fall", "food", "refuge", "rig", "probe", "waiting"]


def section(path):
    im = Image.new("RGB", (1080, 1920), "#132732")
    draw = ImageDraw.Draw(im)
    rng = np.random.default_rng(33)
    for i in range(32):
        y = 453 + 55 * i
        color = ["#3c322e", "#41332b", "#4a3830", "#322c2a", "#392e29"][i % 5]
        ridge = [
            (x, y + int(21 * np.sin(x / 143 + i * 0.3) + rng.uniform(-7, 7)))
            for x in range(0, 1100, 20)
        ]
        draw.polygon(ridge + [(1080, 1920), (0, 1920)], fill=color)
    for x in range(140, 920, 80):
        draw.line((x, 510, x, 1110), fill="#57473e")
    for y in range(510, 1120, 80):
        draw.line((140, y, 910, y), fill="#57473e")
    draw.line(
        [
            (165, 435),
            (285, 589),
            (404, 620),
            (238, 748),
            (420, 868),
            (330, 961),
            (566, 1060),
        ],
        fill="#171719",
        width=32,
    )
    draw.rounded_rectangle(
        (517, 1038, 741, 1104), 12, fill="#101b23", outline=GOLD, width=3
    )
    draw.text((629, 1071), "REFUGE", font=font(29), anchor="mm", fill="white")
    for x in [555, 645]:
        draw.line((x, 445, 600, 318), fill="white", width=6)
    for y in range(350, 446, 26):
        draw.line(
            (600 - (y - 315) * 0.35, y, 600 + (y - 315) * 0.35, y),
            fill="white",
            width=4,
        )
    draw.text((156, 397), "SAN JOSÉ", font=font(42), fill=GOLD)
    grain = rng.normal(0, 4, (1920, 1080, 1))
    Image.fromarray(np.uint8(np.clip(np.array(im) + grain, 0, 255))).save(path)


def sources(scenes, work):
    files = ROOT / "images"
    refs = json.loads((ROOT / "archives.json").read_text())
    output = []
    for s in scenes:
        key = s["asset"]
        path = work / (key + ".png")
        if key in PANELS:
            group, num = divmod(PANELS.index(key), 4)
            src = files / ("underground.png", "rescue.png")[group]
            with Image.open(src) as im:
                im.crop(
                    (
                        round(num * im.width / 4) + 5,
                        0,
                        round((num + 1) * im.width / 4) - 5,
                        im.height,
                    )
                ).save(path)
            record = dict(
                kind="illustration",
                provider="Reconstitution IA",
                credit="Les Marges de l’Histoire · OpenAI ImageGen",
            )
        elif key in ("depth", "shaft"):
            section(path)
            record = dict(
                kind="illustration",
                provider="Schéma hors échelle",
                credit="Les Marges de l’Histoire",
            )
        else:
            number = "201" if key == "note" else key
            record = dict(refs[number], kind="archive")
            src = files / (number + ".jpg")
            require(digest(src) == record["sha256"], "archive " + number)
            if key == "note":
                # The actual slip is on the right, high in the original photograph.
                with Image.open(src) as im:
                    view = im.crop((1010, 0, 1430, 485))
                    card = Image.new("RGB", (1080, 1920), "#191d22")
                    card.paste(
                        view.resize((918, 1060), Image.Resampling.LANCZOS), (81, 246)
                    )
                    card.save(path)
            else:
                path = src
        with Image.open(path) as im:
            record.update(
                id=key,
                media="image",
                query=key,
                width=im.width,
                height=im.height,
                render_sha256=digest(path),
            )
        output.append((path, record))
    return output


@lru_cache(maxsize=12)
def label(text, size):
    im = Image.new("RGBA", (1080, 138))
    d = ImageDraw.Draw(im)
    d.text(
        (500, 67),
        text,
        font=font(size),
        anchor="mm",
        fill=GOLD,
        stroke_width=5,
        stroke_fill="#0d1016",
    )
    return layer(im)


def decorate(frame, scene, j, n):
    key = scene["asset"]
    p = j / (n - 1)
    if key in ("depth", "shaft"):
        # Keep labels fixed relative to the frame.
        end = 456 + round(579 * min(1, p * 1.35))
        if key == "depth":
            cv.line(frame, (822, 458), (822, end), (58, 218, 255), 5, cv.LINE_AA)
            cv.circle(frame, (822, end), 10, (58, 218, 255), -1, cv.LINE_AA)
            stamp(frame, label("≈ 700 m", 63), 682)
        else:
            cv.line(frame, (600, 447), (600, end), (20, 20, 20), 46)
            cv.line(frame, (600, 447), (600, end), (58, 218, 255), 5)
            cv.circle(frame, (600, end), 14, (58, 218, 255), -1, cv.LINE_AA)
    elif key == "7":
        stamp(frame, label("LES SECOURS", 51), 419)
    elif key == "200":
        stamp(frame, label("MINE SAN JOSÉ", 63), 840)
    elif key == "205":
        if p > 0.4:
            fade = min(1, (p - 0.4) * 6)
            region = frame[345:1105]
            cv.convertScaleAbs(region, dst=region, alpha=1 - 0.60 * fade)
            for i, title in enumerate(("69 JOURS", "33 MINEURS", "33 SURVIVANTS")):
                if p >= 0.44 + i * 0.11:
                    stamp(frame, label(title, 85), 465 + i * 159)


def music(tl, path):
    import soundfile as sf

    score(tl, path)
    bed, _ = sf.read(path)
    start = tl[17]["start"] / FPS
    t = np.arange(len(bed)) / RATE - start
    lift = np.clip(t / 1.6, 0, 1)
    bed *= 1 - 0.61 * lift
    for i, chord in enumerate(
        (
            (146.83, 220, 293.66, 349.23),
            (174.61, 220, 261.63, 349.23),
            (130.81, 196, 261.63, 329.63),
        )
    ):
        phase = t - 4 * i
        env = np.clip(phase / 1.1, 0, 1) * np.clip((5.1 - phase) / 1.1, 0, 1)
        for hz in chord:
            bed += 0.085 * env * np.sin(2 * np.pi * hz * t)
    write_wave(path, bed * np.clip((t[-1] - t) / 1.3, 0, 1))
