# Roadmap: Werbevideo-Arbeitsweise im Cutter (Ereignistabelle, Kontaktbogen, Ton auf Bildereignisse)

- Status: in Umsetzung
- Stand: 2026-12-08
- Arbeitsbranch: `ai/plan-cutter-arbeitsweise` (Plan); Umsetzung je Etappe auf eigenem Branch `ai/cutter-w<n>`
- Basiscommit: `a754b19`
- Naechster Schritt: W1-W4 live, W3b gestrichen. Nachtlauf 08.12. geprueft und ok (Toneffekte, Tabelle, Kontaktbogen); offen: Hoerabnahme
  am echten Reel (`575fe3c67448`, wartet in LUNA-OS); danach Gesamtabnahme der Roadmap (W5 optional, nur bei Bedarf).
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
- **Stand 2026-12-07 (CEO-Go):** Abschnitt „Produktionsablauf fuer groessere Videos“ in
  `skills/cco/reel-dramaturgie/SKILL.md` (Version 1.1.0): sechs Phasen mit Freigabe, Regeln (Timing fest, roter Faden,
  klarer Look, nur eigenes/freigegebenes Material), Befehl fuer den Clip-Tausch.

### Etappe W2: Ereignistabelle und Clip-Tausch

- **Ziel:** Der Schnittplan erzeugt eine Ereignistabelle: jedes Ereignis (Schnitt, Uebergang, Bewegung, Effekt-Moment,
  Einblendung) mit Bildnummer bei 30 fps und Sekunde. Sie steht in `metadata.json` und im Bericht. Neu: „Clip N
  tauschen“ -- ein Clip wird durch einen anderen ersetzt, alle anderen Zeitpunkte bleiben gleich (Ausschnitt des neuen
  Clips auf die gleiche Laenge).
- **Gate:** Tests: Tabelle deckt jedes Ereignis des Plans ab, Bildnummern steigen, Summe = Videolaenge; Tausch aendert
  nur den getauschten Abschnitt (alle anderen Zeitpunkte identisch); Gegenproben rot.
- **Pruefung:** ein echtes Reel neu planen, Tabelle gegen ffprobe des Ergebnisses (Schnittpunkte +/- 1 Bild).
- **Aufwand/Risiko:** mittel / niedrig (Bild unveraendert, nur zusaetzliche Daten und eine Tausch-Funktion).
- **Stand 2026-12-07 (CEO-Go):** `cutter/ereignisse.py` rechnet die Tabelle aus den wirklich geschnittenen Segmenten
  (Segmentdauer, Ueberblendung 0,35 s, Zeitlupe vor dem Moment eingerechnet); `pipeline.schneide_ordner` liefert
  `ereignisse` und `ablauf` im Bericht, der Nachtlauf schreibt beide in `metadata.json` (mit Folge-Hinweis und Abspann).
  Clip-Tausch: `reel_daily.tauschen` bzw. `python -m cutter.reel_daily --tauschen <metadata.json> --nr N --durch <clip>`
  -> `reel_tausch_<N>.mp4` + `metadata_tausch_<N>.json` daneben; neuer Clip bekommt eigenen Ausschnitt gleicher Laenge
  ohne Effekt, Uebergaenge und Plan der anderen Clips bleiben; Vergleich alt/neu meldet jede Verschiebung; der neue Clip
  zaehlt fuer die 10-Tage-Sperre. Kein Upload, Freigabe beim CEO. Bild des Nachtlaufs unveraendert.
- **Tests:** `cutter/tests/test_ereignisse.py` (8, davon ein echter Schnitt aus drei erzeugten Clips in zwei Spielen:
  Tabelle = Bildanzahl des Videos +/- 1, Tausch ohne Verschiebung), 7 Gegenproben rot.

### Etappe W3: Kontaktbogen (Vorschau und Beleg)

