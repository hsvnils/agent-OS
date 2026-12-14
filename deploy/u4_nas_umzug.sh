#!/bin/bash
# UMBENENNUNG U4 (CEO-Go 2026-12-14): Projektordner auf der NAS von /volume1/docker/ki-unternehmen nach /volume1/docker/LUNA-OS.
# Die Container laufen danach weiter auf der NAS (gleiche Namen, gleiche Abbilder, gleiche Daten) -- nur der Ordner heisst neu.
# Ausfuehren durch den CEO:   ssh -t luna-nas 'sudo bash /volume1/docker/ki-unternehmen/deploy/u4_nas_umzug.sh'
# Rueckweg:                   ssh -t luna-nas 'sudo bash /volume1/docker/LUNA-OS/deploy/u4_nas_umzug.sh --zurueck'
# Kurze Pause (2-5 Minuten): LUNA-OS, Telegram-Bot, Netz-Agent, OFC-Portal. Telegram-Nachrichten holt der Bot danach nach.
set -u
ALT=/volume1/docker/ki-unternehmen
NEU=/volume1/docker/LUNA-OS
DOCKER=/usr/local/bin/docker
CONTAINER="luna-telegram luna-os luna-netz ofc-portal"

[ "$(id -u)" = 0 ] || { echo "Bitte mit sudo starten."; exit 1; }
nachtruhe() { local h; h=$(TZ=Europe/Berlin date +%H); case "$h" in 03|04|05) echo "!! Zwischen 03 und 06 Uhr laufen Backup und Nachtlaeufe -- spaeter erneut."; exit 1;; esac; }
anhalten() { echo ">> Container anhalten ($1)"; (cd "$1/deploy" && $DOCKER compose down) || { echo "!! Anhalten fehlgeschlagen -- nichts umbenannt."; exit 1; }; }
starten() {
  echo ">> Container starten ($1)"
  (cd "$1/deploy" && $DOCKER compose up -d --force-recreate) || echo "!! Start meldet einen Fehler -- Status unten pruefen."
  echo ">> Netz-Sperre setzen (Netz-Agent nimmt erst danach Auftraege an)"
  bash "$1/deploy/netz_sperre.sh" an >/dev/null 2>&1 && echo "   Netz-Sperre: gesetzt" || echo "   !! Netz-Sperre: Fehler -- DSM-Aufgabe setzt sie in wenigen Minuten erneut"
  echo ">> Status"
  for c in $CONTAINER; do printf '   %-14s %s\n' "$c" "$($DOCKER inspect -f '{{.State.Status}}' "$c" 2>/dev/null || echo fehlt)"; done
  for i in $(seq 30); do
    code=$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8765/ 2>/dev/null)
    [ "$code" = 200 ] || [ "$code" = 401 ] || [ "$code" = 303 ] || [ "$code" = 307 ] && break; sleep 2
  done
  echo "   LUNA-OS antwortet: HTTP ${code:-keine Antwort}"
}

if [ "${1:-}" = "--zurueck" ]; then
  [ -d "$NEU" ] && [ -L "$ALT" ] || { echo "Nichts zurueckzunehmen ($ALT ist keine Verknuepfung)."; exit 1; }
  nachtruhe; anhalten "$NEU"
  rm "$ALT" && mv "$NEU" "$ALT" || { echo "!! Zuruecknennen fehlgeschlagen"; exit 1; }
  starten "$ALT"; echo ">> Rueckweg fertig. DSM-Aufgabe „LUNA Netz-Sperre wiederholen“ ggf. wieder auf $ALT stellen."; exit 0
fi

[ -d "$ALT" ] && [ ! -L "$ALT" ] || { echo "$ALT ist kein Ordner (schon umgezogen?)."; exit 1; }
[ ! -e "$NEU" ] || { echo "$NEU gibt es schon -- Abbruch, nichts geaendert."; exit 1; }
nachtruhe
anhalten "$ALT"
echo ">> Ordner umbenennen + Verknuepfung alter Name -> neuer Ordner"
if ! mv "$ALT" "$NEU"; then echo "!! Umbenennen fehlgeschlagen -- starte am alten Ort"; starten "$ALT"; exit 1; fi
ln -s LUNA-OS "$ALT" && chown -h --reference="$NEU" "$ALT"
starten "$NEU"
echo ">> Fertig. Bitte in DSM -> Aufgabenplaner -> „LUNA Netz-Sperre wiederholen“ den Pfad auf $NEU umstellen (eilt nicht, die"
echo "   Verknuepfung haelt den alten Pfad am Laufen). Pruefung durch Claude: Container, Deploy, naechste Nacht."
