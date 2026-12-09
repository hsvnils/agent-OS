# Roadmap: Betrieb und Qualitaet (aus der Antrags-Durchsicht 2026-09-29)

- Status: abgeschlossen
- Stand: 2026-11-15
- Arbeitsbranch: `ai/antraege-aufraeumen`
- Basiscommit: `79d6fbc`
- Naechster Schritt: keiner -- abgeschlossen 2026-11-15 (CEO-Sammelabnahme nach Pruefung mit Belegen: Wochenlauf an 5 Montagen mit hoechstens einem Antrag, keine Wiederholung abgelehnter Themen).
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur
  aktuellen Arbeit. Sie aktiviert keine Umsetzung automatisch.

## Anlass (CEO, 2026-09-29)

Der CEO hat die offenen Freigaben mit Claude Code durchgesehen („bewerte einmal alles ... was davon wir in Roadmaps
umwandeln ... und was wir mittlerweile nicht mehr brauchen“). Befund (Antrags-Store der NAS, 143 Ereignisse):

- **97 offene Antraege**, alle Kategorie „Innovation/Beschaffung (Kosten pruefen)“, alle aus den automatischen
  Ideen-Laeufen (Unternehmensberater 27, dazu 13 Fachbereiche reihum), Juni bis September.
- Einteilung (CEO-bestaetigt „Passt, lass uns starten“): **8** Fehler-Antraege (Modell-/Backend-Fehler, BF-30),
  **41** schon umgesetzt, **39** nicht (mehr) noetig, **9** in Roadmaps ueberfuehrt (diese Datei, Etappen 1–4, und
  `KUNDEN_FINANZEN_ROADMAP.md` Etappen 3c und 17).
- **Ursache der Flut:** `orchestrator/core/innovation.py` (`InnovationPipeline.run`) reicht jede Idee als Antrag ein,
  ohne mit bestehenden oder abgelehnten Antraegen abzugleichen; der Selbst-Entwicklungs-Lauf
  (`channels/telegram/bot.py`, `_start_selfdev_loop`) ruft sie **taeglich** um 04:00 fuer einen Bereich auf. Deshalb
  kehren dieselben Themen wieder (Infrastruktur-Monitoring 3x, Technik-Inventar 4x, Richtwert je 1.000 Follower 4x,
  Research-Agent 3x, Wissens-Erfassung 5x, Nutzer-Feedback-Kanal 3x).

## Register und bekannte Fehler (B3)

- Register: „Innovation ohne echte Idee: kein Antrag mehr“ (2026-09-27), „Nacht-Jobs ueber das Backoffice: Self-Dev
  04:00“ (2026-09-27), „Gemini 3.5 Flash Free-Tier ... Datenschutz-Haken: Free-Tier nutzt Inhalte“ (2026-07-06).
- Bekannte Fehler: BF-30 (Fehlertext als Antrag, behoben); Lehre „Erzeugt ist nicht angekommen“ (Telegram-Zustellung
  5 Wochen tot, `docs/bekannte-fehler.md`).

## Scope / Nicht-Scope

- Scope: Ideen-Pipeline und Selbst-Entwicklungs-Takt, Doku-Check, Betriebs-Monitoring, Datenschutz-Pruefung (Entwurf).
- Nicht-Scope (Schutzbereiche, `governance/roadmap-workflow.md` B4): `.env`/Secrets, Telegram-Bot starten, Live-Daten
  aendern (ausser dem vom CEO beauftragten Schliessen der 97 Antraege), Container/Zeitplaene ohne Go, Charten,
  CEO-Tor-Kategorien (Rechtliches bleibt Entwurf).

### Etappe 1: Ideen-Laeufe entruempeln (Dubletten-Filter + ruhigerer Takt)

