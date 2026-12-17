"""Prepare ChatGPT originals and an episode for one atomic Git push."""

import argparse
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageOps

from .batch import identifier, read
from .manifest import Episode, ROOT
from common import digest


def original(source, dest):
    """Decode pixels only. Never copy a foreign file or its embedded metadata."""
    if (
        source.is_symlink()
        or not source.is_file()
        or source.stat().st_size > 32_000_000
    ):
        raise ValueError("Source locale non admise")
    data = source.read_bytes()
    with Image.open(BytesIO(data), formats=["PNG", "JPEG"]) as image:
        if (
            image.width * image.height > 25_000_000
            or min(image.size) < 480
            or image.mode != "RGB"
            or getattr(image, "is_animated", False)
        ):
            raise ValueError("Image fixe RVB attendue, 480 px minimum, 25 Mpx maximum")
        image.verify()
    with Image.open(BytesIO(data)) as image:
        pixels = ImageOps.exif_transpose(image)
        pixels.info.clear()
        pixels.save(dest, format="PNG")
    return digest(dest)


def install(path, data):
    if path.is_symlink() or (path.exists() and path.read_bytes() != data):
        raise ValueError("Conflit de fichier, choisir un nouvel identifiant")
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)


def prepare(draft, images, *, queue=False):
    key = identifier(draft["id"])
    slots = {k for k, v in draft["assets"].items() if v == {"chatgpt": True}}
    if not slots or slots != set(images):
        raise ValueError("Une image par emplacement ChatGPT est requise")
    referenced = {shot["asset"] for shot in draft["shots"]}
    if not slots <= referenced:
        raise ValueError("Illustration sans plan")
    for folder in ("illustrations", "episodes", "inbox"):
        if (ROOT / folder).is_symlink():
            raise ValueError("Dossier symbolique interdit")
    assets = draft["assets"].copy()
    outputs = {}
    with TemporaryDirectory() as tmp:
        for name in sorted(slots):
            img = Path(tmp) / (identifier(name) + ".png")
            sha = original(images[name], img)
            rel = "illustrations/" + sha + ".png"
            outputs[ROOT / rel] = img
            assets[name] = dict(
                file=rel,
                sha256=sha,
                kind="reconstruction",
                media="image",
                provider="Reconstitution IA",
                license="Original",
                credit="Les Marges de l’Histoire · ChatGPT Images",
                rights_checked=True,
            )
        body = (
            json.dumps(dict(draft, assets=assets), ensure_ascii=False, indent=2) + "\n"
        )
        episode = Episode.model_validate_json(body)
        for name, asset in episode.assets.items():
            if name not in slots and asset.file:
                asset.path()
        manifest = ROOT / "episodes" / (key + ".json")
        (ROOT / "illustrations").mkdir(exist_ok=True)
        for path, img in outputs.items():
            install(path, img.read_bytes())
        install(manifest, body.encode())
    if queue:
        inbox = ROOT / "inbox/current.json"
        if inbox.is_symlink():
            raise ValueError("Boîte de réception invalide")
        with TemporaryDirectory(dir=inbox.parent) as tmp:
            pending = Path(tmp) / "current.json"
            pending.write_text(json.dumps({"episodes": [key]}) + "\n")
            pending.replace(inbox)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft", type=Path)
    parser.add_argument("--image", action="append", required=True, metavar="KEY=PATH")
    parser.add_argument("--rights-checked", action="store_true", required=True)
    parser.add_argument(
        "--queue", action="store_true", help="Remplacer le lot courant par cet épisode"
    )
    args = parser.parse_args()
    images = {}
    for pair in args.image:
        key, sep, path = pair.partition("=")
        if not sep or key in images:
            parser.error("Association image invalide ou dupliquée")
        images[identifier(key)] = Path(path)
    print(prepare(read(args.draft), images, queue=args.queue).relative_to(ROOT))


if __name__ == "__main__":
    main()
