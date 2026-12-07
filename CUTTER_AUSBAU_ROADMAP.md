# Roadmap: Cutter-Ausbau (Schnittwissen ins echte Video)
- Status: in Umsetzung
- Stand: 2026-12-07
- Arbeitsbranch: `ai/plan-cutter-ausbau` (Plan); Umsetzung je Etappe auf eigenem `ai/`-Branch
- Basiscommit: `ea47a7b`
- Naechster Schritt: Nachtlauf 2026-12-05 pruefen (Folge-Hinweis im Reel, `schnitt.folge_hinweis.ok`, keine Clips ohne Ton, Ton bei Zeitlupe in Echtzeit). C6: CEO importiert die FCPXML-Probe in Resolve Free.
- Hinweis: Diese Roadmap ist ein geplanter Ablauf und wird nur durch einen ausdruecklichen CEO-Auftrag zur
  aktuellen Arbeit. Sie aktiviert keine Umsetzung automatisch.

## Ziel (CEO, 2026-11-09)

„Ich will, dass wir unsere Cutter Kuenste aufstocken.“ Der Skill `davinci-resolve-schnitt` liefert das Wissen; diese Roadmap
bringt es in die Videos, die der Cutter wirklich erzeugt. CEO-Angabe: Auf dem MACO470 laeuft die **kostenlose** Resolve-Version.

## Analyse (read-only, 2026-11-09)

Nachweise:
- Resolve Free: externe Skriptsteuerung und MCP-Server sind Studio-only (lokales Scripting-README, Handbuch S.4318). Eine automatische
  Steuerung von Resolve scheidet damit aus. Keyframes auf Edit-Clips kann auch die Studio-API nicht setzen.
- ffmpeg 6.1.1 auf dem MACO470 hat `zoompan`, `xfade`, `sidechaincompress`, `loudnorm`, `vidstabdetect`, `vidstabtransform`, `minterpolate`,
  `rubberband`, `deesser`, `afftdn`, `lut3d`, `ass` (Befehl `ffmpeg -filters`). Der Grossteil der Techniken geht also ohne Resolve und kostenlos.
- Der Cutter widerspricht heute dem Skill:

| Stelle | Heute | Laut Skill |
|---|---|---|
| `cutter/ffmpeg_ops.py:25` | Zoom linear (`zoom+0.0008`) auf B-Roll | Nie linear, S-Kurve |
| `cutter/pipeline.py:116`, `ffmpeg_ops.py:176` | Crossfade 0,35 s zwischen allen Clips | Harter Schnitt ist Standard |
| `ffmpeg_ops.py:19` | Ein fester Grade fuer alles | Grundkorrektur je Clip, dann Look |
| `ffmpeg_ops.py:186,213,234` | `loudnorm` einstufig auf -16 LUFS, 44,1 kHz | Um -14 LUFS, -1 dBTP, 48 kHz |
| `reel_daily.py`, `worker.py` | Keine Kontrolle des fertigen Videos | Am Ergebnis pruefen |

Umfang: `cutter/` hat 2455 Zeilen Python und eigene Tests unter `cutter/tests`.

## Scope

Schnittplan-Format, Qualitaetskontrolle, neue ffmpeg-Bewegungen und Tonkette, FCPXML-Ausgabe zum Nacharbeiten von Hand in Resolve Free.

## Nicht-Scope (nur mit eigener CEO-Freigabe)

- Kauf von Resolve Studio; automatisches Posten (CEO-Tor Oeffentlichkeit); Import fremder Skills (CEO-Regel 2026-10-16).
- Aushebeln der Skript-Sperre der Free-Version ueber In-App-Bruecken (Lua, Scripts-Menue) und UI-Automation.
- Standard fuer Untertitel: bleibt AUS (CEO-Wunsch), solange der CEO nichts anderes sagt. Musikauswahl: bleibt beim CEO.
- Schutzbereiche nach `governance/roadmap-workflow.md` B4: `.env`, Telegram-Bot, Live-Daten, NAS-Clip-Archiv, Zeitplaene.

## Etappen

