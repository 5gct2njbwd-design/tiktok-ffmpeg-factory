import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

from v3 import batch, connect, drive, remote
from v3.manifest import Asset
from v3.summary import summarize

URL = "https://upload.wikimedia.org/wikipedia/commons/c/cc/test.jpg"


class BatchTest(unittest.TestCase):
    def test_select_and_benchmark(self):
        for size in (1, 3, 5):
            self.assertEqual(len(batch.plan(benchmark=size)), size)
        with self.assertRaises(ValueError):
            batch.plan(benchmark=4)
        with self.assertRaises(ValueError):
            batch.plan("chile-miners-2010,chile-miners-2010")
        with self.assertRaises(ValueError):
            batch.plan("../outside")
        with self.assertRaises(ValueError):
            batch.plan("chile-miners-2010", "missing")

    def test_paste(self):
        ref = batch.read(Path("episodes/chile-miners-2010.json"))
        second = dict(ref, id="other-film")
        with patch.object(batch, "read", return_value={"episodes": [ref, second]}):
            with self.assertRaisesRegex(ValueError, "narration"):
                batch.plan()
            self.assertEqual(list(batch.plan(only="other-film")), ["other-film"])
            second["paragraphs"] = [dict(text="Autre texte")]
            self.assertEqual(len(batch.plan()), 2)

    def test_retry_only_transient(self):
        for codes in ([1], [75, 75]):
            with (
                tempfile.TemporaryDirectory() as d,
                patch.object(batch, "OUT", Path(d) / "films"),
                patch(
                    "v3.batch.subprocess.run",
                    side_effect=[SimpleNamespace(returncode=c) for c in codes],
                ) as call,
                patch("v3.batch.time.sleep"),
                patch("v3.batch.Path.write_text"),
            ):
                with self.assertRaises(RuntimeError):
                    batch.worker(dict(id="sample"))
                self.assertEqual(call.call_count, len(codes))

    def test_windows(self):
        rows = [
            dict(
                id=str(n),
                started=f"2026-01-01T10:00:0{n}",
                finished=f"2026-01-01T10:00:0{n + 3}",
                seconds=3,
                cpu_user_s=3,
                cpu_system_s=1,
                peak_process_kib=1024,
                attempts=1,
                status="success",
            )
            for n in range(5)
        ]
        text = summarize(rows, ["0", "1", "2", "3", "4", "absent"])
        self.assertIn("observée 3", text)
        self.assertIn("20.0 s", text)
        self.assertIn("absent", text)

    def test_workflow(self):
        workflow = Path(".github/workflows/build.yml").read_text()
        self.assertIn("max-parallel: 3", workflow)
        self.assertIn("fail-fast: false", workflow)
        self.assertIn("inputs.mode != 'benchmark'", workflow)


class RemoteTest(unittest.TestCase):
    def asset(self, **updates):
        a = batch.read(Path("chile/archives.json"))["201"]
        a.update(kind="archive", rights_checked=True, source_url=URL)
        a.update(updates)
        return Asset.model_validate_json(json.dumps(a))

    def test_boundaries(self):
        for url in (
            "file:///tmp/x",
            "http://upload.wikimedia.org/wikipedia/commons/a",
            "https://127.0.0.1/a",
            URL + "?key=x",
            URL + "#x",
            URL.replace("test", "%2e%2e/test"),
            URL.replace("upload", "user@upload"),
            URL.replace("org/", "org:443/"),
            URL.replace("org/", "org.example.com/"),
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.asset(source_url=url)
        for kwargs in (
            dict(sha256=None),
            dict(file="also.jpg"),
            dict(rights_checked=False),
            dict(license="Original"),
        ):
            with self.assertRaises(ValueError):
                self.asset(**kwargs)

    def test_reject_redirect_size_and_html(self):
        for status, mime, size in [
            (302, "image/jpeg", 1),
            (200, "text/html", 1),
            (200, "image/jpeg", 50),
        ]:
            with (
                patch("v3.remote.requests.Session") as session,
                self.assertRaises(ValueError),
            ):
                resp = session.return_value.__enter__.return_value.get.return_value.__enter__.return_value
                resp.status_code = status
                resp.headers = {"Content-Type": mime}
                resp.iter_content.return_value = [b"A" * size]
                remote.download(URL, io.BytesIO(), {"image/jpeg"}, 25)

    def test_cache_integrity(self):
        data = Path("chile/images/201.jpg").read_bytes()
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(remote, "CACHE", Path(d)),
            patch.object(
                remote, "download", side_effect=lambda u, out, *a: out.write(data)
            ) as get,
        ):
            asset = self.asset()
            path = asset.path()
            self.assertEqual(path, asset.path())
            self.assertEqual(get.call_count, 1)
            path.write_bytes(b"bad")
            self.assertEqual(asset.path().read_bytes(), data)
            self.assertEqual(get.call_count, 2)
            with self.assertRaisesRegex(ValueError, "Empreinte"):
                self.asset(sha256="a" * 64).path()

    def test_commons_metadata(self):
        asset = self.asset(source_url=None, commons="test.jpg", sha256=None)
        meta = {
            "LicenseShortName": {"value": "CC BY 2.0"},
            "Artist": {"value": "Gobierno de Chile"},
        }
        info = dict(
            extmetadata=meta,
            url=URL + "?utm_source=commons",
            sha1="b" * 40,
            descriptionurl=str(asset.page),
            mime="image/jpeg",
            size=22,
        )

        def api(u, out, *args):
            out.write(
                json.dumps(dict(query=dict(pages=[dict(imageinfo=[info])]))).encode()
            )

        with patch.object(remote, "download", side_effect=api):
            self.assertEqual(remote.resolve_commons(asset), (URL, "b" * 40))
            meta["LicenseShortName"]["value"] = "CC BY-NC 2.0"
            with self.assertRaises(ValueError):
                remote.resolve_commons(asset)


