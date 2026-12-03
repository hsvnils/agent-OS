# Cutter Agent — automatischer Instagram-Reel-Schnitt (lokal, kostenlos)

Uebergib einen **Ordner mit Clips** und bekommst ein fertiges **9:16-Reel** (1080x1920) — vollautomatisch,
ohne externe Dienste. Laeuft lokal auf dem Mac. **Posten bleibt CEO-Tor** (der Cutter erzeugt nur die Datei).

## Was er macht

- Pro Clip wird erkannt, ob **Sprache** enthalten ist (lokales Whisper, nur intern).
  - **Sprech-Clip:** Stille am Rand wird getrimmt.
  - **B-Roll:** ein praegnanter Ausschnitt, Ton leise (Musik kommst du in Instagram dazu).
- **Untertitel: standardmaessig AUS** (CEO-Wunsch). Optional mit `--mit-untertitel` (Einbrennen braucht
  ffmpeg mit libass; sonst `.srt` daneben).
- **Schwarzrand-Entfernung:** eingebrannte schwarze Balken werden per `cropdetect` erkannt und vor dem
  Fuellen weggeschnitten — der Inhalt fuellt das Bild garantiert randlos.
- **Crop-to-Fill auf 9:16:** Querformat-Clips werden vergroessert und mittig beschnitten, sodass sie das
  Hochformat **ganz fuellen** — kein Strecken, keine schwarzen/unscharfen Balken.
- **Effekte:** dezenter Farb-Grade (mehr Kontrast/Saettigung) + sanfter Ken-Burns-Zoom auf B-Roll.
- **Uebergaenge:** fester, weicher **Crossfade (Ueberblenden)** zwischen allen Clips + Audio-Crossfade.
- **Groesse:** Reel wird automatisch unter 50 MB gehalten (Telegram-Versand-Limit).
- Lautheit normalisiert (loudnorm).
- **Gemini** (gratis) ordnet die Clips zu einer stimmigen Reihenfolge (Hook zuerst).

- **Kontrolle am fertigen Video** (`qualitaet.py`): Format, Bildrate, Ton, Lautheit, Schwarzbild, Standbild, Stille. Misst und meldet nur.

## Voraussetzungen

| Werkzeug | Zweck | Status |
|---|---|---|
| **ffmpeg/ffprobe** | Schnitt/Format/Export | vorhanden (brew) |
| **whisper.cpp** + Modell (`~/whisper-models/ggml-*.bin`) | Sprach-Erkennung (intern) | installiert (`base`) |
| **GEMINI_API_KEY** (in `orchestrator/.env`) | KI-Reihenfolge | vorhanden |

**Glossar (seit 2026-12-03):** `cutter/glossar.json` enthaelt Namen (Marke, Verein, Kader), die Whisper als Hinweis bekommt,
und bekannte Hoerfehler, die danach ersetzt werden. Pflegen: Datei bearbeiten, committen, auf MACO470/NAS deployen. Eigener Pfad
per Env `CUTTER_GLOSSAR`. Nur oeffentliche Namen eintragen (Repo ist oeffentlich).

**Nachtlauf (seit 2026-12-03):** sucht ohne `--spiel` ueber alle Spielordner (spieluebergreifend). Frueheres Verhalten
(ein Spiel je Reel): `--ein-spiel` oder Env `REEL_EIN_SPIEL=1`.

## Bedienung

**Einmal-Lauf:**
```bash
cd /Users/nilskrueger/Documents/KI-Unternehmen
source .venv/bin/activate
python -m cutter /Pfad/zum/Clip-Ordner            # -> <ordner>/<name>_reel.mp4
python -m cutter <ordner> --dauer 30 --ohne-gemini # Optionen
```

