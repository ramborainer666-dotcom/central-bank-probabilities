"""Manual, offline dashboard release installer. No Git, scheduler or cloud credentials.

Only static dashboard and data files from the user's selected trusted ZIP
can be installed. Keep the Python server and personal settings untouched.
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import stat
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

MAX_ARCHIVE_BYTES = 60 * 1024 * 1024
MAX_EXTRACTED_BYTES = 180 * 1024 * 1024
MAX_ENTRIES = 600
REQUIRED = {
    "dashboard/index.html", "dashboard/repricing.js",
    "dashboard/repricing-ui.js", "data/latest.json", "data/history.json",
}
ALLOWED_SUFFIXES = {".html", ".js", ".css", ".json", ".svg", ".png", ".ico"}
RELEASE_PATTERN = re.compile(r'<meta\s+name=["\']dashboard-release["\']\s+content=["\']([^"\']+)["\']', re.I)


class UpdateError(ValueError):
    pass


def _validate_zip(blob: bytes) -> dict[str, bytes]:
    if len(blob) > MAX_ARCHIVE_BYTES:
        raise UpdateError("ZIP-Datei zu groß (maximal 60 MB).")
    try:
        archive = zipfile.ZipFile(io.BytesIO(blob))
    except (OSError, zipfile.BadZipFile) as exc:
        raise UpdateError("Ungültiges ZIP-Archiv.") from exc
    selected: dict[str, bytes] = {}
    total = 0
    with archive:
        members = archive.infolist()
        if len(members) > MAX_ENTRIES:
            raise UpdateError("Zu viele Dateien im ZIP-Archiv.")
        for member in members:
            raw = member.filename
            parts = PurePosixPath(raw).parts
            if (not raw or raw.startswith("/") or "\\" in raw
                    or any(p in (".", "..") for p in parts)
                    or re.match(r"^[A-Za-z]:", raw)):
                raise UpdateError("Unsicherer ZIP-Dateipfad.")
            if member.is_dir():
                continue
            if stat.S_IFMT(member.external_attr >> 16) == stat.S_IFLNK:
                raise UpdateError("Symbolische Links sind nicht erlaubt.")
            # GitHub's "Download ZIP" uses one repository-name prefix.
            if len(parts) < 2 or not parts[0].startswith("central-bank-probabilities-"):
                raise UpdateError("Bitte das originale GitHub-Repository-ZIP auswählen.")
            if len(parts) == 2:
                continue  # root-level README, server, and settings are never installed
            relative = "/".join(parts[1:])
            if not (relative.startswith("dashboard/") or relative.startswith("data/")):
                continue
            if Path(relative).suffix.lower() not in ALLOWED_SUFFIXES:
                continue
            if relative in selected:
                raise UpdateError("Doppelte Dateinamen im ZIP-Archiv.")
            total += member.file_size
            if total > MAX_EXTRACTED_BYTES:
                raise UpdateError("Entpackte Dateien überschreiten Größenlimit.")
            data = archive.read(member)
            if len(data) != member.file_size:
                raise UpdateError("Beschädigte Datei im ZIP-Archiv.")
            if relative.endswith(".json"):
                try:
                    json.loads(data)
                except (ValueError, UnicodeError) as exc:
                    raise UpdateError("Ungültige JSON-Datei: " + relative) from exc
            selected[relative] = data
    missing = REQUIRED - selected.keys()
    if missing:
        raise UpdateError("Unvollständiges Update-Paket: " + ", ".join(sorted(missing)))
    try:
        html = selected["dashboard/index.html"].decode("utf-8")
    except UnicodeError as exc:
        raise UpdateError("Ungültige Dashboard-HTML-Kodierung.") from exc
    if not RELEASE_PATTERN.search(html):
        raise UpdateError("Dashboard-Version fehlt.")
    return selected


def install_update(blob: bytes, root: Path) -> dict:
    """Stage/validate before writing; restore every prior file if any write fails."""
    selected = _validate_zip(blob)
    root = Path(root).resolve()
    release = RELEASE_PATTERN.search(selected["dashboard/index.html"].decode("utf-8")).group(1)
    # Restrict updates to existing installation; no arbitrary new paths.
    if not (root / "dashboard" / "index.html").is_file():
        raise UpdateError("Keine bestehende Dashboard-Installation gefunden.")
    with tempfile.TemporaryDirectory(prefix="cb-update-") as workdir:
        work = Path(workdir)
        staging = work / "new"
        backups = work / "old"
        touched: list[tuple[Path, Path | None]] = []
        for relative, content in selected.items():
            dest = staging / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(content)
        try:
            for relative in sorted(selected):
                dest = root / relative
                if dest.is_symlink() or not dest.resolve().is_relative_to(root):
                    raise UpdateError("Unsicherer Installationspfad.")
                dest.parent.mkdir(parents=True, exist_ok=True)
                old = None
                if dest.exists():
                    old = backups / relative
                    old.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(dest, old)
                os.replace(staging / relative, dest)
                touched.append((dest, old))
        except Exception as exc:
            for dest, old in reversed(touched):
                if old is None:
                    dest.unlink(missing_ok=True)
                else:
                    shutil.copy2(old, dest)
            raise UpdateError("Installation fehlgeschlagen; vorhandene Dateien wiederhergestellt.") from exc
    return {"status": "installed", "release": release, "files": len(selected),
            "restart_required": False, "detail": "Dashboard-Dateien aktualisiert. Seite neu laden."}