- **Ziel:** Je Reel ein Bild mit Standbildern an jedem Ereignis (kurz vor, auf, kurz nach dem Schnitt), hochkant fuers
  iPhone lesbar. Zwei Einsaetze: (a) mit der Freigabe-Nachricht des Nachtlaufs, damit der CEO Schnitte auf einen Blick
  sieht; (b) bei manuellen Auftraegen als Look-Test vor dem vollen Render (4 Standbilder, Freigabe, dann Render).
- **Gate:** Tests (Bildgroesse, Anzahl Felder = Ereignisse, Zeitstempel im Bild); Kontaktbogen eines echten Reels;
  **CEO-Sichtabnahme am iPhone**.
- **Pruefung:** Bild kommt beim Empfaenger an (Telegram `typ:"sent"`), nicht nur erzeugt.
- **Aufwand/Risiko:** mittel / niedrig (ffmpeg-Standbilder, kein neues Werkzeug).
- **Stand 2026-12-07 (CEO-Go W3), Teil (a) gebaut:** `cutter/kontaktbogen.py` -- hochkantes JPEG (588 px breit): Einstieg
  (0 / 0,5 / 1 s), je Schnitt kurz davor / auf dem Schnitt (bei Ueberblendung deren Mitte) / kurz danach, je Effekt und
  Punch-in das Bild auf dem Moment; beschriftet mit Zeit, Bildnummer, Art; hoechstens 14 Zeilen (Telegram-Grenzen).
  Nachtlauf und Themen-Reels legen `kontaktbogen.jpg` neben das Reel, er geht mit dem Einreichen an LUNA-OS
  (`kontaktbogen_b64`, nur JPEG bis 8 MB, `reel_freigabe/<id>_bogen.jpg`), der Bot schickt ihn direkt nach dem Video
  (`sendPhoto`, Ereignis `telegram_bogen`); auch beim Clip-Tausch. Scheitert der Bogen, laeuft alles ohne ihn weiter.
- **Probe am echten Reel vom 07.12.:** 11 Zeilen, 588 x 4054 px, 0,5 MB; Tabelle 1242 Bilder gegen 1240 im Video (Tabelle
  fuer die Probe aus gerundeten Metadaten nachgebaut). Befund dabei: der Nachtlauf fiel auf harte Schnitte zurueck
  (Ueberblend-Zeitgrenze, BF-92) -- die Tabelle folgt dem wirklichen Schnittweg.
- **Tests:** `cutter/tests/test_kontaktbogen.py` (8), 9 Gegenproben rot (2 erst nach Nachschaerfen).
- **Teil (b) Look-Test GESTRICHEN (CEO 2026-12-07, „Nichts davon“):** Zweck (Renderzeit sparen) entfallen, seit der MACO470 in
  unter 2 min schneidet und jedes Reel mit Kontaktbogen + Freigabe kommt; auch die Alternative „Clip-Tausch vom iPhone“ nicht
  gewuenscht. Frueher geplant: Look-Test vor dem Render bei Auftraegen von Hand: braucht einen Zwischenschritt im Worker (vier
  Standbilder im geplanten Look, Freigabe, dann Render) und einen Knopf in LUNA-OS/Telegram -> eigenes CEO-Go (W3b).

### Etappe W4: Ton auf Bildereignisse

- **Ziel:** Dezente Toneffekte genau auf Bildereignisse: Whoosh bei Whip-/Zoom-Uebergang, kurzer tiefer Impact bei
  Punch-in/Shake. Die Effekte werden **im Code erzeugt** (gefiltertes Rauschen, Sinus-Abfall), keine fremden Dateien,
  keine Lizenzfragen. Dazu Messung in C1: Abstand Sprache zu Hintergrund (Ziel mind. 15 dB, wo Sprache vorkommt) und
  Lautheit bleibt -14 LUFS / -1 dBTP.
- **Schalter:** `CUTTER_TONEFFEKTE` (Standard aus).
- **Gate:** Tests: Effekt liegt +/- 1 Bild auf dem Ereignis, Spitzenpegel unter Grenze, ohne Schalter Ton bit-gleich
  wie heute; Vergleichspaar mit/ohne, **CEO-Hoerabnahme am iPhone**.
