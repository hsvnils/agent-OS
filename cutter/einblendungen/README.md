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