- Status: umgesetzt (CEO-Go 2026-09-29 „Go fuer Etappe 1“), Deploy + Verifikation offen
- Ergebnis: `core/innovation.py` `finde_dublette` (Kernwoerter ohne Fuellwoerter, Wortstaemme, Wortanfang ab 6 Zeichen;
  Dublette = mind. 2 gemeinsame Kernwoerter, >= 60 % des kuerzeren und >= 30 % des laengeren Titels; Fehler-Antraege
  zaehlen nicht), Pruefung direkt nach der Idee -> bei Dublette kein Antrag, keine CTO/CFO-Bewertung, keine
  Freigabe-Meldung, Hinweis „Thema schon beantragt (A-..., Status)“ in Tool-Antworten und Bot-Log;
  `self_development.selfdev_wochentag` + Bot: Lauf nur am Wochentag `SELF_DEV_WOCHENTAG` (Standard Montag) 04:00,
  intern/extern im Wochenwechsel. Tests `test_ideen_dubletten.py` (7 Faelle, 12 echte Titelpaare) + 5 Gegenproben;
  Suite gruen. Probelauf ueber den echten Verlauf (103 Antraege): 14 waeren als Wiederholung zurueckgehalten worden.
- Live-Test 2026-09-29 (manuell ueber den Chat, Bereich cto): neuer Antrag „RAG-Faehigkeiten“ korrekt als neu gewertet
  (40 % zum naechsten abgelehnten Titel); Grenze: gleiche Woerter statt verwandter Themen -- ausreichend, weil die
  Absage das Thema danach sperrt. Antrag vom CEO abgelehnt.
- Ziel / Scope: Vor dem Einreichen prueft `InnovationPipeline.run` den Titel gegen **alle** bisherigen Antraege
  (auch abgelehnte/geloeschte/erledigte) mit einem regelbasierten Wortvergleich (Fuellwoerter wie „Einfuehrung/
  Etablierung/zentral“ raus, Wortstaemme, gleiche Wortanfaenge ab 6 Zeichen). Treffer -> **kein Antrag**, Ergebnis nennt
  „Dublette zu A-...“, keine Freigabe-Meldung. Selbst-Entwicklung laeuft **einmal pro Woche** (Montag 04:00, per
  `.env` `SELF_DEV_WOCHENTAG` aenderbar) statt taeglich. Nicht-Scope: LLM-Vergleich (kostet), Charten.
- Kalibrierung (2026-09-29, 97 echte Titel): trifft die Wiederholungen (z. B. drei Titel zum Infrastruktur-Monitoring,
  Technik-Inventar, Richtwert, Research-Agent, Secrets-Register); Fehlgriff „Investment: Research statt Ausfuehrung“ ~
  „Research-Agent“ wird durch eine zweite Schwelle (Anteil am laengeren Titel) ausgeschlossen.
- Gate: Test mit den echten Titelpaaren (Treffer und Nicht-Treffer) + Gegenprobe; ein abgelehnter Antrag verhindert
  seine Wiederholung; Takt-Test (Montag ja, Dienstag nein); Suite gruen.
- Verifikation: `.venv/bin/python -m pytest -q orchestrator` -> gruen; nach Deploy: in der Woche nach dem Montagslauf
  hoechstens 1 neuer Antrag, kein Titel wiederholt ein abgelehntes Thema.
- Dry-Run: Vergleich laeuft vorher gegen eine Kopie des Antrags-Stores (Scratchpad), nichts wird eingereicht.
- Risiko / Rueckweg: echte neue Idee faelschlich als Dublette -> Ergebnis nennt den Treffer (CEO kann on-demand
  nachfragen); Rueckweg: Filter per Schalter aus bzw. Git-Revert.
- Abhaengig von / Aufwand: Schliessen der 97 Antraege (damit die Absagen als Vergleich dienen); klein (1 Sitzung).

### Etappe 2: Changelog-Disziplin automatisch pruefen

