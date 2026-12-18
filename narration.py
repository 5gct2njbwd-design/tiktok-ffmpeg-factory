"""One spoken phrase per shot. All offsets are integer PCM samples."""

import re
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np

from common import CACHE, FPS, LOG, digest, ff, request

RATE = 22050
STEP = RATE // FPS
MODEL = "fr_FR-upmc-medium.onnx"
ROOT = "https://huggingface.co/rhasspy/piper-voices/resolve/main/fr/fr_FR/upmc/medium/"
HASHES = {
    MODEL: "5fb1f33170653efe62f5d209d7c89743c5402e24e6010cb0b66cd39ec836e315",
    MODEL + ".json": "ee6df9a4ee72b042c0f8dc666bf3045c8a0c126c71b7bc5e45d2c61bcbdf8954",
}


@lru_cache(maxsize=1)
def speaker():
    import onnxruntime
    from piper_tts import PiperVoice

    CACHE.mkdir(exist_ok=True)
    for name, expected in HASHES.items():
        path = CACHE / name
        if not path.exists() or digest(path) != expected:
            temp = CACHE / (name + ".part")
            request(
                ROOT + name,
                hosts=(
                    "huggingface.co",
                    "cdn-lfs.huggingface.co",
                    "us.aws.cdn.hf.co",
                    "cdn-lfs.hf.co",
                    "cas-bridge.xethub.hf.co",
                    "cdn-lfs-us-1.hf.co",
                ),
                dest=temp,
            )
            if digest(temp) != expected:
                raise ValueError("Empreinte Piper incorrecte")
            temp.replace(path)
    onnxruntime.set_seed(42)
    voice = PiperVoice.load(CACHE / MODEL, include_alignments=True)
    if (
        voice.config.speaker_id_map.get("pierre") != 1
        or voice.config.sample_rate != RATE
    ):
        raise ValueError("Voix Pierre absente")
    return voice


def synth(text, scale):
    from piper_tts import SynthesisConfig

    cfg = SynthesisConfig(
        speaker_id=1, length_scale=scale, noise_scale=0.47, noise_w_scale=0.29
    )
    samples = []
    starts = []
    offset = 0
    for part in speaker().synthesize(text, cfg, include_alignments=True):
        if not part.phoneme_alignments:
            raise ValueError("Alignements Piper absents")
        first = True
        for a in part.phoneme_alignments:
            if a.phoneme == " ":
                first = True
            elif first and a.phoneme not in "^$.,!?;:":
                starts.append(offset)
                first = False
            offset += int(a.num_samples)
        samples.append(part.audio_float_array)
    audio = np.concatenate(samples)
    if not starts or offset != len(audio):
        raise ValueError("Synchronisation Piper incohérente")
    trim = max(0, starts[0] - int(0.065 * RATE))
    return audio[trim:], [t - trim for t in starts]


def write_wave(path, audio):
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", ""))
        w.writeframes((np.clip(audio, -1, 1) * 32760).astype("<i2").tobytes())


def personal(folder, index):
    paths = [
        p
        for p in folder.glob(f"{index:02}.*")
        if p.suffix.lower() in (".m4a", ".mp3", ".wav")
    ]
    if len(paths) != 1:
        raise ValueError(
            f"Un enregistrement attendu : {folder}/{index:02}.m4a, .mp3 ou .wav"
        )
    raw = ff(
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        paths[0],
        "-t",
        "10",
        "-ac",
        "1",
        "-ar",
        str(RATE),
        "-f",
        "f32le",
        "-",
    )
    return np.frombuffer(raw, "<f4"), [0]


def timeline(video, work):
    folder = Path("voice") / video["id"]
    custom = folder.is_dir()
    scale = float(video.get("length_scale", 1.04))
    if not 0.85 <= scale <= 1.25:
        raise ValueError("length_scale hors limites")
    narrator = video.get("narrator", "piper")
    if narrator not in ("D", "piper"):
        raise ValueError("Narrateur inconnu")
    takes = None
    if not custom and narrator == "D":
        from voice_d import produce

        takes = produce(video, work)
    timeline = []
    tracks = []
    frame = 0
    for i, scene in enumerate(video["scenes"], 1):
        if takes is not None:
            audio, starts, pause = takes[i - 1]
        else:
            audio, starts = (
                personal(folder, i) if custom else synth(scene["text"], scale)
            )
            pause = float(scene.get("pause", 0.19))
        if (
            not np.isfinite(audio).all()
            or np.max(np.abs(audio)) < 0.015
            or np.std(audio) < 0.002
        ):
            raise ValueError(f"Voix absente au plan {i}")
        if not 0 <= pause <= 1:
            raise ValueError("pause hors limites")
        frames = max(2 * FPS, round((len(audio) + pause * RATE) / STEP))
        if frames * STEP < len(audio):
            frames += 1
        if frames > 5 * FPS:
            raise ValueError(
                f"Plan {i} trop long ({frames / FPS:.1f} s), scinder la phrase"
            )
        LOG.info("Plan %02d %.2f s, %d repères", i, frames / FPS, len(starts))
        text = scene.get("display", scene["text"]).strip()
        words = re.findall(r"\S+", text)
        if len(words) != len(starts) or "display" in scene:
            starts = starts[:1]  # One full cue, never invent intermediate timestamps.
        timeline.append(
            dict(
                start=frame,
                frames=frames,
                words=words,
                offsets=starts,
                speech_samples=len(audio),
                personal=custom,
            )
        )
        tracks.append(np.pad(audio, (0, frames * STEP - len(audio))))
        frame += frames
    if not 60 * FPS <= frame <= 90 * FPS:
        raise ValueError(f"Durée {frame / FPS:.2f} s hors de [60, 90]")
    if takes is not None:
        from voice_d import word_count

        wpm = word_count(video) * 60 * FPS / frame
        LOG.info("Débit D avec pauses : %.1f mots/min", wpm)
        if not 165 <= wpm <= 180:
            raise ValueError(
                f"Débit D hors cible ({wpm:.1f} mots/min), vérifier les pauses"
            )
    write_wave(work / "voice.wav", np.concatenate(tracks))
    return timeline


