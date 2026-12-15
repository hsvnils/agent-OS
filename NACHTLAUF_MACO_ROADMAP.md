# Roadmap: Nachtlauf-Reel auf den MACO470, NAS als Ersatz

- Status: in Umsetzung
- Stand: 2026-12-08
- Arbeitsbranch: `ai/plan-nachtlauf-maco` (Plan); Umsetzung je Etappe auf eigenem Branch `ai/nachtlauf-n<n>`
- Basiscommit: `44408e9`
- Naechster Schritt: N1-N3 deployt 2026-12-07 13:19 (NAS-Code geprueft, LUNA-OS antwortet, Worker neu, DSM 04:30 mit
  `--nur-falls-fehlt`, MACO-Timer aktiv). N4 Tag 1 (08.12.) bestanden; Wochenauswertung To-do `A-2bfde83c` (15.12.).
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur
  aktuellen Arbeit. Sie aktiviert keine Umsetzung automatisch.

## Ziel (CEO, 2026-12-07)

„Ich dachte immer, der MACO würde nachts schneiden? Denn der läuft ja 24/7“ -> „Go für den Plan zum Umzug“.
Das naechtliche Reel soll auf dem schnellen MACO470 entstehen. Die NAS springt nur ein, wenn bis zu einer Frist kein
Reel vom MACO470 da ist (Camp, Ausfall).

## Analyse (read-only, 2026-12-07)

Nachweise:
- **Heute schneidet die NAS:** DSM-Aufgabe „Reel taeglich“ 03:00 (`/usr/syno/etc/synoschedule.d/root/6.task`):
  `docker exec … luna-os python -u -m cutter.reel_daily --source /reelsrc --outbox /app/reel_work/outbox
  --state /app/reel_work/state --einreichen --schnell-index`. Dazu „Reel Scan“ 01:00 (`cutter.clip_brain`).
- **Bewusste Entscheidung E1** (`docs/maco470-roadmap.md`, August 2026): Nachtlauf bleibt auf der NAS, weil der MACO470
  ins Camp faehrt, die NAS die Clips lokal liest und der Index bei den LUNA-OS-Daten liegt.
- **NAS:** 4 GB RAM, ~1,6 GB frei, 1,1 GB ausgelagert, Ryzen R1600 (2 Kerne) -- `free -m`, `/proc/cpuinfo` 2026-12-07.
  Laufzeit des Nachtlaufs 14-39 Minuten (Zeitstempel in `used.jsonl`); Ueberblenden scheiterte in 5 von 8 Naechten
  (BF-92, inzwischen behoben).
- **MACO470:** 12 Kerne, 32 GB (14 GB fuer Linux), dieselben 9 Testsegmente in 11 s statt Minuten; liest das Clip-Archiv
  ueber SMB (`/mnt/nas-clips`, nur lesen); der Cutter-Worker reicht schon Themen-Reels per LUNA-OS-Bruecke ein und meldet per
  Telegram; ffmpeg 6.1.1 mit `libvpx-vp9` (noetig fuer den Folge-Hinweis mit Alpha).
- **Getrennte Zustaende:** NAS `reel_work/state/` (Index 190 Clips, `used.jsonl` 61 Laeufe, `clip_texte.jsonl` 80),
  MACO470 eigener `REEL_STATE` (`used.jsonl` nur 4 Laeufe). Die **10-Tage-Sperre** liest nur die eigene `used.jsonl` --
  wuerden beide Geraete schneiden, kennte keins die Clips des anderen. Pfade unterscheiden sich (`/reelsrc/…` gegen
  den SMB-Pfad auf dem MACO470).
- **Bremse** (`/api/reel/bremse`, ab 10 wartenden Reels kein neuer Schnitt) und Einreichen laufen ueber LUNA-OS und sind
  geraeteunabhaengig.

## Scope

Gemeinsame Sperr-Historie ueber LUNA-OS, Zeitplan fuer den Nachtlauf auf dem MACO470, Ersatzlauf auf der NAS nur bei
fehlendem Reel, Beobachtung und Revision von E1.

## Nicht-Scope (nur mit eigener CEO-Freigabe)

- „Reel Scan“ 01:00 (clip_brain) bleibt auf der NAS.
- Aenderungen an `.env`, Telegram-Bot, Zugriffsrechten (SMB bleibt nur lesen).
- Neustart-Verhalten des MACO470 (unbeaufsichtigter Neustart bleibt offen, siehe `docs/maco470-roadmap.md`) -- der
  Ersatzlauf der NAS deckt einen Ausfall ab.
- DSM-Aufgaben und systemd-Zeitplaene aendert der CEO selbst (Anleitung kommt mit der Etappe).

## Etappen

### Etappe N1: Gemeinsame Sperr-Historie ueber LUNA-OS

