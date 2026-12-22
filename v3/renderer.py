"""One episode, with no executable settings or episode-specific branches."""

from functools import partial
import logging
import os
import numpy as np
from PIL import Image, ImageOps

import graphics
from common import FPS, digest
from media import probe
from montage import cues, render
from narration import RATE, STEP, mix, score, write_wave
from quality import check_cues, require
from voice_d import produce, word_count


def narration(ep):
    return dict(
        version=ep.version,
        speed=ep.speed,
        scenes=[
            p.model_dump(exclude_none=True, exclude={"display"}) for p in ep.paragraphs
        ],
    )


def synchronize(ep, takes, work):
    opening = {}
    if ep.editorial:
        # Keep a 3 ms consonant margin and shift all measured anchors together.
        audio, starts, pause = takes[0]
        active = np.flatnonzero(np.abs(audio) > 0.005)
        require(len(active) > 0, "accroche muette")
        trim = max(0, int(active[0]) - round(RATE * 0.003))
        shifted = [None if t is None else max(0, t - trim) for t in starts]
        takes = [(audio[trim:], shifted, pause), *takes[1:]]
        opening["voice_onset_ms"] = round((int(active[0]) - trim) * 1000 / RATE, 2)
    track, anchors, words, missing = [], {}, [], []
    pos = 0
    for i, (para, (audio, starts, pause)) in enumerate(
        zip(ep.paragraphs, takes, strict=True)
    ):
        require(
            len(starts) == len(para.text.split())
            and np.isfinite(audio).all()
            and np.std(audio) > 0.002,
            f"narration {i}",
        )
        known = [x for x in starts if x is not None]
        require(
            known
            and known[0] == 0
            and known[-1] < len(audio)
            and all(a < b for a, b in zip(known, known[1:], strict=False)),
            f"repères {i}",
        )
        for j, word in para.tokens().items():
            anchors[i, j] = len(words)
            if starts[j] is None:
                missing.append((i, j))
            words.append((word, None if starts[j] is None else pos + starts[j]))
        clip = np.pad(audio, (0, round(RATE * pause)))
        track.append(clip)
        pos += len(clip)
    return finish_timeline(ep, np.concatenate(track), anchors, words, missing, opening, work)


def synchronize_continuous(ep, audio, starts, work):
    """Use one real take; paragraph markers only map text, never splice audio."""
    require(len(starts) == sum(len(p.text.split()) for p in ep.paragraphs)
            and np.isfinite(audio).all() and np.std(audio) > 0.002, "narration Charon invalide")
    opening = {}
    if ep.editorial:
        active = np.flatnonzero(np.abs(audio) > 0.005)
        require(len(active) > 0, "accroche muette")
        trim = max(0, int(active[0]) - round(RATE * 0.003))
        audio = audio[trim:]
        starts = [None if t is None else max(0, t - trim) for t in starts]
        opening["voice_onset_ms"] = round((int(active[0]) - trim) * 1000 / RATE, 2)
    known = [t for t in starts if t is not None]
    require(known and known[0] == 0 and known[-1] < len(audio)
            and all(a < b for a,b in zip(known, known[1:], strict=False)),
            "repères Charon non croissants")
    anchors, words, missing = {}, [], []
    offset = 0
    for i, para in enumerate(ep.paragraphs):
        for j, word in para.tokens().items():
            anchors[i,j] = len(words)
            t = starts[offset+j]
            if t is None:
                missing.append((i,j))
            words.append((word,t))
        offset += len(para.text.split())
    return finish_timeline(ep, audio, anchors, words, missing, opening, work, adaptive=True)


