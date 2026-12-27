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
from datetime import datetime, timezone

MAX_ARCHIVE_BYTES = 60 * 1024 * 1024
MAX_EXTRACTED_BYTES = 180 * 1024 * 1024
MAX_ENTRIES = 600
REQUIRED = {
    "dashboard/index.html", "dashboard/repricing.js",
    "dashboard/repricing-ui.js", "data/latest.json", "data/history.json",
}
ALLOWED_SUFFIXES = {".html", ".js", ".css", ".json", ".svg", ".png", ".ico"}
PRESERVE = {"data/futures_quotes.json", "data/settings.json"}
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
            if relative in PRESERVE or Path(relative).suffix.lower() not in ALLOWED_SUFFIXES:
                continue
            if relative in selected:
                raise UpdateError("Doppelte Dateinamen im ZIP-Archiv.")
            total += member.file_size
            if total > MAX_EXTRACTED_BYTES:
                raise UpdateError("Entpackte Dateien überschreiten Größenlimit.")
            try:
                data = archive.read(member)
            except (zipfile.BadZipFile, RuntimeError, EOFError) as exc:
                raise UpdateError("Beschädigter ZIP-Inhalt: " + relative) from exc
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


def _date(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _freshness(relative: str, data):
    """Use each feed's own market/reference timestamp, not ZIP creation time."""
    if not isinstance(data, dict):
        return {}
    result = {}
    def add(key, *values):
        value = next((dt for value in values if (dt := _date(value)) is not None), None)
        if value is not None:
            result[key] = max(result.get(key, value), value)
    if relative == "data/rbnz_b2_latest.json":
        add("B2", data.get("asof"), data.get("retrieved_at"))
    elif relative == "data/rba_external_model_latest.json":
        add("RBA", data.get("source_asof_utc"), data.get("retrieved_at"))
        if data.get("records"):
            add("RBA:records", data.get("source_asof_utc"), data.get("retrieved_at"))
    else:
        add("file", data.get("retrieved_at"))
        for row in data.get("records", []):
            if not isinstance(row, dict):
                continue
            key = row.get("bank")
            if not isinstance(key, str):
                continue
            if row.get("rate_name"):
                key += ":" + row["rate_name"]
            add(key, row.get("as_of_date"), row.get("source_asof_utc"),
                row.get("retrieved_at"), data.get("retrieved_at"))
    return result


def _history_keys(data):
    if not isinstance(data, list):
        return set()
    return {(r.get("bank"), r.get("meeting_date"), r.get("source"),
             r.get("retrieved_at"))
            for r in data if isinstance(r, dict) and r.get("retrieved_at")}


def _validate_fresh_data(relative: str, content: bytes, destination: Path):
    # Explicit migration and regular data refresh both protect local data.
    if not relative.startswith("data/") or not relative.endswith(".json") or not destination.is_file():
        return
    try:
        old = json.loads(destination.read_bytes())
        new = json.loads(content)
    except (ValueError, UnicodeError) as exc:
        raise UpdateError("Vorhandene oder eingehende Daten beschädigt: " + relative) from exc
    if relative.endswith("_latest.json") or relative == "data/latest.json":
        before, after = _freshness(relative, old), _freshness(relative, new)
        for key, dt in before.items():
            if key not in after or after[key] < dt:
                raise UpdateError("Ältere oder fehlende Daten (" + key + "): " + relative)
        if isinstance(old, dict) and old.get("records") and isinstance(new, dict) and not new.get("records"):
            raise UpdateError("Vorhandene Daten würden gelöscht: " + relative)
    if relative.endswith("history.json"):
        if not _history_keys(old).issubset(_history_keys(new)):
            raise UpdateError("Das ZIP enthält eine unvollständige Historie: " + relative)


def install_update(blob: bytes, root: Path) -> dict:
    """Stage/validate before writing; restore every prior file if any write fails."""
    selected = _validate_zip(blob)
    root = Path(root).resolve()
    release = RELEASE_PATTERN.search(selected["dashboard/index.html"].decode("utf-8")).group(1)
    old_html = (root / "dashboard" / "index.html")
    same_release = False
    if old_html.is_file():
        try:
            old_match = RELEASE_PATTERN.search(old_html.read_text(encoding="utf-8"))
            if old_match:
                installed = old_match.group(1)
                same_release = installed == release
                old_day = re.match(r"^\d{4}-\d{2}-\d{2}", installed)
                new_day = re.match(r"^\d{4}-\d{2}-\d{2}", release)
                old_seq = re.fullmatch(r"(.+)-(\d+)", installed)
                new_seq = re.fullmatch(r"(.+)-(\d+)", release)
                downgrade = old_day and new_day and new_day.group() < old_day.group()
                downgrade = downgrade or (old_seq and new_seq and old_seq.group(1) == new_seq.group(1)
                                          and int(new_seq.group(2)) < int(old_seq.group(2)))
                if downgrade:
                    raise UpdateError("Das ZIP enthält eine ältere Dashboard-Version.")
        except UnicodeError as exc:
            raise UpdateError("Vorhandene Dashboard-Version ist beschädigt.") from exc
    # Restrict updates to existing installation; no arbitrary new paths.
    if not (root / "dashboard" / "index.html").is_file():
        raise UpdateError("Keine bestehende Dashboard-Installation gefunden.")
    changed = {}
    for relative, content in selected.items():
        dest = root / relative
        if dest.is_symlink() or not dest.resolve().is_relative_to(root):
            raise UpdateError("Unsicherer Installationspfad.")
        if same_release and relative.startswith("dashboard/") and dest.exists():
            # A data refresh is not a software update. Allow missing assets to be repaired.
            continue
        if dest.is_file() and dest.read_bytes() == content:
            continue
        _validate_fresh_data(relative, content, dest)
        changed[relative] = content
    selected = changed
    if not selected:
        return {"status": "up_to_date", "release": release, "files": 0,
                "restart_required": False, "detail": "Bereits aktuell. Keine Dateien verändert."}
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
            "restart_required": False, "detail": "Daten aktualisiert. Seite neu laden." if same_release else "Dashboard-Dateien aktualisiert. Seite neu laden."}

