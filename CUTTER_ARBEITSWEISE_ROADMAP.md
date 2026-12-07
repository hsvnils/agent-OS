# Roadmap: Werbevideo-Arbeitsweise im Cutter (Ereignistabelle, Kontaktbogen, Ton auf Bildereignisse)

- Status: geplant
- Stand: 2026-12-07
- Arbeitsbranch: `ai/plan-cutter-arbeitsweise` (Plan); Umsetzung je Etappe auf eigenem Branch `ai/cutter-w<n>`
- Basiscommit: `a754b19`
- Naechster Schritt: CEO prueft den Plan und gibt je Etappe ein Go (Vorschlag: W1 und W2 zuerst).
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur
  aktuellen Arbeit. Sie aktiviert keine Umsetzung automatisch.

## Ziel (CEO, 2026-12-07)

„Go für den Plan zur Werbevideo-Arbeitsweise im Cutter.“ Grundlage ist die vom CEO abgelegte PDF
`strategie/spaeter-pruefen/WhatsApp_Werbevideo_Prompt.pdf` (Spec-Werbespot, Bewertung im Entscheidungs-Register
2026-12-07). Uebernommen wird die **Arbeitsweise**, nicht das Werkzeug: feste Zeitpunkte fuer jedes Ereignis, erst
Standbilder freigeben, dann rendern, Ton genau auf Bildereignisse, Qualitaetskontrolle an jedem Schnitt.

## Analyse (read-only, 2026-12-07)

Was die PDF empfiehlt und was der Cutter heute schon hat (Nachweise):

| Idee aus der PDF | Stand im Cutter | Luecke |
|---|---|---|
| Ablauf in Phasen mit Freigabe (Brief, Look-Test, Rohschnitt, Ton, Formate, Abnahme) | Nachtlauf: nur Endabnahme; Ordner-Jobs ebenso | kein Phasenablauf fuer groessere Videos (z. B. Kooperations-/Sponsorvideos) |
| Ereignistabelle: jedes Ereignis auf einem festen Bild, „Timing fest, Bild austauschbar“ | `cutter/schnittplan.py` plant je Clip Bewegung/Effekt/Uebergang mit `FPS = 30` (Zeile 23), steht im Bericht | keine durchgehende Tabelle aller Ereignisse (Schnitt, Bewegung, Einblendung, Ton) mit Bildnummer; Clip tauschen = alles neu |
| Standbilder vor dem vollen Render freigeben | nicht vorhanden (`grep -i "kontaktbogen\|vorschau" cutter/*.py` ohne Treffer) | Vorschau fehlt; CEO sieht erst das fertige Video |
| QA: Bildstreifen an jedem Schnitt | `cutter/qualitaet.py` (C1) misst Masse, Ton, Schwarzbild, Standbild | kein Bild-Beleg je Schnitt |
| Ton-Ereignisse genau auf Bildereignisse, Sprache mind. 15 dB ueber Musik | C4: Lautheit je Clip, Ducking-Baustein; keine Toneffekte (`grep -i "sfx\|whoosh" cutter/*.py` ohne Treffer) | keine Effekte auf Uebergaenge/Impact; Abstand Sprache/Hintergrund nicht gemessen |
| 9:16 neu kadrieren statt beschneiden | C3a Zuschnitt aufs Motiv (`cutter/motiv.py`) | erledigt |
| Klarer Grade, kein starker Bloom/Grain („wirkt wie KI“) | fester Grade (C2) | nur als Regel festhalten |

Umfang: `cutter/` 4228 Zeilen Python, eigene Tests unter `cutter/tests/`. Betroffen waeren `schnittplan.py`,
`pipeline.py`, `qualitaet.py`, `reel_daily.py` und der Freigabe-Weg (Telegram/LUNA-OS).

## Scope

Ereignistabelle im Schnittplan, Clip-Tausch bei festem Timing, Kontaktbogen (Standbilder) als Vorschau und Beleg,
selbst erzeugte Toneffekte auf Bildereignisse, Messung Sprache gegen Hintergrund, Phasenablauf als Skill-Wissen.

## Nicht-Scope (nur mit eigener CEO-Freigabe)

- Higgsfield oder andere KI-Videodienste (kostenpflichtig, Werbelink; keine KI-Videos noetig).
- Blender/3D-Rendering (MACO470 ohne starke Grafikkarte), fremdes Marken-Material (Apple, WhatsApp: nur nicht-kommerziell).
- Sprecherstimme per ElevenLabs fuer Videos (kostet je Zeichen = CEO-Tor), Musikauswahl (bleibt beim CEO), Untertitel (bleiben aus).
- Automatisches Posten (CEO-Tor Oeffentlichkeit).
- Schutzbereiche nach `governance/roadmap-workflow.md` B4: `.env`, Telegram-Bot, Live-Daten, NAS-Clip-Archiv, Zeitplaene,
  `cutter-worker` nur per Deploy wie bisher.

## Etappen

Alles, was Bild oder Ton des Nachtlaufs aendert, haengt an einem Schalter (Standard aus) bis zur CEO-Abnahme.
Rueckweg jeweils: Schalter aus.

### Etappe W1: Produktionsablauf als Skill-Wissen (nur Doku)

- **Ziel:** Ablauf fuer groessere Videos (Sponsor-/Kooperationsvideo, Saison-Trailer) in Phasen mit Freigabe: Brief als
  Ereignistabelle -> Look-Test (4 Standbilder) -> Rohschnitt -> Ton -> Formate -> Endabnahme. Dazu die Regeln aus der PDF
  in eigenen Worten (Timing fest, Bild austauschbar; ein Gegenstand/Motiv durch das ganze Video; klarer Grade).
