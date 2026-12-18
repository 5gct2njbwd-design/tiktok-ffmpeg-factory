"""Frame-accurate edit with one H.264 encode and one caption layer."""

import math
import subprocess
from functools import lru_cache
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from common import FPS, LOG, H, W
from media import focus
from narration import STEP

cv.setNumThreads(1)
GOLD = "#ffda3a"
CENTER = 495


@lru_cache(maxsize=60)
def font(size, bold=True):
    weight = "ExtraBold" if bold else "Semibold"
    return ImageFont.truetype(
        str(Path("/usr/share/fonts/truetype/open-sans") / f"OpenSans-{weight}.ttf"),
        size,
    )


def layout(words):
    """Fit measured glyphs, preferring balanced lines and grammatical breaks."""
    options = []
    for size in range(80, 48, -2):
        f = font(size)
        widths = [f.getlength(word) for word in words]
        space = f.getlength(" ")

        def width(values, space=space):
            return sum(values) + space * (len(values) - 1)

        if width(widths) <= 816:
            return size, [words]
        for j in range(1, len(words)):
            a, b = width(widths[:j]), width(widths[j:])
            if max(a, b) > 816:
                continue
            penalty = (
                155
                if words[j - 1].lower()
                in (
                    "le",
                    "la",
                    "les",
                    "de",
                    "du",
                    "ses",
                    "à",
                    "une",
                    "en",
                    "un",
                    "ce",
                    "sur",
                    "ces",
                    "ne",
                    "dans",
                    "on",
                )
                else 0
            )
            options.append((abs(a - b) + penalty + (80 - size) * 23, size, j))
        if options and size <= 74:
            break
    if not options:
        raise ValueError(f"Sous-titre trop long : {' '.join(words)}")
    _, size, j = min(options)
    return size, [words[:j], words[j:]]


def cues(t, accent, break_after=None):
    words = t["words"]
    offsets = t["offsets"]
    split = len(words)
    if len(offsets) == len(words) and len(words) >= 6 and t["frames"] >= 67:
        candidates = []
        for i in range(2, len(words) - 1):
            if offsets[i] is None:
                continue
            at = round(offsets[i] / STEP)
            if min(at, t["frames"] - at) < 26:
                continue
            penalty = (
                22
                if words[i - 1].lower()
                in (
                    "la",
                    "le",
                    "les",
                    "ce",
                    "ses",
                    "de",
                    "du",
                    "à",
                    "ne",
                    "un",
                    "une",
                    "au",
                    "se",
                    "sur",
                    "en",
                    "plus",
                )
                else 0
            )
            candidates.append(
                (
                    abs(at - t["frames"] / 2)
                    + penalty
                    - 14 * words[i - 1].endswith(",")
                    - 45 * words[i - 1].endswith((".", "!", "?", ";", ":")),
                    i,
                )
            )
        if candidates:
            split = min(candidates)[1]
    if break_after and len(offsets) == len(words):
        if not 0 < break_after < len(words):
            raise ValueError("Découpage de sous-titre impossible")
        if offsets[break_after] is None:
            raise ValueError("Repère de sous-titre absent")
        if (
            min(offsets[break_after] / STEP, t["frames"] - offsets[break_after] / STEP)
            >= 22
        ):
            split = break_after
    result = []
    for left, right in [(0, split), (split, len(words))]:
        if left == right:
            continue
        chunk = words[left:right]
        size, lines = layout(chunk)
        stopwords = {
            "depuis",
            "voici",
            "avant",
            "après",
            "toujours",
            "plus",
            "encore",
            "maintenant",
            "entre",
            "autour",
            "là",
            "comme",
            "c’est",
            "cette",
            "quand",
            "dès",
            "leurs",
            "pour",
        }
        emphasis = [word for word in chunk if word.lower() not in stopwords] or chunk
        highlight = next(
            (w for w in chunk if accent and accent.lower() in w.lower()),
            max(emphasis, key=len),
        )
        result.append(
            dict(
                first=round(offsets[left] / STEP) if left else 0,
                anchor_sample=offsets[left],
                size=size,
                lines=lines,
                highlight=highlight,
            )
        )
    return result


def layer(image):
    rgba = np.array(image)
    alpha = rgba[:, :, 3:].astype(np.float32) / 255
    return (
        (rgba[:, :, :3][:, :, ::-1] * alpha).astype(np.uint8),
        np.repeat(np.rint((1 - alpha) * 255).astype(np.uint8), 3, axis=2),
    )