def score(timeline, path):
    """Original, instrumental underscore. No external recording or sample."""
    n = sum(t["frames"] for t in timeline) * STEP
    t = np.arange(n) / RATE
    rng = np.random.default_rng(42)
    bed = np.zeros(n)
    for i, notes in enumerate(
        (
            (73.42, 110, 146.83, 220),
            (58.27, 87.31, 146.83, 174.61),
            (65.41, 98, 130.81, 196),
            (55, 82.41, 130.81, 164.81),
        )
    ):
        phase = (t / 8 - i) % 4
        env = np.sin(np.pi * np.minimum(phase / 1.35, 1)) ** 2
        for j, hz in enumerate(notes):
            bed += (
                env
                * (0.19 - j * 0.032)
                * np.sin(2 * np.pi * hz * t + 0.36 * np.sin(1.7 * t + j))
            )
    beat = t % 0.8
    bed += (
        0.19
        * np.sin(2 * np.pi * (56 * beat - 0.95 * np.exp(-30 * beat)))
        * np.exp(-8 * beat)
    )
    for shot in timeline[::3]:
        start = max(0, shot["start"] * STEP - RATE // 2)
        size = min(n - start, RATE)
        air = np.convolve(rng.normal(size=size), np.ones(25) / 25, "same")
        bed[start : start + size] += 0.18 * air * np.hanning(size)
    bed *= np.minimum(1, t * 3) * np.clip((t[-1] - t) / 2, 0, 1)
    write_wave(path, bed)


def integrated_loudness(path, preprocess=""):
    """Read LUFS without touching the actual PCM. No chained lookahead filters."""
    import subprocess
    import json
    import math
    graph = (preprocess+"," if preprocess else "")+"loudnorm=I=-16:LRA=7:TP=-2:print_format=json"
    p = subprocess.run(["ffmpeg","-v","info","-nostdin","-i",str(path),"-af",graph,"-f","null","-"],
                       capture_output=True,check=True,timeout=120)
    data = json.loads(re.search(rb'\{[^{}]*"input_i"[^{}]*\}',p.stderr)[0])
    level = float(data["input_i"])
    if not math.isfinite(level):
        raise ValueError("Piste audio muette")
    return level


def mix(timeline, work, music, *, soundtrack=score, cinematic=False):
    args = ["-i", work / "voice.wav"]
    compressor = "highpass=f=68,acompressor=threshold=0.16:ratio=2:attack=10:release=100"
    graph = "[0:a]"+compressor+"[vo]"
    if music:
        soundtrack(timeline, work / "music.wav")
        args += ["-i", work / "music.wav"]
        if cinematic:
            vg = -16 - integrated_loudness(work / "voice.wav", compressor)
            bg = -26 - integrated_loudness(work / "music.wav")
            graph += f";[vo]volume={vg:.3f}dB[v];[1:a]volume={bg:.3f}dB[bed];[v][bed]amix=inputs=2:normalize=0:duration=first[mix]"
        else:
            graph += ";[1:a]volume=0.085[bed];[vo][bed]amix=inputs=2:normalize=0:duration=first[mix]"
    if cinematic:
        samples = sum(shot["frames"] for shot in timeline)*(48000//FPS)
        exact = f"aresample=48000,apad,atrim=end_sample={samples},asetpts=N/SR/TB"
        graph += (";[mix]" if music else ";[vo]")+exact+"[a]"
        ff(*args,"-filter_complex",graph,"-map","[a]",work/"premix.wav")
        gain = -16-integrated_loudness(work/"premix.wav")
        # A sample-accurate short limiter, not the three-second loudnorm lookahead.
        ff("-i",work/"premix.wav","-af",f"volume={gain:.3f}dB,alimiter=limit=0.75:attack=5:release=50:level=false:latency=true,{exact}",work/"mix.wav")
    else:
        graph += (";[mix]" if music else ";[vo]")+"loudnorm=I=-16:LRA=7:TP=-2,aresample=48000[a]"
        ff(*args,"-filter_complex",graph,"-map","[a]",work/"mix.wav")
