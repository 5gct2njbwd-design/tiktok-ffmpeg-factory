"""Episode-specific sources, animated shaft and closing figures."""

import json
import graphics
from pathlib import Path

from PIL import Image
from common import digest
from quality import require

ROOT = Path(__file__).parent
PANELS = ["tunnel", "portrait", "fall", "food", "refuge", "rig", "probe", "waiting"]


def sources(scenes, work):
    files = ROOT / "images"
    refs = json.loads((ROOT / "archives.json").read_text())
    output = []
    for s in scenes:
        key = s["asset"]
        path = work / (key + ".png")
        if key in PANELS:
            group, num = divmod(PANELS.index(key), 4)
            src = files / ("underground.png", "rescue.png")[group]
            with Image.open(src) as im:
                im.crop(
                    (
                        round(num * im.width / 4) + 5,
                        0,
                        round((num + 1) * im.width / 4) - 5,
                        im.height,
                    )
                ).save(path)
            record = dict(
                kind="illustration",
                provider="Reconstitution IA",
                credit="Les Marges de l’Histoire · OpenAI ImageGen",
            )
        elif key in ("depth", "shaft"):
            graphics.section(path, "SAN JOSÉ")
            record = dict(
                kind="illustration",
                provider="Schéma hors échelle",
                credit="Les Marges de l’Histoire",
            )
        else:
            number = "201" if key == "note" else key
            record = dict(refs[number], kind="archive")
            src = files / (number + ".jpg")
            require(digest(src) == record["sha256"], "archive " + number)
            if key == "note":
                # The actual slip is on the right, high in the original photograph.
                with Image.open(src) as im:
                    view = im.crop((1010, 0, 1430, 485))
                    card = Image.new("RGB", (1080, 1920), "#191d22")
                    card.paste(
                        view.resize((918, 1060), Image.Resampling.LANCZOS), (81, 246)
                    )
                    card.save(path)
            else:
                path = src
        with Image.open(path) as im:
            record.update(
                id=key,
                media="image",
                query=key,
                width=im.width,
                height=im.height,
                render_sha256=digest(path),
            )
        output.append((path, record))
    return output


def decorate(frame, scene, j, n):
    key = scene["asset"]
    settings = {
        "depth": dict(diagram="depth", depth="≈ 700 m"),
        "shaft": dict(diagram="shaft"),
        "7": dict(label="LES SECOURS"),
        "200": dict(label="MINE SAN JOSÉ", label_size=63, label_y=840),
        "205": dict(closing=["69 JOURS", "33 MINEURS", "33 SURVIVANTS"]),
    }
    graphics.decorate(frame, settings.get(key, {}), j, n)


def music(tl, path):
    graphics.music(tl, path, lift_at=17)
