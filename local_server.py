"""Local, background-capable Central Bank Dashboard server.

Standard-library only. Bind to 127.0.0.1 (never the public network).
Refresh the GitHub checkout every 90 seconds via git pull --ff-only, retaining
local files if the network is unavailable or Git reports a conflict.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1"
PORT = 8766
SYNC_SECONDS = 90
LOG = ROOT / "dashboard-sync.log"
STATUS_LOCK = threading.Lock()
STATUS = {"last_check_utc": None, "last_success_utc": None, "last_error": None, "server_started_utc": None, "sync_interval_seconds": SYNC_SECONDS, "checkout_commit": None}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _record_result(error: str | None) -> None:
    with STATUS_LOCK:
        STATUS["last_check_utc"] = utc_now()
        if error is None:
            STATUS["last_success_utc"] = STATUS["last_check_utc"]
            STATUS["last_error"] = None
        else:
            STATUS["last_error"] = error[-500:]
    if error:
        # Logging failure must not stop scheduled future checks.
        try:
            with LOG.open("a", encoding="utf-8") as handle:
                handle.write(f"{utc_now()} | {error[-500:]}\n")
        except Exception:
            pass


def find_git() -> str | None:
    """Find Git even when Windows autostart omits Git from PATH."""
    candidate = shutil.which("git.exe" if sys.platform == "win32" else "git")
    if candidate:
        return candidate
    if sys.platform != "win32":
        return None
    roots = [
        os.environ.get("ProgramFiles", r"C:\\Program Files"),
        os.environ.get("ProgramFiles(x86)", r"C:\\Program Files (x86)"),
    ]
    user = os.environ.get("LOCALAPPDATA")
    guesses = [Path(p) / "Git" / "cmd" / "git.exe" for p in roots if p]
    if user:
        guesses.extend((
            Path(user) / "Programs" / "Git" / "cmd" / "git.exe",
            Path(user) / "Git" / "cmd" / "git.exe",
        ))
    for p in guesses:
        if p.is_file():
            return str(p)
    return None


def sync_once() -> None:
    """Update quietly and report every failure, including encoding problems."""
    kwargs = {"cwd": str(ROOT), "capture_output": True, "text": True,
              "encoding": "utf-8", "errors": "replace", "timeout": 55}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    git = find_git()
    if not git:
        _record_result("Git executable not found: check Windows Git installation and PATH (including hidden autostart environment)")
        return
    try:
        result = subprocess.run([git, "pull", "--ff-only", "--no-rebase"], **kwargs)
        error = None if result.returncode == 0 else (
            result.stderr or result.stdout or "Git returned a nonzero exit code").strip()
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    if error is None:
        try:
            revision = subprocess.run([git, "rev-parse", "--short=12", "HEAD"], **kwargs)
            if revision.returncode == 0:
                with STATUS_LOCK:
                    STATUS["checkout_commit"] = revision.stdout.strip()
        except Exception:
            pass
    _record_result(error)


def updater() -> None:
    while True:
        try:
            sync_once()
        except BaseException as exc:
            _record_result(f"Unexpected sync worker error: {type(exc).__name__}: {exc}")
        time.sleep(SYNC_SECONDS)

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self):
        # Never let the browser keep old dashboard assets after a Git pull.
        # Bank-history JSON changes frequently; those must also be fresh.
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("Pragma", "no-cache")
        super().end_headers()

    def do_GET(self) -> None:
        if self.path.split("?", 1)[0] == "/api/local-sync":
            with STATUS_LOCK:
                data = json.dumps(dict(STATUS)).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        super().do_GET()

    def log_message(self, fmt, *args):
        # No terminal is visible when launched through the VBS shortcut.
        pass


if __name__ == "__main__":
    STATUS["server_started_utc"] = utc_now()
    threading.Thread(target=updater, daemon=True, name="github-sync").start()
    try:
        ThreadingHTTPServer((HOST, PORT), Handler).serve_forever(poll_interval=0.5)
    except OSError as exc:
        _record_result(f"Cannot bind {HOST}:{PORT}: {exc}")
        raise