def stamp(frame, stamp, y):
    foreground, mult = stamp
    area = frame[y : y + len(mult)]
    cv.multiply(area, mult, dst=area, scale=1 / 255)
    cv.add(area, foreground, dst=area)


def subtitle(cue):
    img = Image.new("RGBA", (W, 240))
    d = ImageDraw.Draw(img)
    f = font(cue["size"])
    lines = cue["lines"]
    for row, line in enumerate(lines):
        x = CENTER - f.getlength(" ".join(line)) / 2
        y = 114 + (row - (len(lines) - 1) / 2) * cue["size"] * 1.14
        for word in line:
            color = GOLD if word == cue["highlight"] else "#ffffff"
            d.text(
                (x, y + 5),
                word,
                font=f,
                anchor="lm",
                fill="#000000ca",
                stroke_width=5,
                stroke_fill="#00000098",
            )
            d.text(
                (x, y),
                word,
                font=f,
                anchor="lm",
                fill=color,
                stroke_width=3,
                stroke_fill="#101015ed",
            )
            x += f.getlength(word + " ")
    return layer(img)


def header(record):
    img = Image.new("RGBA", (W, 160))
    d = ImageDraw.Draw(img)
    for i in range(3):
        x = 75 + i * 15
        d.polygon([(x, 60), (x + 10, 60), (x + 22, 27), (x + 12, 27)], fill=GOLD)
    d.text(
        (145, 43), "LES MARGES DE L’HISTOIRE", font=font(31), fill="white", anchor="lm"
    )
    kind = "ARCHIVE" if record["kind"] == "archive" else "ILLUSTRATION"
    credit = (
        record["credit"].replace("Courtesy ", "")
        if record["provider"] == "NASA"
        else record["provider"]
    )
    d.text(
        (76, 94),
        kind + "   /   " + credit,
        font=font(26, False),
        fill=GOLD,
        anchor="lm",
    )
    return layer(img)


def shade(cinematic=False):
    rows = np.interp(
        np.arange(H),
        [0, 190, 320, 550, 850, 1130, 1340, 1620, H],
        [0.29, 0.34, 0.52, 1, 1, 0.77, 0.48, 0.68, 0.48],
    )
    if cinematic:
        rows = np.maximum(rows, np.interp(np.arange(H), [0, 320, 550, 1130, 1340, H], [.40, .65, 1, .83, .55, .50]))
    return np.broadcast_to(np.uint8(255 * rows)[:, None, None], (H, W, 3)).copy()


def framing(width, height, zoom, panel=False):
    """Preserve intentional camera panels, but limit extra magnification."""
    if not 1 <= zoom <= 4:
        raise ValueError("zoom hors limites")
    fit = max(W / width, H / height)
    if not panel:
        zoom = min(zoom, max(1.0, 1.35 / fit))
    motion = 0.085 if fit * zoom <= 1.15 else (0.035 if fit * zoom <= 1.8 else 0.015)
    return zoom, motion


