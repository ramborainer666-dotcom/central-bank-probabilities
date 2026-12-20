# Central Bank Probability Monitor

Browser-Dashboard für FED, ECB, BOE, BOC, RBA, RBNZ, BOJ und SNB.

## Stand

Der Collector ruft die öffentlich sichtbaren Meeting-Tabellen von centralbank.watch bereits automatisch über GitHub Actions ab. Dafür gibt es keine dokumentierte öffentliche API; Verfügbarkeit und Datenstand der Quelle sind daher nicht garantiert.

Das Dashboard trennt:
- kumulierte Wahrscheinlichkeit `higher/same/lower` gegenüber dem aktuellen Zinssatz;
- Wahrscheinlichkeit einer frischen Bewegung beim betreffenden Meeting (nicht vollständige Hike/Hold/Cut-Verteilung);
- erwartete Zinsänderung in Basispunkten;
- Veränderung zwischen historischen Snapshots.

Fehlende Werte werden nicht erfunden. Es wird nie eine vermeintliche isolierte Drei-Wege-Verteilung aus einer kumulierten Verteilung konstruiert.

## Lokal auf Windows

```powershell
git clone https://github.com/ramborainer666-dotcom/central-bank-probabilities.git
cd central-bank-probabilities
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m http.server 8766
```

Dann http://localhost:8766/dashboard/ öffnen. Um lokal Daten abzurufen: `.\.venv\Scripts\python.exe -m collectors.collect`. Für GitHub-Snapshots später `git pull` ausführen.

## Status der automatischen Abfrage

Workflow `.github/workflows/collect.yml`: Drei geplante Abrufe pro Werktag (06:17, 12:17 und 19:17 UTC) und zusätzlich manuell startbar. GitHub darf geplante Starts verzögern. Jeder erfolgreiche Abruf aktualisiert `data/latest.json` einschließlich des Prüfzeitpunkts; `data/history.json` erhält nur inhaltlich veränderte Beobachtungen. Das Projekt nutzt keine kostenpflichtigen Datenquellen.

## Datenqualität

Pro Bank werden bis zu 9 zukünftige Meetings gesammelt, um neben dem Zweimeeting-Vergleich auch den längerfristigen relativen Zinspfad zu zeichnen. In `history.json` erscheinen Änderungen nur bei verändertem inhaltlichen Snapshot; `retrieved_at` ist ausdrücklich der Abrufzeitpunkt und **kein** nachgewiesener Markt-Datenzeitpunkt. Quellseite und Fehler bleiben nachvollziehbar.

## Datenqualitaet und bekannte Luecken (03.11.2026)