Reihenfolge: C1 zuerst, weil sie jede weitere Etappe messbar macht. C2 vor C3. C4, C5 und C6 sind unabhaengig. Alles, was das Bild aendert, haengt am Schalter
`CUTTER_STIL` (`v1` = heute, `v2` = neu), Standard bleibt `v1` bis zur CEO-Abnahme. Rueckweg jeweils: Schalter auf `v1`.

### Etappe C1: Kontrolle am fertigen Video (deployt 2026-11-09)
- **Ziel:** Nach jedem Render prueft der Cutter das Ergebnis selbst: Masse, fps, Tonspur, Dauer, Lautheit und True Peak (`ebur128`), Schwarzbild, Standbild, lange Stille.
- **Wirkung:** Schlechte Reels gehen nicht zur Freigabe, sondern werden mit Grund gemeldet. Erst nur messen und melden, Sperren erst nach CEO-Freigabe.
- **Gate:** Tests mit erzeugten Fehlvideos (schwarz, stumm, falsches Format) werden rot erkannt, gesundes Video gruen; Gegenprobe.
- **Pruefung:** Lauf auf Probeclips, Bericht zeigt erwartete Werte; nach Deploy der naechste echte Job mit Bericht im Log.
- **Stand 2026-11-09:** `cutter/qualitaet.py`, eingebunden in `pipeline.py`, `reel_daily.py`, `worker.py`; sechs echte Reels nachgemessen (je ca. 2 s). Reine B-Roll-Reels sind absichtlich leise, dort wird der Tonpegel nicht bewertet.
- **Befund:** siehe BF-92.

### Etappe C2: Schnitt-Grundlagen (Standard seit 2026-12-03: v2 + Spielwechsel, Sichtabnahme D durch CEO 2026-12-04: passt)
- **Vorab CEO-Entscheidung:** Der CEO hat am 2026-06-27 „immer Ueberblenden als fester Effekt“ vorgegeben; der harte Schnitt als Standard weicht davon ab. Nur nach ausdruecklicher Aenderung, sonst bleibt Ueberblenden.
- **Ziel:** Harter Schnitt als Standard, Push-in mit S-Kurve statt linear, Schnitt auf Wortgrenzen und Stille, staerkster Moment nach vorne, 48 kHz, Lautheit zweistufig auf -14 LUFS / -1 dBTP.
- **Gate:** Tests gruen; dasselbe Spiel als `v1` und `v2` nebeneinander, **CEO-Sichtabnahme am iPhone**.
- **Pruefung:** ffprobe und C1-Bericht je Variante; ein Vergleichspaar liegt dem CEO vor.
- **Stand 2026-11-09:** Schalter `CUTTER_STIL` (Standard `v1`) und `CUTTER_UEBERGANG` (Standard `weich`, CEO-Vorgabe 2026-06-27). v2: S-Kurve, `fps` vor `zoompan` (BF-93), Tonblende am harten Schnitt, 48 kHz, Lautheit zweistufig -14 LUFS (B-Roll -24 LUFS, Startwert), Sprech-Clips enden an Satzgrenze oder Pause, lauteste Stelle als Ausschnitt, staerkster Clip vorn. Drei Varianten aus HSV gegen BMG gerendert, C1-Bericht ohne Befund.
- **Stand 2026-12-03:** Varianten A/B/C spieluebergreifend neu gerendert (10 Clips, 8 Spiele) und per Telegram geschickt. **CEO-Wahl: „Kombi aus B und C“** -- auf Rueckfrage: hart innerhalb eines Spiels, Ueberblenden beim Spielwechsel. Gebaut als `CUTTER_UEBERGANG=spielwechsel` (neuer Standard, zusammen mit `CUTTER_STIL=v2`): Clips eines Spiels werden hintereinander gestellt (Spiel des staerksten Clips zuerst), Bloecke per `concat`, dazwischen xfade/acrossfade; der Nachtlauf reicht die Spielzuordnung je Clip durch. Variante D (gleiche Auswahl, 6 Spiele nach Budget, 5 Ueberblendungen, 42,7 s) per Telegram. Tests `cutter/tests/test_stil_v2.py` `Spielwechsel` + echter Pipeline-Lauf, Gegenproben rot. Rueckweg: `CUTTER_UEBERGANG=weich` (= B) bzw. `CUTTER_STIL=v1` (= A).

