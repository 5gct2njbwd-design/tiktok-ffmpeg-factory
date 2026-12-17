"""Public catalogue searches and a local, checksum-verified cache of original assets."""

import html
import json
import os
import re
import time
from hashlib import sha256
from urllib.parse import quote

import cv2 as cv
import numpy as np

from common import CACHE, FPS, LOG, digest, request, run, save

COVER = "https://api.coverr.co/videos"
JPL = "https://www.jpl.nasa.gov/jpl-image-use-policy/"
COMMONS = "commons.wikimedia.org"
ASSETS = "images-assets.nasa.gov"


def nasa(item):
    key = item["nasa_id"]
    kind = item["media"]
    if kind not in ("image", "video") or not key or "/" in key or ".." in key:
        raise ValueError("Identifiant NASA non valide")
    safe = quote(key, safe="")
    url = f"https://{ASSETS}/{kind}/{safe}/{safe}" + (
        "~large.mp4" if kind == "video" else "~orig.jpg"
    )
    return dict(
        provider="NASA",
        id=key,
        url=url,
        media=kind,
        credit=item["credit"],
        kind=item["kind"],
        page="https://images.nasa.gov/details/" + safe,
        license=item.get("license", JPL),
    )


def search_nasa(query, kind):
    data = request(
        "https://images-api.nasa.gov/search",
        params={"q": query, "media_type": kind},
        hosts=("images-api.nasa.gov",),
    )
    for row in data["collection"]["items"]:
        d = row["data"][0]
        description = d.get("description", "")
        # No blanket public-domain assumption for third-party or partner footage.
        if not re.search(
            r"credit:\s*NASA/JPL-Caltech[.\s]*$", description, re.IGNORECASE
        ):
            continue
        if re.search(
            r"copyright|©|courtesy of|music by|provided by", description, re.IGNORECASE
        ):
            continue
        yield nasa(
            dict(
                nasa_id=d["nasa_id"],
                media=kind,
                kind="illustration",
                credit="Courtesy NASA/JPL-Caltech",
            )
        )


def commons(query, kind):
    params = dict(
        action="query",
        generator="search",
        gsrsearch=query + " filetype:" + ("bitmap" if kind == "image" else "video"),
        gsrnamespace=6,
        gsrlimit=25,
        prop="imageinfo",
        iiprop="url|extmetadata|size|mime",
        format="json",
    )
    result = request(f"https://{COMMONS}/w/api.php", params=params, hosts=(COMMONS,))
    if result.get("error", {}).get("code") == "cirrussearch-too-busy-error":
        time.sleep(2)
        params.update(gsrsearch=query, gsrlimit=20)
        result = request(
            f"https://{COMMONS}/w/api.php", params=params, hosts=(COMMONS,)
        )
    if "error" in result:
        raise RuntimeError("Wikimedia : " + result["error"]["code"])
    pages = result.get("query", {}).get("pages", {})
    for page in sorted(pages.values(), key=lambda x: x["index"]):
        info = page["imageinfo"][0]
        md = info["extmetadata"]
        license_name = md.get("LicenseShortName", {}).get("value", "")
        author = html.unescape(
            re.sub("<[^>]+>", "", md.get("Artist", {}).get("value", ""))
        ).strip()
        license_url = md.get("LicenseUrl", {}).get("value", "")
        attribution = bool(
            re.fullmatch(r"CC BY (2.0|2.5|3.0|4.0)", license_name)
            and license_url.startswith("https://creativecommons.org/licenses/by/")
            and author
        )
        if (not attribution and license_name not in ("CC0", "Public domain")) or md.get(
            "Restrictions", {}
        ).get("value"):
            continue
        if not info["mime"].startswith(kind + "/"):
            continue
        if info["mime"] not in ("image/jpeg", "image/png", "video/webm", "video/ogg"):
            continue
        if (
            info["size"] > 350_000_000
            or info["height"] < 720
            or info["height"] * info["width"] > 50_000_000
        ):
            continue
        yield dict(
            provider="Commons",
            id=str(page["pageid"]),
            media=kind,
            url=info["url"],
            credit=page["title"] + " · " + author + " · Wikimedia Commons",
            page=info["descriptionurl"],
            license_url=license_url,
            license=license_name,
            kind="illustration",
        )