- Status: umgesetzt (CEO-Go 2026-09-29 „Go fuer Etappe 2“) -- wirkt sofort im Doku-Check (laeuft mit der Testsuite), kein
  Deploy noetig. Ergebnis: `scripts/doku_check.py` `pruefe_changelog`: Kopf `## [JJJJ-MM-TT HH:MM] — Akteur`, gueltiges
  Datum, Was/Warum/Betroffen mit Inhalt in derselben Zeile, keine Zeit mehr als 10 min in der Zukunft (BF-09), neueste
  zuerst ab `CHANGELOG_REIHENFOLGE_AB = 2026-09-29` (die 5 aelteren Abweichungen bis 2026-09-28 bleiben, keine
  Historien-Aenderung). Ist-Stand: 472 Eintraege, alle im Format. Test `test_doku_check.test_1b` + 5 Gegenproben (eine
  fand einen echten Fehler: leeres Feld galt als gefuellt, weil das Muster ueber den Zeilenumbruch sprang -> behoben).
  Pre-Commit-Hinweis bewusst weggelassen (Doku-Check laeuft ohnehin mit jeder Testsuite).
- Herkunft: aus Antraegen „Automatisiertes Changelog-Validierungssystem“ / „Automatisierte Ueberpruefung der
  Changelog-Disziplin“, CAO)
- Ziel / Scope: `scripts/doku_check.py` prueft zusaetzlich, dass der neueste Changelog-Eintrag das Pflichtformat hat
  (Kopf `## [JJJJ-MM-TT HH:MM] — Akteur`, Was/Warum/Betroffen) und dass Eintraege nicht in der Zukunft liegen (BF-09:
  geschaetzte Uhrzeiten); optional: Commit ohne Aenderung an `projekt_changelog.md` im Pre-Commit-Hinweis. 0 EUR.
- Gate: Test mit gueltigem, fehlerhaftem und zukuenftigem Eintrag + Gegenprobe; Doku-Check auf dem echten Repo gruen.
- Risiko / Rueckweg: Fehlalarm -> Regel lockern; Rueckweg Git-Revert. Aufwand: klein.

### Etappe 3: Betriebs-Monitoring Ende-zu-Ende

- Nachtrag 2026-12-09 (CEO-Auftrag nach BF-127): Waechter prueft zusaetzlich das Clip-Laufwerk `/mnt/nas-clips` (eingehaengt laut `/proc/mounts`, `ls` antwortet in 15 s, eigener Prozess, haengender Zugriff wird abgebrochen); Meldung nach zwei Laeufen wie bei den anderen Befunden. Tests `test_betriebswaechter.py::TestLaufwerk`.

- Status: deployt + verifiziert technisch (2026-09-29 16:06): NAS main ed9235b + Neustart, Timer auf dem MACO470 aktiv
  (`systemctl enable --now luna-waechter.timer`); simulierter Ausfall (Herzschlag 1 h zurueck) -> 2. Lauf 1 Meldung,
  nach Ruecksetzen 1 Entwarnung, Zustand leer, kein Versandfehler. Offen: CEO bestaetigt, dass beide Telegram-Meldungen ankamen.
- Ergebnis: `core/betriebswaechter.py` (Herzschlag, Status, Befunde, Melde-Logik: Alarm erst nach 2 Laeufen, Erinnerung je
  24 h, Entwarnung), Bot schreibt den Herzschlag im 15-Minuten-Abruf, `GET /api/betrieb/status` in LUNA-OS,
  `deploy/luna_waechter.py` (mit `--probe`) + `deploy/luna-waechter.service`/`.timer` (alle 15 min, Meldung direkt per
  Telegram vom MACO470). Schwellen: Bot > 45 min stumm, Meldung > 30 min unzugestellt, Backup > 26 h oder fehlgeschlagen.
  Tests `test_betriebswaechter.py` (6) + 5 Gegenproben; Probelauf gegen das echte System (vor Deploy): Backup erkannt
  (ok, 12,6 h), NAS-Schnittstelle noch nicht vorhanden -> erwartet. Kosten 0 EUR.
- Verifikation nach Deploy: `.venv/bin/python deploy/luna_waechter.py --probe` -> `Befunde: keine`; Timer aktiv
  (`systemctl list-timers luna-waechter.timer`); Test-Ausfall: Herzschlag-Datei auf der NAS 1 h zurueckdatieren ->
  nach zwei Laeufen genau eine Telegram-Meldung, danach „wieder in Ordnung“.
