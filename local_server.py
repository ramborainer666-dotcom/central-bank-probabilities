"""Local-only Central Bank Dashboard server, without Git or background software sync.

Code updates are initiated explicitly from the UI using a trusted GitHub ZIP.
The updater replaces only static dashboard/data assets, never Python programs.
"""
from __future__ import annotations

import json
import secrets
import threading
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from app_update import MAX_ARCHIVE_BYTES, UpdateError, install_update

ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1"
PORT = 8766
UPDATE_TOKEN = secrets.token_urlsafe(32)
UPDATE_LOCK = threading.Lock()
STARTED = datetime.now(timezone.utc).isoformat(timespec="seconds")
UPDATE_STATE = {"last_install_utc": None, "last_error": None, "installed_release": None}


def _release() -> str | None:
    try:
        from app_update import RELEASE_PATTERN
        m = RELEASE_PATTERN.search((ROOT / "dashboard" / "index.html").read_text(encoding="utf-8"))
        return m.group(1) if m else None
    except OSError:
        return None


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        super().end_headers()

    def _json(self, code, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _local_host(self):
        return self.headers.get("Host", "") in (f"{HOST}:{PORT}", f"localhost:{PORT}")

    def do_GET(self):
        if not self._local_host():
            self._json(403, {"error": "Nur lokale Anfragen sind erlaubt."})
            return
        path = urlsplit(self.path).path
        if path in ("/api/app-status", "/api/local-sync"):
            # local-sync is kept solely as a compatibility diagnostic endpoint.
            response = {
                "mode": "manual_updates_only", "git_required": False,
                "automatic_software_updates": False, "server_started_utc": STARTED,
                "release": _release(), "last_install_utc": UPDATE_STATE["last_install_utc"],
                "last_error": UPDATE_STATE["last_error"],
                "update_token": UPDATE_TOKEN if path == "/api/app-status" else None,
            }
            self._json(200, response)
            return
        if path == "/":
            self.send_response(302)
            self.send_header("Location", "/dashboard/index.html")
            self.end_headers()
            return
        if not self._public_asset(path):
            self._json(404, {"error": "Datei nicht freigegeben."})
            return
        super().do_GET()

    @staticmethod
    def _public_asset(path):
        # Never expose .git, local server code, logs, settings or directories.
        if not (path.startswith("/dashboard/") or path.startswith("/data/")):
            return False
        if path.endswith("/") or any(part.startswith(".") for part in path.split("/")[1:]):
            return False
        if ".." in path.split("/") or "\\\\" in path:
            return False
        return Path(path).suffix.lower() in (".html", ".js", ".css", ".json", ".svg", ".png", ".ico")

    def do_HEAD(self):
        if not self._local_host() or not self._public_asset(urlsplit(self.path).path):
            self.send_error(404)
            return
        super().do_HEAD()

    def do_POST(self):
        if not self._local_host():
            self._json(403, {"error": "Nur lokale Anfragen sind erlaubt."})
            return
        if urlsplit(self.path).path != "/api/install-update":
            self._json(404, {"error": "Unbekannte Aktion."})
            return
        if self.headers.get("Origin") not in (f"http://{HOST}:{PORT}", f"http://localhost:{PORT}"):
            self._json(403, {"error": "Ungültige Herkunft."})
            return
        if not secrets.compare_digest(self.headers.get("X-Update-Token", ""), UPDATE_TOKEN):
            self._json(403, {"error": "Ungültige Update-Freigabe."})
            return
        if self.headers.get("Content-Type", "").split(";", 1)[0].strip() != "application/zip":
            self._json(415, {"error": "Nur ZIP-Dateien sind zulässig."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if not 0 < length <= MAX_ARCHIVE_BYTES:
            self._json(413, {"error": "Update-Paket fehlt oder ist zu groß."})
            return
        if not UPDATE_LOCK.acquire(blocking=False):
            self._json(409, {"error": "Update läuft bereits."})
            return
        try:
            package = self.rfile.read(length)
            outcome = install_update(package, ROOT)
            UPDATE_STATE["last_install_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            UPDATE_STATE["installed_release"] = outcome["release"]
            UPDATE_STATE["last_error"] = None
            self._json(200, outcome)
        except (UpdateError, OSError, ValueError) as exc:
            UPDATE_STATE["last_error"] = str(exc)
            self._json(400, {"error": str(exc)})
        finally:
            UPDATE_LOCK.release()

    def log_message(self, fmt, *args):
        # Do not log request headers, tokens or local paths.
        pass


if __name__ == "__main__":
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever(poll_interval=0.5)
