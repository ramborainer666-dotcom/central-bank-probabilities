# Central Bank Probability Monitor

Lokales Analyse-Dashboard für FED, ECB, BOE, BOC, RBA, RBNZ, BOJ und SNB.

**Aktuelle Architektur (27.12.2026): Keine automatischen Software-Updates und kein Git auf dem Windows-PC erforderlich.** Die ältere VBS-/Git-Synchronisierung wurde abgeschafft. Detailliertes Design, Sicherheitsgrenzen und offene Punkte für kommerziellen Vertrieb stehen in [ARCHITECTURE.md](ARCHITECTURE.md).

## Einmaliger Umstieg vom alten Dashboard (Windows)

1. Melde dich auf GitHub an und öffne das [private Projekt](https://github.com/ramborainer666-dotcom/central-bank-probabilities).
2. Über **Code → Download ZIP** das originale Repository herunterladen; ZIP vollständig in einen Ordner entpacken. Keine anderen ZIP-Dateien verwenden.
3. Im **entpackten Ordner** `Dashboard installieren.cmd` doppelklicken. Die sichtbare Installation zeigt den Zielpfad `C:\Trading\central-bank-probabilities`, fragt vor Änderungen und sichert alte Dateien. Git ist nicht nötig.
4. Die Frage zum **Autostart über Windows-Aufgabenplanung** bei Bedarf mit `j` beantworten. Optional die alte VBS-Startverknüpfung nach Rückfrage entfernen.
5. **Windows einmal neu starten**, damit der alte Python-Hintergrundprozess beendet und der neue Server geladen wird.
6. Das Dashboard unter [http://127.0.0.1:8766/dashboard/index.html](http://127.0.0.1:8766/dashboard/index.html) öffnen; [http://127.0.0.1:8766/api/app-status](http://127.0.0.1:8766/api/app-status) muss `"mode":"manual_updates_only"` liefern. Falls kein Autostart eingerichtet wurde, im Installationsordner `Dashboard starten.cmd` doppelklicken (sichtbares Fenster bleibt während der Nutzung geöffnet).

**Wichtig:** Das ist eine einmalige Migration aus einer bisher nicht automatisch aktualisierbaren Altinstallation. Die alten VBS-Skripte sind nicht mehr Teil des neuen GitHub-Projekts. Keine Avira-Ausnahmen oder pauschale Deaktivierung von Sicherheitssoftware erforderlich. Bei einer Warnung den Dateiursprung prüfen und nicht erzwingen.

## Laufender Betrieb / Update-Button

Das Dashboard besitzt oben rechts:

- **Daten neu laden**: liest bereits vorhandene lokale JSON-Dateien erneut ein. Lädt ausdrücklich keine neuen Cloud-Daten herunter.
- **Update-ZIP holen**: öffnet den authentifizierten GitHub-Download (privates Repository, ggf. anmelden).
- **Dashboard aktualisieren**: die heruntergeladene ZIP-Datei auswählen. Der lokale Server prüft Herkunftsformat, ZIP-Inhalt, Release-Version, erforderliche Dateien und JSON-Syntax; nur geänderte Dateien werden mit Wiederherstellungsmöglichkeit übernommen. Auch bei unveränderter Softwareversion können neue Daten installiert werden; ein identisches Paket meldet „Bereits aktuell“ und ältere Daten oder unvollständige Historien werden abgewiesen.

**Korrektur vom 27.12.2026:** Wer bereits die erste manuelle Architektur installiert hat, lädt einmal das neue ZIP herunter und führt den Installationsassistenten plus Neustart aus, damit auch das korrigierte Python-Datenmodul übernommen wird. Danach genügt wieder der Update-Button.

Es gibt **kein stilles `git pull`**, keine periodischen Code-Downloads und keine Git-Zugangsdaten auf dem Kunden-PC. Der Installer verarbeitet nur `dashboard/` und `data/`, nicht die laufenden Python-Programmdateien. Ein späteres Backend-Update erfolgt bewusst erneut über den Installationsassistenten plus Neustart.

Die **Cloud-Collectors in GitHub Actions** laufen weiterhin unabhängig vom PC, damit neue Daten erzeugt werden. Der lokale PC übernimmt sie erst, wenn der Nutzer ausdrücklich ein neues ZIP installiert.

## Fachliche Datenregeln

- Repricing: Vergleich von erwarteten Zinsänderungen in Basispunkten, jeweils zu einem festen gleichen Kalenderhorizont (3M / 6M / 9M / 12M) in aktuellem und historischem Snapshot. Keine extrapolierten Werte hinter dem letzten beobachteten Meeting.
- BoC-Polymarket-Wahrscheinlichkeiten sind kein CORRA-/OIS-Zinspfad und werden nicht als bp-Repricing ausgegeben.
- RBNZ offizielle B2-Wholesale-Daten (OCR, 30-/60-/90-Tage-Bank-Bill-Zinsen) sind ein **separater** Geldmarktindikator; sie werden nicht als OCR-Meeting-Wahrscheinlichkeiten ausgegeben.
- Für Quellen mit ungenügender Datenabdeckung wird `–` gezeigt, nicht geschätzt.
- Die Anzeigen können unterschiedliche Modelle / Anbieter verwenden. Vor Tradingentscheidungen Datenstand und Messdefinition überprüfen.

## Entwickeln und prüfen

In einer Entwicklungsumgebung (nicht beim Endkunden):

```bash
python -m unittest discover -s tests -v
node --test tests/test_repricing.cjs
python local_server.py
```

Der Server verwendet nur die Python-Standardbibliothek und bindet sich ausschließlich an `127.0.0.1:8766`. Ein vorhandenes Python 3.12+ wird in dieser **Beta-Version** benötigt. Die GitHub-Actions-Tests überprüfen Python-Logik, JavaScript-Syntax und fachliche Repricing-Regeln.

## Verkaufsfähigkeit

Die Anwendung ist eine **technisch getestete Beta, keine fertig auslieferbare Kundensoftware**. Vor einem Verkauf fehlen u. a. signierter Windows-Installer mit eigener Laufzeitumgebung, kryptografisch signierte Updates, getestetes vollständiges Backend-Rollback, Windows-/Antivirus-End-to-End-Tests, Support-/Logging-Prozesse und die Klärung der Weiterverteilungsrechte für verwendete Marktdaten. Siehe [ARCHITECTURE.md](ARCHITECTURE.md).

