"""Isolated audition. No permanent narrator selection or long-form rendering."""

import argparse
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
import subprocess
import time
import zipfile

import numpy as np
import requests

from common import digest, ff, save

TEXT = (
    "La NASA allait vivre sept minutes de terreur. Et personne sur Terre ne pouvait intervenir. "
    "À des millions de kilomètres de notre planète, un robot devait réussir seul l’un des "
    "atterrissages les plus complexes de l’histoire spatiale."
)
ROOT = Path(".cache/audition")
VOICES = {"A": "javert", "B": "M2", "C": "M4", "D": "M5", "E": "M1"}
RELEASE = {
    "super": "https://huggingface.co/Supertone/supertonic-3/resolve/3cadd1ee6394adea1bd021217a0e650ede09a323/",
    "pock": "https://huggingface.co/kyutai/pocket-tts-without-voice-cloning/resolve/0fc18535ef60b43603130f82832a2b6dbbe6b04b/languages/french/",
}
VOSK_URL = "https://alphacephei.com/vosk/models/vosk-model-small-fr-0.22.zip"


def prepare(which):
    checks = json.loads(Path(__file__).with_name("sha256.json").read_text())
    for name, expected in checks.items():
        group, _, filename = name.partition("/")
        if group not in which:
            continue
        path = ROOT / name
        if path.exists() and digest(path) == expected:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        url = VOSK_URL if name == "vosk.zip" else RELEASE[group] + filename
        for attempt in range(3):
            temp = path.with_suffix(".part")
            try:
                with requests.get(url, timeout=(15, 120), stream=True) as resp:
                    resp.raise_for_status()
                    with temp.open("wb") as file:
                        for block in resp.iter_content(512 * 1024):
                            file.write(block)
                if digest(temp) != expected:
                    raise ValueError(f"SHA-256 incorrect pour {name}")
                temp.replace(path)
                break
            except (ValueError, requests.RequestException):
                if attempt == 2:
                    raise RuntimeError(
                        f"Téléchargement refusé ou incomplet : {name}"
                    ) from None
                time.sleep(2**attempt)
            finally:
                temp.unlink(missing_ok=True)
    if "vosk.zip" in which:
        with zipfile.ZipFile(ROOT / "vosk.zip") as archive:
            archive.extractall(ROOT)


def pocket():
    import pocket_tts
    import torch
    import yaml
    from pocket_tts import TTSModel

    torch.set_num_threads(2)
    root = (ROOT / "pock").resolve()
    cfg = yaml.safe_load(
        (Path(pocket_tts.__file__).parent / "config/french.yaml").read_text()
    )
    cfg["weights_path"] = str(root / "model.safetensors")
    cfg["flow_lm"]["lookup_table"]["tokenizer_path"] = str(root / "tokenizer.json")
    config = root / "french.yaml"
    config.write_text(yaml.safe_dump(cfg))
    model = TTSModel.load_model(config=config, temp=0.55)
    torch.manual_seed(21)
    state = model.get_state_for_audio_prompt(root / "embeddings/javert.safetensors")
    return model.generate_audio(state, TEXT).numpy().squeeze(), model.sample_rate


def supertonic():
    from supertonic import TTS

    return TTS(model_dir=ROOT / "super", auto_download=False, intra_op_num_threads=2)


def synthesize(model, style):
    if style == "javert":
        return pocket()
    np.random.seed(21)
    audio, _ = model.synthesize(
        TEXT, model.get_voice_style(style), lang="fr", speed=0.98, total_steps=10
    )
    return audio.squeeze(), model.sample_rate


def normalize(samples, rate, output):
    import soundfile as sf

    if not np.isfinite(samples).all() or np.max(np.abs(samples)) < 0.03:
        raise ValueError("Échantillon silencieux ou invalide")
    # Keep 90 ms of lead-in. Avoid clipping the initial consonant.
    first = np.flatnonzero(np.abs(samples) > 0.012)[0]
    samples = samples[max(0, first - round(0.09 * rate)) :]
    length = len(samples) / rate
    tempo = length / np.clip(length, 15.95, 18.75)
    if not 0.83 <= tempo <= 1.12:
        raise ValueError(f"Durée brute atypique : {length:.2f} s")
    raw = ROOT / "raw.wav"
    sf.write(raw, samples, rate)
    ff(
        "-i",
        raw,
        "-af",
        f"atempo={tempo:.6f},highpass=f=58,loudnorm=I=-16:LRA=7:TP=-2",
        "-ar",
        "48000",
        "-ac",
        "1",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        output,
    )
    raw.unlink()
    return float(tempo)