**Video-KI (OPT-IN, Standard AUS):** Normalerweise ordnet Gemini die Clips nur anhand des **Transkripts**
(es sieht die Clips nicht). Mit `--video-ki` (oder `CUTTER_VIDEO_KI=1` in der Umgebung) werden die Clips als
**Video zu Gemini hochgeladen**, damit das Modell sie **ansieht** (visueller Hook/Highlight -> bessere
Reihenfolge). Modell per `CUTTER_VIDEO_MODEL` (Default `gemini-2.5-flash-lite`).
```bash
python -m cutter <ordner> --video-ki      # A/B gegen die normale (Text-)Reihenfolge
```
> **CEO-Tor / Datenschutz:** Dabei gehen die **Rohclips an Google**. Nur auf **Paid-Tier** vertretbar
> (Free-Tier nutzt Inhalte fuers Training). Kosten sind gering (~1-3 Cent/Lauf), aber es ist bewusst opt-in.
> Bei jedem Fehler faellt der Cutter automatisch auf die Text- bzw. Dateiname-Reihenfolge zurueck. Der
> Bericht zeigt unter `reihenfolge`, welcher Weg genutzt wurde (`gemini-video` | `gemini-text` | `dateiname`).

**Szenenbewusster B-Roll-Ausschnitt (Standard AN, lokal/gratis):** Fuer Clips ohne Sprache waehlt der Cutter
den Ausschnitt nicht mehr blind „ab ~20 %", sondern legt ihn per **ffmpeg-Szenenerkennung** auf die laengste
zusammenhaengende Szene (kurz nach dem Schnitt) -- so startet das Reel nicht mitten in einem Uebergang. Kein
OpenCV/keine Extra-Abhaengigkeit. Abschaltbar mit `--ohne-szenen` bzw. `CUTTER_SZENEN=0`.

**Stil-Schalter (CUTTER_AUSBAU C2):** `CUTTER_STIL=v2` (Standard seit 2026-12-03) oder `v1`, `CUTTER_UEBERGANG=spielwechsel` (Standard seit 2026-12-03: hart innerhalb eines Spiels, Ueberblenden beim Spielwechsel), `weich` oder `hart`,
in `orchestrator/.env` oder der Prozess-Umgebung. `v2`: Push-in mit S-Kurve, richtige Geschwindigkeit bei 25/60 fps, 48 kHz,
Lautheit zweistufig (-14 LUFS, reine B-Roll -24 LUFS), Sprech-Clips enden an Satzgrenze oder Pause, lauteste Stelle als B-Roll-Ausschnitt,
staerkster Clip als Hook. Der Bericht nennt `stil`, `motiv`, `ton` (je Clip gemessen/Korrektur), `schnitt_weg` (`spielwechsel`, `weich`, `hart`, `hart_notweg`), `ueberblendungen` und `uebergang_fehler`.
**Schnittplan (C3, `cutter/schnittplan.py`):** In Stil v2 bekommt jedes Reel einen gepruefen JSON-Plan: je Clip eine Bewegung (Push-in, Punch-in 110/120 % auf den lauten Moment, statisch), genau ein Impact-Effekt je Reel (Shake, bei >= 50 fps Speed Ramp), Zoom nur in der Pixelreserve; Uebergangsart beim Spielwechsel per `CUTTER_UEBERGANG_ART` (weich/zoom/whip). Ungueltiger Plan -> Schnitt wie bisher; `CUTTER_PLAN=0` schaltet ab. Der Plan steht im Bericht.
**Resolve-Uebergabe (C6, `cutter/fcpxml.py`):** `python -m cutter.fcpxml <metadata.json>` schreibt eine FCPXML 1.9 (Schnitte, Ueberblendung beim Spielwechsel, Zoom-Keyframes, Lautstaerke, Spielmarken) zum Import in Resolve Free (`Datei > Importieren > Timeline`); Pfade per `--zuordnung` fuer Windows.
**Spracherkennung:** whisper.cpp (MACO470: `~/whisper.cpp/build/bin/whisper-cli` oder `WHISPER_CPP_BIN`, Modell in `~/whisper-models`), 8 Threads, `-sns`; reine Geraeusch-Segmente („*Police*“, „[Musik]“) fallen weg; danach Glossar-Korrektur.
**Bildinhalt (C5 Stufe 2):** Der Worker laesst im Leerlauf 2-3 Standbilder je Clip vom lokalen Bildmodell (`gemma3:12b` ueber Ollama auf dem MACO470) beschreiben -> „Bildinhalt“ und „Stichworte“ in der Clip-Beschreibung; `CUTTER_BILD=0` schaltet ab, `CUTTER_BILD_URL`/`CUTTER_BILD_MODELL` aendern Server/Modell.
**Clip-Beschreibungen (C5, `cutter/clip_texte.py`):** Je Clip einmal lokal gemessen (laute Momente, Szenenwechsel, Bewegung, Sprache) und als Text mit Zeitmarken in `<REEL_STATE>/clip_texte.jsonl` gespeichert; der Worker beschreibt im Leerlauf je Runde einen Clip, der Nachtlauf bis zu 20 vor dem Schnitt (`REEL_CLIP_TEXTE_NACHT`); die Ausschnittwahl liest daraus. `CUTTER_CLIP_TEXTE=0` schaltet ab; `python -m cutter.clip_texte --zeigen <pfad>` zeigt eine Beschreibung.
**Ton (C4):** In Stil v2 wird jeder Clip auf einen gemeinsamen Pegel gebracht (Atmo -24, Sprache -16 LUFS, max. +-12 dB), Hochpass gegen Wind, Sprach-Kette mit Rauschminderung/De-Esser/Kompressor, Limiter; `CUTTER_TON=0` schaltet ab.
**Zuschnitt aufs Motiv (C3a, `cutter/motiv.py`):** In Stil v2 folgt der 9:16-Ausschnitt von Querformat-Clips ruhig dem Bewegungsschwerpunkt statt starr der Bildmitte; `CUTTER_MOTIV=0` schaltet ab.