class DriveTest(unittest.TestCase):
    def setUp(self):
        self.item = dict(
            id="remote",
            name="sample",
            parents=["root"],
            ownedByMe=True,
            shared=False,
            trashed=False,
            permissions=[dict(role="owner", type="user")],
        )
        self.client = object.__new__(drive.Drive)
        self.client.headers = {}

    def test_private_only(self):
        self.assertEqual(drive.private(self.item, "root"), "remote")
        for change in (
            dict(ownedByMe=False),
            dict(shared=True),
            dict(trashed=True),
            dict(permissions=[]),
            dict(parents=["other"]),
        ):
            with self.assertRaises(drive.DriveError):
                drive.private(dict(self.item, **change), "root")

    def test_no_secret_in_error(self):
        with patch("v3.drive.requests.Session") as session:
            session.return_value.__enter__.return_value.request.side_effect = (
                drive.requests.RequestException("SECRET")
            )
            with self.assertRaises(drive.DriveError) as err:
                drive.request("GET", drive.API)
            self.assertNotIn("SECRET", str(err.exception))

    def test_create_verify_skip_and_conflict(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(drive, "request", return_value={"id": "remote"}) as api,
        ):
            path = Path(d) / "sample"
            path.write_bytes(b"content")
            checksum = batch.sha(path)
            item = dict(self.item, size="7", sha256Checksum=checksum)
            self.client.find = Mock(return_value=None)
            self.client.meta = Mock(return_value=item)
            self.client.put("root", path, checksum)
            api.assert_called_once()
            self.client.meta.assert_called_once_with("remote")
            self.client.find.return_value = item
            self.client.put("root", path, checksum)
            item["sha256Checksum"] = "corrupt"
            with self.assertRaises(drive.DriveError):
                self.client.put("root", path, checksum)
            self.assertEqual(api.call_count, 1)

    def test_bundle_integrity(self):
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d) / "raw"
            raw.mkdir()
            for s in batch.LAYOUT:
                (raw / ("test" + s)).write_text("content")
            qa = dict(
                id="test",
                manifest=dict(paragraphs=[dict(text="test")]),
                quality=dict(sha256=batch.sha(raw / "test.mp4")),
            )
            (raw / "test-qa.json").write_text(json.dumps(qa))
            dest = Path(d) / "test"
            files = batch.organize(raw, dest, "test")
            (dest / "checksums.json").write_text(
                json.dumps(dict(manifest="m", files=files))
            )
            drive.validate_bundle(dest)
            (dest / "video/test.mp4").write_text("corrupt")
            with self.assertRaises(drive.DriveError):
                drive.validate_bundle(dest)

    def test_oauth_setup(self):
        from urllib.parse import parse_qs, urlsplit
        import hashlib
        import base64

        root = dict(self.item, mimeType=drive.FOLDER)
        token = dict(scope=drive.SCOPE, access_token="access", refresh_token="refresh")
        with (
            patch("v3.connect.HTTPServer") as server,
            patch("v3.connect.webbrowser.open") as browser,
            patch(
                "v3.connect.request", side_effect=[token, {"files": []}, root]
            ) as api,
        ):
            callback = server.return_value.__enter__.return_value
            callback.server_port = 12345
            callback.code = "response"
            data = connect.connect(dict(client_id="client", client_secret="secret"))
            params = parse_qs(urlsplit(browser.call_args.args[0]).query)
            self.assertEqual(params["state"], [callback.state])
            self.assertEqual(params["scope"], [drive.SCOPE])
            self.assertEqual(params["redirect_uri"], ["http://127.0.0.1:12345/"])
            self.assertNotIn("client_secret", params)
            verifier = api.call_args_list[0].kwargs["data"]["code_verifier"]
            digest = hashlib.sha256(verifier.encode()).digest()
            self.assertEqual(
                params["code_challenge"],
                [base64.urlsafe_b64encode(digest).decode().rstrip("=")],
            )
            self.assertNotIn("access_token", data)
            self.assertEqual(data["folder_id"], "remote")
            self.assertEqual(data["refresh_token"], "refresh")

    def test_refuse_broader_token(self):
        with patch.object(
            drive,
            "request",
            return_value={"scope": "https://www.googleapis.com/auth/drive"},
        ):
            with self.assertRaises(drive.DriveError):
                drive.Drive(
                    dict(
                        client_id="client",
                        client_secret="secret",
                        refresh_token="token",
                        folder_id="root",
                    )
                )

    def test_drive_duplicate_script(self):
        properties = dict(script="a" * 64, manifest="b" * 64)
        self.client.find = Mock(
            return_value=dict(
                self.item, mimeType=drive.FOLDER, appProperties=properties
            )
        )
        with patch.object(drive, "request") as api:
            self.assertEqual(self.client.folder("root", "sample", properties), "remote")
            with self.assertRaises(drive.DriveError):
                self.client.folder("root", "new-id", properties)
            with self.assertRaises(drive.DriveError):
                self.client.folder(
                    "root", "sample", dict(properties, manifest="c" * 64)
                )
            api.assert_not_called()
