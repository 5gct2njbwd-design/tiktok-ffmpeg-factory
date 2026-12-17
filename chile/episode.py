"""Episode edit only. Keep the V2.1 synthesizer, compositor and MP4 checks."""

from pathlib import Path
import json
import logging
import tempfile

import numpy as np
from common import FPS, save
from montage import render, cues
from narration import RATE, STEP, write_wave, mix
from quality import inspect, require, check_cues
from voice_d import produce, word_count

ROOT = Path(__file__).parent
NAME = "chile-miners-2010"
SPEED = 1.11
# Extra breaths after each paragraph. Internal pauses come from M5 itself.
GAPS = [
    0.11,
    0.08,
    0.23,
    0.09,
    0.16,
    0.13,
    0.09,
    0.38,
    0.16,
    0.11,
    0.25,
    0.08,
    0.07,
    0.07,
    0.09,
    0.12,
    0.23,
]
# First spoken word, optional caption split, emphasis, shot, horizontal focus.
CUTS = [
    ((0, 0), 3, "dix-sept", "tunnel", 0.5),
    ((0, 6), 4, "vie", "portrait", 0.5),
    ((1, 0), 4, "Chili", "200", 0.51),
    ((1, 8), 4, "piégés", "fall", 0.5),
    ((1, 17), 8, "remonter", "depth", 0.5),
    ((3, 0), 3, "dérisoires", "refuge", 0.5),
    ((3, 9), 2, "bouchée", "food", 0.5),
    ((4, 0), 3, "forages", "rig", 0.5),
    ((4, 8), 9, "dix-septième", "215", 0.71),
    ((6, 0), 3, "papier", "probe", 0.5),
    ((6, 9), 4, "espagnol", "201", 0.53),
    ((8, 0), None, "33", "note", 0.5),
    ((9, 0), 3, "vivants", "7", 0.47),
    ((10, 0), None, "difficile", "10", 0.57),
    ((11, 0), 4, "tunnel", "shaft", 0.5),
    ((11, 8), 7, "capsule", "5", 0.33),
    ((12, 0), 3, "profondeurs", "waiting", 0.5),
    ((13, 0), 4, "octobre", "2", 0.26),
    ((13, 9), 3, "surface", "21", 0.47),
    ((14, 0), None, "monde", "28", 0.53),
    ((15, 0), None, "jours", "216", 0.55),
    ((15, 5), 6, "libres", "205", 0.395),
]


def paragraphs():
    script = (ROOT / "narration.txt").read_text().strip()
    speech = (
        script.replace("5 août 2010", "cinq août deux mille dix")
        .replace("12 au 13", "douze au treize")
        .replace(" :", ",")
        .replace("« ", "")
        .replace(" »", "")
    )
    scenes = [
        dict(text=p, pause=g) for p, g in zip(speech.split("\n\n"), GAPS, strict=True)
    ]
    scenes[14]["seed"] = 75
    return script, dict(speed=SPEED, scenes=scenes)


def edit(script, video, takes, work):
    # Anchor every shot to the final PCM. Only date and quotation typography differ.
    track, anchors, words = [], {}, []
    pos = 0
    for i, (s, (a, starts, gap)) in enumerate(zip(video["scenes"], takes, strict=True)):
        for j, (word, start) in enumerate(zip(s["text"].split(), starts, strict=True)):
            if (i, j) in ((1, 4), (1, 5)):
                continue
            word = {
                (1, 1): "5",
                (1, 3): "2010,",
                (13, 5): "12",
                (13, 7): "13",
                (7, 4): "espagnol :",
                (8, 0): "« Nous",
                (8, 7): "33. »",
            }.get((i, j), word)
            anchors[i, j] = len(words)
            words.append((word, None if start is None else pos + start))
        clip = np.pad(a, (0, round(RATE * gap)))
        pos += len(clip)
        track.append(clip)
    displayed = " ".join(w for w, _ in words).replace(" ", " ")
    require(
        displayed
        == " ".join(script.split()).replace("les trente-trois. »", "les 33. »"),
        "texte du récit",
    )
    total = round(pos / STEP)
    pcm = np.concatenate(track)
    write_wave(
        work / "voice.wav", np.pad(pcm, (0, max(0, total * STEP - pos)))[: total * STEP]
    )
    cuts = [anchors[key] for key, *_ in CUTS] + [len(words)]
    frames = [round(words[i][1] / STEP) for i in cuts[:-1]] + [total]
    scenes, tl = [], []
    for i, (_, split, accent, asset, x) in enumerate(CUTS):
        selection = words[cuts[i] : cuts[i + 1]]
        frame = frames[i]
        t = dict(
            start=frame,
            frames=frames[i + 1] - frame,
            words=[w for w, _ in selection],
            offsets=[None if n is None else n - frame * STEP for _, n in selection],
        )
        t["cues"] = cues(t, accent, split)
        scenes.append(
            dict(asset=asset, accent=accent, break_after=split, focus=[x, 0.5, 1])
        )
        tl.append(t)
    check_cues(tl)
    wpm = word_count(video) * 60 * FPS / total
    require(65 <= total / FPS <= 80 and 170 <= wpm <= 185, "durée et débit")
    return dict(scenes=scenes), tl