- Herkunft: (aus drei Antraegen „zentrales Infrastruktur-Monitoring (+ Alerting)“, CTO)
- Bestand: Betriebswacht (Cutter-Queue, Worker-Herzschlag, Reel-Nacht), Selbstwartung/Systemcheck, Sicherheits-Audit.
- Luecke: Niemand prueft von aussen, ob die NAS-Container leben, ob Telegram-Nachrichten **ankommen** und ob das
  naechtliche Backup auf dem MACO470 gelaufen ist.
- Ziel / Scope (Vorschlag, Details bei Go): leichter Waechter auf dem MACO470 (systemd-Timer, kein LLM) prueft
  LUNA-OS-Erreichbarkeit, Alter des letzten Bot-Herzschlags/Watch-Logs, Ergebnis des Backups; bei Ausfall eine
  Meldung ueber einen zweiten Weg (z. B. Mail aus LUNAs Postfach oder Telegram direkt vom MACO470). Nicht-Scope: neue
  kostenpflichtige Monitoring-Dienste.
- Gate: gezielt simulierter Ausfall (Herzschlag alt) loest genau eine Meldung aus; Normalbetrieb bleibt still.
- Risiko / Rueckweg: Meldungsflut -> Dedup wie Betriebswacht; Timer abschaltbar. Aufwand: mittel. Neuer Dienst/Timer =
  Schutzbereich -> eigenes Go.

### Etappe 4: Datenschutz-Check der KI-Nutzung (Entwurf)

- Status: umgesetzt (CEO-Go 2026-09-29 „weiter mit Etappe 4“) -- Entwurf `docs/datenschutz-ki-nutzung.md` liegt dem CEO vor;
  Befund: Belege/Buchhaltung lokal, Chat/DM-Analyse/Gegenlesen/Bildschirm ueber Gemini; Gemini-Gratis im EWR ohne
  Training (Bedingungen 28.04.2026, Register korrigiert); AI Act Art. 50 ab 02.08.2026 fuer heutiges LUNA kaum relevant.
  CEO-Entscheidung 2026-09-29: 5.1 so lassen (Gemini-Gratis, Restrisiko Vertrag akzeptiert), 5.2 entfaellt (LUNA ist
  internes Werkzeug, Website-Datenschutz wird woanders gepflegt), 5.3 keine Maskierung. -> Etappe 4 abgeschlossen.
- Herkunft: (aus Antraegen „Leitfaden LLM-Datenschutz“ (CLO) und „Expertise EU AI Act“ (CLO))
- Ziel / Scope: read-only Bestandsaufnahme, welche Daten an welches Modell gehen (Chat ueber Gemini-Gratis, das
  Eingaben nutzen darf; Backoffice lokal; Beleg-/Kundendaten), plus kurze Einordnung der fuer einen Creator relevanten
  Pflichten (DSGVO, EU AI Act Transparenz). Ergebnis: Entwurf mit Empfehlungen (z. B. Kunden-/Rechnungsdaten nur lokal).
- Gate: Liste aller Datenfluesse zu Modellen mit Beleg aus `docs/datenfluesse.md` und Code; CEO entscheidet.
- Risiko: Rechtsfragen -> nur Entwurf (CEO-Tor Recht). Aufwand: klein.

## Reihenfolge

1 -> 2 -> 3; 4 unabhaengig. Content-Feedback-Loop und CRM-Lead -> Angebot stehen in `KUNDEN_FINANZEN_ROADMAP.md`.

## Kosten

0 EUR (Eigenbau, vorhandene Geraete). Etappe 3 ggf. Telegram/Mail ueber vorhandene Zugaenge.

## Dokumentationspflichten

Changelog, Etappen-Status hier, `ROADMAP.md`, `docs/entscheidungs-register.md`, `docs/bekannte-fehler.md`,
`docs/datenfluesse.md` (Etappe 3: neue Verbindung MACO470 -> NAS/Telegram).

## Definition of Done

Keine wiederkehrenden Dubletten mehr in den Freigaben, Changelog-Format automatisch geprueft, ein stiller Ausfall von
NAS/Bot/Backup wird gemeldet, Datenschutz-Entwurf liegt dem CEO vor. Status „abgeschlossen“ setzt der CEO.
