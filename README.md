# RoboFight

Programmiere deinen Roboter in Python. Kämpfe, Sensoren und jeder Schritt durch die Welt laufen in Python auf dem Server. Im Browser gibt es einen Editor, eine 3D-Ansicht und die Wiedergabe. Die Wiedergabetasten beeinflussen weder Roboter noch Ergebnis.

## Lokal starten

Mit Python 3.12 und Node 22 im Projektordner ausführen.

```sh
python -m pip install -r server/requirements.txt
npm ci
python -m server
```

[Spiel öffnen](http://127.0.0.1:8000) und ein Konto mit Fantasienamen und mindestens acht Zeichen Passwort anlegen. Ein lokaler Server hat seine eigene Spielgemeinschaft. Für mehrere Geräte müssen alle dieselbe Serveradresse verwenden. Der Browser braucht WebGL 2 und JavaScript. Alle Grafik- und Editorbibliotheken werden vom eigenen Server geladen.

Das Paket lässt sich nach `npm ci` mit `python scripts/standalone.py RoboFight.pyz` bauen. Es enthält die Browserdateien. Zum Spielen mit dem Paket reichen Python 3.12, FastAPI und Uvicorn.

```sh
python -m pip install fastapi uvicorn
python RoboFight.pyz
```

Die Paketversion verwendet `RoboFight.db` im persönlichen Ordner. Im Quellprojekt liegt die Datenbank standardmäßig im Projektordner. Mit `--db PFAD` lässt sie sich festlegen. Bei einem Wechsel den Server stoppen, die Datenbank sichern und für die neue Version denselben Pfad angeben. Bestehende Konten können sich anmelden. Die neuen Punkte und Entwürfe sind von den früheren Rastermissionen getrennt.

## Die ersten zehn Minuten

1. **Schrottplatz** – Der gelbe Kern liegt drei Felder entfernt. Zwei Befehle sind schon da. Unter Hilfe eine Karte ergänzen oder die fehlende Python-Zeile schreiben. Dann „Code starten“ wählen.
2. **Funkmaus** – In der Funktion `update(robot)` trifft der Roboter selbst die Entscheidung. Was soll er tun, wenn `robot.enemy_ahead()` wahr ist? Ersetze `pass` durch einen eingerückten Befehl und beobachte den Kampf.
3. **Alte Presse** – Jeder Versuch beginnt am Start der aktuellen Karte mit der ursprünglichen Blickrichtung. Bolt bleibt bei einem Fehler stehen, bis du das Programm erneut startest. Ergänze deinen bisherigen Code. Chips liegen bei jedem Versuch an denselben Stellen und bringen nur einmal Punkte.
4. **Freies Training** – Vergleiche Pixel, Bunker und Orbit. Ändere nur eine Entscheidung und vergleiche deine persönlichen Werte unter Erfolge. Die Programmierprüfung ist erst für die Ranglisten erforderlich.

## Programmieren

Im Handbuch im Spiel stehen die Welt- und Arena-Befehle. In der Welt sind direkte Befehle möglich. Später übernimmt `update(robot)` autonom die nächste Entscheidung. Im Kampf läuft die Funktion achtmal pro Sekunde. Eine Geschwindigkeit bleibt erhalten. Der letzte Fähigkeitsbefehl pro Schritt zählt unabhängig davon. Die Simulation berechnet die Begegnung vorab. Der Browser interpoliert die gespeicherten Zustände in Echtzeit. Für die Wettkampfwertung zählt nur das Serverergebnis.

```python
def update(robot):
    if robot.sudden_death:
        robot.move_towards(robot.target())
    elif robot.enemy_ahead():
        robot.stop()
    else:
        robot.move_towards(robot.nearest_enemy())

    if robot.ready("shoot") and robot.enemy_ahead():
        robot.shoot()
```

- **Projekte** – Eigene Entwürfe je Roboter und Modus, je Station und für die Prüfung. Öffne „+ Datei“, etwa für `wege.py`. „In allen Entwürfen verwenden“ macht daraus eine persönliche Bibliothek. Verwende `import wege` in deinen Programmen.
- **Tests** – `tests.py` kann eigene Module importieren und Funktionen mit `assert` prüfen. Im Test gibt es keinen laufenden Roboter. Der Debugger zeigt bis zu 500 Schritte mit Zeile und lokalen Werten. Auf schmalen Bildschirmen liegen Tests und Versionen in „Werkzeuge“.
- **Versionen** – Entwürfe werden automatisch gespeichert. Benannte Versionen enthalten alle Dateien. Bei Wiederherstellung wird der vorherige Entwurf gesichert und die aktuelle persönliche Bibliothek eingebunden. Liga- und Teamversionen bleiben bis zum erneuten Einreichen unverändert.
- **Python** – Eingeschränkter CPython-Sprachumfang mit Funktionen, Variablen, Schleifen, Listen, Dictionaries, eigenen Modulen sowie Teilen von math und random. Bis zu 16 Dateien, 20.000 Zeichen je Datei und 64.000 Zeichen insgesamt. Keine Installation eigener Pakete. Keine Datei- oder Netzwerk-API für Schülerprogramme.

## Wettbewerb und Fortschritt

Ein Programm muss in der Prüfung mit dem Basisroboter zwei Tore, drei Kristalle und 50 Schaden in drei getrennten Tests erreichen. Die Programmierliga legt Roboter und Fähigkeiten fest. In der offenen Liga gelten alle gekauften Teile. Eine Einreichung wird erst mit einem zweiten eingereichten Bot zu einer gewerteten Serie. Es gibt keine erfundenen Ranglisteneinträge.

Eine Serie spielt denselben Modus auf bis zu drei Karten. Bei zwei Siegen endet sie. Bei Gleichstand schrumpft das Feld, dann entscheidet die verbleibende Struktur. Bei exakter Gleichheit bleibt ein Remis möglich. Die Elo-Wertung startet bei 1000 und verwendet K = 32. Der kooperative Titan-Raid hat keine gegnerische Rangliste. Die freiwillige Teamfreigabe stellt anderen einen festen Bot als Partner zur Verfügung. Der Quelltext wird nicht an andere Spieler geschickt.

Weltaufgaben wechseln montags um 00 Uhr UTC ab 14. Dezember 2026. Abgelaufene Aufgaben sind im Wochenauswahlfeld trainierbar, auch nach verpassten Wochen. Persönliche Rekorde und Lösungen bleiben erhalten. Die Rangliste der vergangenen Woche bleibt eingefroren. Vier Wochen bilden eine Saison.

100 XP ergeben ein Kontolevel, 150 je Roboter eine Meisterschaftsstufe. Drei neue Varianten erfüllen das Tagesziel. Wiederkehr, Fehler, Erfolg und individuelle Rekorde bringen unterschiedliche Belohnungen. Die vier Meilensteine messen Navigation, Energieeffizienz, Zuverlässigkeit und Strategie. Hinweise werden pro Konzept nach eigenständigen Lösungen reduziert und bei Fehlern wieder eingeblendet. Das ist eine Heuristik, keine pädagogische Leistungsdiagnose.

## Lehrkräfte

Beim Start zeigt der Server einen temporären Lehrkraft-Schlüssel. Für einen festen Schlüssel vor dem Start die Umgebungsvariable `ROBOFIGHT_TEACHER_KEY` setzen. Bei der Registrierung den Schlüssel unter „Klasse oder Lehrkraft“ eintragen. Im Konto lassen sich Klassen, Schülerkonten und Aufgaben anlegen. Alternativ können Spieler einer Klasse per Code beitreten und sie wieder verlassen. Lehrkräfte sehen die Namen ihrer Klasse und den Lernfortschritt. Die Ranglisten verwenden generierte Aliasse. Für Zeiträume gilt UTC. Bei Überschneidungen hat die zuletzt erstellte aktive Aufgabe Vorrang.

## Hostinger und Updates auf main

[Einmalige Installation und automatische Updates](DEPLOY.md#recommended--one-time-setup-for-automatic-updates) · Der VPS übernimmt erfolgreich getestete Commits von main.

Die Anleitung [DEPLOY.md](DEPLOY.md) beschreibt den VPS-Betrieb für robo.tinfo.space mit Docker Compose, getrennter Simulation, Datensicherung und HTTPS. Das Paket und der lokale Start sind für vertrauenswürdige Entwicklungstests gedacht. Für den VPS die Compose-Dateien verwenden. Vor einem öffentlichen Einsatz mit Kindern den Schutz der Ausführungsumgebung und die Datenschutz- und Löschprozesse prüfen.

Unter Konto lassen sich Passwort, einmaliger Rettungscode und Löschung verwalten. Nach einem Passwortwechsel verfallen alle Sitzungen. Bei der Löschung eines Lehrkraftkontos werden dessen Klassen aufgelöst. Die einzelnen Schülerkonten bleiben erhalten.

`ROBOFIGHT_INPROCESS=1` ist ausschließlich für automatisierte Tests bestimmt. Es aktiviert auch die alten Testendpunkte. Diese Option niemals im laufenden Spiel setzen.

## Qualitätssicherung

```sh
python -m pip install pytest httpx -r server/requirements.txt
python -m pytest -q
```

Die neuen Spieltests liegen in `tests/test_live.py`. Die frühere Raster-Engine bleibt für Regressionstests im Quellcode. Die aktiven Einstiegspunkte sind `web/index.html`, `web/js/game.js`, `web/js/stage.js` und `server/live_api.py`.
