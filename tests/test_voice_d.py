import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from narration import RATE, timeline
from render import credits, select
from voice_d import align_words, trimmed, word_count


class VoiceDTest(unittest.TestCase):
    def test_external_script_is_preserved(self):
        text = "Là, qui pouvait encore entendre l’appel du robot ?"
        video = dict(
            id="external",
            narrator="D",
            title="Essai",
            date="2021-02-18",
            sources=["https://www.jpl.nasa.gov/"],
            scenes=[dict(text=text, visual_query="rover") for _ in range(24)],
        )
        selected = select(json.loads(json.dumps(dict(videos=[video]))), None, None)[0]
        self.assertEqual(word_count(selected), 192)
        take = (np.sin(np.arange(int(2.7 * RATE))), [0], 0.1)
        with (
            tempfile.TemporaryDirectory() as folder,
            patch("voice_d.produce", return_value=[take] * 24) as generate,
        ):
            tl = timeline(selected, Path(folder))
            generate.assert_called_once_with(video, Path(folder))
        self.assertTrue(all(" ".join(t["words"]) == text for t in tl))
        self.assertIn("M5", credits([], video, False))
        self.assertNotIn("M5", credits([], video, True))

    def test_alignment_uses_recorded_times(self):
        text = "Le robot sur Mars."
        for start in (0.6, 0.9):
            observed = [
                dict(word="le", start=0),
                dict(word="robot", start=0.2),
                dict(word="mars", start=start),
            ]
            self.assertEqual(
                align_words(text, observed),
                [0, round(0.2 * RATE), None, round(start * RATE)],
            )

    def test_trim_protects_internal_pause(self):
        samples = np.zeros(2000)
        samples[[500, 1400]] = 0.1
        cut = trimmed(samples, 1000)
        self.assertEqual(np.flatnonzero(cut).tolist(), [55, 955])
        with self.assertRaises(ValueError):
            trimmed(np.zeros(300), 1000)

    def test_reject_out_of_range_speed_after_pauses(self):
        v = json.loads(Path("batch.json").read_text())["videos"][0]
        take = (np.sin(np.arange(3 * RATE)), [0], 0.4)
        with (
            tempfile.TemporaryDirectory() as folder,
            patch("voice_d.produce", return_value=[take] * len(v["scenes"])),
        ):
            with self.assertRaisesRegex(ValueError, "Débit D"):
                timeline(v, Path(folder))
