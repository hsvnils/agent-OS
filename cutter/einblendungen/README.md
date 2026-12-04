# Einblendungen (CUTTER_AUSBAU C7, Probe 2026-12-03)

`probe/index.html` ist die Probe-Komposition fuer HyperFrames (`heygen-com/hyperframes`, Apache-2.0): Bauchbinde
„HSV – Gegner · Datum“ bei jedem Spielwechsel und HSVInside-Abspann, 1080x1920, durchsichtig. Sie ist **nicht** an
den Cutter angebunden (Entscheidung nach CEO-Sichtabnahme, siehe `CUTTER_AUSBAU_ROADMAP.md` C7).

Nachbauen auf dem MACO470 (Probe-Ordner `~/hyperframes-probe`, nichts im System):

- Schriften neben die Komposition legen, sonst holt HyperFrames Schriften bei Google Fonts:
  `mkdir -p fonts && cp /usr/share/fonts/truetype/dejavu/DejaVuSans{,-Bold}.ttf fonts/`
- Telemetrie aus: `HYPERFRAMES_NO_TELEMETRY=1 DO_NOT_TRACK=1 HF_CLI_TELEMETRY_DISABLED=1`
- Rendern: `npx --no-install hyperframes render <ordner> --format webm -o einblendung.webm`
- Drueberlegen: `ffmpeg -i reel.mp4 -c:v libvpx-vp9 -i einblendung.webm -filter_complex "[0:v][1:v]overlay=format=auto:eof_action=pass,format=yuv420p[v]" -map "[v]" -map 0:a -c:a copy out.mp4`

## Im Nachtlauf: Folge-Hinweis (seit 2026-12-04, CEO-Wahl G4)

`cutter/folge_hinweis.py` legt nach jedem Nachtlauf-Schnitt zwei fertige Bausteine ueber das Reel: `fertig/folge_pille.webm` (Pille „Folge @hanserautisch fuer mehr“ ab 0,3 s, oben) und `fertig/folge_abspann.webm` (letzte 2,8 s). Im Betrieb laeuft nur ffmpeg (Decoder `libvpx-vp9` fuer Alpha), kein HyperFrames. Bericht `schnitt.folge_hinweis`; Schalter `CUTTER_FOLGE_HINWEIS=0`.

Text oder Aussehen aendern: `folge_pille/index.html` bzw. `folge_abspann/index.html` anpassen, auf dem MACO470 wie oben neu rendern (`-o fertig/folge_pille.webm` usw.) und die beiden Dateien committen. `folge_g2/` bis `folge_g4/` sind die Testvarianten vom 2026-12-04.
