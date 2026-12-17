"""Private, create-only Google Drive export. No HTTP responses or credentials in logs."""

import json
import mimetypes
import os
from pathlib import Path
import re
import sys
import uuid

import requests
from .batch import LAYOUT, identifier, read, sha, fingerprint

API = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
TOKEN = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/drive.file"
FOLDER = "application/vnd.google-apps.folder"
FIELDS = "id,name,mimeType,parents,ownedByMe,shared,trashed,permissions(type,role),sha256Checksum,size,appProperties"


class DriveError(RuntimeError):
    pass


def check(ok, message):
    if not ok:
        raise DriveError(message)


def safe_id(value):
    check(
        isinstance(value, str) and re.fullmatch("[a-zA-Z0-9_-]+", value),
        "ID Drive incorrect",
    )
    return value


def request(method, url, **kwargs):
    try:
        # Fixed Google endpoints only. Never follow a redirect with OAuth headers.
        with requests.Session() as session:
            session.auth = lambda req: req
            response = session.request(
                method, url, timeout=(10, 180), allow_redirects=False, **kwargs
            )
            check(
                response.status_code in (200, 201),
                f"Google HTTP {response.status_code}",
            )
            return response.json()
    except requests.RequestException:
        raise DriveError("Échec réseau Google") from None


def private(item, parent=None):
    perms = item.get("permissions", [])
    check(
        item.get("ownedByMe") is True
        and item.get("shared") is False
        and item.get("trashed") is False
        and len(perms) == 1
        and perms[0].get("role") == "owner"
        and perms[0].get("type") == "user",
        "Accès refusé : objet non privé ou permissions non vérifiables",
    )
    if parent:
        check(item.get("parents") == [parent], "Parent Drive inattendu")
    return safe_id(item.get("id"))


def validate_bundle(folder):
    key = identifier(folder.name)
    expected = {f"{sub}/{key}{suffix}" for suffix, sub in LAYOUT.items()}
    receipt = read(folder / "checksums.json")
    check(set(receipt["files"]) == expected, "Liste de fichiers invalide")
    for path in folder.rglob("*"):
        check(not path.is_symlink(), "Lien symbolique refusé")
    for path in expected:
        check(
            sha(folder / path) == receipt["files"][path], "Empreinte locale incorrecte"
        )
    report = read(folder / "rapports" / f"{key}-qa.json")
    check(
        report["id"] == key
        and report["quality"]["sha256"] == receipt["files"][f"video/{key}.mp4"],
        "Rapport incohérent",
    )
    text = " ".join(s["text"] for s in report["manifest"]["paragraphs"])
    return receipt, fingerprint(" ".join(text.casefold().split()))


class Drive:
    def __init__(self, config):
        self.root = safe_id(config["folder_id"])
        result = request(
            "POST",
            TOKEN,
            data={
                **{
                    k: config[k]
                    for k in ("client_id", "client_secret", "refresh_token")
                },
                "grant_type": "refresh_token",
            },
        )
        check(result.get("scope") == SCOPE, "Autorisation drive.file requise")
        self.headers = {"Authorization": "Bearer " + result["access_token"]}

    def meta(self, key):
        return request(
            "GET",
            API + "/" + safe_id(key),
            params={"fields": FIELDS},
            headers=self.headers,
        )

    def find(self, parent, query):
        result = request(
            "GET",
            API,
            headers=self.headers,
            params={
                "q": f"'{safe_id(parent)}' in parents and trashed=false and ({query})",
                "fields": "nextPageToken,incompleteSearch,files(id)",
                "pageSize": 2,
                "spaces": "drive",
            },
        )
        files = result.get("files", [])
        check(
            not result.get("incompleteSearch")
            and not result.get("nextPageToken")
            and len(files) <= 1,
            "Conflit Drive ou recherche incomplète",
        )
        return self.meta(files[0]["id"]) if files else None

    def folder(self, parent, name, properties=None):
        safe_id(name)
        query = f"name='{name}'"
        if properties:
            query += (
                " or appProperties has { key='script' and value='"
                + properties["script"]
                + "' }"
            )
        item = self.find(parent, query)
        if item is None:
            result = request(
                "POST",
                API,
                headers=self.headers,
                json=dict(
                    name=name,
                    mimeType=FOLDER,
                    parents=[parent],
                    appProperties=properties or {},
                ),
            )
            item = self.meta(result["id"])
        key = private(item, parent)
        check(
            item["mimeType"] == FOLDER
            and item["name"] == name
            and (not properties or item.get("appProperties") == properties),
            "ID ou narration déjà utilisé pour une autre version",
        )
        return key

    def put(self, parent, path, expected):
        check(re.fullmatch("[a-zA-Z0-9_.-]+", path.name), "Nom non autorisé")
        item = self.find(parent, f"name='{path.name}'")
        if item is None:
            boundary = uuid.uuid4().hex
            mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            meta = json.dumps(dict(name=path.name, parents=[parent]))
            body = (
                (
                    f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n"
                    f"--{boundary}\r\nContent-Type: {mime}\r\n\r\n"
                ).encode()
                + path.read_bytes()
                + f"\r\n--{boundary}--\r\n".encode()
            )
            result = request(
                "POST",
                UPLOAD,
                headers={
                    **self.headers,
                    "Content-Type": "multipart/related; boundary=" + boundary,
                },
                params={"uploadType": "multipart"},
                data=body,
            )
            item = self.meta(result["id"])
        private(item, parent)
        check(
            item["name"] == path.name
            and item.get("sha256Checksum") == expected
            and int(item.get("size", -1)) == path.stat().st_size,
            "Conflit ou contrôle SHA-256 Drive en échec",
        )

    def export(self, folder):
        receipt, script = validate_bundle(folder)
        root = self.meta(self.root)
        check(
            private(root) == self.root and root["mimeType"] == FOLDER, "Racine invalide"
        )
        dest = self.folder(
            self.root, folder.name, dict(script=script, manifest=receipt["manifest"])
        )
        children = {}
        for name, value in sorted(receipt["files"].items()):
            group = Path(name).parent.name
            if group not in children:
                children[group] = self.folder(dest, group)
            self.put(children[group], folder / name, value)
        # Written last. A retry verifies each existing object, never overwrites it.
        self.put(dest, folder / "checksums.json", sha(folder / "checksums.json"))


def main():
    conf = json.loads(os.environ.pop("FACTORY_DRIVE_OAUTH"))
    drive = Drive(conf)
    bundles = sorted(Path("bundles").glob("film-*/*/checksums.json"))
    check(bundles, "Aucun lot validé à exporter")
    errors = 0
    for receipt in bundles:
        name = identifier(receipt.parent.name)
        try:
            drive.export(receipt.parent)
            print(name, "· export privé vérifié")
        except DriveError as exc:
            print(name, "·", exc, file=sys.stderr)
            errors += 1
        except Exception:
            print(name, "· export interrompu", file=sys.stderr)
            errors += 1
    check(not errors, "Conserver les archives GitHub et relancer après correction")


if __name__ == "__main__":
    try:
        main()
    except DriveError as exc:
        sys.exit(str(exc))
    except Exception:
        sys.exit(
            "Drive non configuré ou indisponible. Les artefacts restent disponibles."
        )