def retime_continuous(ep, words, indexes, total):
    """Choose adjacent real word boundaries, without changing audio or plan order."""
    base = indexes[:]
    flex = getattr(ep, "flex_timing", False)
    def frame(i):
        return total if i == len(words) else round(words[i][1] / STEP)
    beats = set(ep.editorial.beats) if ep.editorial else set()
    from functools import lru_cache

    @lru_cache(maxsize=None)
    def valid_cues(k, prev, j):
        shot = ep.shots[k-1]
        split = (base[k-1]+shot.split-prev) if shot.split else None
        if shot.split and not 0 < split < j-prev:
            return False
        chunk=words[prev:j]
        t=dict(frames=frame(j)-frame(prev), words=[w for w,_ in chunk],
               offsets=[None if n is None else n-frame(prev)*STEP for _,n in chunk])
        try:
            cs=cues(t,shot.accent,split)
            if shot.split and len(cs)!=2:
                return False
            check_cues([{**t,"cues":cs}], flex_timing=flex)
            return True
        except ValueError:
            return False

    # The explicitly planned timeline takes priority when it already passes QA.
    if flex and all(words[i][1] is not None for i in base[:-1]):
        cuts=[frame(i) for i in base]
        beat_frames=[cuts[i] for i in sorted(beats)]
        lengths=[b-a for a,b in zip(cuts,cuts[1:])]
        if (all(30<=n<=210 for n in lengths) and (not ep.editorial or lengths[0]<=105)
                and (not beats or (beat_frames[0]<=255 and max(np.diff([*beat_frames,total]))<=405))
                and all(valid_cues(k,a,b) for k,(a,b) in enumerate(zip(base,base[1:]),1))):
            return base
    states = {(base[0], 0): (0, [base[0]])}
    for k in range(1, len(base)):
        orig = base[k]
        candidates = [orig] if k == len(base)-1 else [
            j for j in range(max(1,orig-(9 if flex else 3)),min(len(words),orig+(10 if flex else 4)))
            if words[j][1] is not None and (flex or abs(frame(j)-frame(orig)) <= 30)
        ]
        new = {}
        for (prev,last_beat),(cost,path) in states.items():
            for j in candidates:
                if j <= prev:
                    continue
                length = frame(j)-frame(prev)
                lo = 30 if flex else 60
                hi = (105 if flex else 90) if k==1 and ep.editorial else (210 if flex else 150)
                if not lo <= length <= hi:
                    continue
                if k in beats and (frame(j) > (255 if flex else 228) if not last_beat else frame(j)-last_beat>(405 if flex else 360)):
                    continue
                if k == len(base)-1 and beats and frame(j)-last_beat>(405 if flex else 360):
                    continue
                if not valid_cues(k,prev,j):
                    continue
                delta=abs(j-orig)*30+(abs(frame(j)-frame(orig)) if orig==len(words) or words[orig][1] is not None else 0)
                # Prefer the exact planned boundary; otherwise respect phrase punctuation.
                if delta and j < len(words) and not words[j-1][0].endswith((".",",","!","?",";")):
                    delta+=4
                next_beat=frame(j) if k in beats else last_beat
                key=(j,next_beat)
                val=(cost+delta,path+[j])
                if key not in new or val[0]<new[key][0]:
                    new[key]=val
        require(new, f"plan Charon {k}: aucun raccord voisin fiable")
        states=new
    return min(states.values(),key=lambda x:x[0])[1]


def finish_timeline(ep, pcm, anchors, words, missing, opening, work, adaptive=False):
    pos = len(pcm)
    total = round(pos / STEP)
    duration = total / FPS
    count = word_count(narration(ep))
    wpm = count * 60 / duration
    flex = getattr(ep, "flex_timing", False)
    low, high = (56,65) if flex and ep.format == "long" else (30,55) if flex else (35,45) if ep.format == "short" else (61,75)
    require(low <= duration <= high, f"durée {duration:.2f} s hors de {low}–{high} s")
    wpm_low,wpm_high = (145,235) if flex else (165,195) if ep.format == "short" else (170,185)
    require(wpm_low <= wpm <= wpm_high, f"débit {wpm:.2f} hors de {wpm_low}–{wpm_high} mots/min")
    indexes = [anchors[s.start] for s in ep.shots] + [len(words)]
    require(
        (flex and adaptive and words[0][1] is not None) or all(words[i][1] is not None for i in indexes[:-1]), "coupe sur mot sans repère"
    )
    original_indexes = indexes[:]
    if adaptive:
        indexes = retime_continuous(ep, words, indexes, total)
        opening["retimed_shots"] = [
            {"shot":i,"word_shift":b-a} for i,(a,b) in enumerate(zip(original_indexes,indexes)) if a!=b
        ]
    frames = [round(words[i][1] / STEP) for i in indexes[:-1]] + [total]
    if ep.editorial:
        beats = [frames[i] for i in ep.editorial.beats]
        require(frames[1] <= (3.5 if flex else 3) * FPS, "premier plan au-delà de 3 s")
        require(beats[0] <= (8.5 if flex else 7.6) * FPS, "première relance après 7,6 s")
        require(max(np.diff([*beats, total])) <= (13.5 if flex else 12) * FPS, "plus de 12 s sans relance")
        opening["beat_seconds"] = [round(b / FPS, 3) for b in beats]
    scenes, tl = [], []
    for i, shot in enumerate(ep.shots):
        chunk = words[indexes[i] : indexes[i + 1]]
        frame = frames[i]
        t = dict(
            start=frame,
            frames=frames[i + 1] - frame,
            words=[w for w, _ in chunk],
            offsets=[None if n is None else n - frame * STEP for _, n in chunk],
        )
        split = (original_indexes[i] + shot.split - indexes[i]) if shot.split else None
        t["cues"] = cues(t, shot.accent, split)
        require(
            not shot.split or len(t["cues"]) == 2,
            f"coupure de sous-titre trop courte au plan {i}",
        )
        asset = ep.assets[shot.asset]
        scenes.append(
            dict(
                **shot.model_dump(exclude={"start", "split"}),
                break_after=split,
                diagram=asset.diagram,
                depth=asset.depth,
            )
        )
        tl.append(t)
    check_cues(tl, flex_timing=flex)
    require(
        [w for t in tl for w in t["words"]] == [w for w, _ in words],
        "texte absent ou répété",
    )
    write_wave(
        work / "voice.wav", np.pad(pcm, (0, max(0, total * STEP - pos)))[: total * STEP]
    )
    return (
        dict(scenes=scenes, cinematic=ep.version == 4),
        tl,
        dict(words=count, wpm=round(wpm, 2), unmatched=missing, format=ep.format, cinematic_version=ep.version, flex_timing=flex, **opening),
    )


