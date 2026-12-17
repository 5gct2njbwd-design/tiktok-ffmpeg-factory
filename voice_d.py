"""Supertonic M5. Align the actual speech after trimming and tempo adjustment."""

from difflib import SequenceMatcher
import json
import re

import numpy as np

from audition.generate import ROOT, VOICES, prepare, supertonic, tokens
from common import LOG, ff
from narration import RATE


def align_words(text, observed):
    # Match exact lexical units only. Keep the whole cue if no split is reliable.
    words = text.split()
    units = [tokens(word) for word in words]
    flat = [w for group in units for w in group]
    matches = SequenceMatcher(None, flat, [w["word"] for w in observed], autojunk=False)
    times = {}
    for a, b, size in matches.get_matching_blocks():
        for j in range(size):
            times[a + j] = round(observed[b + j]["start"] * RATE)
    starts = []
    pos = 0
    for group in units:
        starts.append(times.get(pos) if group else None)
        pos += len(group)
    starts[0] = 0
    return starts


def trimmed(samples, rate):
    active = np.flatnonzero(np.abs(samples) > 0.005)
    if not len(active) or not np.isfinite(samples).all():
        raise ValueError("Prise D invalide")
    return samples[
        max(0, active[0] - round(rate * 0.055)) : active[-1] + round(rate * 0.095)
    ]


def word_count(video):
    return sum(
        1
        for scene in video["scenes"]
        for word in scene["text"].split()
        if re.search(r"\w", word)
    )


def produce(video, work, *, natural=False):
    import soundfile as sf
    from vosk import KaldiRecognizer, Model, SetLogLevel

    from contextlib import nullcontext
    import os

    shared = os.environ.get("V3_SHARED_CACHE") == "1"
    ROOT.mkdir(exist_ok=True, parents=True)
    with (ROOT / "prepare.lock").open("a") if shared else nullcontext() as lock:
        if shared:
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX)
        prepare({"super", "vosk.zip"})
        SetLogLevel(-1)
        aligner = Model(str(ROOT / "vosk-model-small-fr-0.22"))
        tts = supertonic()
    style = tts.get_voice_style(VOICES["D"])
    speed = float(video.get("speed", 1.12))
    if not 1.10 <= speed <= 1.15:
        raise ValueError("Vitesse D hors de [1.10, 1.15]")
    scenes = video["scenes"]
    clips = []
    for i, scene in enumerate(scenes):
        np.random.seed(scene.get("seed", 21 + i) if natural else 21 + i)
        audio, _ = tts.synthesize(
            scene["text"], style, lang="fr", speed=speed, total_steps=10
        )
        clips.append(trimmed(audio.squeeze(), tts.sample_rate))

    pauses = [float(s.get("pause", 0.12)) for s in scenes]
    if not all(0 <= p <= 1 for p in pauses):
        raise ValueError("pause hors limites")
    count = word_count(video)
    speech = sum(map(len, clips)) / tts.sample_rate
    target = count * 60 / 172
    tempo = 1.0
    if not natural and not 166 <= count * 60 / (speech + sum(pauses)) <= 179:
        tempo = float(np.clip(speech / max(0.1, target - sum(pauses)), 0.88, 1.12))
    LOG.info("Voix D, vitesse %.2f, correction atempo %.4f", speed, tempo)
    tracks = []
    for scene, clip, pause in zip(scenes, clips, pauses, strict=True):
        src = work / "take.wav"
        sf.write(src, clip, tts.sample_rate)
        args = [] if tempo == 1 else ["-af", f"atempo={tempo}"]
        raw = ff("-i", src, *args, "-ar", str(RATE), "-f", "f32le", "-")
        audio = np.frombuffer(raw, "<f4")
        sf.write(src, audio, RATE)
        pcm = ff("-i", src, "-ar", "16000", "-f", "s16le", "-")
        text = scene["text"]
        grammar = json.dumps([" ".join(tokens(text))], ensure_ascii=False)
        rec = KaldiRecognizer(aligner, 16000, grammar)
        rec.SetWords(True)
        rec.AcceptWaveform(pcm)
        observed = json.loads(rec.FinalResult()).get("result", [])
        starts = align_words(text, observed)
        tracks.append((audio, starts, pause))
    return tracks
