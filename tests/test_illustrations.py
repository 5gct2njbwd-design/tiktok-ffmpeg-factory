import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image, ImageChops, PngImagePlugin

from v3 import illustrations
from v3.manifest import load


class Originals(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for folder in ("episodes", "inbox"):
            (self.root / folder).mkdir()
        self.draft = json.loads(Path("episodes/apollo-8-earthrise.json").read_text())
        self.draft["id"] = "test"
        for key in ["camera", "film"]:
            self.draft["assets"][key] = {"chatgpt": True}
        for target in ["v3.illustrations.ROOT", "v3.manifest.ROOT"]:
            mocked = patch(target, self.root)
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_roundtrip(self):
        source = self.root / "source.png"
        info = PngImagePlugin.PngInfo()
        info.add_text("Comment", "private")
        im = Image.new("RGB", (480, 854), "navy")
        im.save(source, pnginfo=info)
        images = {"camera": source, "film": source}
        manifest = illustrations.prepare(self.draft, images, queue=True)
        self.assertEqual(illustrations.prepare(self.draft, images), manifest)
        self.assertEqual(len(list((self.root / "illustrations").iterdir())), 1)
        self.assertEqual(
            json.loads((self.root / "inbox/current.json").read_text()),
            {"episodes": ["test"]},
        )
        episode = load(manifest)
        a = episode.assets["camera"]
        self.assertTrue(episode.assets["0"].commons)
        self.assertEqual(a.kind, "reconstruction")
        with Image.open(a.path()) as clean:
            self.assertFalse(clean.info)
            self.assertIsNone(ImageChops.difference(im, clean).getbbox())
        with self.assertRaises(ValueError):
            a.model_copy(update={"kind": "archive"}).path()
        self.draft["title"] = "modification"
        with self.assertRaises(ValueError):
            illustrations.prepare(self.draft, images, queue=True)
        a.path().write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            load(manifest)

    def test_missing_and_invalid(self):
        path = self.root / "file.png"
        path.write_bytes(b"not an image")
        with self.assertRaises(ValueError):
            illustrations.prepare(self.draft, {"camera": path}, queue=True)
        with self.assertRaises(OSError):
            illustrations.prepare(
                self.draft, {"camera": path, "film": path}, queue=True
            )
        Image.new("RGB", (200, 320)).save(path)
        with self.assertRaises(ValueError):
            illustrations.prepare(
                self.draft, {"camera": path, "film": path}, queue=True
            )
        self.assertFalse((self.root / "inbox/current.json").exists())

    def test_symlink(self):
        path = self.root / "link.png"
        path.symlink_to(Path("episodes/apollo-8-earthrise.json").resolve())
        with self.assertRaises(ValueError):
            illustrations.original(path, self.root / "out.png")