- **Ziel:** Jedes eingereichte Reel nimmt seine Rohvideos mit (Pfad **relativ zum Quellordner**, z. B.
  `HSV vs BMG - 06.11.2026/IMG_4256 Lina.mov`, dazu Groesse/Dauer fuer Kopien). `reel_select` liest die Sperre aus
  LUNA-OS (`/api/reel`, Clips der letzten 10 Tage) **und** aus der eigenen `used.jsonl`; faellt LUNA-OS aus, gilt die
  eigene Datei. Einmalige Uebernahme der bisherigen NAS-Historie (61 Laeufe) in die relative Form.
- **Gate:** Tests: Clip vom NAS-Lauf ist auf dem MACO470 gesperrt und umgekehrt (verschiedene Wurzelpfade); LUNA-OS
  nicht erreichbar -> eigene Datei; Gegenproben rot. Trockenlauf mit echten Daten: gleiche Sperrliste auf beiden Wegen.
- **Aufwand/Risiko:** mittel / niedrig.
- **Stand 2026-12-07 (CEO-Go N1+N2):** `reel_select.relativ`/`fremde_sperre`, `ohne_gesperrte(inhalte_fremd=...)`;
  `reel_daily.lauf(sperre_zentral=True)` liest die Reel-Liste von LUNA-OS (`LunaBridge.reel_liste`, Ausfall -> eigene
  Datei); Nachtlauf und Themen-Reels melden ihre Clips beim Einreichen (`clips`: relativer Pfad, Groesse, Dauer).
  NAS-Historie uebernommen: 61 Laeufe in `REEL_STATE/used.jsonl` des MACO470 (Sicherung `used.jsonl.vor-n1`), Pfade
  umgerechnet; alle Clips der letzten 10 Tage auf dem MACO470 gefunden (238 aeltere ab Juli nicht, ausserhalb der Frist);
  Sperrliste fuer 08.12. = 79 wie auf der NAS.

### Etappe N2: Nachtlauf auf dem MACO470

- **Ziel:** Zeitplan auf dem MACO470 (systemd-Timer `luna-reel-nacht.timer`, 03:00) startet denselben
  `cutter.reel_daily --einreichen` mit MACO-Pfaden, mit Index inkl. Ton-/Szenenanalyse (dort schnell genug). Dauer und
  Ergebnis werden protokolliert; der Cutter-Worker laeuft daneben weiter.
- **Vorab:** Probelauf ohne Einreichen (Reel landet nur lokal), Laufzeit messen, Kontaktbogen und Ereignistabelle pruefen.
- **CEO-Schritt:** Timer installieren (`sudo`, Anleitung als kopierbare Befehle).
- **Gate:** Probelauf ok; erster echter Nachtlauf: Reel in LUNA-OS und Telegram (Video + Kontaktbogen), Ueberblendungen da.
- **Aufwand/Risiko:** mittel / mittel (neuer Zeitplan).
- **Stand 2026-12-07 (CEO-Go N2):** `deploy/luna-reel-nacht.service` + `.timer` (03:00, User `luna`, Pfade aus `.env`);
  `reel_daily --probe` (schneidet, reicht nicht ein, sperrt nichts); Sperrdatei `lauf.lock` je Zustand (Nachtlauf und
  Themen-Reel nie zugleich); `_pfad` liest `.env` als Rueckfall. **CEO-Vorgabe:** jedes Reel auf der NAS sichern (inkl.
  Datum) -> LUNA-OS legt jedes eingereichte Reel in `reel_work/outbox/<Datum>/` ab (`reel.mp4`, `metadata.json`,
  `kontaktbogen.jpg`; gleiches Video nicht doppelt, zweites Reel am Tag `<Datum>_<id>/`).
- **Probelauf MACO470 (2026-12-07):** erster Lauf 17:24 min (Index einmalig ueber SMB mit Ton-/Szenenanalyse + 20
  Clip-Beschreibungen), Folge-Lauf 1:53 min; 10 Clips, 44,9 s, `spielwechsel` mit 5 Ueberblendungen, Tabelle 1298 = 1298
  Bilder, Kontaktbogen ok, 0 gesperrte Clips, Spitze 1,6 GB.
- **Tests:** `cutter/tests/test_nachtlauf.py` (11), 10 Gegenproben rot (1 erst nach Nachschaerfen); Archiv vergleicht
  Inhalt statt nur Groesse (vom Test gefunden).

### Etappe N3: NAS als Ersatz

- **Ziel:** Neuer Schalter `--nur-falls-fehlt`: der NAS-Lauf fragt LUNA-OS, ob fuer heute schon ein Reel eingereicht
  oder eine gebremste Nacht gemeldet ist, und schneidet nur sonst. DSM-Aufgabe von 03:00 auf 04:30 mit Schalter.
- **CEO-Schritt:** DSM-Aufgabe „Reel taeglich“ anpassen (Uhrzeit + Schalter, Anleitung kommt mit).
- **Gate:** Tests (Reel da -> NAS uebersprungen; kein Reel -> NAS schneidet; LUNA-OS nicht erreichbar -> NAS schneidet);
  Probe: MACO-Timer einen Tag aus -> NAS liefert.
