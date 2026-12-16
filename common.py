"""Small, bounded I/O primitives. Never propagate signed URLs to logs."""

import hashlib
import json
import logging
import subprocess
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

CACHE = Path(".cache")
FPS, W, H = 30, 1080, 1920
LOG = logging.getLogger("factory")
UA = "HistoryFactory/2.0 (https://github.com/5gct2njbwd-design/tiktok-ffmpeg-factory)"


def run(*cmd):
    p = subprocess.run(cmd, check=False, capture_output=True, timeout=600)
    if p.returncode:
        raise RuntimeError(f"{cmd[0]} : {p.stderr.decode(errors='replace')[-600:]}")
    return p.stdout


def ff(*args):
    return run("ffmpeg", "-nostdin", "-v", "error", "-y", *args)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def request(url, *, params=None, key=None, hosts=(), dest=None, limit=350_000_000):
    """Retry transient errors only. Never send provider credentials across redirects."""
    for attempt in range(3):
        target = url
        try:
            for redirect in range(6):
                parsed = urlparse(target)
                if (
                    parsed.scheme != "https"
                    or parsed.hostname not in hosts
                    or parsed.username
                    or parsed.port
                ):
                    raise ValueError("Origine non autorisée")
                headers = {"User-Agent": UA}
                if key:
                    if parsed.hostname != "api.coverr.co" or redirect:
                        raise ValueError("Redirection API interdite")
                    headers["x-api-key"] = key
                with requests.get(
                    target,
                    params=None if redirect else params,
                    headers=headers,
                    allow_redirects=False,
                    stream=True,
                    timeout=(10, 60),
                ) as r:
                    if r.is_redirect:
                        target = urljoin(target, r.headers["Location"])
                        continue
                    status = r.status_code
                    if status == 200:
                        if dest is None:
                            return r.json()
                        size = 0
                        with dest.open("wb") as file:
                            for block in r.iter_content(1024 * 512):
                                size += len(block)
                                if size > limit:
                                    raise ValueError("Média trop lourd")
                                file.write(block)
                        if not size:
                            raise ValueError("Fichier vide")
                        return
                    if status < 500:
                        raise RuntimeError(f"{parsed.hostname} HTTP {status}")
                    break
            else:
                raise RuntimeError("Trop de redirections")
        except requests.RequestException:
            status = "réseau ou JSON invalide"
        LOG.warning("%s : %s (essai %d)", parsed.hostname, status, attempt + 1)
        if attempt < 2:
            time.sleep(2**attempt)
    raise RuntimeError(f"{parsed.hostname} : {status}")


def save(path, data):
    temp = path.with_suffix(".part")
    temp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temp.replace(path)