**Unbeaufsichtigt (Mac anlassen, Clips reinlegen — fertig):**
```bash
python -m cutter.watch        # Inbox ~/CutterInbox  ->  Outbox ~/CutterOutbox
```
Lege deine Clips in einen **Unterordner** von `~/CutterInbox` (z. B. `~/CutterInbox/reel_montag/`).
Sobald dort ~30 s nichts Neues mehr dazukommt, wird automatisch geschnitten; das Reel landet in
`~/CutterOutbox/`. Du musst nicht am Rechner sitzen.

**Automatisch beim Mac-Start (eingerichtet):** Ein `launchd`-Dienst startet den Watcher bei jedem Login.
```bash
cp cutter/com.hanserautisch.cutter.watch.plist ~/Library/LaunchAgents/
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.hanserautisch.cutter.watch.plist
launchctl list | grep cutter            # laeuft?
tail -f ~/Library/Logs/cutter-watch.log # Live-Log
# Stoppen: launchctl bootout gui/$(id -u)/com.hanserautisch.cutter.watch
```

**Telegram-Meldung (V2):** Ist ein Reel fertig, schickt der Watcher es **als Video an deinen LUNA-Chat**
(gleiches Bot-Token, `TELEGRAM_*` aus `orchestrator/.env`). Du bekommst das Ergebnis aufs Handy, ohne am
Rechner zu sitzen. Senden an dich selbst ist kein CEO-Tor; Instagram-Posten machst du weiter manuell.

## Grenzen (ehrlich)

- **Sprech-Content** (Talking-Head/Vlog): sehr gutes automatisches Ergebnis.
- **Reine B-Roll/Montage:** solider Auto-Schnitt, aber „echtes Profi-Niveau" ist mit keiner Technik
  vollautomatisch garantiert. Qualitaet wird iterativ getunt.
- Musik kommt bewusst **nicht** automatisch dazu (Lizenz/Copyright) — in Instagram beim Posten hinzufuegen.