- **Aufwand/Risiko:** klein / niedrig.
- **Stand 2026-12-07 (CEO-Go N3, „Backup ja“):** Nachtlauf-Reels tragen `art: "nacht"` (Themen-Reels nicht), LUNA-OS
  speichert die Kennung; `reel_daily --nur-falls-fehlt` beendet sich ohne Schnitt, wenn fuer heute ein Nachtlauf-Reel bei
  LUNA-OS liegt (LUNA-OS weg -> schneiden). Backup: `deploy/backup-from-nas.sh` spiegelt `reel_work/outbox/` nach
  `~/LUNA-Backups/reel_archiv/` (nur neue/geaenderte Dateien). Tests `cutter/tests/test_nachtlauf_n3.py` (7, davon ein
  echter Lauf des Backup-Skripts gegen eine nachgebaute NAS), 6 Gegenproben rot.

### Etappe N4: Beobachtung und Abschluss

- **Ziel:** Eine Woche Laufzeiten, Ueberblendungen, Ersatzfaelle, Sperr-Treffer beobachten; danach E1 im
  Entscheidungs-Register als revidiert eintragen und `docs/maco470-roadmap.md` anpassen.
- **Gate:** 7 Naechte mit Reel (vom MACO470 oder Ersatz), keine Clip-Wiederholung innerhalb von 10 Tagen.
- **Tag 1 (08.12.): bestanden.** Nachtlauf 08.12. geprueft (read-only, 2026-12-08): MACO470-Timer 03:00:13, Ende 03:02:23 (2 min 10 s), Exit 0; Reel `575fe3c67448` (art nacht, 10 Clips aus 6 Spielen, Kontaktbogen) in LUNA-OS, Telegram und Kontaktbogen zugestellt (`telegram`/`telegram_bogen` ok 03:02:58); NAS-Ersatz 04:30 hat nicht geschnitten (kein zweites Reel, kein Eintrag in der NAS-Sperrliste); Archiv NAS `reel_work/outbox/2026-12-08/` md5-gleich mit dem MACO-Original; Backup 03:20 hat es nach `~/LUNA-Backups/reel_archiv/2026-12-08/` gespiegelt (erster Spiegel-Lauf: 163 Dateien, 99 Tage). Sperre: keiner der 10 Clips in den 79 Clips der Reels 29.11.-07.12. (MACO- und NAS-Liste, Pfad und Dateigroesse); Gegenprobe: dieselbe Pruefung findet die heutigen Clips. Ueberblendungen 5 (`schnitt_weg=spielwechsel`). Tag 2-7 siehe naechster Punkt.
- **Woche 08.-14.12. (geprueft 2026-12-15, nur gelesen): Gate bestanden, Abschluss wartet auf den CEO.** Jede Nacht ein Reel vom MACO470 (eingereicht je 03:02, kein NAS-Ersatz noetig), auch am 15.12.; kein Clip doppelt seit dem 08.12., kein Clip frueher als 10 Tage nach seiner letzten Nutzung (5 Faelle mit genau 10 Tagen = erlaubt); Backup-Spiegel 11.-15.12. md5-gleich mit dem Original. Laufzeit 15.12.: 2 min 6 s; Laufzeiten 09.-14.12. nicht mehr belegbar (Journal reicht nur bis 14.12. 22:50), Ueberblendungen nur fuer den 08.12. ausgewertet. Nebenbefund 15.12.: Reel ueber 50 MiB nicht per Telegram zugestellt (BF-133).

## Reihenfolge

N1 -> N2 -> N3 -> N4. N1 zuerst, damit beim Wechsel keine Sperre verloren geht.

## Verifikation (vorab festgelegt)

- N1: `cutter/tests` gruen inkl. neuer Tests; `/api/reel` liefert je Reel `clips` relativ; Sperrliste MACO = NAS.
- N2: `journalctl -u luna-reel-nacht` zeigt Lauf und Dauer; LUNA-OS-Reel-Log `einreichen` + `telegram` + `telegram_bogen`.
- N3: DSM-Lauf protokolliert „uebersprungen: Reel vom MACO470 vorhanden“ bzw. schneidet bei fehlendem Reel.

## Dokumentationspflichten

`projekt_changelog.md`, Etappen-Status hier, `ROADMAP.md` (Verzeichnis), `docs/entscheidungs-register.md` (E1 revidiert),
`docs/maco470-roadmap.md`, `docs/datenfluesse.md` (Clips im Einreichen, neuer Zeitplan), `docs/bekannte-fehler.md`.

## Definition of Done

Der Nachtlauf laeuft auf dem MACO470, die NAS springt nur bei fehlendem Reel ein, die Sperre gilt geraeteuebergreifend,
eine Woche ohne Ausfall beobachtet, der CEO nimmt ab, Claude Code traegt „abgeschlossen“ ein.

## Kosten

Keine (vorhandene Geraete, keine neuen Dienste).
