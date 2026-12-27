"""Regression tests for the explicit offline ZIP updater and local server."""
import io
import json
import http.client
import threading
import tempfile
import unittest
import zipfile
from pathlib import Path
from http.server import ThreadingHTTPServer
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

    def test_real_http_rejects_repo_internals_and_unauthorized_writes(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),local_server.Handler)
        t=threading.Thread(target=server.serve_forever,daemon=True)
        t.start()
        def request(method,path,body=None,headers=None):
            conn=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=4)
            conn.request(method,path,body,headers={"Host":"127.0.0.1:8766",**(headers or {})})
            resp=conn.getresponse()
            result=(resp.status,resp.read())
            conn.close()
            return result
        try:
            status,data=request("GET","/api/app-status")
            self.assertEqual(status,200)
            state=json.loads(data)
            self.assertEqual(state["mode"],"manual_updates_only")
            self.assertFalse(state["git_required"])
            self.assertGreater(len(state["update_token"]),30)
            for path in ("/.git/config","/local_server.py","/README.md",
                         "/dashboard/","/data/","/.env"):
                code,_=request("GET",path)
                self.assertEqual(code,404,path)
            status,_=request("GET","/dashboard/index.html")
            self.assertEqual(status,200)
            bad_origin={"Origin":"http://evil.example","Content-Type":"application/zip",
                        "X-Update-Token":state["update_token"]}
            self.assertEqual(request("POST","/api/install-update",b"xxx",bad_origin)[0],403)
            bad_token={"Origin":"http://127.0.0.1:8766","Content-Type":"application/zip",
                       "X-Update-Token":"wrong"}
            self.assertEqual(request("POST","/api/install-update",b"xxx",bad_token)[0],403)
            good_headers={"Origin":"http://127.0.0.1:8766","Content-Type":"application/zip",
                          "X-Update-Token":state["update_token"]}
            code,data=request("POST","/api/install-update",b"bad zip",good_headers)
            self.assertEqual(code,400)
            self.assertIn("ZIP",json.loads(data)["error"])
        finally:
            server.shutdown()
            server.server_close()
            t.join(timeout=3)

    def test_update_endpoint_no_git_status(self):
        self.assertEqual(local_server.PORT,8766)
        self.assertGreater(len(local_server.UPDATE_TOKEN),30)
        self.assertIsNone(local_server.UPDATE_STATE["last_install_utc"])


if __name__=="__main__":
    unittest.main()
