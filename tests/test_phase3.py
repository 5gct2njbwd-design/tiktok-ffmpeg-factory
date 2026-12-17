import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from narration import RATE
from v3.manifest import Episode
from v3.renderer import synchronize


class EditorialTest(unittest.TestCase):
    def setUp(self):
        self.raw = json.loads(Path("episodes/chile-miners-2010.json").read_text())
        self.raw["editorial"] = dict(
            topic="Sauvetages",
            structure="Chronologie",
            hook="Visage",
            beats=[1, 3, 5, 8, 11, 13, 16, 18, 20],
        )

    def episode(self):
        return Episode.model_validate_json(json.dumps(self.raw))

    def test_invalid_beats(self):
        for beats in ([], [0], [1, 1], [4, 1], [22]):
            self.raw["editorial"]["beats"] = beats
            with self.assertRaises(ValueError):
                self.episode()

    def test_inbox_schema(self):
        schema = json.loads(Path("inbox/schema.json").read_text())
        models = Episode.model_json_schema()
        refs = models.pop("$defs")
        self.assertEqual(schema["$defs"], dict(refs, Episode=models))

    def test_hook_and_anchor_shift(self):
        self.raw["paragraphs"] = [dict(text=" ".join(["mot"] * 18)) for _ in range(10)]
        self.raw["shots"] = [
            dict(start=[i, j], asset="portrait", accent="mot")
            for i in range(10)
            for j in (0, 8 if not i else 9)
        ]
        self.raw["editorial"]["beats"] = [1, 2, 5, 8, 11, 14, 17, 19]
        ep = self.episode()
        takes = []
        size = round(0.34 * RATE)
        for p in ep.paragraphs:
            n = len(p.text.split())
            takes.append(
                (np.sin(np.arange(n * size) * 0.1), [j * size for j in range(n)], 0)
            )
        first, starts, _ = takes[0]
        trim = round(0.05 * RATE)
        takes[0] = (np.pad(first, (trim, 0)), [0] + [v + trim for v in starts[1:]], 0)
        with tempfile.TemporaryDirectory() as td:
            _, timeline, stats = synchronize(ep, takes, Path(td))
            self.assertLessEqual(stats["voice_onset_ms"], 3.01)
            self.assertEqual(timeline[0]["start"], 0)
            self.assertEqual(timeline[1]["start"], round(8 * 0.34 * 30))
            self.assertEqual(
                stats["beat_seconds"][0], round(timeline[1]["start"] / 30, 3)
            )
            ep.editorial.beats = [1, 19]
            with self.assertRaisesRegex(ValueError, "12 s"):
                synchronize(ep, takes, Path(td))
            ep.editorial.beats = [5, 19]
            with self.assertRaisesRegex(ValueError, "7,6"):
                synchronize(ep, takes, Path(td))
            ep.editorial = None
            _, legacy, stats = synchronize(ep, takes, Path(td))
            self.assertNotIn("voice_onset_ms", stats)
            self.assertGreater(legacy[1]["start"], timeline[1]["start"])
