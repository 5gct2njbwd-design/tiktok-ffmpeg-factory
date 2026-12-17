"""Cloud runner. Only fully validated films leave the temporary directory."""

import argparse
import hashlib
import json
import logging
import os
import re
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

from common import LOG, digest, save
from media import Library
from montage import render
from narration import mix, timeline
from quality import inspect


def select(data, day=None, ids=None):
    seen = set()
    selected = []
    for video in data["videos"]:
        name = video["id"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,59}", name) or name in seen:
            raise ValueError(f"Identifiant non conforme ou dupliqué : {name}")
        seen.add(name)
        if "publish_on" in video:
            date.fromisoformat(video["publish_on"])
        if (day and video.get("publish_on") != day) or (ids and name not in ids):
            continue
        if (
            not video.get("title")
            or not video.get("sources")
            or not video.get("scenes")
        ):
            raise ValueError(f"{name} : titre, sources et scènes obligatoires")
        if date.fromisoformat(video["date"]).year <= 2000:
            raise ValueError(f"{name} : événement antérieur à 2001")
        for i, s in enumerate(video["scenes"], 1):
            if not s.get("text", "").strip() or not s.get("visual_query", "").strip():
                raise ValueError(f"{name} plan {i} : text et visual_query obligatoires")
            if s.get("asset") and s["asset"] not in video.get("assets", {}):
                raise ValueError(f"{name} plan {i} : source inconnue")
        selected.append(video)
    if ids and set(ids) - seen:
        raise ValueError("Identifiant absent du lot")
    if day and len(selected) != 2:
        raise ValueError(
            f"{day} : {len(selected)} vidéo(s) programmée(s), deux requises"
        )
    if not selected:
        raise ValueError("Lot vide")
    return selected


def fingerprint(video):
    files = [
        *Path(".").glob("*.py"),
        Path("requirements.txt"),
        Path("audition/generate.py"),
        Path("audition/sha256.json"),
        *(Path("voice") / video["id"]).glob("*"),
    ]
    inputs = [(str(p), digest(p)) for p in sorted(files) if p.is_file()]
    data = json.dumps([video, inputs], sort_keys=True).encode()
    return hashlib.sha256(data).hexdigest()


def credits(records, video, custom):
    credits = [video["title"]]
    for item in records:
        if item["provider"] == "Commons":
            credits.append(
                f"{item['credit']} · {item['license']} {item['license_url']} · {item['page']} · recadrage et animation"
            )
        else:
            credits.append(item["credit"])
    if not custom and video.get("narrator") == "D":
        credits.append(
            "Voix synthétique D · Supertone Supertonic 3 M5 · https://huggingface.co/Supertone/supertonic-3/blob/main/LICENSE"
        )
    elif not custom:
        credits.append(
            "Voix synthétique Piper, UPMC Pierre · données CC BY-SA 4.0 · https://github.com/marytts/upmc-pierre-data"
        )
    return "\n".join(dict.fromkeys(credits)) + "\n"


def process(video, output, library, resume):
    name = video["id"]
    key = fingerprint(video)
    paths = {ext: output / f"{name}.{ext}" for ext in ["mp4", "jpg", "json", "txt"]}
    if resume and all(p.exists() for p in paths.values()):
        try:
            old = json.loads(paths["json"].read_text())
        except (ValueError, OSError):
            old = {}
        if not isinstance(old, dict):
            old = {}
        if old.get("key") == key and old.get("quality", {}).get("sha256") == digest(
            paths["mp4"]
        ):
            LOG.info("%s déjà validé, reprise au suivant", name)
            return
    start = time.monotonic()
    with tempfile.TemporaryDirectory(dir=output) as temp:
        work = Path(temp)
        tl = timeline(video, work)
        mix(tl, work, video.get("music", False))
        sources = [
            library.choose(s, video.get("assets", {}), t["frames"])
            for s, t in zip(video["scenes"], tl, strict=True)
        ]
        render(video, tl, sources, work)
        result = inspect(work / "film.mp4", tl, work / "sheet.jpg")
        if not tl[0]["personal"] and video.get("narrator") == "D":
            from voice_d import word_count

            result.update(
                narrator="Supertonic 3 M5",
                words=word_count(video),
                wpm=round(word_count(video) * 60 / result["duration"], 2),
            )
        result["render_seconds"] = round(time.monotonic() - start, 1)
        records = [item for _, item in sources]
        save(
            work / "sources.json",
            dict(
                key=key,
                title=video["title"],
                sources=video["sources"],
                shots=records,
                timeline=tl,
                quality=result,
            ),
        )
        (work / "credits.txt").write_text(
            credits(records, video, tl[0]["personal"]), encoding="utf-8"
        )
        for src, ext in [
            ("sources.json", "json"),
            ("credits.txt", "txt"),
            ("sheet.jpg", "jpg"),
            ("film.mp4", "mp4"),
        ]:
            (work / src).replace(paths[ext])
        LOG.info("Validé %s · %s", name, result)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("batch.json"))
    parser.add_argument("--output", type=Path, default=Path("output"))
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--check", action="store_true")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--day")
    group.add_argument("--ids", nargs="+")
    args = parser.parse_args()
    videos = select(json.loads(args.input.read_text()), args.day, args.ids)
    LOG.info("%d vidéo(s) sélectionnée(s)", len(videos))
    if args.check:
        return
    args.output.mkdir(parents=True, exist_ok=True)
    library = Library()
    os.environ.pop("COVERR_API_KEY", None)  # Keep the API key out of FFmpeg children.
    failures = []
    for video in videos:
        library.used.clear()
        try:
            process(video, args.output, library, args.resume)
        except Exception as exc:
            failures.append(video["id"])
            LOG.error("%s : %s : %s", video["id"], type(exc).__name__, exc)
    if failures:
        sys.exit("Échecs : " + ", ".join(failures))


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    main()