- **Ort:** neuer Abschnitt in `skills/cco/reel-dramaturgie/SKILL.md` (bestehender Skill, keine Dublette).
- **Gate:** Doku-Check gruen; CEO liest den Abschnitt.
- **Aufwand/Risiko:** klein / keins.

### Etappe W2: Ereignistabelle und Clip-Tausch

- **Ziel:** Der Schnittplan erzeugt eine Ereignistabelle: jedes Ereignis (Schnitt, Uebergang, Bewegung, Effekt-Moment,
  Einblendung) mit Bildnummer bei 30 fps und Sekunde. Sie steht in `metadata.json` und im Bericht. Neu: „Clip N
  tauschen“ -- ein Clip wird durch einen anderen ersetzt, alle anderen Zeitpunkte bleiben gleich (Ausschnitt des neuen
  Clips auf die gleiche Laenge).
- **Gate:** Tests: Tabelle deckt jedes Ereignis des Plans ab, Bildnummern steigen, Summe = Videolaenge; Tausch aendert
  nur den getauschten Abschnitt (alle anderen Zeitpunkte identisch); Gegenproben rot.
- **Pruefung:** ein echtes Reel neu planen, Tabelle gegen ffprobe des Ergebnisses (Schnittpunkte +/- 1 Bild).
- **Aufwand/Risiko:** mittel / niedrig (Bild unveraendert, nur zusaetzliche Daten und eine Tausch-Funktion).

### Etappe W3: Kontaktbogen (Vorschau und Beleg)

- **Ziel:** Je Reel ein Bild mit Standbildern an jedem Ereignis (kurz vor, auf, kurz nach dem Schnitt), hochkant fuers
  iPhone lesbar. Zwei Einsaetze: (a) mit der Freigabe-Nachricht des Nachtlaufs, damit der CEO Schnitte auf einen Blick
  sieht; (b) bei manuellen Auftraegen als Look-Test vor dem vollen Render (4 Standbilder, Freigabe, dann Render).
- **Gate:** Tests (Bildgroesse, Anzahl Felder = Ereignisse, Zeitstempel im Bild); Kontaktbogen eines echten Reels;
  **CEO-Sichtabnahme am iPhone**.
- **Pruefung:** Bild kommt beim Empfaenger an (Telegram `typ:"sent"`), nicht nur erzeugt.
- **Aufwand/Risiko:** mittel / niedrig (ffmpeg-Standbilder, kein neues Werkzeug).

### Etappe W4: Ton auf Bildereignisse

- **Ziel:** Dezente Toneffekte genau auf Bildereignisse: Whoosh bei Whip-/Zoom-Uebergang, kurzer tiefer Impact bei
  Punch-in/Shake. Die Effekte werden **im Code erzeugt** (gefiltertes Rauschen, Sinus-Abfall), keine fremden Dateien,
  keine Lizenzfragen. Dazu Messung in C1: Abstand Sprache zu Hintergrund (Ziel mind. 15 dB, wo Sprache vorkommt) und
  Lautheit bleibt -14 LUFS / -1 dBTP.
- **Schalter:** `CUTTER_TONEFFEKTE` (Standard aus).
- **Gate:** Tests: Effekt liegt +/- 1 Bild auf dem Ereignis, Spitzenpegel unter Grenze, ohne Schalter Ton bit-gleich
  wie heute; Vergleichspaar mit/ohne, **CEO-Hoerabnahme am iPhone**.
- **Aufwand/Risiko:** mittel / mittel (Geschmackssache -> nur nach Abnahme an).

### Etappe W5 (optional): Formate neu kadriert

- **Ziel:** Aus derselben Ereignistabelle zusaetzlich 4:5 oder 1:1 (Feed) neu kadriert statt beschnitten, ueber den
  Motiv-Zuschnitt aus C3a. 16:9 nur, wenn die Quellen quer sind (Handyclips meist hochkant).
- **Vorab:** CEO entscheidet, ob ein zweites Format gebraucht wird.

## Reihenfolge

W1 (sofort, nur Doku) -> W2 -> W3 -> W4; W5 nur bei Bedarf. W3 und W4 bauen auf der Tabelle aus W2 auf.

## Verifikation (vorab festgelegt)

- W2: `cutter/tests/` gruen inkl. neuer Tests; echtes Reel: Schnittpunkte laut Tabelle = Szenenwechsel laut ffmpeg +/- 1 Bild.
- W3: Kontaktbogen-Datei existiert je Reel, Telegram-Zustellung mit `typ:"sent"` im Log des naechsten Nachtlaufs.
- W4: C1-Bericht des Vergleichspaars: -14 LUFS +/- 1, True Peak <= -1 dBTP, Effekt-Zeitpunkte laut Tabelle.

## Dokumentationspflichten

`projekt_changelog.md` (immer), Etappen-Status hier, `ROADMAP.md` (Verzeichnis), `docs/entscheidungs-register.md`
(Toneffekte an/aus, Look-Test-Pflicht), `docs/datenfluesse.md` (falls der Kontaktbogen einen neuen Zustellweg bekommt),
`docs/bekannte-fehler.md` (Befunde), Skill `skills/cco/reel-dramaturgie/SKILL.md` (W1).

## Definition of Done

W1-W4 gebaut und vom CEO abgenommen (Sicht- und Hoerabnahme am iPhone), Schalter nach Abnahme an, Doku vollstaendig,
der CEO nimmt ab, Claude Code traegt „abgeschlossen“ ein.

## Folgethemen

- Sprecherstimme fuer Sponsorvideos (ElevenLabs „Lola“ ist vorhanden, kostet aber je Zeichen -> eigene CEO-Freigabe).
- Eigene, im Code erzeugte Musik-Betten (wie in der PDF) -- erst nach W4 und nur, wenn der CEO Musik aus Code will.
