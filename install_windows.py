"""One-time visible Windows migration from the old Git/VBS dashboard.

Run from the *extracted, trusted* GitHub Download ZIP folder:
    py -3 install_windows.py

No Git, no admin privileges, no antivirus exclusions and no background update.
It preserves local configuration, backs up overwritten files, and offers an
optional native Windows Task Scheduler login start (NOT via VBS).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from app_update import _validate_fresh_data

TARGET = Path(os.environ.get("CB_DASHBOARD_HOME", r"C:\Trading\central-bank-probabilities"))
SOURCE = Path(__file__).resolve().parent
REQUIRED = (
    "app_update.py", "local_server.py", "Dashboard starten.cmd", "dashboard/index.html",
    "dashboard/repricing.js", "dashboard/repricing-ui.js",
    "data/latest.json", "data/history.json",
)
EXTENSIONS = {".html", ".js", ".css", ".json", ".png", ".svg", ".ico"}
PRESERVE = {"data/futures_quotes.json", "data/settings.json"}


def available_files(source: Path) -> dict[str, Path]:
    files = {}
    for rel in ("app_update.py", "local_server.py", "Dashboard starten.cmd"):
        files[rel] = source / rel
    for folder in ("dashboard", "data"):
        for path in (source / folder).rglob("*"):
            if not path.is_file() or path.is_symlink() or path.suffix.lower() not in EXTENSIONS:
                continue
            rel = path.relative_to(source).as_posix()
            if rel not in PRESERVE:
                files[rel] = path
    missing = [name for name in REQUIRED if name not in files or not files[name].is_file()]
    if missing:
        raise RuntimeError("Fehlende Dateien im Update-Paket: " + ", ".join(missing))
    for rel, path in files.items():
        if rel.endswith(".json"):
            json.loads(path.read_text(encoding="utf-8"))
    return files


def install(source: Path, target: Path) -> tuple[int, Path]:
    import tempfile
    files = available_files(source)
    # Refuse stale data before copying any file.
    for rel, path in files.items():
        if rel.startswith("data/"):
            _validate_fresh_data(rel, path.read_bytes(), target / rel)
    target.mkdir(parents=True, exist_ok=True)
    backup_dir = target / "_backup_before_manual_migration" / time.strftime("%Y%m%d-%H%M%S")
    changes = []
    with tempfile.TemporaryDirectory(prefix="cb-install-") as work:
        staging = Path(work)
        for rel, path in files.items():
            dest = staging / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)
        try:
            for rel in sorted(files):
                destination = target / rel
                if destination.is_symlink() or not destination.resolve().is_relative_to(target.resolve()):
                    raise RuntimeError("Unsicherer Zielpfad.")
                destination.parent.mkdir(parents=True, exist_ok=True)
                previous = None
                if destination.exists():
                    previous = backup_dir / rel
                    previous.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(destination, previous)
                os.replace(staging / rel, destination)
                changes.append((destination, previous))
        except Exception:
            for destination, previous in reversed(changes):
                if previous is None:
                    destination.unlink(missing_ok=True)
                else:
                    shutil.copy2(previous, destination)
            raise
    return len(files), backup_dir


def schedule_start(target: Path) -> None:
    if sys.platform != "win32":
        raise RuntimeError("Windows-Aufgabenplanung ist nur unter Windows verfügbar.")
    python = Path(sys.executable)
    pythonw = python.with_name("pythonw.exe")
    launcher = pythonw if pythonw.is_file() else python
    arguments = f'"{launcher}" "{target / "local_server.py"}"'
    result = subprocess.run(
        ["schtasks.exe", "/Create", "/SC", "ONLOGON", "/TN",
         "Central Bank Dashboard", "/TR", arguments, "/F"],
        capture_output=True, text=True, errors="replace", timeout=30
    )
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip())


def main() -> int:
    if sys.platform != "win32":
        print("Dieser Migrationsassistent ist nur für Windows vorgesehen.")
        return 2
    print("\nCentral Bank Dashboard – einmalige Umstellung ohne Git und VBS")
    print("Quelle: ", SOURCE)
    print("Ziel:   ", TARGET)
    print("WICHTIG: Nur ZIP-Dateien aus deinem eigenen GitHub-Repository verwenden.")
    answer = input("Dateien sichern und installieren? [j/N] ").strip().lower()
    if answer not in ("j", "ja"):
        print("Abgebrochen. Keine Änderungen.")
        return 0
    try:
        count, backup = install(SOURCE, TARGET)
        print(f"{count} Dateien übernommen. Sicherung: {backup}")
        answer = input("Autostart über Windows-Aufgabenplanung einrichten? [j/N] ").strip().lower()
        if answer in ("j", "ja"):
            schedule_start(TARGET)
            print("Autostart über Windows-Aufgabenplanung eingerichtet.")
            startup = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "Central Bank Dashboard.lnk"
            if startup.is_file():
                remove = input("Alte VBS-Autostart-Verknüpfung entfernen? [j/N] ").strip().lower()
                if remove in ("j", "ja"):
                    startup.unlink()
                    print("Alte Verknüpfung entfernt.")
        print("\nWICHTIG: Windows einmal neu starten. Der ALTE Hintergrundserver")
        print("läuft bis dahin weiter, kann aber keine Updates installieren.")
        print("Nach Neustart: http://127.0.0.1:8766/dashboard/index.html")
        print("Ohne Autostart: Dashboard starten.cmd im Installationsordner öffnen.")
        print("Updates danach ausschließlich über den Button.")
        return 0
    except Exception as exc:
        print("Installation fehlgeschlagen:", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

