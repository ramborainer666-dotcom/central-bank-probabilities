"""Regression tests for the explicit offline ZIP updater and local server."""
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import app_update
import local_server


def package(changes=None, prefix="central-bank-probabilities-main"):
    files = {
        "dashboard/index.html": '<meta name="dashboard-release" content="new-release">',
        "dashboard/repricing.js": "const foo=1;",
        "dashboard/repricing-ui.js": "const bar=1;",
        "data/latest.json": '{"records":[]}',
        "data/history.json": "[]",
    }
    files.update(changes or {})
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path, content in files.items():
            z.writestr(prefix + "/" + path, content)
    return out.getvalue()


class ManualUpdates(unittest.TestCase):
    def test_application_does_not_depend_on_git_or_background_sync(self):
        self.assertFalse(hasattr(local_server, "sync_once"))
        self.assertFalse(hasattr(local_server, "updater"))
        self.assertFalse(hasattr(local_server, "SYNC_SECONDS"))
        self.assertEqual(local_server.HOST, "127.0.0.1")

    def test_installs_static_files_and_preserves_service_and_settings(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root/"dashboard").mkdir()
            (root/"dashboard"/"index.html").write_text("old")
            (root/"local_server.py").write_text("old server")
            (root/"settings.json").write_text('{"local":true}')
            result=app_update.install_update(package(),root)
            self.assertEqual(result["status"],"installed")
            self.assertEqual(result["release"],"new-release")
            self.assertIn("new-release",(root/"dashboard"/"index.html").read_text())
            self.assertEqual((root/"local_server.py").read_text(),"old server")
            self.assertEqual((root/"settings.json").read_text(),'{"local":true}')

    def test_rejects_missing_required_asset_before_writing(self):
        blob=io.BytesIO()
        with zipfile.ZipFile(blob,"w") as z:
            z.writestr("central-bank-probabilities-main/dashboard/index.html",
                       '<meta name="dashboard-release" content="new">')
        with self.assertRaisesRegex(app_update.UpdateError,"Unvollständiges"):
            app_update._validate_zip(blob.getvalue())

    def test_rejects_directory_escape_and_executables(self):
        with self.assertRaisesRegex(app_update.UpdateError,"Unsicherer"):
            app_update._validate_zip(package({
                "../dashboard/pwned.js":"let x=1;"
            }))
        values=app_update._validate_zip(package({
            "local_server.py":"danger",
            "dashboard/attack.exe":"danger",
            ".github/workflows/evil.yml":"danger"
        }))
        self.assertNotIn("local_server.py",values)
        self.assertNotIn("dashboard/attack.exe",values)
        self.assertNotIn(".github/workflows/evil.yml",values)

    def test_rejects_invalid_json_and_wrong_archive(self):
        with self.assertRaisesRegex(app_update.UpdateError,"Ungültige JSON"):
            app_update._validate_zip(package({"data/latest.json":"{broken"}))
        with self.assertRaisesRegex(app_update.UpdateError,"originale GitHub"):
            app_update._validate_zip(package(prefix="unknown"))

    def test_rejects_oversized_upload(self):
        with patch.object(app_update,"MAX_ARCHIVE_BYTES",10):
            with self.assertRaisesRegex(app_update.UpdateError,"zu groß"):
                app_update._validate_zip(package())

    def test_does_not_modify_existing_installation_on_invalid_archive(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"dashboard").mkdir()
            path=root/"dashboard"/"index.html"
            path.write_text("unchanged")
            with self.assertRaises(app_update.UpdateError):
                app_update.install_update(b"invalid zip",root)
            self.assertEqual(path.read_text(),"unchanged")

    def test_update_endpoint_no_git_status(self):
        self.assertEqual(local_server.PORT,8766)
        self.assertGreater(len(local_server.UPDATE_TOKEN),30)
        self.assertIsNone(local_server.UPDATE_STATE["last_install_utc"])


if __name__=="__main__":
    unittest.main()
