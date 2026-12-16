import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from audition.generate import TEXT, match, tokens
from audition.preview import edit
from media import Library
from montage import cues, framing
from quality import check_cues, streams


class AuditionTest(unittest.TestCase):
    def setUp(self):
        self.video = json.loads(Path("examples/mars.json").read_text())["videos"][0]
        self.words = tokens(TEXT)

    def test_same_text_new_voice_new_timing(self):
        anchors = []
        for speed in [0.43, 0.46]:
            take = dict(
                duration=len(self.words) * speed,
                word_starts=[i * speed for i in range(len(self.words))],
            )
            scenes, tl = edit(take, self.video)
            self.assertEqual(" ".join(s["text"] for s in scenes["scenes"]), TEXT)
            for s, t in zip(scenes["scenes"], tl, strict=True):
                t["cues"] = cues(t, s["accent"], s["break_after"])
            self.assertLessEqual(check_cues(tl)["max_anchor_delta_ms"], 17)
            anchors.append(tl[1]["start"])
        self.assertNotEqual(*anchors)

    def test_repeated_or_missing_word(self):
        words = [dict(start=i * 0.4, word=w) for i, w in enumerate(self.words)]
        with self.assertRaises(ValueError):
            match(TEXT, words[:15] + words[14:])
        with self.assertRaises(ValueError):
            match(TEXT, words[:9] + words[10:])
        self.assertIsNone(match(TEXT, words[:6] + words[7:])[6])

    def test_duration_separated_from_production(self):
        v = dict(
            codec_name="h264",
            width=1080,
            height=1920,
            avg_frame_rate="30/1",
            r_frame_rate="30/1",
            pix_fmt="yuv420p",
            nb_frames="480",
        )
        a = dict(codec_name="aac", sample_rate=48000, duration=16)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.mp4"
            p.write_bytes(b"ftypmoov")

            def inspect(**kw):
                with patch(
                    "quality.run",
                    return_value=json.dumps(
                        {"streams": [v, a], "format": {"duration": 16}}
                    ),
                ):
                    streams(p, 480, **kw)

            with self.assertRaises(ValueError):
                inspect()
            inspect(excerpt=True)
            v.update(width=512, height=910)
            with self.assertRaises(ValueError):
                inspect(excerpt=True)

    def test_avoid_upscale_zoom(self):
        self.assertLessEqual(framing(1280, 720, 2)[0], 1)
        self.assertLess(framing(1280, 720, 2)[1], framing(3840, 2160, 1)[1])
        self.assertEqual(framing(3840, 2160, 2.14, panel=True)[0], 2.14)

    def test_same_archive_fallback(self):
        lib = Library()
        scene = self.video["scenes"][0]
        with patch.object(
            lib,
            "get",
            side_effect=[RuntimeError("404"), (Path("large"), dict(duration=205))],
        ) as get:
            _, record = lib.choose(scene, self.video["assets"], 90)
        first, last = (call.args[0] for call in get.call_args_list)
        self.assertTrue(first["url"].endswith("~orig.mp4"))
        self.assertTrue(last["url"].endswith("~large.mp4"))
        self.assertEqual(first["id"], last["id"])
        self.assertEqual(record["variant"], "large")
