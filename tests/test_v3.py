import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from narration import RATE
from v3.delivery import cover
from v3.manifest import Episode, load
from v3.renderer import narration, synchronize


class PhaseOne(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = Path("episodes/chile-miners-2010.json")
        cls.ep = load(cls.path)

    def test_speech_and_explicit_typography(self):
        raw = " ".join(word for p in self.ep.paragraphs for word in p.tokens().values())
        expected = (
            Path("chile/narration.txt")
            .read_text()
            .replace("les trente-trois. »", "les 33. »")
        )
        self.assertEqual(raw.split(), expected.split())
        v = narration(self.ep)
        self.assertEqual(v["scenes"][14]["seed"], 75)
        self.assertNotIn("seed", v["scenes"][1])

    def test_bad_manifest(self):
        for key, bad in [
            ("id", "../other"),
            ("speed", 1.8),
            ("music_lift", 99),
            ("facts", []),
            ("shots", []),
            ("cover_shot", 42),
            ("unknown", False),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                Episode.model_validate_json(
                    json.dumps({**json.loads(self.path.read_text()), key: bad})
                )

    def test_guardrails(self):
        for change in (
            lambda d: d["facts"][0].update(verified=False),
            lambda d: d["shots"][2].update(start=[0, 0]),
            lambda d: d["shots"][0].update(asset="absent"),
            lambda d: d["shots"][1].update(split=99),
            lambda d: d["shots"][2].update(start=[1, 4]),
            lambda d: d["assets"]["7"].update(rights_checked=False),
            lambda d: d["assets"]["7"].update(license_url="https://invalid.test/"),
            lambda d: d["assets"]["7"].update(sha256="0" * 64),
            lambda d: d["assets"]["7"].update(file="../outside.jpg"),
        ):
            with tempfile.TemporaryDirectory() as td, self.assertRaises(ValueError):
                d = json.loads(self.path.read_text())
                change(d)
                path = Path(td) / "invalid.json"
                path.write_text(json.dumps(d))
                load(path)

    def test_duplicate_json_key(self):
        with (
            tempfile.TemporaryDirectory() as td,
            self.assertRaisesRegex(ValueError, "dupliquée"),
        ):
            path = Path(td) / "invalid.json"
            path.write_text('{"id":"a","id":"b"}')
            load(path)

    def other(self):
        # No Chilean terms, no named preset, 20 plans across 10 paragraphs.
        d = json.loads(self.path.read_text())
        d.update(
            id="another-film",
            music_lift=None,
            cover_shot=0,
            paragraphs=[
                dict(
                    text="Voici neuf mots pour tester ce plan de cinéma. " * 2, pause=0
                )
                for _ in range(10)
            ],
            shots=[
                dict(start=[i, j], asset="sky", accent="cinéma", split=4)
                for i in range(10)
                for j in (0, 9)
            ],
            assets={"sky": d["assets"]["200"]},
        )
        return Episode.model_validate_json(json.dumps(d))

    def takes(self, seconds):
        size = round(seconds * RATE)
        return [
            (
                np.sin(np.arange(size) * 0.1),
                [round(i * size / 18) for i in range(18)],
                0,
            )
            for _ in range(10)
        ]

    def test_reuse_reanchors_no_duplicate(self):
        ep = self.other()
        with tempfile.TemporaryDirectory() as td:
            _, tl, stats = synchronize(ep, self.takes(6.2), Path(td))
            _, other, _ = synchronize(ep, self.takes(6.3), Path(td))
        self.assertEqual(stats["words"], 180)
        self.assertEqual(len(tl), 20)
        self.assertNotEqual(tl[1]["start"], other[1]["start"])
        self.assertEqual(
            [w for t in tl for c in t["cues"] for line in c["lines"] for w in line],
            [w for p in ep.paragraphs for w in p.text.split()],
        )

    def test_reject_duration_or_rate(self):
        for seconds in (6, 6.6, 7.6):
            with self.subTest(seconds=seconds), self.assertRaises(ValueError):
                synchronize(self.other(), self.takes(seconds), Path("."))

    def test_missing_anchor(self):
        takes = self.takes(6.2)
        takes[0][1][9] = None
        with self.assertRaisesRegex(ValueError, "sans repère"):
            synchronize(self.other(), takes, Path("."))

    def test_official_cover(self):
        with tempfile.TemporaryDirectory() as td:
            background = Path("template-lmdh-v2/test-background.jpg")
            ep = self.ep.model_copy(
                update=dict(
                    cover_shot=0,
                    cover_title="7 MINUTES",
                    cover_bridge="DE",
                    cover_impact="TERREUR",
                    cover_footer="MARS — 2021",
                )
            )
            result = cover(ep, [(background, dict(media="image", id="test"))], Path(td))
            self.assertEqual(result["profile"], [1080, 1440])
            self.assertLessEqual(result["bounds"]["title"][3], 1535)
