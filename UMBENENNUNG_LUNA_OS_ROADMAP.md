# Roadmap: Umbenennung „ki-unternehmen“ -> „LUNA-OS“ (Repo, Ordner auf MACO470 und NAS)

- Status: in Umsetzung
- Stand: 2026-12-14
- Arbeitsbranch: `ai/plan-umbenennung` (Plan); Umsetzung je Etappe auf eigenem Branch `ai/umbenennung-u<n>`
- Basiscommit: `d661711`
- Naechster Schritt: U4 umgesetzt 2026-12-14 11:04 (CEO per sudo). Offen: Nacht 14./15.12. pruefen (Backup 03:20,
  Social-Laeufe) -- To-do 15.12. 09:30; CEO stellt DSM-Aufgabe „LUNA Netz-Sperre wiederholen“ um; danach U5 (ab 28.12.).
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur aktuellen Arbeit.
  Sie aktiviert keine Umsetzung automatisch.

## Auftrag (CEO, 2026-12-09)

„Koennen wir ‚KI-Unternehmen‘ umbenennen? Das sollte idealerweise ‚LUNA-OS‘ heissen, also auch der Ordner.“ -- „Weiter mit
Umbenennung.“

## Analyse (read-only, 2026-12-09)

- **GitHub-Repo** heisst schon `agent-OS` (`git remote get-url origin`); GitHub leitet alte Adressen nach einer Umbenennung
  weiter.
- **Repo-Inhalt:** „ki-unternehmen“ steht an 56 Stellen in 29 Dateien (`git grep -i -c`), u. a. `deploy/docker-compose.yml`
  (7 Pfade `/volume1/docker/ki-unternehmen`), `deploy/sync-to-nas.sh`, `deploy/sync-to-maco.sh`, `deploy/backup-from-nas.sh`,
  `deploy/*.service`, `scripts/ui_pruefung/daten_holen.py`, Tests (`cutter/tests/test_nachtlauf_n3.py`), Doku.
- **MACO470 (`/home/luna/ki-unternehmen`):** 6 Systemdienste mit festem Pfad in `/etc/systemd/system/` -- `cutter-worker`
  (2), `backoffice-worker` (2), `luna-waechter` (2), `luna-reel-nacht` (2), `luna-backup` (1), `sprachdienst` (1); die Timer
  selbst enthalten keinen Pfad. Die Python-Umgebung `.venv` hat den Pfad fest in jedem Startskript
  (`#!/home/luna/ki-unternehmen/.venv/bin/python3`) -> nach dem Umbenennen neu anlegen. Keine Crontab-Eintraege.
  Windows-Seite (`C:\Users\Nils\luna-desktop`, `start_luna.bat`): keine Treffer.
- **NAS (`/volume1/docker/ki-unternehmen`):** Container `luna-telegram`, `luna-os`, `luna-netz` binden den Ordner per Pfad ein
  (`docker-compose.yml`); `/etc/crontab` ohne Treffer; **DSM-Aufgabenplaner** (z. B. naechtliches Reel als Ersatz, Netz-Sperre)
  ist nur in DSM einsehbar -> CEO prueft. Containernamen bleiben gleich.
- **Claude Code:** Das Projekt-Gedaechtnis liegt unter `~/.claude/projects/-home-luna-ki-unternehmen/` und haengt am Ordnerpfad
  -> beim Umzug nach `-home-luna-LUNA-OS` mitkopieren, sonst startet eine neue Sitzung ohne Gedaechtnis.
- **Nutzen:** Ordnung und einheitlicher Name; technisch aendert sich nichts. **Risiko:** kurze Pausen der Dienste, Ausfall des
  Nachtlaufs/Backups bei einem Fehler -> Wartungsfenster tagsueber, Uebergangs-Verknuepfung, Rueckweg jederzeit.

## Entscheidungen fuer den CEO

| Nr. | Frage | Empfehlung |
|---|---|---|
| E-U1 | **Entschieden (CEO 2026-12-09): wie empfohlen.** Genauer Name? | Ordner und Repo **`LUNA-OS`** (wie gewuenscht). Containernamen (`luna-os`, `luna-telegram`, `luna-netz`) bleiben. |
| E-U2 | **Entschieden (CEO 2026-12-09): wie empfohlen.** Uebergang? | **Verknuepfung** alter Name -> neuer Ordner (`ki-unternehmen -> LUNA-OS`) fuer zwei Wochen, damit Vergessenes weiterlaeuft; danach entfernen (U5). |
| E-U3 | **Entschieden (CEO 2026-12-09): wie empfohlen.** Reihenfolge? | U1 Repo/GitHub -> U2 Texte und Pfade im Repo -> U3 MACO470 -> U4 NAS -> U5 Aufraeumen. MACO470 und NAS an verschiedenen Tagen. |
| E-U4 | **Entschieden (CEO 2026-12-09): wie empfohlen.** Wann? | Wartungsfenster tagsueber (nicht 02:30-04:00: Nachtlauf 03:00, Backup 03:20), nach einem erfolgreichen Nachtlauf. |

