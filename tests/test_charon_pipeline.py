import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from narration import RATE
from v3.renderer import synchronize_continuous


class CharonPipeline(unittest.TestCase):
    def episode(self):
        from test_v3 import PhaseOne
        PhaseOne.setUpClass()
        return PhaseOne().other()

    def test_continuous_no_artificial_pauses(self):
        ep = self.episode()
        audio = np.sin(np.arange(62 * RATE) * 0.1).astype("float32")
        starts = [int(i * len(audio) / 180) for i in range(180)]
        with TemporaryDirectory() as td:
            _, timeline, stats = synchronize_continuous(ep, audio, starts, Path(td))
        self.assertEqual(stats["words"], 180)
        self.assertEqual(len(timeline), 20)
        self.assertAlmostEqual(stats["wpm"], 180 * 60 / 62, places=2)
        self.assertEqual([w for t in timeline for w in t["words"]],
                         [w for p in ep.paragraphs for w in p.text.split()])

    def test_missing_shot_anchor_stops(self):
        ep = self.episode()
        audio = np.sin(np.arange(62 * RATE) * 0.1).astype("float32")
        starts = [int(i * len(audio) / 180) for i in range(180)]
        starts[9] = None
        with TemporaryDirectory() as td, self.assertRaisesRegex(ValueError, "sans repère"):
            synchronize_continuous(ep, audio, starts, Path(td))