class Library:
    def __init__(self):
        self.calls = 0
        self.key = os.getenv("COVERR_API_KEY")
        self.used = set()
        self.downloads = {}

    def coverr(self, query):
        if not self.key:
            raise RuntimeError("COVERR_API_KEY absent")
        if self.calls >= 40:
            raise RuntimeError("Limite locale Coverr atteinte")
        self.calls += 1
        try:
            data = request(
                COVER,
                params=dict(
                    query=query,
                    page_size=20,
                    urls="true",
                    filter="is_premium:false,is_ai_generated:false",
                ),
                key=self.key,
                hosts=("api.coverr.co",),
            )
        except RuntimeError as err:
            if "429" in str(err) or "401" in str(err) or "403" in str(err):
                self.calls = 40
            raise

        # Preserve relevance order for comparable footage. A tall original beats
        # a landscape file whose usable vertical crop would be smaller.
        def rank(row):
            h, w = int(row.get("max_height") or 0), int(row.get("max_width") or 0)
            return (min(h, w * 16 / 9) >= 1920, bool(row.get("is_vertical")), h >= 2160)

        for row in sorted(data["hits"], key=rank, reverse=True):
            url = (row.get("urls") or {}).get("mp4_download")
            if (
                not url
                or row.get("is_premium")
                or row.get("is_ai_generated")
                or row.get("sponsored")
            ):
                continue
            yield dict(
                provider="Coverr",
                media="video",
                id=row["id"],
                url=url,
                page="https://coverr.co/videos/" + quote(str(row["id"]), safe=""),
                license="https://coverr.co/license",
                credit="Videos by Coverr (coverr.co)",
                kind="illustration",
            )

    def get(self, item):
        key = item["provider"] + ":" + item["id"]
        if item.get("variant") == "original":
            key += ":original"
        if key in self.downloads:
            return self.downloads[key]
        path = CACHE / sha256(key.encode()).hexdigest()
        CACHE.mkdir(exist_ok=True)
        meta = path.with_suffix(".json")
        try:
            cached = json.loads(meta.read_text())
        except (ValueError, OSError):
            cached = {}
        if not (
            path.exists()
            and isinstance(cached, dict)
            and cached.get("sha256") == digest(path)
        ):
            LOG.info("Téléchargement %s", key)
            hosts = {
                "NASA": (ASSETS,),
                "Commons": ("upload.wikimedia.org",),
                "Coverr": (
                    "storage.coverr.co",
                    "cdn.coverr.co",
                    "storage.googleapis.com",
                ),
            }
            tmp = path.with_suffix(".part")
            try:
                request(item["url"], hosts=hosts[item["provider"]], dest=tmp)
                info = probe(tmp, item["media"])
                info["sha256"] = digest(tmp)
                tmp.replace(path)
                save(meta, info)
            finally:
                tmp.unlink(missing_ok=True)
        info = json.loads(meta.read_text())
        self.downloads[key] = (path, info)
        return path, info

    def choose(self, scene, assets, frames):
        if "asset" in scene:
            item = nasa(assets[scene["asset"]])
            return self.checked(item, scene, frames)
        q = scene["visual_query"]
        providers = {
            "coverr": lambda: self.coverr(q),
            "commons-image": lambda: commons(q, "image"),
            "commons-video": lambda: commons(q, "video"),
            "nasa-image": lambda: search_nasa(q, "image"),
            "nasa-video": lambda: search_nasa(q, "video"),
        }
        defaults = (["coverr"] if self.key else []) + ["commons-image", "commons-video"]
        for name in scene.get("providers", defaults):
            try:
                attempts = 0
                for item in providers[name]():
                    if (name, item["id"]) in self.used:
                        continue
                    attempts += 1
                    try:
                        result = self.checked(item, scene, frames)
                        self.used.add((name, item["id"]))
                        return result
                    except (ValueError, RuntimeError) as err:
                        LOG.warning("%s rejeté : %s", name, err)
                    if attempts >= 4:
                        break
            except (ValueError, RuntimeError, KeyError) as err:
                LOG.warning("Recherche %s : %s", name, err)
        raise ValueError(
            f"Aucun média exploitable pour « {q} ». Préciser la requête ou la source."
        )

    def checked(self, item, scene, frames):
        if item["kind"] not in ("archive", "illustration") or not item["credit"]:
            raise ValueError("Statut éditorial ou crédit manquant")
        start = float(scene.get("start", 0))
        if item["provider"] == "NASA" and item["media"] == "video":
            # Never reuse the old ~large cache entry for an original master.
            master = dict(
                item,
                variant="original",
                url=item["url"].replace("~large.mp4", "~orig.mp4"),
            )
            try:
                path, info = self.get(master)
                if info["duration"] < start + frames / FPS:
                    raise ValueError("Original trop court")
                item = master
            except (ValueError, RuntimeError) as err:
                LOG.warning(
                    "Original NASA indisponible (%s). Version large de la même référence.",
                    err,
                )
                path, info = self.get(item)
                item = dict(item, variant="large")
        else:
            path, info = self.get(item)
        if start < 0 or (
            item["media"] == "video" and info["duration"] < start + frames / FPS
        ):
            raise ValueError("Extrait trop court")
        record = {k: v for k, v in item.items() if k != "url"}
        return path, dict(record, **info, offset=start, query=scene["visual_query"])


def probe(path, kind):
    data = json.loads(
        run(
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file,pipe",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,codec_name:format=duration,format_name",
            "-of",
            "json",
            path,
        )
    )
    if not data["streams"]:
        raise ValueError("Aucune piste visuelle")
    stream = data["streams"][0]
    if (
        min(stream["width"], stream["height"]) < 480
        or stream["width"] * stream["height"] > 50_000_000
    ):
        raise ValueError("Dimensions incompatibles")
    if kind == "video":
        if data["format"]["format_name"] not in (
            "mov,mp4,m4a,3gp,3g2,mj2",
            "matroska,webm",
            "ogg",
        ):
            raise ValueError("Conteneur refusé")
        stream["duration"] = float(data["format"].get("duration", 0))
    elif stream["codec_name"] not in ("png", "mjpeg"):
        raise ValueError("Image non prise en charge")
    return stream


def focus(image):
    """Use a high-detail region as a default focal point, damped towards centre."""
    small = cv.resize(image, (160, 90))
    edges = cv.Canny(small, 55, 145)
    score = cv.GaussianBlur(
        edges.astype(np.float32), (0, 0), 16, sigmaY=19, borderType=cv.BORDER_CONSTANT
    )
    y, x = np.unravel_index(score.argmax(), score.shape)
    if score.max() < 1:
        return [0.5, 0.5, 1.02]
    return [0.5 + 0.72 * (x / 160 - 0.5), 0.5 + 0.6 * (y / 90 - 0.5), 1.02]