## Etappen

### U1 GitHub-Repo umbenennen (klein, Risiko niedrig)
- **Zurueckgestellt 2026-12-09 (CEO):** „Lass uns da den Namen agent-OS ruhig erstmal lassen.“ (`gh` ist auf dem MACO470 nicht installiert; Umbenennen ginge in den GitHub-Einstellungen.)
- `agent-OS` -> `LUNA-OS` (GitHub-Einstellungen; per `gh repo rename` nur mit ausdruecklicher CEO-Freigabe), danach lokale
  Remote-Adressen anpassen (MACO470, Mac). Alte Adresse leitet weiter.
- Gate: `git fetch`/`git push` von MACO470 und Mac funktionieren.

### U2 Pfade und Namen im Repo (mittel, Risiko niedrig -- nur Text, noch keine Wirkung)
- **Umgesetzt 2026-12-09, angepasst nach Pruefung:** Fast alle Fundstellen sind wirksame Pfade (wuerden vor dem Umzug ins Leere zeigen) oder
  Geschichte (Changelog, alte Roadmaps, Register -- bleibt unveraendert). Deshalb macht U2 die wirksamen Pfade **namensunabhaengig**:
  `deploy/docker-compose.yml` relativ zum Repo (`..`, mit `docker compose config` in einer Wegwerf-Kopie auf der NAS geprueft);
  `sync-to-nas.sh`/`backup-from-nas.sh` fragen die NAS nach dem Ordner (`LUNA-OS` zuerst, nur mit Inhalt, sonst `ki-unternehmen`);
  `sync-to-maco.sh` ebenso auf dem MACO470; `youtube_oauth.py`, `google_oauth_neu.py`, `scripts/ui_pruefung/daten_holen.py` finden
  die NAS-`.env` selbst. Systemdienste (`deploy/*.service`) und Anleitungen in der Doku folgen in U3/U4 (dort wird der Pfad
  tatsaechlich neu); Mac-Dateien (`.claude/launch.json`, `cutter/*.plist`) sind Nicht-Scope. Tests `test_umbenennung.py`
  (3 Gegenproben rot), Backup-Test `cutter/tests/test_nachtlauf_n3.py` weiter gruen. Folge: U3/U4 sind reine Ordner-Umzuege.
- Alle 56 Stellen auf `LUNA-OS` umstellen; Pfade, die auf der NAS/dem MACO470 wirken (`docker-compose.yml`, `deploy/*.service`,
  `sync-to-*.sh`, `backup-from-nas.sh`), bleiben bis U3/U4 ueber die Verknuepfung gueltig; README/AGENTS.md: Name „LUNA-OS“.
- Gate: volle Suite, Doku-Check; noch kein Deploy der geaenderten Dienstdateien.

### U3 MACO470 umziehen (mittel, Risiko mittel -- Dienste kurz aus; sudo = CEO)
1. Timer/Dienste anhalten (`cutter-worker`, `backoffice-worker`, `sprachdienst`, Timer `luna-waechter`/`luna-reel-nacht`/`luna-backup`).
2. `mv /home/luna/ki-unternehmen /home/luna/LUNA-OS`, Verknuepfung `ln -s LUNA-OS ki-unternehmen`.
3. `.venv` neu anlegen und Pakete installieren; Dienstdateien aus `deploy/` nach `/etc/systemd/system/` kopieren, `daemon-reload`.
4. Claude-Gedaechtnis nach `~/.claude/projects/-home-luna-LUNA-OS/` kopieren.
5. Dienste/Timer starten; Waechter-Probe, Backup-Trockenlauf, Cutter-Worker-Status.
- Gate: alle Dienste aktiv, naechster Nachtlauf und Backup erfolgreich. Rueckweg: Verknuepfung entfernen, Ordner zuruecknennen.
- Umsetzung 2026-12-14: Vorpruefung -- 6 Dienstdateien zeigten fest auf den alten Ordner (cutter-worker, backoffice-worker,
  sprachdienst, luna-waechter, luna-reel-nacht, luna-backup); Windows-Aufgaben `LUNA-WSL-Autostart`/`-Keepalive` und die
  Desktop-Starter nicht. Alle 9 Dienst-/Timer-Dateien liegen jetzt in `deploy/` mit `/home/luna/LUNA-OS` (cutter-worker und
  luna-backup neu im Repo). Ein Skript `deploy/u3_maco_umzug.sh` (sudo, CEO) macht Schritte 1-5 in einem Lauf, bricht ab, wenn
  Nachtlauf oder Backup gerade laufen, und hat einen Rueckweg (`--zurueck`). Abweichung: Claude-Gedaechtnis wird nicht kopiert,
  sondern der neue Projektname verweist auf dasselbe Verzeichnis (eine Quelle, kein Auseinanderlaufen); U5 entscheidet spaeter.
  Paketliste der `.venv` wird vorher gesichert (`~/.u3-pakete.txt`) und 1:1 neu installiert. Tests `test_umbenennung.py::TestU3Maco`.

