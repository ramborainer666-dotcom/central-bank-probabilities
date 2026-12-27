# Central Bank Monitor — Architektur und Lieferstatus

## Ziel und Grenzen

**Ziel:** Windows-Lokalanwendung, reproduzierbar installierbar, ohne Git auf dem Kunden-PC, mit expliziten Software-Updates und unabhängigem Finanzdaten-Collector.

**Aktueller Entwicklungsstand: technische Basis / Beta. Nicht als verkaufsfertiges Produkt zertifiziert.** Insbesondere fehlen signierte Installations- und Updatepakete, unabhängiger Windows-End-to-End-Test, Nutzungsrechtsprüfung sämtlicher externer Marktdaten, vollständiges Rollback der ausführbaren Komponente und ein formaler Incident-/Supportprozess.

## Architektur

```text
GitHub Actions (nur Server/Cloud)
  └── Collectors → Schemaprüfung → Quellen-/Zeitstempel → JSON im privaten Repo
                                                 │
                                       Nutzer lädt GitHub-ZIP
                                                 │
Windows PC: einmalige Migration aus ZIP        │
  install_windows.py (sichtbar, kein VBS/Git)    │
  ├── Sicherung bestehender Installation         │
  ├── Kopie app_update.py, local_server.py       │
  ├── statische UI + JSON                        │
  └── optional: Windows-Aufgabenplanung          │
                                                 ▼
127.0.0.1:8766 (Python-Standardbibliothek)
  ├── GET /dashboard/…  ──→ Dashboard im Browser
  ├── GET /data/…       ──→ lokal vorhandene Snapshots
  ├── GET /api/app-status → Versionsstatus + CSRF-Token
  └── POST /api/install-update ← explizit gewähltes GitHub-ZIP
       ├── Herkunfts-/Tokenprüfung
       ├── maximale Größe und Dateizahl
       ├── Verzeichnis-Traversal-/Symlinkschutz
       ├── Pflichtdateien, JSON und Release-Marker prüfen
       ├── lokale Benutzerdaten schützen
       └── Staging + dateiweises Rollback bei Fehlern
```

## Betriebsmodell

1. **Datenbeschaffung** bleibt unabhängig vom Kunden-PC in den GitHub-Workflows. Fehlende Quellen-/Meetingwerte bleiben fehlend. Für RBNZ-B2 ist die Quelle separat von OCR-Meeting-Preisen.
2. **Lokaler Betrieb** ist offline möglich, sobald die benötigten JSON-Dateien vorhanden sind. Die Oberfläche zeigt den veröffentlichten Datenstand; „Daten neu laden“ liest nur vorhandene lokale Daten neu ein.
3. **Software- und Datenlieferung** erfolgt nur über ein bewusst heruntergeladenes ZIP. Die Standardbibliothek übernimmt den Updatevorgang; weder Git-Installation noch Zugriffstoken für den privaten GitHub-Account werden im Server benötigt.
4. **Systemupdate**: der laufende Python-Server wird durch den ZIP-Button absichtlich **nicht** überschrieben. Änderungen an Python-Komponenten benötigen den Installationsassistenten und einen Neustart. Damit wird kein laufender Prozess während eines Updates ausgetauscht.
5. **Autostart** ist ausschließlich ein Start des lokalen Servers, *kein* Software-Update. Er wird optional als Windows-Aufgabe bei Anmeldung eingerichtet. Alte versteckte VBS-Startskripte sind aus dem neuen Repository entfernt.

## Sicherheitsgrenzen

- Bindung nur auf `127.0.0.1`, Host-/Origin-/CSRF-Prüfung beim schreibenden Update-Endpunkt.
- Kein öffentlicher Zugriff auf `.git`, Python-Quellcode, Logs und lokale Einstellungen über den HTTP-Dateiserver.
- Nur statische Assets unter `dashboard/` und `data/` aus dem Paket. Keine `.py`-, `.exe`-, `.bat`- oder `.vbs`-Ausführung durch ZIP-Upload.
- Keine automatische Ausführung beliebigen Downloads.
- **Vertrauensgrenze:** Ein Paket aus dem privaten GitHub-Projekt ist *noch nicht kryptografisch signiert*. Manuelle Prüfung der Herkunft bleibt erforderlich. Für kommerziellen Vertrieb ist eine verifizierte, signierte Release-Pipeline zwingend.

## Nichtfunktionale Akzeptanzkriterien

- Lokale UI startet ohne Git und ohne laufende GitHub-Verbindung.
- Entfernte Git-/VBS-Komponenten verhindern nicht mehr das Starten des neuen Servers.
- Ein beschädigtes, altes oder unvollständiges ZIP wird abgelehnt; vorhandene Dateien bleiben unverändert.
- Keine Veröffentlichung lokaler Konfigurationen per HTTP.
- UI/JSON und Berechnungsregeln haben automatisierte Regressionstests.
- Neue Daten werden mit Abruf- und Quellzeitpunkt versehen, sofern verfügbar; keine fingierten Beobachtungen.
- Bei Fehlern gibt das Update-UI eine verständliche Meldung zurück.

## Für tatsächlich verkaufsfähige Version noch erforderlich

1. Signierter Windows-Installer mit eigener Laufzeitumgebung (kein vorhandenes Python voraussetzen), saubere Deinstallation und reproduzierbare Versionspakete.
2. Signierte Release-Manifeste mit Hashes, Releasemanager und überprüfbarem, *vollständigem* atomischem App-Rollback (einschließlich Servercode).
3. Echte UI-/HTTP-/Installations-End-to-End-Tests auf mehreren Windows-Versionen, unter anderem mit Antivirus und beschädigten Updates.
4. Finanzdaten-Lizenzen, Lizenzvertrag, Haftungsausschlüsse, Datenschutz- und Informationssicherheitsprüfung; insbesondere Weitergabe-/Rechte an Fremddaten.
5. Monitoring, Support-, Recovery- und Sicherheits-Patch-Prozess, Definition eines messbaren Qualitäts-/SLA-Niveaus.

Das aktuelle Konzept priorisiert bewusst Zuverlässigkeit und Datenkorrektheit gegenüber einer fälschlich als fertig bezeichneten Vermarktung.