def crop(img, point, progress, index, panel=False):
    h, w = img.shape[:2]
    x, y, z = point
    if not (0 <= x <= 1 and 0 <= y <= 1 and 1 <= z <= 4):
        raise ValueError("focus hors limites")
    k = progress if index % 2 else 1 - progress
    z, motion = framing(w, h, z, panel)
    scale = max(W / w, H / h) * z * (1 + motion * k)
    dx = np.clip(
        x * w * scale - W / 2 + (progress - 0.5) * 68 * (-1) ** (index // 2),
        0,
        w * scale - W,
    )
    dy = np.clip(y * h * scale - H / 2 + (k - 0.5) * 40, 0, h * scale - H)
    mat = np.float32([[scale, 0, -dx], [0, scale, -dy]])
    return cv.warpAffine(
        img, mat, (W, H), flags=cv.INTER_LANCZOS4, borderMode=cv.BORDER_REPLICATE
    )


def frames(path, record, count):
    if record["media"] == "image":
        still = cv.imread(str(path))
        if still is None:
            raise ValueError("Image illisible")
        for _ in range(count):
            yield still
        return
    cap = cv.VideoCapture(str(path), cv.CAP_FFMPEG, [cv.CAP_PROP_N_THREADS, 2])
    try:
        if not cap.isOpened():
            raise ValueError("Vidéo illisible")
        fps = cap.get(cv.CAP_PROP_FPS)
        if not 1 <= fps <= 240:
            raise ValueError("Cadence source invalide")
        start = round(record["offset"] * fps)
        if start and not cap.set(cv.CAP_PROP_POS_FRAMES, start):
            raise ValueError("Positionnement vidéo impossible")
        prev = -1
        for i in range(count):
            target = math.floor(i * fps / FPS)
            if target > prev:
                for _ in range(target - prev):
                    if not cap.grab():
                        raise ValueError("Extrait tronqué")
                ok, frame = cap.retrieve()
                if not ok:
                    raise ValueError("Décodage impossible")
                prev = target
            yield frame
    finally:
        cap.release()


def render(video, timeline, sources, work, *, decorate=None):
    total = sum(t["frames"] for t in timeline)
    cinematic = video.get("cinematic", False)
    if cinematic:
        import cinematic as cinema
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-nostdin",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{W}x{H}",
        "-r",
        str(FPS),
        "-i",
        "pipe:0",
        "-i",
        str(work / "mix.wav"),
        "-c:v",
        "libx264",
        "-threads",
        "2",
        "-preset",
        "medium",
        "-crf",
        "18",
        "-maxrate",
        "4.4M" if cinematic else "20M",
        "-bufsize",
        "2M" if cinematic else "32M",
        "-pix_fmt",
        "yuv420p",
        "-profile:v",
        "high",
        "-level:v",
        "4.1",
        "-g",
        "60",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-ar",
        "48000",
        "-movflags",
        "+faststart",
        str(work / "film.mp4"),
    ]
    mask = shade(cinematic)
    prev = None
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        try:
            for i, (scene, t, (path, record)) in enumerate(
                zip(video["scenes"], timeline, sources, strict=True)
            ):
                LOG.info(
                    "Montage %02d/%02d · %s", i + 1, len(timeline), record["query"]
                )
                head = header(record)
                t["cues"] = cues(t, scene.get("accent"), scene.get("break_after"))
                subtitles = {cue["first"]: subtitle(cue) for cue in t["cues"]}
                n = t["frames"]
                transition = (
                    (0, 6, 0, 9, 4)[i % 5]
                    if prev is not None and record["kind"] == sources[i - 1][1]["kind"]
                    else 0
                )
                direction = scene.get("direction") if cinematic else None
                foreground = None
                if direction:
                    transition = 5 if prev is not None and direction["transition"] == "dissolve" and record["kind"] == sources[i-1][1]["kind"] else 0
                    t["direction"] = direction
                t["dissolve_frames"] = transition
                for j, img in enumerate(frames(path, record, n)):
                    if j == 0:
                        t["focus"] = scene.get("focus") or focus(img)
                        t["base_zoom"], t["extra_zoom"] = framing(
                            img.shape[1],
                            img.shape[0],
                            t["focus"][2],
                            scene.get("panel", False),
                        )
                    if direction:
                        if j == 0:
                            foreground = cinema.prepare_foreground(img, direction)
                        frame = cinema.camera(img, t["focus"], j / (n-1), direction, foreground=foreground)
                        cinema.ambience(frame,direction,j,n,i)
                        cinema.route(frame,direction,j,n)
                    else:
                        frame = crop(img, t["focus"], j / (n - 1), i, scene.get("panel", False))
                    if j == n // 2 and cv.resize(frame, (64, 108)).std() < 4:
                        raise ValueError(f"Plan {i + 1} uniforme")
                    if j < transition:
                        a = (1 - math.cos(math.pi * (j + 1) / (transition + 1))) / 2
                        cv.addWeighted(frame, a, prev, 1 - a, 0, dst=frame)
                    if j == n - 1:
                        prev = frame.copy()
                    cv.multiply(frame, mask, dst=frame, scale=1 / 255)
                    if decorate is not None:
                        decorate(frame, scene, j, n)
                    stamp(frame, head, 164)
                    if j in subtitles:
                        sub, at = subtitles[j], j
                    stamp(frame, sub, 1180 + round(14 * max(0, 1 - (j - at) / 6) ** 2))
                    cv.rectangle(frame, (88, 1448), (902, 1452), (95, 93, 91), -1)
                    cv.rectangle(
                        frame,
                        (88, 1448),
                        (88 + round(814 * (t["start"] + j + 1) / total), 1452),
                        (58, 218, 255),
                        -1,
                    )
                    encoder.stdin.write(memoryview(frame))
        finally:
            encoder.stdin.close()
    if encoder.returncode:
        raise RuntimeError("Échec du codage H.264")