### U4 NAS umziehen (mittel, Risiko mittel -- Container kurz aus; sudo = CEO)
1. `docker compose down` im Ordner `deploy`.
2. `mv /volume1/docker/ki-unternehmen /volume1/docker/LUNA-OS`, Verknuepfung alter Name -> neuer Ordner.
3. `docker compose up -d --force-recreate` (Pfade sind seit U2 relativ, keine Aenderung an der Datei noetig); DSM-Aufgabenplaner-Eintraege auf den neuen Pfad (CEO).
4. `sync-to-nas.sh`/`backup-from-nas.sh` zeigen auf den neuen Pfad (aus U2).
- Gate: LUNA-OS, Telegram-Bot und Netz-Agent laufen, Deploy mit Readback, Backup in der Nacht erfolgreich.
- Umsetzung 2026-12-14: Vorpruefung -- Compose-Datei nur relativ (Test), `.env`-Dateien ohne Ordnerpfad, Projektname bleibt
  `deploy`, Deploy/Backup finden den Ordner seit U2 selbst; einzige feste Stelle: DSM-Aufgabe „LUNA Netz-Sperre wiederholen“
  (`.../ki-unternehmen/deploy/netz_sperre.sh an`), CEO stellt sie um (Verknuepfung haelt sie bis U5 am Laufen). Skript
  `deploy/u4_nas_umzug.sh` (sudo, CEO): bricht 03-06 Uhr und bei vorhandenem Ziel ab, `compose down`, umbenennen +
  Verknuepfung, `compose up -d --force-recreate`, Netz-Sperre setzen, Status der 4 Container + HTTP-Probe; Rueckweg `--zurueck`.
  CEO entschied, U4 noch vor dem U3-Gate auszufuehren (Fehlersuche bei einem Backup-Ausfall in der Nacht dann weniger eindeutig).
  Tests `test_umbenennung.py::TestU4Nas`.
- Ergebnis 2026-12-14 11:04: Ordner `/volume1/docker/LUNA-OS`, Verknuepfung `ki-unternehmen -> LUNA-OS`; 4 Container
  laufen, LUNA-OS 401 (intern + extern), OFC-Portal 200 (intern + extern), Netz-Sperre gesetzt, Bot pollt (1 min),
  0 unzugestellt, Stories 0,5 h alt; Code-md5 = main; Deploy-Probelauf findet `LUNA-OS` selbst.

### U5 Aufraeumen (klein)
- Nach zwei Wochen ohne Befund: Verknuepfungen entfernen, altes Claude-Gedaechtnis-Verzeichnis archivieren.

## Scope / Nicht-Scope

- Scope: Repo-Name, Ordnernamen auf MACO470 und NAS, Pfade in Repo, Diensten und Aufgaben.
- Nicht-Scope: Containernamen, Domains (`os.hanserautisch.synology.me`), App-Namen in LUNA-OS, Mac-Ordner (Entwicklung,
  optional spaeter), Inhalte der `.env` (bleiben unveraendert, nur der Ordner zieht mit).

## Risiko und Umkehrbarkeit

Jeder Schritt ist umkehrbar (Ordner zuruecknennen, alte Dienstdateien aus Git). Die Verknuepfung haelt Vergessenes am Laufen.
Dienst-Neustarts und sudo-Befehle fuehrt der CEO aus (keine Dienste ohne ihn neu starten).

## Gate je Etappe

Tests und Doku-Check gruen; nach U3/U4 Pruefung aller Dienste und eine erfolgreiche Nacht (Nachtlauf, Backup) vor der
naechsten Etappe.

## Dokumentationspflicht

`projekt_changelog.md`, `docs/entscheidungs-register.md`, `docs/bekannte-fehler.md` (falls etwas klemmt), AGENTS.md
(Dateiuebersicht/Name), Memory-Hinweise (Pfade).

## Definition of Done

Repo und Ordner heissen `LUNA-OS`, alle Dienste laufen ueber den neuen Pfad, keine Verknuepfung mehr noetig, CEO-Abnahme.
