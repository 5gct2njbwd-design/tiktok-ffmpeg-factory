"""One continuous Charon take. Never switch voices or retry an API automatically."""
from contextlib import nullcontext
import json
import hashlib
import os
from pathlib import Path

import numpy as np

from audition.cloud_voice import GEMINI_MODEL, STYLE, CINEMATIC_STYLE, gemini
from audition.generate import ROOT, prepare, tokens
from common import ff
from narration import RATE
from voice_d import align_words, trimmed

NARRATOR = "Gemini 3.8 Flash TTS · Charon"
CREDIT = "Voix de synthèse IA · Google Gemini 3.8 Flash TTS · Charon · https://ai.google.dev/gemini-api/docs/speech-generation"


def cache_path(video):
    text = "\n\n".join(p["text"] for p in video["scenes"])
    style = CINEMATIC_STYLE if video.get("version") == 4 else STYLE
    fingerprint = hashlib.sha256(json.dumps([GEMINI_MODEL,"Charon",style,text],
                                            ensure_ascii=False).encode()).hexdigest()
    return Path(".cache/charon") / (fingerprint + ".wav")


def produce(video, work, *, source=None):
    """Return one PCM array and one measured absolute sample offset per text word.
    source is only for local/CI reuse of a previously generated recording.
    """
    from vosk import KaldiRecognizer, Model, SetLogLevel

    paragraphs = [p["text"] for p in video["scenes"]]
    if not paragraphs or not all(p.strip() for p in paragraphs):
        raise ValueError("Narration Charon vide")
    text = "\n\n".join(paragraphs)
    if len(text) > 1600:
        raise ValueError("Texte Charon au-delà de la limite interne de 1600 caractères")

    # Prepare the alignment model before any API call.
    ROOT.mkdir(exist_ok=True, parents=True)
    shared = os.environ.get("V3_SHARED_CACHE") == "1"
    with (ROOT / "prepare.lock").open("a") if shared else nullcontext() as lock:
        if shared:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        prepare({"vosk.zip"})
        SetLogLevel(-1)
        aligner = Model(str(ROOT / "vosk-model-small-fr-0.22"))

    if source is None:
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("GEMINI_API_KEY absent; aucune voix de remplacement automatique")
        source = work / "charon-original.wav"
        source.write_bytes(gemini(text, "Charon", key, style=CINEMATIC_STYLE) if video.get("version") == 4 else gemini(text, "Charon", key))

    # No time-stretch, pitch change or artificial paragraph pauses.
    raw = ff("-i", source, "-ar", str(RATE), "-ac", "1", "-f", "f32le", "-")
    audio = trimmed(np.frombuffer(raw, "<f4"), RATE)
    aligned = work / "charon-alignment.wav"
    import soundfile as sf
    sf.write(aligned, audio, RATE)
    pcm = ff("-i", aligned, "-ar", "16000", "-ac", "1", "-f", "s16le", "-")
    grammar = json.dumps([" ".join(tokens(p)) for p in paragraphs], ensure_ascii=False)
    rec = KaldiRecognizer(aligner, 16000, grammar)
    rec.SetWords(True)
    observed = []
    for i in range(0, len(pcm), 8000):
        if rec.AcceptWaveform(pcm[i:i+8000]):
            observed.extend(json.loads(rec.Result()).get("result", []))
    observed.extend(json.loads(rec.FinalResult()).get("result", []))
    if not observed:
        raise ValueError("Aucun mot reconnu dans la narration Charon")
    starts = align_words(text, observed)
    if sum(t is not None for t in starts) < 0.88 * len(starts):
        raise ValueError("Alignement Charon insuffisant; vérifier la diction et les ancres")
    return audio, starts
