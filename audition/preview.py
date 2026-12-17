"""Render only the 15–20 second audition, using the existing V2 compositor."""

import argparse
import json
import logging
import tempfile
from pathlib import Path

from audition.generate import TEXT, VOICES
from common import FPS, digest, ff, save
from media import Library
from montage import render
from narration import RATE, STEP, mix
from quality import inspect, require

# (first word, second cue, shot in the reference episode, highlighted word).
# Cuts follow the selected recording. No absolute timestamps shared across voices.
BEATS = [
    (0, 4, 9, "terreur"),
    (8, 12, 2, "personne"),
    (15, 20, 3, "millions"),
    (23, 28, 17, "seul"),
    (31, 34, 1, "complexes"),
]


def edit(take, reference):
    words = TEXT.split()
    starts = take["word_starts"]
    total = round(take["duration"] * FPS)
    require(15 * FPS <= total <= 20 * FPS, "durée d’essai")
    require(len(starts) == len(words), "texte de l’essai")
    scenes = []
    timeline = []
    for i, (first, split, source, accent) in enumerate(BEATS):
        last = BEATS[i + 1][0] if i + 1 < len(BEATS) else len(words)
        if starts[first] is None or starts[split] is None:
            raise ValueError(f"Vérifier l’alignement du plan {i + 1}")
        frame = round(starts[first] * FPS) if i else 0
        end = round(starts[last] * FPS) if last < len(words) else total
        require(60 <= end - frame <= 150, "plan hors rythme")
        scene = reference["scenes"][source - 1].copy()
        scene.pop("display", None)
        scene.update(
            text=" ".join(words[first:last]), break_after=split - first, accent=accent
        )
        scenes.append(scene)
        timeline.append(
            dict(
                start=frame,
                frames=end - frame,
                words=words[first:last],
                offsets=[
                    None if a is None else round(a * RATE) - frame * STEP
                    for a in starts[first:last]
                ],
            )
        )
    return dict(reference, scenes=scenes), timeline


def preview(letter, folder, out):
    reference = json.loads(Path("examples/mars.json").read_text())["videos"][0]
    meta = json.loads((folder / "mesures.json").read_text())
    take = meta["samples"][letter]
    path = folder / f"{letter}.m4a"
    require(
        meta["text"] == TEXT and take["style"] == VOICES[letter],
        "paragraphe ou voix modifiée",
    )
    require(
        digest(path) == take["sha256"],
        "empreinte audio différente, regénérer les repères",
    )
    video, tl = edit(take, reference)
    lib = Library()
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as folder_name:
        work = Path(folder_name)
        samples = sum(t["frames"] for t in tl) * STEP
        ff(
            "-i",
            path,
            "-af",
            f"aresample={RATE},apad,atrim=end_sample={samples}",
            "-ac",
            "1",
            work / "voice.wav",
        )
        mix(tl, work, True)
        sources = [
            lib.choose(scene, video["assets"], t["frames"])
            for scene, t in zip(video["scenes"], tl, strict=True)
        ]
        render(video, tl, sources, work)
        result = inspect(work / "film.mp4", tl, work / "planche.jpg", excerpt=True)
        ff(
            "-xerror",
            "-i",
            work / "film.mp4",
            "-map",
            "0:v",
            "-map",
            "0:a",
            "-f",
            "null",
            "-",
        )
        records = [item for _, item in sources]
        save(
            out / "extrait.json",
            dict(
                voice=letter,
                voice_sha256=take["sha256"],
                text=TEXT,
                sources=video["sources"],
                shots=records,
                timeline=tl,
                quality=result,
            ),
        )
        (out / "credits.txt").write_text(
            "Les Marges de l’Histoire · Mars, 18 février 2021\nCourtesy NASA/JPL-Caltech\n"
            f"Voix synthétique d’essai {letter} · {take['style']} · "
            + (
                "Kyutai Pocket TTS, CC BY 4.0, Javert (Butter, don CC0)"
                if letter == "A"
                else "Supertone Supertonic 3, OpenRAIL-M"
            )
            + "\n"
        )
        (work / "film.mp4").replace(out / f"Mars-{letter}.mp4")
        (work / "planche.jpg").replace(out / "planche.jpg")
        print("Extrait vérifié", result)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--voice", default="B", choices=list(VOICES))
    parser.add_argument("--folder", type=Path, default=Path("output/voix"))
    parser.add_argument("--out", type=Path, default=Path("output/extrait"))
    args = parser.parse_args()
    preview(args.voice, args.folder, args.out)