### Etappe C2a: Whisper-Glossar (gebaut 2026-12-03)
- **Auftrag (CEO 2026-12-03):** „trag alle drei ein und bau das Glossar“; Idee aus dem Artikel „The Ultimate Claude Video Editor Map“ (shwetacreates, 2026-12-01).
- **Stand:** `cutter/glossar.json` (Marke, Verein, Kader-Startliste von Claude Code, bekannte Hoerfehler) und `cutter/glossar.py`. Die Begriffe gehen als Hinweis an whisper.cpp (`--prompt`), faster-whisper (`initial_prompt`) und Deepgram (`keywords`); danach werden bekannte Hoerfehler als ganze Woerter ersetzt. Eigene Datei per Env `CUTTER_GLOSSAR`. Kaputte oder fehlende Datei: Transkription laeuft unveraendert. Tests `cutter/tests/test_glossar.py` mit Gegenproben.
- **Wirkung:** nur wo transkribiert wird (Ordner-Jobs, Reels mit `--mit-transkript`); der Nachtlauf transkribiert weiter nicht (Standard).
- **Offen:** Kader-Startliste pruefen und pflegen (CEO).

### Nachtrag 2026-12-03: Nachtlauf spieluebergreifend
- **Auftrag (CEO 2026-12-03):** „Du musst nicht mehr stumpf Videos aus nur einem Spiel schneiden, sondern kannst dich generell an den Videoeinsendungen von Spielen bedienen. Also auch spieluebergreifend.“
- **Stand:** `reel_daily` sucht ohne `--spiel` ueber alle Spielordner (Auswahl reihum ueber die Spiele, Anti-Doppel 14 Tage), der Index wird dabei ueber die Datei-Signatur weiterverwendet (Gemini-Tags bleiben erhalten). Rueckweg: `--ein-spiel` oder Env `REEL_EIN_SPIEL=1`. Caption ohne Spiel-Hashtag, nur Themen-Caption. Erster Lauf nach dem Deploy probt das ganze Archiv einmal (laenger).

### Etappe C3: Bewegung aus dem Schnittplan (gebaut 2026-12-03, Sichtabnahme H durch CEO 2026-12-04: passt)
- **Ziel:** JSON-Schnittplan je Reel (Clip, Zeiten, Bewegung, Uebergang). Bausteine: Punch-in-Stufen 100/110/120 %, Speed Ramp, Freeze, kurzer Impact-Shake, Whip- und Zoom-Uebergang, Dosierregel „hoechstens eine Hauptbewegung“. Regeln und Grenzen aus dem Skill, Zoom nur innerhalb der Pixelreserve.
- **Neu (CEO 2026-12-03):** Zuschnitt auf 9:16 um das Motiv statt starr aus der Bildmitte (`ffmpeg_ops._FUELLEN`): Bewegungsschwerpunkt je Clip bestimmen, Ausschnitt dorthin legen, ruhig gefuehrt (keine Spruenge). Nur ffmpeg-Mittel.
- **Gate:** Tests rechnen Kurven nach (Anfang, Ende, keine Spruenge); Plan ohne gueltige Reserve wird abgelehnt; CEO-Sichtabnahme.
- **Stand 2026-12-03 (CEO-Go „Rest von C3 Schnittplan“):** `cutter/schnittplan.py` baut je Reel einen JSON-Plan (je Clip Bewegung, Effekt, Moment, Reserve; je Schnitt Uebergang) und prueft ihn; der Plan steht im Bericht (`schnittplan`, bei Ablehnung `schnittplan_abgelehnt` und Schnitt wie bisher). Bausteine: Push-in (S-Kurve), Punch-in 110/120 % in 6 Bildern mit Ease-out auf einen lauten Moment (>= 6 LU ueber dem Clip), statisch, Impact-Shake (0,4 s abklingend, fester 4-%-Rand), Speed Ramp 100 -> 70 -> 40 -> 70 -> 100 % (Bild per `setpts`, Ton per `atempo`, nur Quellen ab 50 fps), Freeze 0,6 s am Clip-Ende (Baustein, im Standardplan ungenutzt), Uebergangsarten weich/zoom/whip (`xfade` fade/zoomin/smoothleft; Standard weich beim Spielwechsel, `CUTTER_UEBERGANG_ART`). Regeln: eine Hauptbewegung je Einstellung, Effekt nie mit Zoom, genau ein Effekt je Reel (lautester Moment, >= 10 LU ueber dem Clip), Zoom nur in der Pixelreserve (4K quer 12,5 %, 1080p 5 %, max. 20 %). Ohne Clip-Beschreibung liefert dieselbe Lautheitsmessung Moment und Hoehepunkte (Vergleich mit dem ganzen Clip, nicht dem Ausschnitt). Nur Stil v2, `CUTTER_PLAN=0` schaltet ab. Tests `cutter/tests/test_schnittplan.py` (15, Kurven Bild fuer Bild, echte Renders fuer Ramp/Freeze/Punch/Shake), Gegenproben rot.
- **Nachtrag 2026-12-04 (CEO-Go nach Pruefung des ersten Nachtlaufs):** Der Nachtlauf vom 04.12. hatte 3,8 s Stille, weil ein Clip keine Tonspur hatte. Seitdem meiden Nachtlauf-Auswahl (`reel_select.mit_ton`) und Ordner-Schnitt in Stil v2 Clips ohne Ton (Bericht `ohne_ton_ausgelassen`; nur wenn kein Clip Ton hat, bleiben alle). Der Ton wird nie mehr verlangsamt: bei Speed Ramp und Freeze laeuft er in Echtzeit aus der Quelle weiter (statt `atempo` 0,4), das Bild bleibt Zeitlupe. Tests `test_reel` +2, `test_cutter` +1, `test_schnittplan` Ton-Einsatz in Echtzeit statt atempo-Kette; Gegenproben rot.
- **Befund Variante H (gleiche 10 Clips wie D-F):** Plan gueltig; Punch-in 110 % bei 2 Clips (4K), ein Shake auf dem lautesten Moment (30-fps-Clip -> kein Ramp), sonst Push-in/statisch im Wechsel; 1080p-Quellen nur 5 % Zoom. Per Telegram zur Sichtabnahme. Beim ersten Render fehlten alle Momente (Spitze wurde nur gegen den Ausschnitt verglichen) -- behoben.