def tokens(text):
    return re.findall("[a-zà-öø-ÿ']+", text.lower().replace("’", "'"))


def match(text, result):
    expected = tokens(text)
    observed = [w["word"] for w in result]
    # No interpolation of missing words. An unmatched spoken content word can be a repeated phrase.
    offsets = [None] * len(expected)
    for op, a, b, c, d in SequenceMatcher(
        None, expected, observed, autojunk=False
    ).get_opcodes():
        if op == "insert" and d - c == 1 and observed[c] in {"de", "le", "la"}:
            continue
        if (
            op == "delete"
            and b - a == 1
            and expected[a] in {"de", "ne", "les", "à", "des"}
        ):
            continue  # Unrecognised linking word. Leave it null, never interpolate its start.
        if op != "equal":
            raise ValueError(
                f"Vérifier la diction aux mots {a + 1}–{b + 1} : {observed[c:d]}"
            )
        offsets[a:b] = [float(w["start"]) for w in result[c:d]]
    known = [t for t in offsets if t is not None]
    if len(known) < len(expected) - 2 or any(
        b <= a for a, b in zip(known, known[1:], strict=False)
    ):
        raise ValueError("Repères non croissants")
    return offsets


def align(path, model):
    from vosk import KaldiRecognizer

    rec = KaldiRecognizer(
        model, 16000, json.dumps([" ".join(tokens(TEXT))], ensure_ascii=False)
    )
    rec.SetWords(True)
    pcm = ff("-i", path, "-ar", "16000", "-ac", "1", "-f", "s16le", "-")
    rec.AcceptWaveform(pcm)
    words = json.loads(rec.FinalResult()).get("result", [])
    return match(TEXT, words)


def build(out, letters):
    from vosk import Model, SetLogLevel
    from quality import audio

    SetLogLevel(-1)
    out.mkdir(parents=True, exist_ok=True)
    prepare({"vosk.zip"} | {"pock" if i == "A" else "super" for i in letters})
    aligner = Model(str(ROOT / "vosk-model-small-fr-0.22"))
    tts = supertonic() if any(i != "A" for i in letters) else None
    samples = {}
    for letter in letters:
        style = VOICES[letter]
        start = time.monotonic()
        path = out / f"{letter}.m4a"
        data, rate = synthesize(tts, style)
        speed = normalize(data, rate, path)
        offsets = align(path, aligner)
        seconds = float(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "csv=p=0",
                    path,
                ]
            )
        )
        if not 15 <= seconds <= 20 or offsets[-1] >= seconds:
            raise ValueError(f"Durée de {letter} incorrecte")
        samples[letter] = dict(
            style=style,
            duration=seconds,
            tempo=speed,
            word_starts=offsets,
            sha256=digest(path),
            **audio(path),
            generation_seconds=round(time.monotonic() - start, 2),
        )
        print(letter, style, seconds, samples[letter]["lufs"], flush=True)
    save(out / "mesures.json", dict(text=TEXT, samples=samples))
    (out / "Ecoute.txt").write_text(
        "Les Marges de l’Histoire · Comparatif sans musique\n\n"
        + TEXT
        + "\n\n"
        + "\n".join(
            f"{letter} · {s['duration']:.2f} s · {s['lufs']:.1f} LUFS"
            for letter, s in samples.items()
        )
        + "\n\nVoix synthétiques à comparer au même volume.\n"
        "A · Kyutai Pocket TTS français, Javert (Butter, don CC0), modèle CC BY 4.0.\n"
        "https://huggingface.co/kyutai/pocket-tts-without-voice-cloning\n"
        "B, C, D, E · Supertone Supertonic 3, M2, M4, M5, M1, OpenRAIL-M.\n"
        "https://huggingface.co/Supertone/supertonic-3/blob/main/LICENSE\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("output/voix"))
    parser.add_argument("--only", choices=list(VOICES))
    args = parser.parse_args()
    build(args.out, args.only or VOICES)