- Live-Abfrage erfolgreich fuer FED, ECB, BOE, BOJ und SNB; RBNZ kann seit dem Parser-Update auch eine einzelne valide Sitzung speichern.
- BoC: Die oeffentliche centralbank.watch-Seite hat aktuell keine vertrauenswuerdige Meeting-Preistabelle. Keine geschatzten Daten.
- RBA: Die RBA hat am 03.11.2026 den offiziellen Cash-Rate-Target auf 4,85 % erhoeht (https://www.rba.gov.au/news/). Die centralbank.watch-Seite zeigt teilweise noch 4,60 % bzw. widerspruechliche Sitzungstermine. Daher vergleicht der Collector RBA-Daten mit dem offiziellen aktuellen Satz und haelt abweichende Daten zurueck. Keine manuelle Umdeutung veralteter Wahrscheinlichkeiten.
- RateProbability ist **kein automatischer Fallback**: Die Nutzungsbedingungen (https://rateprobability.com/terms) untersagen automatisiertes Scraping ohne schriftliche Erlaubnis.
- Alte Snapshots werden bei Ausfall einer Quelle nicht als neue Beobachtungen historisiert. `stale_banks` kennzeichnet voruebergehend weiter angezeigte Altwerte.
- GitHub Actions: drei Abrufversuche an Werktagen um 06:17, 12:17 und 19:17 UTC. Der Workflow garantiert nicht, dass drei verschiedene Marktaktualisierungen bereitstehen.
- Die Website zeigt kumulierte Hike/Hold/Cut-Verteilung. Die isolierte Bewegung ist keine vollstaendige Drei-Wege-Verteilung; dies ist im Dashboard ausdruecklich gekennzeichnet.

## Eigene Futures-Berechnung (separater Datenkanal)

Die Engine `models/futures.py` berechnet aus dem Preis eines tagesdurchschnittsbasierten 100-minus-Zins-Kontrakts den erwarteten Zinssatz nach einer Sitzung. Bei CORRA COA benutzt sie eine explizit approximierte Zwei-Block-Tagesaufzinsung; die korrekte Settlement-Berechnung benötigt den echten Fixing-Kalender samt Feiertagen und Overnight-Rates.

**Keine Live-Kurse werden ohne Genehmigung beschafft.** Die Quellenmethodik ist in den Börsendokumentationen belegt:
- CME: https://www.cmegroup.com/articles/2023/understanding-the-cme-group-fedwatch-tool-methodology.html
- ASX: https://www.asx.com.au/markets/trade-our-derivatives-market/futures-market/rba-rate-tracker
- TMX CORRA COA: https://www.m-x.ca/en/markets/interest-rate-derivatives/coa

Ablauf:
1. `data/futures_quotes.template.json` als `data/futures_quotes.json` kopieren. Nur überprüfte Werte einer für diesen Zweck freigegebenen Kursquelle verwenden. `meeting_effective` bezeichnet den Kalendertag, ab dem der neue Overnight-Referenzzins im Kontrakt gilt; nicht blind den Sitzungstag einsetzen.
2. `python -m models.calculate --input data/futures_quotes.json`
3. `data/model_latest.json` separat im Dashboard ansehen. Die bestehende `data/latest.json` wird **nicht** überschrieben.

Derzeit enthält `model_latest.json` bewusst keine Futures-Beobachtungen. Bei einem erwarteten Schritt über 25 bp liefert das einfache binäre Modell `null` für Hike/Hold/Cut, statt scheinbar exakte Prozentwerte zu behaupten. Für mehrere Meetings braucht es für jedes Meeting passende Futures, einen konsistenten Ausgangssatz, ein Termin-/Fixing-Modell und eine vollständige Wahrscheinlichkeitsverteilung; die Ein-Meeting-Engine ist dafür noch **kein Ersatz**.

Tests: `python -m unittest discover -s tests -v`. Der separate CI-Workflow `model-tests.yml` startet bei Codeänderungen.

## Offizielle Referenzzinssätze – neu (v0.4)

Zusätzlicher und technisch unabhängiger Datenabruf über `models/official_reference.py`:
- **BoC:** CORRA-Fixing über die ausdrücklich dokumentierte Bank-of-Canada-Valet-API: https://www.bankofcanada.ca/valet/docs/ und https://www.bankofcanada.ca/rates/interest-rates/corra/ .
- **RBA:** Aktueller Cash-Rate-Target samt Wirksamkeitsdatum: https://www.rba.gov.au/cash-rate-target-overview.html . Rechte: https://www.rba.gov.au/copyright/ . Quelle: Reserve Bank of Australia 2026. Kein RBA-Endorsement impliziert.
- Output: `data/official_reference_latest.json` mit `rate_type`, `as_of_date` und `retrieved_at`. Fehlgeschlagene Quellen werden als `stale_banks` gemeldet; ältere Daten bleiben bei Teilausfall sichtbar.
- Workflow `.github/workflows/official-references.yml`: werktags 12:43 UTC; auch manuell startbar. Keine Futureskurse werden abgerufen.
- Tests: `python -m unittest discover -s tests -v`.

**Wichtig:** Die Montréal-Exchange-COA-Preise und ASX-IB-Futures-Preise werden **noch nicht automatisiert**. Eine Website mit Kursen ist keine Zusage zur Nutzung als automatisierter Zeitreihen-Feed. Auf Nachfrage Freigabe oder offiziellen lizenzierten Marktdatenfeed einrichten. Quellgebundene Futuresdaten nicht mit staatlichen offiziellen Referenzzinssätzen verwechseln.

## Automatische Alternativdaten (v0.5)

**RBA:** RBA Rate Watch stellt eigene modellierte Wahrscheinlichkeiten als JSON unter CC BY 4.0 zur Verfügung, mit Quellenangabe: https://rbaratewatch.com/methodology/ . Der neue Collector `models/rba_open_model.py` nutzt **ausschließlich die veröffentlichten Modell-Ergebnisse**, nicht den ASX-Futures-Feed im Hintergrund. Er prüft den Herausgeber-Zeitstempel (<72 h), das Datum des nächsten Meetings, die Summe der fünf Wahrscheinlichkeiten und den aktuellen offiziellen RBA-Zins. Bei fehlenden oder veralteten Daten schreibt er nichts Neues. Workflow: `.github/workflows/rba-ccby.yml` (werktäglich 06:45 UTC). Kein Hinweis auf einen verifizierten Live-Lauf bis zum GitHub-Test.

**BoC:** Der öffentliche, dokumentierte Polymarket-Gamma-API-Endpunkt https://docs.polymarket.com/api-reference/events/get-event-by-slug liefert die verschiedenen handelsbasierten Meeting-Ausgänge. Der Collector `models/boc_prediction_markets.py` ruft registrierte BoC-Events ab, kontrolliert Meeting-Datum, Marktöffnung, Mindestvolumen, Vollständigkeit der Kategorien und die Summe der Preise. Niedrige Liquidität oder widersprüchliche Preise -> kein Snapshot. Workflow `.github/workflows/boc-prediction-market.yml` (werktags 06:27/12:27/19:27 UTC). Auch hier ist der erste echte Lauf noch zu bestätigen.

**Unterschied:** Polymarket-Preise sind *Prognosemarktpreise*, keine Futures- oder OIS-Raten; RBA Rate Watch veröffentlicht *Modellwahrscheinlichkeiten aus Futures*, aber nicht die originären Preisfeeds. Die beiden Kategorien werden getrennt im Browser-Dashboard und in separaten JSON-Dateien geführt. Der vorhandene Central-Bank-Watch-Collector bleibt unverändert. Keine manuellen Dateneingaben erforderlich. Bis zum Live-Test keine Garantie, dass die externen Quellen aktuelle und vollständige Wahrscheinlichkeiten liefern.

## Gemeinsame Hauptansicht und echte historische Snapshots (v0.6)

- BOC-Kacheln verwenden ausschließlich aktuelle (<48h) BoC-Prognosemarkt-Preise aus `boc_prediction_market_latest.json`. Die Preise werden **nicht** auf 100 % normiert. Dieser Datenkanal liefert **keinen implizierten Zinssatz** und wird deshalb aus dem Zinspfad-Vergleich ausgeschlossen.
- RBA-Kacheln verwenden ausschließlich aktuelle (<72h seit Herausgeber-Zeitstempel) modellierte Futures-Wahrscheinlichkeiten aus `rba_external_model_latest.json`; der modellierte Zinspfad wird im Diagramm als separates RBA-Modell markiert.
- Alle anderen Banken verwenden den bisherigen Central Bank Watch-Datenkanal (kumulierte statt isolierte Wahrscheinlichkeiten); die Hauptansicht unterscheidet die Quellen und sagt klar, welche Art von Wahrscheinlichkeit angezeigt wird.
- Historische Daten für BOC und RBA liegen unter `data/boc_prediction_market_history.json` und `data/rba_external_model_history.json`. Der Snapshot-Verlauf ist immer nach **Bank, Quelle und identischem Meeting-Datum** getrennt. Die GitHub-Workflows committen Daten und Historie zusammen.
- Nur tatsächlich geänderte Wahrscheinlichkeiten gelangen in die Historie. Eine neue erfolgreiche BoC-Abfrage aktualisiert trotzdem den Abrufzeitstempel in der Latest-Datei, damit unveränderte Quoten nicht fälschlich veraltet erscheinen.
- Die BoC-Historie wurde zusätzlich mit vier **tatsächlich bereits vorhandenen GitHub-Commits** vom 04./05.11.2026 befüllt; keine simulierten Werte. Die RBA-Historie beginnt mit dem ersten gespeicherten Herausgeber-Datensatz am 05.11.2026.
- Bei fehlendem oder veraltetem externem Feed werden BOC/RBA-Kacheln **nicht** durch ungleichartige Central Bank Watch-Zahlen ersetzt; die Kachel meldet fehlende aktuelle Daten.

## Windows: Dashboard ohne PowerShell-Fenster (v0.7)

Das Dashboard bleibt ein lokal an `127.0.0.1:8766` gebundener Webserver. **PowerShell muss nicht geöffnet bleiben.** Die im Projekt enthaltene `Dashboard starten.vbs` startet `local_server.py` unsichtbar und öffnet die lokale Dashboard-Adresse im Browser. Der Python-Hintergrundserver muss während der Nutzung laufen; beim Windows-Neustart wird er beendet, es sei denn, der optionale Autostart ist aktiviert.

**Einmalige Umstellung eines bereits laufenden Dashboards:**
1. Im bisherigen PowerShell-Webserver `Strg+C` drücken.
2. Im Projektordner `C:\Trading\central-bank-probabilities` einmal `git pull` ausführen, danach PowerShell schließen.
3. `Dashboard starten.vbs` doppelklicken. Kein PowerShell-Fenster wird angezeigt.
4. Optional: `Dashboard Autostart einrichten.vbs` doppelklicken. Legt eine Verknüpfung im Windows-Benutzerautostart an; beim Login wird der Webserver unsichtbar gestartet und die Webseite ist danach im Browser unter http://127.0.0.1:8766/dashboard/index.html verfügbar. `Dashboard Autostart entfernen.vbs` deaktiviert das wieder. **Projektordner nach Einrichtung nicht verschieben**, sonst zeigt die Autostart-Verknüpfung ins Leere.

Der Server aktualisiert den lokalen GitHub-Checkout beim Start und danach alle **15 Minuten** über `git pull --ff-only`; er überschreibt keine lokalen Änderungen und benötigt die Git-Credentials, die beim erstmaligen Klonen verwendet wurden. Bei fehlender Internetverbindung bleiben lokal vorhandene Daten sichtbar. Bei einem Git-Fehler werden Meldungen in `dashboard-sync.log` gespeichert; der JSON-Endpunkt `http://127.0.0.1:8766/api/local-sync` zeigt den Synchronisationsstatus. Der Server gibt keinen Port im öffentlichen Netzwerk frei.

Ein offenes Browserfenster wird **nicht** automatisch alle 15 Minuten neu geladen. Bei Bedarf die Webseite mit `F5` aktualisieren. Wenn die Seite bereits offen ist, kann sie während der 15-minütigen Git-Synchronisation unverändert angezeigt bleiben.

Voraussetzungen: Python und Git sind auf dem Windows-PC installiert; `py` muss in der Eingabeaufforderung funktionieren. Die früheren Befehle `py -m http.server` und `python -m http.server` sollten ab dieser Umstellung **nicht parallel** benutzt werden, da Port 8766 sonst belegt ist.

## Weekly Repricing Monitor – rollierende sieben Kalendertage (v0.8)

Die Startseite zeigt jetzt ein automatisches **7-Tage-Repricing-Review** oberhalb der bisherigen historischen Hike-Grafik:

- Heatmap pro Zentralbank für **3, 6, 9 und 12 Monate**; grün bedeutet hawkisheres, rot dovisheres Repricing. Fehlende Marktpreise bleiben leer.
- Wählbares Ranking der stärksten Verschiebungen auf 6M oder 12M.
- Für die links angeklickte Bank Zinspfad-Vergleich (aktuell gegen rund 7 Tage zuvor) im selben Zukunftshorizont. Ältere Linie ist transparent.
- Automatische, kopierbare Wochen-Notiz sowie Veränderungen der relativen Zinserwartungen in zwölf FX-Paaren (6M/12M).
- Separate Tabelle der Veränderungen in **Prozentpunkten (pp)** beim nächsten *identischen* Meeting für alle Banken, sofern zwei vergleichbare Snapshots vorhanden sind.

**Wichtig zur Methodik:**
1. Der letzte Snapshot muss innerhalb der vergangenen **5 Kalendertage** liegen. Verglichen wird mit einem historischen Snapshot ungefähr 7 Tage zuvor, maximal 3 Tage vor dem Zielstichtag (und höchstens 12 Stunden danach). Die tatsächlichen Vergleichsdatumswerte werden angezeigt. So kann auch ein Wochenende überbrückt werden, ohne einen fehlenden Marktwert zu erfinden.
2. bp-Repricing = Veränderung der impliziten erwarteten Rate, jeweils bezogen auf den in der Quelle abgeleiteten Ausgangszins bei einem *gleichen relativen Zukunftshorizont* von 3/6/9/12 Monaten. Zwischen datierten Meetings gilt der letzte veröffentlichte implizite Sitzungssatz; **hinter dem letzten eingepreisten Meeting wird nichts extrapoliert**. Feiertage, zwischenzeitliche Zentralbankentscheidungen oder Quellwechsel können die Vergleichbarkeit mindern.
3. **BoC wird nicht in bp-Heatmap oder FX-Spread-Matrix aufgenommen:** Polymarket bietet Meeting-Quoten, aber keinen CORRA/OIS-Zinspfad. BoC erscheint nur in der pp-Tabelle als Prognosemarkt.
4. **RBA**-Werte stammen aus dem separaten futuresbasierten Modell von RBA Rate Watch. Der Rest des bp-Zinspfads kommt von Central Bank Watch. Diese unterschiedliche Methodik wird ausdrücklich angezeigt; Vergleiche sind indikativ und nicht wie identische OIS-Forward-Kurven zu behandeln.
5. Die Prozentspalten unterscheiden strikt **kumulierte** Central-Bank-Watch-Wahrscheinlichkeiten von den **isolierten** RBA-Modell- und BoC-Prognosemarkt-Wahrscheinlichkeiten. Sie werden nicht in einem gemeinsamen pp-Ranking verrechnet.
6. Repricing-Berechnung und Darstellungslogik liegen in `dashboard/repricing.js` und `dashboard/repricing-ui.js`, mit Node-Tests in `tests/test_repricing.cjs`. Der bestehende GitHub-Collector bleibt unverändert. Kein manueller Import nötig.

**Lokal** übernimmt der unsichtbare `local_server.py` alle 15 Minuten `git pull --ff-only`. Nach einem Update die geöffnete Webseite bei Bedarf mit F5 neu laden; die Anzeige berechnet den sieben Tage zurückliegenden Vergleich jedes Mal aus den bereits gespeicherten Roh-Snapshots neu.

## Windows-Autostart und frei wählbare Rückblicke (v0.9)

**Neue Rückblick-Schalter:** 1 / 2 / 3 / 4 / 6 / 8 Wochen. Ein einziger Umschalter oben im Repricing-Monitor steuert die bp-Heatmap, das 6M-/12M-Ranking, die Zinspfad-Vergleichskurve, die FX-Differenzen, die pp-Meeting-Tabelle und den Text der kopierbaren Notiz. Standard: 1 Woche. Bei fehlender Historie (insbesondere 8 Wochen vor Beginn der Aufzeichnungen) erscheint ein Strich statt eines geschätzten Werts. Der Startwert jeder Bank stammt aus dem neuesten Snapshot, die ältere Vergleichsaufnahme wird ungefähr `weeks * 7` Kalendertage zuvor gesucht. Wochenenden werden durch den vorhandenen Toleranzbereich abgedeckt; der tatsächliche Abstand wird in der Oberfläche angezeigt. Test: `node --test tests/test_repricing.cjs`.

**Windows ohne offene PowerShell:** `Dashboard starten.vbs` legt beim normalen Doppelklick jetzt **selbstständig** eine Verknüpfung `Central Bank Dashboard.lnk` im persönlichen Windows-Autostart an und startet den Python-Service unsichtbar über `pyw.exe`, mit einem versteckten `py.exe`-Fallback. Beim Windows-**Login** wird die Startdatei mit `--quiet` ausgeführt. Die Hintergrundanwendung läuft, sobald die Person angemeldet ist; vor der Anmeldung ist der persönliche Autostart nicht aktiv. Der Dienst bleibt nach Schließen von PowerShell und Browser aktiv. Den Autostart löscht `Dashboard Autostart entfernen.vbs`.

**Einmalig auf dem bestehenden PC:** Im Projektordner `C:\Trading\central-bank-probabilities` einmal `git pull` ausführen und PowerShell schließen. Im Datei-Explorer anschließend `Dashboard starten.vbs` doppelklicken. Nach einem Windows-Neustart und **Anmeldung** sollte `http://127.0.0.1:8766/dashboard/index.html` ohne PowerShell wieder erreichbar sein. Bei Problemen `dashboard-sync.log` kontrollieren und den Netzwerkstatus über `/api/local-sync` prüfen. Browsercache mit Strg+F5 leeren.

**Wichtig:** Das versteckte Starten ist unabhängig von der GitHub-Actions-Automatik. Bei ausgeschaltetem PC werden keine lokalen Dateien synchronisiert; nach der nächsten Anmeldung setzt der lokale Sync alle 15 Minuten fort. Eine aktuell geöffnete Browserseite wird weiterhin bei Bedarf mit F5 neu geladen.

## Zuverlässige Darstellung von UI-Updates (v1.0)

**Wichtig: Zwei separate Stufen.** (1) Der lokale Python-Server holt neue GitHub-Dateien. Die neue Version prüft alle **90 Sekunden** statt alle 15 Minuten. Der Server meldet seinen lokalen Git-Commit unter `/api/local-sync`. (2) Die Browserseite fragt alle **30 Sekunden** mit `cache: no-store` nach einer neueren HTML-Version und lädt bei geändertem `dashboard-release` selbstständig neu. Bei erneutem Wechsel auf den Browser-Tab wird zusätzlich geprüft. Der HTTP-Server setzt `Cache-Control: no-store` für HTML/JS/JSON. Der Head-Tag `meta[name="dashboard-release"]` muss bei zukünftigen UI-Änderungen angepasst werden, sonst bleibt ein bereits geöffnetes Tab bei seiner bisherigen UI.

**Einmalige Migrationsgrenze:** Eine **bereits vor v1.0 geöffnete** Browserseite enthält den neuen 30-Sekunden-Prüfer noch nicht; und ein bereits laufender Python-Prozess verwendet zunächst seinen alten 15-Minuten-Abgleich. Das lässt sich ohne Zugriff auf den Nutzer-PC nicht rückwirkend in den laufenden Prozess einschalten. Nach dem nächsten Windows-Login startet der neue Python-Code automatisch. Eine einmalige neue Seitenladung übernimmt die neue HTML-Prüfung. **Danach** sind weitere UI-Updates automatisch sichtbar. Kein manueller `git pull` bei normalen Updates mehr nötig.

Neue Versionen erst als erfolgreich bezeichnen, nachdem `Validate probability models` inkl. aller Python/Node/HTML-Tests grün ist. Der GitHub-Erfolg beweist noch nicht, dass die bereits geöffnete lokale Browserseite aktualisiert ist; dies zeigt erst der lokale Commit bzw. UI-Release-Tag.
