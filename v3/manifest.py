"""One strict, non-executable episode file, with zero-based speech anchors."""

from datetime import date
import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    StringConstraints,
    model_validator,
)

from common import digest
from quality import require

ROOT = Path(__file__).resolve().parents[1]
Text = Annotated[str, StringConstraints(pattern=r"\S")]
Index = Annotated[int, Field(ge=0)]
Ratio = Annotated[float, Field(ge=0, le=1)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Fact(Model):
    claim: Text
    url: HttpUrl
    verified: bool


class Display(Model):
    start: Index
    count: int = Field(ge=1)
    word: Text


class Paragraph(Model):
    text: Text
    pause: Ratio = 0.12
    seed: int | None = Field(default=None, ge=0, le=4294967295)
    display: list[Display] = []

    def tokens(self):
        words = self.text.split()
        visible = dict(enumerate(words))
        end = 0
        for change in self.display:
            require(
                end <= change.start and change.start + change.count <= len(words),
                "substitution hors texte ou chevauchée",
            )
            end = change.start + change.count
            visible[change.start] = change.word
            for index in range(change.start + 1, end):
                del visible[index]
        return visible


class Asset(Model):
    kind: Literal["archive", "illustration", "reconstruction", "diagram"]
    credit: Text
    license: Literal[
        "CC BY 2.0",
        "CC BY 2.5",
        "CC BY 3.0",
        "CC BY 4.0",
        "CC0",
        "Public domain",
        "Original",
    ]
    rights_checked: bool
    provider: Text | None = None
    page: HttpUrl | None = None
    license_url: HttpUrl | None = None
    file: Text | None = None
    source_url: Text | None = None
    commons: Text | None = None
    sha256: str | None = Field(default=None, pattern="^[0-9a-f]{64}$")
    media: Literal["image", "video"] = "image"
    crop: tuple[Index, Index, Index, Index] | None = None
    inset: bool = False
    diagram: Literal["depth", "shaft"] | None = None
    heading: Text | None = None
    depth: Text | None = None

    @model_validator(mode="after")
    def check(self):
        require(self.rights_checked, "droits non vérifiés")
        if self.kind == "archive" or self.license != "Original":
            require(
                self.provider and self.page and self.license_url,
                "provenance ou licence absente",
            )
        if self.license.startswith("CC BY"):
            url = self.license_url
            require(
                url.host == "creativecommons.org"
                and url.path.rstrip("/") == "/licenses/by/" + self.license[6:],
                "lien CC BY incohérent",
            )
        if self.kind == "diagram":
            require(
                self.diagram
                and self.heading
                and self.depth
                and self.license == "Original"
                and not (self.file or self.source_url or self.commons)
                and self.media == "image",
                "schéma incomplet",
            )
        else:
            require(
                sum(bool(x) for x in (self.file, self.source_url, self.commons)) == 1
                and (self.commons or self.sha256)
                and not self.diagram,
                "une source unique et son empreinte sont requises",
            )
        if self.source_url or self.commons:
            require(
                self.license != "Original"
                and self.page.scheme == "https"
                and self.license_url.scheme == "https",
                "source externe sans droits",
            )
            if self.source_url:
                from .remote import validate_url

                validate_url(self.source_url)
            if self.commons:
                require(
                    self.page.host == "commons.wikimedia.org"
                    and not any(c in self.commons for c in "|/:#?")
                    and len(self.commons) <= 250,
                    "Titre Commons invalide",
                )
        if self.crop:
            x, y, x2, y2 = self.crop
            require(self.media == "image" and x < x2 and y < y2, "recadrage invalide")
        require(not self.inset or self.crop, "encart sans recadrage")
        return self

    def path(self):
        if self.source_url or self.commons:
            from .remote import fetch

            return fetch(self)
        p = (ROOT / self.file).resolve()
        require(
            not Path(self.file).is_absolute()
            and p.is_relative_to(ROOT)
            and not any(part.startswith(".") for part in p.relative_to(ROOT).parts),
            "chemin média interdit",
        )
        if p.is_relative_to(ROOT / "illustrations"):
            require(
                self.kind == "reconstruction"
                and self.license == "Original"
                and self.media == "image"
                and self.provider == "Reconstitution IA"
                and self.file == f"illustrations/{self.sha256}.png",
                "illustration ChatGPT mal identifiée",
            )
        require(p.is_file() and digest(p) == self.sha256, "empreinte " + self.file)
        return p


class Shot(Model):
    start: tuple[Index, Index]
    asset: Text
    accent: Text
    focus: tuple[Ratio, Ratio, Annotated[float, Field(ge=1, le=4)]] = (0.5, 0.5, 1)
    split: int | None = Field(default=None, gt=0)
    offset: float = Field(default=0, ge=0)
    label: Text | None = None
    label_size: int = Field(default=51, ge=20, le=90)
    label_y: int = Field(default=419, ge=310, le=1020)
    closing: list[Text] = Field(default=[], max_length=3)


class Editorial(Model):
    topic: Text
    structure: Text
    hook: Text
    experiment: Text | None = None
    beats: list[Index] = Field(min_length=1)


class Episode(Model):
    editorial: Editorial | None = None
    version: Literal[3]
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")
    date: date
    title: Text
    description: Text
    cover_title: Text
    cover_bridge: str = ""
    cover_impact: Text
    cover_footer: Text
    cover_shot: Index = 0
    facts: list[Fact] = Field(min_length=1)
    speed: float = Field(default=1.11, ge=1.10, le=1.15)
    music_lift: Index | None = None
    paragraphs: list[Paragraph] = Field(min_length=1)
    assets: dict[str, Asset]
    shots: list[Shot] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_edit(self):
        require(all(f.verified for f in self.facts), "fait non validé")
        require(
            self.cover_shot < len(self.shots)
            and (self.music_lift is None or self.music_lift < len(self.shots)),
            "index hors montage",
        )
        if self.editorial:
            beats = self.editorial.beats
            require(
                beats == sorted(set(beats))
                and beats[0] > 0
                and beats[-1] < len(self.shots),
                "indices de relance invalides",
            )
            require(
                self.shots[0].asset in self.assets
                and self.assets[self.shots[0].asset].kind != "diagram",
                "ouvrir sur le sujet",
            )
        visible = {
            (i, j): w
            for i, p in enumerate(self.paragraphs)
            for j, w in p.tokens().items()
        }
        starts = [s.start for s in self.shots]
        require(
            starts[0] == (0, 0) and starts == sorted(set(starts)), "ordre des plans"
        )
        positions = {key: i for i, key in enumerate(visible)}
        for i, s in enumerate(self.shots):
            require(
                s.asset in self.assets and s.start in positions,
                f"plan {i}: média ou mot absent",
            )
            require(
                not s.offset or self.assets[s.asset].media == "video",
                "offset sur une image",
            )
        cuts = [positions[k] for k in starts] + [len(visible)]
        for i, s in enumerate(self.shots):
            require(
                s.split is None or s.split < cuts[i + 1] - cuts[i],
                f"coupure invalide au plan {i}",
            )
        return self


def load(path):
    def unique(pairs):
        obj = dict(pairs)
        require(len(pairs) == len(obj), "clé JSON dupliquée")
        return obj

    raw = Path(path).read_bytes()
    json.loads(raw, object_pairs_hook=unique)
    episode = Episode.model_validate_json(raw)
    for asset in episode.assets.values():
        if asset.file:
            asset.path()
    return episode