### Etappe C3a: Zuschnitt aufs Motiv (gebaut 2026-12-03, CEO-Go, Sichtabnahme E durch CEO 2026-12-04: passt)
- **Stand:** `cutter/motiv.py`: je Clip-Ausschnitt 4 Bilder/s in 96x54 Graustufen, Bildunterschiede spaltenweise -> waagerechter Bewegungsschwerpunkt; schwache Bewegung zieht zur Mitte, Glaettung ~1,5 s, Schwenk hoechstens 12 % der Bildbreite je Sekunde, kleine Wege (< 4 %) = fester Ausschnitt. Als stueckweise lineare Kurve in `crop=x=` (an den Rand begrenzt). Nur bei echtem Spielraum (Quer-/3:4-Format), Hochformat unveraendert; Analysefehler -> Bildmitte wie bisher. Nur Stil v2, Schalter `CUTTER_MOTIV=0` schaltet ab. Tests `cutter/tests/test_motiv.py` (Kurve nachgerechnet, Tempo-Grenze, echter Render mit Motiv am Rand), Gegenproben rot.
- **Befund an echten Clips (Variante E, gleiche 10 Clips wie D):** Effekt dezent -- 8 von 9 Querformat-Clips bleiben nahe der Mitte (0,45-0,55), Emily 0,61, Melissa bis 0,61. Grund: Handyclips mit Eigenbewegung der Kamera, die Bewegung verteilt sich uebers ganze Bild. Startwerte (`STAERKE_VOLL`, `MAX_TEMPO`) nach CEO-Sichtung ggf. nachstellen.