def main():
    import subprocess
    from chile.art import decorate, music, sources
    from common import run

    out = Path("output")
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as folder:
        work = Path(folder)
        script, video = paragraphs()
        takes = produce(video, work, natural=True)
        edit_list, tl = edit(script, video, takes, work)
        media = sources(edit_list["scenes"], work)
        mix(tl, work, True, soundtrack=music)
        render(edit_list, tl, media, work, decorate=decorate)
        path = work / "film.mp4"
        q = inspect(path, tl, work / "sheet.jpg")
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
        check = subprocess.run(
            [
                "ffmpeg",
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
        require(
            "black_start:" not in check.stderr and "silence_start:" not in check.stderr,
            "noir ou silence",
        )
        q.update(
            words=word_count(video),
            wpm=round(word_count(video) * 60 / q["duration"], 2),
            narrator="Supertonic 3 · M5 (D)",
            speed=SPEED,
            atempo=1,
            pitch_shift=0,
            black_intervals_100ms=0,
            silent_intervals_400ms=0,
            mean_shot_seconds=round(q["duration"] / len(tl), 2),
        )
        records = [item for _, item in media]
        refs = [
            "https://www.bbc.co.uk/news/world-latin-america-11054376",
            "https://www.bbc.co.uk/news/world-latin-america-11539784",
            "https://earthobservatory.nasa.gov/IOTD/view.php?id=46018",
        ]
        save(
            work / "report.json",
            dict(
                id=NAME,
                script=script,
                quality=q,
                ffprobe=probe,
                changes=[
                    "Synthèse par paragraphe, vitesse unique, sans étirement.",
                    "Dates prononcées en lettres. Débit mesuré avec les pauses sur le texte prononcé.",
                    "Repères Vosk après synthèse, plans calés sur les mots. Pause avant le billet.",
                    "Musique originale V2 avec résolution harmonique au sauvetage.",
                ],
                limits=[
                    "Les repères sont automatiques. « rationnent » est hors lexique Vosk, sans coupe sur ce mot.",
                    "Les plans souterrains et le forage sont des reconstitutions. Schémas hors échelle.",
                    "Archives recadrées et parfois agrandies. Deux cadrages du même cliché pour le billet.",
                    "Le texte du billet en français est la traduction fournie.",
                ],
                paragraphs=video["scenes"],
                sources=refs,
                shots=records,
                timeline=tl,
            ),
        )
        lines = [
            "Les Marges de l’Histoire · Les 33 mineurs chiliens, 2010",
            "Voix de synthèse D · Supertone Supertonic 3 M5 · https://huggingface.co/Supertone/supertonic-3/blob/main/LICENSE",
            "Musique et schémas originaux · Les Marges de l’Histoire",
            "Reconstitutions générées avec OpenAI ImageGen. Les personnes illustrées sont fictives.",
            "Contexte documentaire",
            *refs,
            "",
            "Archives Wikimedia Commons · recadrage vertical, animation et sous-titres",
        ]
        for i, r in enumerate(records, 1):
            if r["kind"] == "archive":
                lines.append(
                    f"Plan {i:02} · {r['credit']} · {r['license']} · {r['license_url']}\n{r['page']}"
                )
            else:
                lines.append(f"Plan {i:02} · Illustration · {r['provider']}")
        (work / "credits.txt").write_text("\n".join(lines) + "\n")
        for src, ext in [
            ("film.mp4", "mp4"),
            ("sheet.jpg", "jpg"),
            ("report.json", "json"),
            ("credits.txt", "txt"),
        ]:
            (work / src).replace(out / f"{NAME}.{ext}")
        print("Chili vérifié", q, probe)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
