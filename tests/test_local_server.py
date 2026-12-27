"""Tests for safe unattended local Git synchronization (no network)."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import local_server


class LocalServerTests(unittest.TestCase):
    def test_server_cache_policy_and_refresh_interval(self):
        self.assertLessEqual(local_server.SYNC_SECONDS, 120)
        from unittest.mock import MagicMock
        handler = object.__new__(local_server.Handler)
        handler.send_header = MagicMock()
        handler.flush_headers = MagicMock()
        # Test via parent end_headers to avoid an open HTTP connection.
        with patch("http.server.SimpleHTTPRequestHandler.end_headers"):
            handler.end_headers()
        handler.send_header.assert_any_call("Cache-Control", "no-store, max-age=0")

    def test_successful_git_sync(self):
        with patch.object(local_server, "find_git", return_value="git"):
            with patch.object(local_server.subprocess, "run", return_value=SimpleNamespace(returncode=0,stdout="Already up to date.",stderr="")) as run:
                local_server.sync_once()
        commands=[c.args[0] for c in run.call_args_list]
        self.assertIn(["git", "pull", "--ff-only", "--no-rebase"], commands)
        self.assertIn(["git", "rev-parse", "--short=12", "HEAD"], commands)
        self.assertIsNone(local_server.STATUS["last_error"])
        self.assertIsNotNone(local_server.STATUS["last_success_utc"])

    def test_find_git_without_path_in_windows_startup(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/"Git"/"cmd"/"git.exe"
            path.parent.mkdir(parents=True)
            path.touch()
            with patch.object(local_server.sys, "platform", "win32"):
                with patch.object(local_server.shutil, "which", return_value=None):
                    with patch.dict(local_server.os.environ, {"ProgramFiles":temp}, clear=True):
                        self.assertEqual(local_server.find_git(), str(path))

    def test_unavailable_git_is_reported_without_spawning(self):
        with patch.object(local_server, "find_git", return_value=None):
            with patch.object(local_server.subprocess, "run") as run:
                local_server.sync_once()
        run.assert_not_called()
        self.assertIn("Git executable not found", local_server.STATUS["last_error"])

    def test_failed_git_sync_retains_checkout_and_logs(self):
        with TemporaryDirectory() as temp:
            with patch.object(local_server, "LOG", Path(temp)/"dashboard-sync.log"):
                with patch.object(local_server, "find_git", return_value="git"):
                    with patch.object(local_server.subprocess, "run", return_value=SimpleNamespace(returncode=1,stdout="",stderr="Network unavailable")):
                        local_server.sync_once()
                self.assertIn("Network unavailable", local_server.STATUS["last_error"])
                self.assertIn("Network unavailable",(Path(temp)/"dashboard-sync.log").read_text())
    def test_decode_failure_does_not_stop_future_updates(self):
        with TemporaryDirectory() as temp:
            with patch.object(local_server, "LOG", Path(temp)/"dashboard-sync.log"):
                with patch.object(local_server, "find_git", return_value="git"):
                    with patch.object(local_server.subprocess, "run", side_effect=UnicodeDecodeError("utf-8", b"\\xff",0,1,"invalid")):
                        local_server.sync_once()
                self.assertIn("UnicodeDecodeError",local_server.STATUS["last_error"])
if __name__=="__main__":
    unittest.main()