### Etappe C4: Ton (gebaut 2026-12-03, CEO-Go, Hoerabnahme F durch CEO 2026-12-04: passt)
- **Ziel:** Dialog-Kette in ffmpeg (Hochpass, Rauschminderung, De-Esser, Kompressor), Ducking per `sidechaincompress`, Stadion-Atmo nach Aktion. Eigene Musik nur, wenn der CEO sie liefert.
- **Gate:** Messwerte im C1-Bericht im Ziel, CEO hoert Vergleichspaar am Handy.
- **Stand 2026-12-03:** Je Clip-Ausschnitt wird die Lautheit gemessen (`segment_lautheit`) und auf ein Ziel gebracht -- Stadion-Atmo -24 LUFS, Sprache -16 LUFS, hoechstens +-12 dB, ohne Messung (Stille) keine Korrektur; die Dynamik im Clip bleibt (Jubel bleibt lauter = „Atmo nach Aktion“). Ketten (`ton_kette`): Atmo Hochpass 40 Hz (Wind, Trittschall), keine Rauschminderung (Fangesang ist kein Rauschen); Sprache Hochpass 80 Hz, `afftdn`, `deesser`, Kompressor 3:1; beide Limiter -1 dBFS ohne Auto-Pegel. Danach wie bisher Mastern des ganzen Reels. Nur Stil v2, Schalter `CUTTER_TON=0`. Bericht `ton` je Clip (gemessen, Korrektur). **Ducking nicht gebaut:** braucht eigene Musik, die nur der CEO liefert (Musik kommt bisher in der App dazu). Tests `cutter/tests/test_ton.py` (echte Messung: leiser und lauter Clip gleich laut, Limiter haelt -0,5 dBTP, Stille ohne Korrektur, Pipeline-Bericht und Schalter), Gegenproben rot.
- **Befund Variante F (gleiche 10 Clips wie D/E):** Clips lagen roh zwischen -20,9 und -12,6 LUFS (8,3 dB Unterschied), Korrekturen -3,1 bis -11,4 dB. Kurzzeit-Lautheit ueber das Reel: Streuung 2,4 -> 1,1 LU, leisester Moment -30,0 -> -27,4 LUFS; C1-Bericht ohne Befund (-24,0 LUFS, -9,8 dBTP).

### Etappe C5: Clip-Beschreibungen als Text (Stufe 1 und 2 gebaut 2026-12-03)
- **Ziel:** Textbeschreibung mit Zeitmarken je Clip im Clip-Archiv (eigene Umsetzung der Idee), damit Auswahl und Hook-Suche Clips nicht neu ansehen muessen. Verzahnt mit M4e/M5 in `docs/maco470-roadmap.md`.
- **Offen:** Beschreibung lokal oder mit Gemini; Gemini-Stufe ist CEO-Tor. Vor Umsetzung Entscheidung einholen.
- **CEO-Entscheidung 2026-12-03:** lokal -- „Geschwindigkeit ist unwichtig, das kann stetig, aber langsam sein“.
- **Stand Stufe 1 (gebaut 2026-12-03):** `cutter/clip_texte.py` misst je Clip lokal und ohne KI: laute Momente (Momentan-Lautheit, Spitzen >= 6 LU ueber dem Median, mit Abstand), lautester Moment, Szenenwechsel, Bewegung je Sekunde (Staerke, Lage links/Mitte/rechts, Kameraschwenk; Abschnitte unter 2 s zusammengefasst) und Sprache (lokales Whisper mit Glossar, sobald vorhanden) -> Text mit Zeitmarken. Speicher `<REEL_STATE>/clip_texte.jsonl`, Schluessel geraeteunabhaengig (Spielordner/Datei, Groesse, Aenderungszeit). Stetig: Cutter-Worker beschreibt im Leerlauf je Runde einen Clip (mit Sprache), der Nachtlauf auf der NAS vor jedem Schnitt bis zu 20 Clips (ohne Sprache, `REEL_CLIP_TEXTE_NACHT`); `CUTTER_CLIP_TEXTE=0` schaltet ab. Clips ohne Spracherkennung werden markiert und spaeter nachgeholt. Nutzung: Ausschnittwahl liest lautesten Moment und Szenenwechsel aus der Beschreibung statt neu zu messen. CLI `python -m cutter.clip_texte --max N` / `--zeigen <pfad>`. Tests `cutter/tests/test_clip_texte.py` (12), Gegenproben rot.
- **Befund 2026-12-03:** 12 Archiv-Clips in 48 s (ca. 4 s je Clip). Handyclips zeigen meist „Kameraschwenk oder Gewusel“; laute Momente werden gefunden. Auf dem MACO470 gab es keine Spracherkennung (BF-108) -- **seit 2026-12-03 eingerichtet** (whisper.cpp, M5); der Hintergrundlauf holt die Sprache in den vorhandenen Beschreibungen nach.
- **Stufe 2 (gebaut 2026-12-03, CEO-Go):** `gemma3:27b` laedt auf dem MACO470 nicht (Zeitueberschreitung beim Start, zu gross); der CEO hat `gemma3:12b` (8,2 GB) per `ollama pull` geladen. Messung an 4 Archiv-Standbildern: ~10 s je Bild (einmalig 25 s Laden), Beschreibungen brauchbar, eher allgemein (Tribuene, Nachtspiel, Fahnen; Gaesteblock nicht erkannt, „Choreo“ teils uebertrieben). Umsetzung: je Clip 2-3 Standbilder (lautester Moment bzw. 30 %, Mitte, 80 %; mind. 2 s Abstand, 896 px) an Ollama (`CUTTER_BILD_URL`, Standard LAN-Adresse des MACO470; `CUTTER_BILD_MODELL`, Standard `gemma3:12b`; `keep_alive` 1 min), Ergebnis als „Bildinhalt <Zeit>: …“ und „Stichworte:“ in der Clip-Beschreibung. Der Worker holt den Bildteil im Leerlauf nach, ohne neu zu messen; laeuft Ollama nicht oder scheitert die Antwort, wird nichts gespeichert und spaeter erneut versucht. Nachtlauf auf der NAS ohne Bild. `CUTTER_BILD=0` schaltet ab. Nebenbei: typische Whisper-Erfindungen („Musik“, „Untertitel im Auftrag des ZDF“) gefiltert. Echtlauf: 2 Clips in 76 s inkl. Laden. Tests `test_clip_texte.py` +8, Gegenproben rot.

