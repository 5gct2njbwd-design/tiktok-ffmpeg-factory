import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from common import digest, request
from media import Library, commons, focus, probe
from montage import cues, layout, crop
from narration import RATE, personal, timeline, write_wave
from quality import check_cues
from render import select, process, fingerprint


class FactoryTest(unittest.TestCase):
    def setUp(self):
        self.v = json.loads(Path("examples/mars.json").read_text())["videos"][0]
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = Path(self.tmp.name)

    def test_calendar(self):
        day = "2027-01-15"
        first = dict(self.v, publish_on=day)
        second = dict(first, id="partie-2")
        data = {
            "videos": [first, second, dict(first, id="autre", publish_on="2027-01-16")]
        }
        self.assertEqual(select(data, day), [first, second])
        self.assertEqual(select(data, ids=["partie-2"]), [second])
        with self.assertRaises(ValueError):
            select(data, "2027-01-16")

    def test_reject_invalid(self):
        for v in [
            dict(self.v, id="../x"),
            dict(self.v, scenes=[]),
            dict(self.v, date="1999-01-01"),
            self.v,
        ]:
            with self.assertRaises(ValueError):
                select({"videos": [self.v, v]})

    def test_timing_and_duplicates(self):
        t = dict(
            words="Sur Mars, une roue tourne.".split(),
            frames=90,
            offsets=[1000, 10000, 30000, 43000, 50000],
        )
        t["cues"] = cues(t, "roue", 2)
        self.assertEqual(check_cues([t])["cues"], 2)
        self.assertEqual(t["cues"][1]["first"], 41)
        t["cues"][1]["lines"][0].append("une")
        with self.assertRaises(ValueError):
            check_cues([t])

    def test_personal(self):
        a = np.sin(np.arange(RATE * 2) * 2 * np.pi * 220 / RATE) * 0.5
        write_wave(self.work / "01.wav", a)
        data, starts = personal(self.work, 1)
        self.assertEqual(starts, [0])
        self.assertEqual(len(data), len(a))
        with self.assertRaises(ValueError):
            personal(self.work, 2)

    def test_no_blank_substitute(self):
        with patch("media.commons", return_value=iter([])):
            with self.assertRaisesRegex(ValueError, "Aucun média"):
                Library().choose(
                    dict(visual_query="ocean", providers=["commons-image"]), {}, 90
                )

    def test_silence_rejected(self):
        with patch("narration.synth", return_value=(np.zeros(RATE), [0])):
            with self.assertRaisesRegex(ValueError, "Voix absente"):
                timeline(self.v, self.work)

    def test_bounds(self):
        with patch("narration.synth", return_value=(np.sin(np.arange(6 * RATE)), [0])):
            with self.assertRaisesRegex(ValueError, "trop long"):
                timeline(self.v, self.work)
        with self.assertRaises(ValueError):
            layout(["x" * 90])

    def test_malformed_media(self):
        path = self.work / "image"
        path.write_bytes(b"<html>not an image</html>")
        with self.assertRaises(RuntimeError):
            probe(path, "image")

    def test_secret_origin(self):
        with patch("common.requests.get") as get:
            with self.assertRaises(ValueError):
                request("https://example.org/", hosts=("example.org",), key="dummy")
            get.assert_not_called()

    def test_coverr(self):
        rows = [
            dict(id="paid", is_premium=True),
            dict(id="ai", is_ai_generated=True),
            dict(id="ok"),
        ]
        for row in rows:
            row["urls"] = {
                "mp4_download": "https://storage.coverr.co/videos/v?token=dummy"
            }
        with (
            patch.dict(os.environ, COVERR_API_KEY="dummy"),
            patch("media.request", return_value={"hits": rows}) as mock,
        ):
            lib = Library()
            with patch.object(lib, "get", return_value=(Path("x"), {"duration": 4})):
                _, item = lib.choose(
                    dict(providers=["coverr"], visual_query="sea"), {}, 90
                )
            self.assertEqual(item["id"], "ok")
            self.assertEqual(item["kind"], "illustration")
            self.assertNotIn("dummy", json.dumps(item))
            self.assertEqual(mock.call_args.kwargs["key"], "dummy")
            lib.calls = 40
            with self.assertRaises(RuntimeError):
                list(lib.coverr("sea"))

    def test_commons_rights(self):
        info = dict(
            extmetadata={"LicenseShortName": {"value": "CC BY-NC 4.0"}},
            mime="image/jpeg",
            height=900,
            width=1600,
            size=40000,
        )
        page = dict(imageinfo=[info], index=1)
        with patch("media.request", return_value=dict(query=dict(pages={"1": page}))):
            self.assertEqual(list(commons("photo", "image")), [])

    def test_movement(self):
        image = np.zeros((600, 1000, 3), np.uint8)
        image[150:430:3, 620:800] = 255
        point = focus(image)
        self.assertGreater(point[0], 0.5)
        self.assertFalse(
            np.array_equal(crop(image, point, 0, 1), crop(image, point, 1, 1))
        )

    def test_resume_checks_hash(self):
        stem = self.work / self.v["id"]
        for ext in (".mp4", ".jpg", ".txt"):
            stem.with_suffix(ext).write_text("ok")
        stem.with_suffix(".json").write_text(
            json.dumps(
                dict(
                    key=fingerprint(self.v),
                    quality=dict(sha256=digest(stem.with_suffix(".mp4"))),
                )
            )
        )
        with patch("render.timeline", side_effect=ValueError("rebuild")) as build:
            process(self.v, self.work, Library(), True)
            build.assert_not_called()
            stem.with_suffix(".mp4").write_text("broken")
            with self.assertRaisesRegex(ValueError, "rebuild"):
                process(self.v, self.work, Library(), True)