def prepare(ep, work):
    media = []
    for i, shot in enumerate(ep.shots):
        a = ep.assets[shot.asset]
        path = work / f"asset-{i}.png"
        if a.kind == "diagram":
            graphics.section(path, a.heading)
            provider = "Schéma hors échelle"
        else:
            src = a.path()
            provider = (
                "Reconstitution IA"
                if a.kind == "reconstruction"
                else a.provider or "Création originale"
            )
            info = probe(src, a.media)
            if ep.flex_timing and ep.format == "long" and a.kind in ("reconstruction", "illustration") and a.media == "image":
                with Image.open(src) as original:
                    w, h = original.size
                    if a.crop:
                        x, y, x2, y2 = a.crop
                        w, h = x2-x, y2-y
                    require(w >= 864 and h >= 1536 and original.mode != "P",
                            f"Plan {i+1}: fournir un original portrait HD en couleurs complètes, sans planche")
            if a.crop:
                with Image.open(src) as im:
                    require(
                        a.crop[2] <= im.width and a.crop[3] <= im.height,
                        "recadrage hors image",
                    )
                    view = im.crop(a.crop)
                    if a.inset:
                        card = Image.new("RGB", (1080, 1920), "#191d22")
                        card.paste(
                            ImageOps.contain(
                                view, (918, 1060), Image.Resampling.LANCZOS
                            ),
                            (81, 246),
                        )
                        view = card
                    view.save(path)
            else:
                path = src
        entry = dict(
            a.model_dump(mode="json", exclude_none=True),
            provider=provider,
            id=shot.asset,
            query=shot.asset,
            kind="archive" if a.kind == "archive" else "illustration",
            origin=a.kind,
            offset=shot.offset,
            render_sha256=digest(path),
        )
        if a.media == "video":
            entry.update(info)
        else:
            with Image.open(path) as im:
                entry.update(width=im.width, height=im.height)
                if shot.direction and shot.direction.route:
                    require(im.width * 16 == im.height * 9, "carte V4 en 9:16 exact")
        media.append((path, entry))
    return media


def film(ep, work, media):
    provider = os.environ.get("FACTORY_VOICE_PROVIDER", "supertonic")
    if provider == "gemini":
        from .cloud_narration import NARRATOR, cache_path, produce as cloud_produce
        from shutil import copyfile
        voice = narration(ep)
        cached = cache_path(voice) if os.environ.get("FACTORY_CACHE_VOICE") == "1" else None
        reused = cached is not None and cached.is_file()
        audio, starts = cloud_produce(voice, work, source=cached if reused else None)
        if cached is not None and not reused and getattr(ep, "flex_timing", False):
            # This take already passed audio and alignment checks in cloud_produce.
            cached.parent.mkdir(parents=True, exist_ok=True)
            copyfile(work / "charon-original.wav", cached)
        edit, tl, stats = synchronize_continuous(ep, audio, starts, work)
        # Keep a synchronized and rate-validated original take if later video QA fails.
        if cached is not None and not reused:
            cached.parent.mkdir(parents=True, exist_ok=True)
            copyfile(work / "charon-original.wav", cached)
        stats.update(narrator=NARRATOR, voice_provider="gemini", speech_mode="continuous", api_calls=0 if reused else 1, cached_voice=reused)
    elif provider == "supertonic":
        takes = produce(narration(ep), work, natural=True)
        edit, tl, stats = synchronize(ep, takes, work)
    else:
        raise ValueError("FACTORY_VOICE_PROVIDER inconnu")
    logging.info("Synchronisation %s", stats)
    for (_, item), shot in zip(media, tl, strict=True):
        if item["media"] == "video":
            require(
                item["offset"] + shot["frames"] / FPS <= item["duration"],
                "archive vidéo trop courte",
            )
    soundtrack = (
        score
        if ep.music_lift is None
        else partial(graphics.music, lift_at=ep.music_lift)
    )
    if ep.version == 4:
        from cinematic import soundtrack as cinematic_score
        soundtrack = partial(cinematic_score, scenes=edit["scenes"], lift_at=ep.music_lift)
    if ep.id == "013-braquage":
        from v3.polar import polar
        soundtrack = polar
    if ep.id == "014-islande":
        from v3.nordic import nordic
        soundtrack = nordic
    if ep.id == "015-dart":
        from v3.orbit import orbit
        soundtrack = orbit
    if ep.id == "016-hudson":
        from v3.hudson import hudson
        soundtrack = hudson
    if ep.id == "017-svalbard":
        from v3.frost import frost
        soundtrack = frost
    if ep.id == "018-suez":
        from v3.harbor import harbor
        soundtrack = harbor
    mix(tl, work, True, soundtrack=soundtrack, cinematic=ep.version == 4)
    render(edit, tl, media, work, decorate=graphics.decorate)
    return tl, stats
