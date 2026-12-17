"""Public, credited media only. No account credentials or redirect following."""

from pathlib import Path
import hashlib
import html
import json
import re
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit, unquote

import requests
from common import UA, digest
from media import probe
from quality import require

CACHE = Path(".cache/approved")
COMMONS = "https://commons.wikimedia.org/w/api.php"
HOSTS = {
    "upload.wikimedia.org": ("/wikipedia/commons/",),
    "thumb.wikimedia.org": ("/wikipedia/commons/thumb/",),
    "images-assets.nasa.gov": ("/image/", "/video/"),
}
MIME = {
    "image": {"image/jpeg", "image/png"},
    "video": {"video/mp4", "video/webm", "video/ogg", "video/quicktime"},
}
LIMIT = {"image": 32_000_000, "video": 350_000_000}


class TemporaryDownload(RuntimeError):
    """Eligible for the single bounded worker retry."""


def validate_url(url):
    require(
        url.isascii() and not re.search(r"[\s\\?#\x00-\x1f]", url),
        "URL publique simple requise",
    )
    p = urlsplit(url)
    require(
        p.scheme == "https"
        and p.netloc in HOSTS
        and p.path.startswith(HOSTS[p.netloc]),
        "Origine de média interdite",
    )
    path = unquote(p.path)
    require(
        not any(t in path for t in ("\\", "%", "//", "?", "#"))
        and not {".", ".."}.intersection(path.split("/"))
        and not re.search(r"[\x00-\x1f]", path),
        "Chemin de média interdit",
    )


def download(url, dest, types, limit, params=None):
    if url != COMMONS:
        validate_url(url)
    try:
        with requests.Session() as session:
            session.auth = lambda req: (
                req
            )  # No .netrc credentials, retain the system HTTPS proxy.
            with session.get(
                url,
                params=params,
                headers={"User-Agent": UA},
                timeout=(10, 45),
                stream=True,
                allow_redirects=False,
            ) as response:
                if response.status_code in (408, 429, 500, 502, 503, 504):
                    raise TemporaryDownload("Fournisseur temporairement indisponible")
                require(
                    response.status_code == 200, "Ressource indisponible ou redirigée"
                )
                mime = response.headers.get("Content-Type", "").split(";")[0].lower()
                require(mime in types, "Type de média refusé")
                require(
                    int(response.headers.get("Content-Length", 0)) <= limit,
                    "Taille annoncée excessive",
                )
                total = 0
                for chunk in response.iter_content(256 * 1024):
                    total += len(chunk)
                    require(total <= limit, "Taille maximale dépassée")
                    dest.write(chunk)
                require(total > 0, "Fichier vide")
    except requests.RequestException:
        raise TemporaryDownload("Téléchargement interrompu") from None


def resolve_commons(asset):
    """Check current Commons metadata before trusting the file fingerprint."""
    from io import BytesIO

    buf = BytesIO()
    download(
        COMMONS,
        buf,
        {"application/json"},
        1_000_000,
        dict(
            action="query",
            format="json",
            formatversion=2,
            prop="imageinfo",
            iiprop="url|sha1|extmetadata|size|mime",
            titles="File:" + asset.commons,
        ),
    )
    pages = json.loads(buf.getvalue())["query"]["pages"]
    require(len(pages) == 1 and pages[0].get("imageinfo"), "Fichier Commons absent")
    info = pages[0]["imageinfo"][0]
    meta = info["extmetadata"]

    def field(name):
        return html.unescape(
            re.sub("<[^>]*>", "", meta.get(name, {}).get("value", ""))
        ).strip()

    require(
        field("LicenseShortName") == asset.license and not field("Restrictions"),
        "Licence Commons incompatible",
    )
    if asset.license.startswith("CC BY"):
        author = field("Artist")
        require(
            author and author.casefold() in asset.credit.casefold(),
            "Crédit Commons incomplet",
        )
    require(
        info["size"] <= LIMIT[asset.media] and info["mime"] in MIME[asset.media],
        "Format Commons refusé",
    )
    require(
        unquote(str(asset.page)).replace(" ", "_")
        == unquote(info["descriptionurl"]).replace(" ", "_"),
        "Page Commons incohérente",
    )
    require(re.fullmatch("[0-9a-f]{40}", info["sha1"]), "Empreinte Commons absente")
    # Commons adds UTM tracking; never send query parameters to file hosts.
    url = info["url"].partition("?")[0]
    validate_url(url)
    require(
        urlsplit(url).netloc == "upload.wikimedia.org", "Origine Commons incorrecte"
    )
    return url, info["sha1"]


def fetch(asset):
    if asset.commons:
        url, expected = resolve_commons(asset)
        algorithm = "sha1"
    else:
        url, expected = asset.source_url, asset.sha256
        algorithm = "sha256"
    validate_url(url)
    CACHE.mkdir(parents=True, exist_ok=True)
    require(not CACHE.is_symlink(), "Cache interdit")
    target = CACHE / expected

    def validate(path):
        require(
            0 < path.stat().st_size <= LIMIT[asset.media], "Taille de média refusée"
        )
        with path.open("rb") as f:
            header = f.read(16)
            if asset.media == "image":
                require(
                    header.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")),
                    "Signature image refusée",
                )
            else:
                require(
                    header[4:8] == b"ftyp"
                    or header.startswith((b"OggS", b"\x1aE\xdf\xa3")),
                    "Signature vidéo refusée",
                )
            f.seek(0)
            require(
                hashlib.file_digest(f, algorithm).hexdigest() == expected,
                "Empreinte du média différente",
            )
        if asset.sha256:
            require(digest(path) == asset.sha256, "SHA-256 différent")
        probe(path, asset.media)

    if target.is_file() and not target.is_symlink():
        try:
            validate(target)
            return target
        except (ValueError, RuntimeError):
            pass
    with NamedTemporaryFile(dir=CACHE, delete=False) as tmp:
        path = Path(tmp.name)
        try:
            download(url, tmp, MIME[asset.media], LIMIT[asset.media])
            tmp.flush()
            validate(path)
            path.replace(target)
        finally:
            path.unlink(missing_ok=True)
    return target