- **Aufwand/Risiko:** mittel / mittel (Geschmackssache -> nur nach Abnahme an).
- **Stand 2026-12-07 (CEO-Go W4):** `cutter/toneffekte.py` -- Whoosh (rosa Rauschen, Band 350-5000 Hz, 0,5 s an-/abschwellend,
  Hoehepunkt auf der Uebergangsmitte) und Impact (tiefer Ton 48-138 Hz, 0,6 s abklingend, Einsatz auf dem Moment), beide
  per ffmpeg erzeugt; Schalter `CUTTER_TONEFFEKTE` aus (Standard, Ton bit-gleich) / an (Whoosh bei Wisch-/Zoom-Uebergang,
  Impact bei Punch-in und Shake) / voll (zusaetzlich leiser Whoosh bei Ueberblendungen); Begrenzer nach dem Mischen, damit
  Effekt-Spitzen die Lautheit des Reels nicht druecken; danach Mastern auf das Ziel des Reels. Ereignisse `ton` in der Tabelle.
  C1 misst den Abstand Sprache/Hintergrund (Ziel >= 15 dB), wo transkribiert wurde (Nachtlauf transkribiert nicht).
- **Tests:** `cutter/tests/test_toneffekte.py` (8: Einsatz +/- 1 Bild per silencedetect, Bild bit-gleich, Lautheit/Spitze,
  aus = Datei unveraendert), 8 Gegenproben rot (2 erst nach Nachschaerfen).
- **Hoerprobe (Probe-Reel MACO470, 43 s, 5 Ueberblendungen, 1 Shake, 1 Punch-in):** A ohne, B an (2 Impacts), C voll
  (+5 leise Whooshs); alle -24,1 LUFS (B-Roll-Ziel), True Peak -10,2 / -6,6 / -6,7 dBTP. Gleiche Probe zuerst versehentlich
  auf -14 LUFS gemastert (nicht vergleichbar) -- korrigiert. Abnahme: CEO hoert am iPhone und waehlt aus/an/voll.

### Etappe W5 (optional): Formate neu kadriert

- **Ziel:** Aus derselben Ereignistabelle zusaetzlich 4:5 oder 1:1 (Feed) neu kadriert statt beschnitten, ueber den
  Motiv-Zuschnitt aus C3a. 16:9 nur, wenn die Quellen quer sind (Handyclips meist hochkant).
- **Vorab:** CEO entscheidet, ob ein zweites Format gebraucht wird.

## Kostenvoranschlag (CFO) zur Ausstattung laut Anleitung (2026-12-07)

Die PDF nennt unter „What you need“ eine Ausstattung. Je Posten: brauchen wir es, und was kostet es. Preise laut
Anbieterseiten bzw. Fachpresse, Stand Dezember 2026, ohne Gewaehr (vor einem Kauf live pruefen); Dollarpreise ohne
Steuern, Euro grob umgerechnet.