### Etappe C6: Uebergabe an Resolve Free (Probe gebaut 2026-12-03, Import durch CEO offen)
- **Ziel:** Cutter schreibt zum Reel eine FCPXML-Datei, die der CEO per `File > Import > Timeline` zum Nacharbeiten oeffnet.
- **Probe zuerst:** Ob Keyframes und Uebergaenge beim Import ankommen, ist nicht dokumentiert. Eine Testdatei entscheidet, was gebaut wird.
- **Gate:** CEO importiert die Probe in Resolve Free; Schnitte und Zeiten stimmen. Scheitert das Wesentliche, faellt die Etappe weg; erst dann waere ein Kostenvoranschlag fuer Studio (CFO) sinnvoll.
- **Stand 2026-12-03 (CEO-Go):** `cutter/fcpxml.py` schreibt FCPXML 1.9 aus der `metadata.json` eines Reels: Zeitachse 1080x1920/30, Zeiten auf ganze Bilder, je Clip Quelle + Ausschnitt + „Fuellen“, Cross Dissolve nur beim Spielwechsel, Push-in als Zoom-Keyframes (1,00 -> 1,12, Ease), Lautstaerke je Clip (C4-Korrektur), Marke mit Spielname je Spielwechsel. Pfade fuer Windows per Zuordnung (Standard `/mnt/nas-clips` -> `file://192.168.178.129/SocialMediaTeam`). Noch nicht an den Nachtlauf angebunden -- erst nach dem Import-Ergebnis. CLI `python -m cutter.fcpxml <metadata.json> [-o ziel] [--zuordnung LINUX=URL]`. Tests `cutter/tests/test_fcpxml.py` (7), Gegenprobe rot.
- **Probe fuer den CEO:** `C:\Users\Nils\Videos\LUNA-Resolve-Probe\probe_c6_variante_F.fcpxml` mit lokalen Kopien der 10 Clips aus Variante F (293 MB). In Resolve: neues Projekt, Projekteinstellungen 1080x1920 / 30 fps, dann `Datei > Importieren > Timeline` und die Datei waehlen. Zu pruefen: Clips und Zeiten, 5 Ueberblendungen, Zoom-Keyframes, Lautstaerken, 6 Marken.

