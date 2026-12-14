#!/usr/bin/env bash
# UMBENENNUNG U3 (CEO-Go 2026-12-14): Projektordner auf dem MACO470 von ~/ki-unternehmen nach ~/LUNA-OS umziehen.
# Ausfuehren durch den CEO (sudo):   sudo bash ~/ki-unternehmen/deploy/u3_maco_umzug.sh
# Rueckweg:                          sudo bash ~/LUNA-OS/deploy/u3_maco_umzug.sh --zurueck
# Dienste kurz aus (Cutter, Backoffice, Sprache, Timer); .env, Daten und Git bleiben unveraendert, sie ziehen nur mit.
set -euo pipefail
NUTZER=luna
ALT=/home/luna/ki-unternehmen
NEU=/home/luna/LUNA-OS
DIENSTE="cutter-worker backoffice-worker sprachdienst"
TIMER="luna-waechter.timer luna-reel-nacht.timer luna-backup.timer"
EINHEITEN="cutter-worker.service backoffice-worker.service sprachdienst.service luna-waechter.service luna-waechter.timer luna-reel-nacht.service luna-reel-nacht.timer luna-backup.service luna-backup.timer"
GED_ALT=/home/luna/.claude/projects/-home-luna-ki-unternehmen
GED_NEU=/home/luna/.claude/projects/-home-luna-LUNA-OS

[ "$(id -u)" = 0 ] || { echo "Bitte mit sudo starten."; exit 1; }
laeuft_nichts() { for t in luna-reel-nacht.service luna-backup.service; do systemctl is-active --quiet "$t" && { echo "!! $t laeuft gerade -- spaeter erneut."; exit 1; }; done; return 0; }
anhalten() { echo ">> Dienste und Timer anhalten"; systemctl stop $TIMER $DIENSTE; }
starten() { echo ">> Dienste und Timer starten"; systemctl daemon-reload; systemctl start $DIENSTE $TIMER; sleep 5
  for d in $DIENSTE $TIMER; do printf '   %-28s %s\n' "$d" "$(systemctl is-active "$d")"; done; }

if [ "${1:-}" = "--zurueck" ]; then
  [ -d "$NEU" ] && [ -L "$ALT" ] || { echo "Nichts zurueckzunehmen ($ALT ist keine Verknuepfung)."; exit 1; }
  laeuft_nichts; anhalten
  rm "$ALT"; mv "$NEU" "$ALT"
  [ -L "$GED_NEU" ] && rm "$GED_NEU"
  for e in $EINHEITEN; do sed "s#$NEU#$ALT#g" "$ALT/deploy/$e" > "/etc/systemd/system/$e"; done
  echo ">> Python-Umgebung am alten Ort neu aufbauen"
  sudo -u $NUTZER bash -c "cd $ALT && python3 -m venv --clear .venv && .venv/bin/pip install -q --upgrade pip && .venv/bin/pip install -q -r /home/luna/.u3-pakete.txt"
  starten; echo ">> Rueckweg fertig."; exit 0
fi

[ -d "$ALT" ] && [ ! -L "$ALT" ] || { echo "$ALT ist kein Ordner (schon umgezogen?)."; exit 1; }
[ ! -e "$NEU" ] || { echo "$NEU gibt es schon -- Abbruch."; exit 1; }
laeuft_nichts
echo ">> Paketliste sichern"
sudo -u $NUTZER bash -c "$ALT/.venv/bin/pip freeze > /home/luna/.u3-pakete.txt"
anhalten
echo ">> Ordner umziehen + Verknuepfung alter Name -> neuer Ordner"
mv "$ALT" "$NEU"
ln -s LUNA-OS "$ALT"; chown -h $NUTZER:$NUTZER "$ALT"
echo ">> Python-Umgebung neu aufbauen (Pfade in .venv sind fest)"
sudo -u $NUTZER bash -c "cd $NEU && python3 -m venv --clear .venv && .venv/bin/pip install -q --upgrade pip && .venv/bin/pip install -q -r /home/luna/.u3-pakete.txt"
echo ">> Dienstdateien aus deploy/ installieren"
for e in $EINHEITEN; do install -m 644 "$NEU/deploy/$e" "/etc/systemd/system/$e"; done
echo ">> Claude-Gedaechtnis: neuer Projektname zeigt auf dasselbe Verzeichnis"
[ -e "$GED_NEU" ] || sudo -u $NUTZER ln -s "$GED_ALT" "$GED_NEU"
starten
echo ">> Probe: Waechter einmal, Backup nur Trockenlauf"
systemctl start luna-waechter.service || true
sudo -u $NUTZER bash -c "cd $NEU && .venv/bin/python -c 'import orchestrator, cutter, backoffice; print(\"   Import ok\")'"
echo ">> Fertig. Pruefung durch Claude: Dienste, Waechter, naechster Nachtlauf 03:00 und Backup 03:20."