| Posten laut Anleitung | Brauchen wir es? | Einmalig | Monatlich |
|---|---|---|---|
| Python, numpy, Pillow, OpenCV, ffmpeg | vorhanden auf dem MACO470 | 0 € | 0 € |
| Blender (Cycles auf Grafikkarte) | fuer Fan-Reels nein; ohne Grafikkarte sehr langsam | 0 € (Programm frei) | 0 € |
| Schriften SF Pro | nein -- Apple-Lizenz nur fuer Apple-Apps; freie Schrift (z. B. Inter, OFL) nehmen | 0 € | 0 € |
| 3D-Modell iPhone, WhatsApp-Logo und -Toene | nein -- nur nicht-kommerziell/Spec; Partner-Logos nur mit Erlaubnis | 0 € | 0 € |
| NASA Black Marble, Stockfotos | bei Bedarf -- gemeinfrei bzw. freie Lizenzen (Pexels, Unsplash) | 0 € | 0 € |
| Toneffekt-Bibliothek | nein -- W4 erzeugt die Effekte im Code | 0 € | 0 € |
| Sprecherstimme ElevenLabs | nur fuer Sponsorvideos (Folgethema); LUNA nutzt ElevenLabs schon. Tarife: Starter ca. 6 $, Creator ca. 22 $, Pro ca. 99 $ im Monat; ein 20-s-Text sind etwa 300 Zeichen. Alternative: lokale Stimme (Register 2026-10-28) | 0 € | 0 € bis ca. 6 € (falls eigener Tarif noetig) |
| DaVinci Resolve | Free ist installiert; Studio nur, wenn C6 (Import) scheitert | 0 € (Studio: ca. 295 $ einmalig, ca. 250-280 €) | 0 € |
| Musik/Toene von Epidemic Sound (Alternative) | nicht noetig; Achtung: der Creator-Tarif deckt keine Werbung fuer Kunden (dafuer Pro) | 0 € | Creator ca. 10-18 $ |
| Higgsfield (Werbelink in der PDF) | nein -- KI-Video brauchen wir nicht | 0 € | 15-129 $ |
| Grafikkarte fuer Blender (und Haru, lokales LLM) | nur bei Hardware-Upgrade; RTX 5060 Ti 16 GB ca. 630 € + Oculink-Gehaeuse ca. 100-180 € (Fertiggeraet Morefine G2 ca. 1.099 $) | ca. 750-850 € | 0 € |

**Ergebnis:** Fuer W1-W4 entstehen **keine Kosten** (0 € einmalig, 0 € monatlich). Kostenpflichtig waere nur Optionales:
eigene ElevenLabs-Sprecherstimme (ab ca. 6 $/Monat), Resolve Studio (ca. 295 $ einmalig) oder die Grafikkarte
(ca. 750-850 € einmalig). Budget-Check (HoA): Monatsbudget 100 €/Monat laut `finance/budget.md`; in
`finance/kosten-statistik.md` sind noch keine Ist-Kosten erfasst, der Restbetrag laesst sich daher nicht belegen. Jede
der optionalen Positionen ist ein CEO-Tor und wird erst bei Bedarf einzeln vorgelegt.

Quellen: elevenlabs.io/pricing, blackmagicdesign.com (Resolve Studio), epidemicsound.com (Creator-Tarif),
higgsfield.ai/blog (Preise), notebookcheck.com (RTX 5060 Ti eGPU, Euro-Preis), wccftech.com (Morefine G2).

## Reihenfolge

W1 (sofort, nur Doku) -> W2 -> W3 -> W4; W5 nur bei Bedarf. W3 und W4 bauen auf der Tabelle aus W2 auf.

## Verifikation (vorab festgelegt)

- W2: `cutter/tests/` gruen inkl. neuer Tests; echtes Reel: Schnittpunkte laut Tabelle = Szenenwechsel laut ffmpeg +/- 1 Bild.
- W3: Kontaktbogen-Datei existiert je Reel, Telegram-Zustellung mit `typ:"sent"` im Log des naechsten Nachtlaufs.
- W4: C1-Bericht des Vergleichspaars: -14 LUFS +/- 1, True Peak <= -1 dBTP, Effekt-Zeitpunkte laut Tabelle.
- **Nachweis Nachtlauf 08.12. (Reel `575fe3c67448`):** W2 -- Tabelle 1298 Bilder = Video 1298 Bilder (ffprobe -count_frames); harte Schnitte laut Tabelle Bild 138/399/638/904, ffmpeg-Szenenwechsel 138/398/638/904 (+/- 1). W3 -- `kontaktbogen.jpg` liegt am Reel, Telegram `telegram_bogen` ok. W4 -- `toneffekte.ok`, zwei `impact` genau auf `shake` (31,973 s) und `punch_in` (40,506 s), je ein Ereignis `art: ton`; Lautheit -24,1 LUFS / -6,6 dBTP = B-Roll-Ziel (Entscheidungs-Register). Nebenbefund BF-122: gemeldete Dauer 44,9 s statt 43,3 s.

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