### Etappe C7: HyperFrames-Probe fuer Einblendungen (Folge-Hinweis G4 im Nachtlauf seit 2026-12-04)
- **Ziel:** Animierte Einblendungen (z. B. „HSV – Gegner, Datum“, Hook-Text, HSVInside-Abspann) aus HTML/CSS mit `heygen-com/hyperframes` (Apache-2.0) rendern und per ffmpeg ueberlagern.
- **Vorab:** Register-Eintrag, Lizenz und Abhaengigkeiten pruefen (Node.js und ein Browser ohne Fenster auf dem MACO470 = neue Abhaengigkeit). Untertitel bleiben aus (CEO-Vorgabe); Einblendungen sind etwas anderes und brauchen die Sichtabnahme.
- **Gate:** Probe-Einblendung auf dem MACO470 gerendert, Laufzeit und Speicher gemessen, CEO-Sichtabnahme am iPhone.
- **Stand 2026-12-03 (Probe gelaufen, CEO-Go inkl. Downloads):** Probe-Ordner `~/hyperframes-probe` auf dem MACO470, nichts im System und nichts am Cutter. Geladen: Node.js 22.23.5 (nodejs.org, 31 MB, Pruefsumme ok), `hyperframes` 0.10.10 (npm, 79 Pakete, 125 MB, ohne Installationsskripte), Chrome ohne Fenster 158 (283 MB, `~/.cache/hyperframes`). Der CEO hat `libnss3`/`libnspr4` per apt nachinstalliert (Chrome brauchte sie). Komposition `cutter/einblendungen/probe/index.html` (Bauchbinde je Spielwechsel + HSVInside-Abspann, reines CSS, Schrift als Datei).
- **Messung:** 42,7 s Einblendung (1080x1920, 30 fps) als WebM **mit Alpha** in 66-70 s, Spitze 1,1 GB RAM, ohne GPU (Software-WebGL); Ausgabe 1 MB. Drueberlegen per ffmpeg 15 s. Ergebnis Variante G (47 MB) per Telegram.
- **Netz/Telemetrie:** Telemetrie an PostHog eingebaut -- mit `HYPERFRAMES_NO_TELEMETRY=1`, `DO_NOT_TRACK=1`, `HF_CLI_TELEMETRY_DISABLED=1` aus (beim Render keine PostHog-Verbindung). Ohne mitgelieferte Schriftdatei holt HyperFrames Schriften bei Google Fonts (beobachtet: 190 Verbindungen zu Google); mit Schrift als Datei **null Verbindungen nach aussen** (Verbindungsprotokoll alle 0,2 s). Eine echte Netzsperre (`unshare -n`) scheitert an der Ordnerpruefung von HyperFrames. Fuer einen Dauerbetrieb waeren das Netz-Agent-Regel (AGENTS.md 5.7) und eine CISO-Freigabe zu klaeren.
- **Stand 2026-12-04 (CEO: D, E, F, H passen; G „so testen, dass es einen Hinweis gibt, dass die Leute @hanserautisch fuer mehr folgen sollen“):** Zwei Test-Kompositionen auf dem freigegebenen Reel vom 04.12.: `cutter/einblendungen/folge_g2/` (Spielname bei jedem der 5 Spielwechsel + Abspann „Mehr Stadion-Momente? Folge @hanserautisch“ in den letzten 2,8 s) und `cutter/einblendungen/folge_g3/` (nur Folge-Hinweis: Pille „Folge @hanserautisch fuer mehr“ bei 0:15 oben ausserhalb der Reels-Bedienelemente + derselbe Abspann). Rendern 58-66 s, 1,1 GB RAM, 0 Verbindungen nach aussen; beide per Telegram an den CEO. Nur Test, nicht gepostet.
- **CEO-Wahl 2026-12-04:** „Hinweis wie in G3, aber direkt am Anfang des Videos“ -> `cutter/einblendungen/folge_g4/` (Pille ab 0,3 s, 3,6 s lang, Abspann wie G3), Test per Telegram. Naechster Schritt: Anbindung an den Nachtlauf nach CEO-Go und CISO-Freigabe.
- **Im Nachtlauf (CEO-Go 2026-12-04 „Einbau in den Nachtlauf“):** Pille und Abspann werden einmalig mit HyperFrames gerendert (`cutter/einblendungen/folge_pille/`, `folge_abspann/`) und als durchsichtige Bausteine (VP9 mit Alpha, zusammen 0,5 MB) in `cutter/einblendungen/fertig/` abgelegt; `cutter/folge_hinweis.py` legt sie im Nachtlauf per ffmpeg ueber das fertige Reel (Pille ab 0,3 s, Abspann in den letzten 2,8 s, Ton unveraendert) und ersetzt das Reel; scheitert es, bleibt das Reel ohne Hinweis (Bericht `schnitt.folge_hinweis`). Damit laeuft im Betrieb **kein HyperFrames und kein Browser** -- die CISO-Frage zum Dauerbetrieb entfaellt; neue Bausteine entstehen nur bei Text-/Designaenderung (manuell auf dem MACO470). Echtlauf am Reel vom 04.12.: 15 s. Schalter `CUTTER_FOLGE_HINWEIS=0`. Tests `cutter/tests/test_folge_hinweis.py` (5, echte Renders: Pille vorn, Bild sonst unveraendert, Abspann am Ende, Laenge und Ton bleiben, Fehler/Schalter lassen das Original), Gegenproben rot. Offen: erster Nachtlauf auf der NAS (Container-ffmpeg muss `libvpx-vp9` dekodieren koennen; sonst steht der Fehler im Bericht).
- **Bewertung:** funktioniert, Alpha sauber, Laufzeit fuer den Nachtlauf tragbar (+~1,5 min je Reel). Risiken: Version vor 1.0, Werkzeug mit eingebauter Telemetrie und Cloud-Funktionen, Node + Chrome als neue Abhaengigkeit. Rueckbau: Ordner `~/hyperframes-probe` und `~/.cache/hyperframes` loeschen.

