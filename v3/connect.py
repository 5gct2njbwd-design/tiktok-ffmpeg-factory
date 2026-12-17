"""One-time setup on the owner's desktop. OAuth code and tokens stay off stdout."""

import argparse
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import secrets
import subprocess
import sys
import time
from urllib.parse import parse_qs, urlsplit, urlencode
import webbrowser

from .drive import (
    API,
    FIELDS,
    FOLDER,
    SCOPE,
    TOKEN,
    check,
    private,
    request,
    DriveError,
)

REPO = "5gct2njbwd-design/tiktok-ffmpeg-factory"


class Callback(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        params = parse_qs(urlsplit(self.path).query)
        if not secrets.compare_digest(params.get("state", [""])[0], self.server.state):
            self.send_error(400)
            return
        self.server.code = params.get("code", [None])[0]
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Retournez dans le terminal. Vous pouvez fermer cet onglet.")


def connect(client):
    verifier = secrets.token_urlsafe(48)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )
    with HTTPServer(("127.0.0.1", 0), Callback) as server:
        server.state = secrets.token_urlsafe(32)
        server.timeout = 5
        redirect = f"http://127.0.0.1:{server.server_port}/"
        params = dict(
            response_type="code",
            redirect_uri=redirect,
            client_id=client["client_id"],
            scope=SCOPE,
            access_type="offline",
            prompt="consent",
            state=server.state,
            code_challenge_method="S256",
            code_challenge=challenge,
        )
        check(
            webbrowser.open(
                "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)
            ),
            "Navigateur local requis",
        )
        deadline = time.monotonic() + 300
        while not hasattr(server, "code") and time.monotonic() < deadline:
            server.handle_request()
        check(getattr(server, "code", None), "Autorisation refusée ou expirée")
    token = request(
        "POST",
        TOKEN,
        data=dict(
            **client,
            grant_type="authorization_code",
            code=server.code,
            code_verifier=verifier,
            redirect_uri=redirect,
        ),
    )
    check(
        token.get("scope") == SCOPE and token.get("refresh_token"),
        "Consentement drive.file hors ligne requis",
    )
    headers = {"Authorization": "Bearer " + token["access_token"]}
    marker = {"factory": "lmdh-v3"}
    found = request(
        "GET",
        API,
        headers=headers,
        params={
            "q": "trashed=false and appProperties has { key='factory' and value='lmdh-v3' }",
            "fields": "nextPageToken,files(" + FIELDS + ")",
            "pageSize": 2,
        },
    )
    roots = found.get("files", [])
    check(len(roots) <= 1 and not found.get("nextPageToken"), "Plusieurs racines Drive")
    if roots:
        root = roots[0]
    else:
        root = request(
            "POST",
            API,
            headers=headers,
            params={"fields": FIELDS},
            json={
                "name": "Les Marges de l’Histoire — V3",
                "mimeType": FOLDER,
                "appProperties": marker,
            },
        )
    check(root.get("mimeType") == FOLDER, "Racine invalide")
    return dict(**client, refresh_token=token["refresh_token"], folder_id=private(root))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("client", type=Path)
    args = parser.parse_args()
    base = ["gh", "--version"]
    subprocess.run(base, check=True, stdout=subprocess.DEVNULL)
    config = json.loads(args.client.read_text())["installed"]
    data = connect({k: config[k] for k in ("client_id", "client_secret")})
    subprocess.run(
        [
            "gh",
            "secret",
            "set",
            "FACTORY_DRIVE_OAUTH",
            "--repo",
            REPO,
            "--env",
            "drive",
        ],
        input=json.dumps(data).encode(),
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print("Dossier privé vérifié et secret de l’environnement drive installé.")


if __name__ == "__main__":
    try:
        main()
    except DriveError as exc:
        sys.exit(str(exc))
    except Exception:
        sys.exit(
            "Vérifier le client Google Desktop, le consentement, gh et les droits sur l’environnement drive."
        )