### CEO-Vorgabe 2026-12-07: Rohvideo-Sperre 10 Tage (Branch `ai/cutter-sperre`)

- Vorgabe (CEO): ein Rohvideo darf fruehestens 10 Tage nach seiner Nutzung wieder in einem Video vorkommen.
- Befund: `reel_work/state/used.jsonl` (61 Laeufe seit 08.07.) zeigt 103 Wiederholungen innerhalb von 10 Tagen in
  16 Laeufen, z. B. `IMG_2221` am 05., 06. und 07.12. Ursache: die 14-Tage-Regel war nur eine Vorliebe mit Rueckfall auf
  genutzte Clips, und die Streuung reihum ueber die Spiele mischte genutzte Clips eines Spiels vor frische anderer.
  Ausserdem liegen Videos doppelt im Archiv (gleiche Datei, Name umgedreht).
- Umsetzung: `reel_select.SPERR_TAGE = 10`, `lade_gesperrte` (Kalendertage nach Reel-Datum), `ohne_gesperrte` (auch Kopien
  gleicher Groesse und Dauer); `waehle_clips(gesperrt=...)` waehlt gesperrte nie, lieber weniger Clips; `reel_daily.lauf`
  meldet „alle Rohvideos in den letzten 10 Tagen genutzt“, wenn nichts frei ist. Gilt fuer Nachtlauf und Themen-Reels;
  manuelle Ordner-Auftraege des CEO bleiben unveraendert.
- Tests: `TestSperre10Tage` (4), 6 Gegenproben rot. Trockenlauf echte Daten: 08.12. 79 gesperrt (+12 Kopien), 99 frei,
  Auswahl 12 Clips ohne gesperrten; 09.12. 105 frei.
- Verifikation nach Deploy: Nachtlauf 08.12. -> kein Clip aus `used.jsonl` der letzten 10 Tage im neuen Eintrag.
- Status: deployt 2026-12-07 08:56 (NAS-Code geprueft, Cutter-Worker neu gestartet); Pruefung Nachtlauf als To-do
  `A-69a54bb6` am 08.12. 10:00.

## Dokumentationspflicht

`projekt_changelog.md` immer; Etappen-Status hier; `ROADMAP.md`; `docs/entscheidungs-register.md`; `docs/bekannte-fehler.md`; `docs/datenfluesse.md` bei neuen Dateien oder Verbindungen; `cutter/README.md`. Deploy auf den MACO470 per `deploy/sync-to-maco.sh`, Neustart `cutter-worker` je mit eigener Freigabe.

## Definition of Done

C1 bis C4 verifiziert und `CUTTER_STIL=v2` nach CEO-Abnahme Standard; C5 und C6 entschieden (gebaut oder begruendet verworfen). Der CEO nimmt ab.
