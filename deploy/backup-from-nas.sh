#!/usr/bin/env bash
# Off-NAS-Backup der LIVE-Datenstores (Investment-Historie u. a.) vom NAS auf den Mac.
#
# Die Stores (investment/, antraege/, research/, notifications/, agenda/, aktivitaet/, watch/, brain/,
# finance/kosten-log, orchestrator/memory) sind bewusst gitignored + vom Code-Sync ausgeschlossen, damit ein
# Deploy sie nie ueberschreibt -> die "Wahrheit" liegt nur im NAS-Docker-Volume. Dieses Skript zieht eine
# zeitgestempelte Kopie auf den Mac (zweite, unabhaengige Kopie der append-only-Historie).
#
# WICHTIG: Ziel liegt **ausserhalb** von ~/Documents/~Desktop/~Downloads, damit der launchd-Automatismus
# ohne "Full Disk Access" laeuft (macOS-TCC blockt sonst den Zugriff). Default: ~/LUNA-Backups.
#
# Nutzung:  bash backup-from-nas.sh           (manuell)
#           BACKUP_DIR=/pfad bash backup-from-nas.sh
# Automatisch: MACO470 per systemd-Timer `luna-backup.timer` (seit 2026-09-25, 03:20);
#              MacBook zusaetzlich per launchd (com.hanserautisch.investment-backup) 03:00, solange es laeuft.
set -uo pipefail

NAS_SSH="${NAS_SSH:-luna-nas}"     # ueberschreibbar (Tests)
# UMBENENNUNG U2 (CEO 2026-12-09): Ordner auf der NAS selbst finden -- `LUNA-OS` zuerst, sonst `ki-unternehmen`
# (gilt vor und nach dem Umzug; ueberschreibbar mit NAS_PATH=...).
nas_ordner() {
  ssh -n -o BatchMode=yes -o ConnectTimeout=10 "$NAS_SSH" \
    'for d in /volume1/docker/LUNA-OS /volume1/docker/ki-unternehmen; do if [ -d "$d/orchestrator" ] || [ -f "$d/antraege/log.jsonl" ]; then echo "$d"; break; fi; done' 2>/dev/null | head -1
}
NAS_PATH="${NAS_PATH:-$(nas_ordner)}"
NAS_PATH="${NAS_PATH:-/volume1/docker/ki-unternehmen}"
DEST_BASE="${BACKUP_DIR:-$HOME/LUNA-Backups}"
STAMP="$(date +%Y-%m-%d_%H%M)"
DEST="${DEST_BASE}/${STAMP}"

FILES=(
  investment/log.jsonl
  antraege/log.jsonl
  research/log.jsonl
  notifications/log.jsonl
  agenda/log.jsonl
  aktivitaet/log.jsonl
  watch/log.jsonl
  brain/log.jsonl
  finance/kosten-log.jsonl
  orchestrator/memory/log.jsonl
  # 2026-09-25 (BF-04): weitere append-only Stores. Nur append-only hierher -- der Schrumpf-Check unten
  # summiert alle JSONL-Zeilen. Fehlende Dateien ueberspringt der Abruf. Bewusst NICHT: Caches/Herzschlag
  # (docs/datenfluesse.md, Block ohne-backup), Reel-Videos der Freigabe-Ablage + Instagram-Token (CEO 2026-09-25);
  # das Reel-Archiv je Datum wird seit 2026-12-07 unten gespiegelt.
  crm/log.jsonl
  ig_inbox/log.jsonl
  reel_freigabe/log.jsonl
  approvals/log.jsonl
  investment/features.jsonl
  trajektorien/log.jsonl
  social/log.jsonl
  entwicklung/roadmap.jsonl
  nutzung/log.jsonl
  agenten_nutzung/log.jsonl
  backoffice/log.jsonl
  buchhaltung/log.jsonl
  einwilligungen/log.jsonl
  # PROMPT_INJECTION_SCHUTZ I4: Verdacht/Sperren (ohne Inhalte, append-only)
  sicherheit/injection.jsonl
  # NETZ_AGENT Q5: Zaehler je Auftrag (ohne Inhalte, append-only)
  sicherheit/netz_agent.jsonl
  # TODOS_ROADMAP: eigene To-dos des CEO (append-only)
  todos/log.jsonl
  reichweite/log.jsonl
  # META_ZAHLEN MZ1: Tageswerte der Facebook-Seite (append-only)
  meta_zahlen/log.jsonl
  # SOCIAL_ZAHLEN_NETZ N7: Rohmessungen der Twitch-Streams (append-only)
  twitch/live.jsonl
  # POSTINGS P1: Text je Beitrag/Video (append-only)
  meta_zahlen/texte.jsonl
  # OFC_ROADMAP O1: Fanclub HSVInside -- Spiele/Tickets/Zahlungen (append-only, getrennt von der Buchhaltung)
  fanclub/log.jsonl
  fanclub/satzung/logo.png       # OFC_PORTAL MP0a: Logo fuer Satzungs-PDF und Formular (kein JSONL)
  # OFC_NACHRICHTEN N1: Mails von/an Mitglieder (append-only; Loeschen nur ueber MP10/N4)
  fanclub/nachrichten/log.jsonl
  fanclub/nachrichten/gesehen.jsonl
  fanclub/nachrichten/geloescht.jsonl   # N4: Kennungen geloeschter Mails (nur Pruefsumme)
  # APP_KENNZAHLEN: Archiv der App-Kennzahlen (append-only, nur Tagessummen)
  app_kennzahlen/log.jsonl
  # JARVIS J7: feste Regeln des CEO fuer LUNA (append-only)
  regeln/log.jsonl
  # JARVIS J9: Wochenplanung -- Vorschlaege + eingetragene Zeitbloecke (append-only)
  wochenplan/log.jsonl
  # Auftrag per weitergeleiteter Mail -- bearbeitete Mail-IDs (append-only)
  mail_auftraege/log.jsonl
  # Briefkopf + Bankverbindung (nur NAS, nie im Git; kein JSONL -> nicht im Zeilen-Check)
  buchhaltung/firmendaten.json
  buchhaltung/katalog.json       # Leistungskatalog/Preise (Etappe 3b; Aenderungen zusaetzlich in der Kette)
  buchhaltung/textbausteine.json # Mail-Vorlagen + Signatur (TEXTBAUSTEINE T1; Aenderungen zusaetzlich in der Kette)
  buchhaltung/logo.jpg           # Logo fuer Angebote/Preisliste
  buchhaltung/zeiterfassung.json # Etappe 25: kalkulatorischer Stundensatz (nur NAS/Backup, nie im Git)
  akquise/ideen.json             # PARTNERLISTE P1: Akquise-Ideen (loeschbar, nicht in der Kette)
  netzwerk/geraete.json          # NETZWERK_WACHE: bekannte Geraete im Heimnetz (Namen, MAC)
  netzwerk/zustand.json          # NETZWERK_WACHE: letzte Befunde je Bereich
  radar/news.json                # MODELL_RADAR: Hersteller-Beitraege
  radar/stand.json               # MODELL_RADAR: Quellenstand, Wochenbericht
  radar/vorschlaege.json         # MODELL_RADAR: schon gemachte Vorschlaege
  radar/lokal_tests.json         # MODELL_RADAR R4: Probelaeufe lokaler Modelle
  skills_werkstatt/werkstatt.json      # SKILL_WERKSTATT: Ideen, Entwuerfe, Ergebnisse
  skills_werkstatt/rueckmeldungen.json # SKILL_WERKSTATT: Rueckmeldungen je Skill
  skills_werkstatt/radar.json          # SKILL_WERKSTATT: Skill-Radar (nur Ideen)
  orchestrator/state/luna_os_passkeys.json # LUNA-OS-Login: oeffentliche Passkey-Schluessel (Face ID)
)

mkdir -p "$DEST"
echo ">> [$(date '+%Y-%m-%d %H:%M:%S')] Backup ${NAS_SSH}:${NAS_PATH}  ->  ${DEST}"

REMOTE_LIST=""
for f in "${FILES[@]}"; do REMOTE_LIST="${REMOTE_LIST} ${f}"; done
ssh -n -o BatchMode=yes "$NAS_SSH" "cd ${NAS_PATH} && tar czf - \$(for f in ${REMOTE_LIST}; do [ -f \"\$f\" ] && echo \"\$f\"; done) 2>/dev/null" \
  | tar xzf - -C "$DEST" 2>/dev/null || true

# Buchhaltungs-Belege (PDF/Fotos/XRechnung, KUNDEN_FINANZEN Etappe 1): ganzer Ordner, Dateien werden nie
# geloescht -> Anzahl darf nur wachsen (Schrumpf-Check unten).
ssh -n -o BatchMode=yes "$NAS_SSH" "cd ${NAS_PATH} && [ -d buchhaltung/belege ] && tar czf - buchhaltung/belege 2>/dev/null" \
  | tar xzf - -C "$DEST" 2>/dev/null || true
BELEGE=$(find "$DEST/buchhaltung/belege" -type f 2>/dev/null | wc -l | tr -d ' ')
# Einwilligungen in Aufnahmen (EINWILLIGUNG_AUFNAHMEN E2): unterschriebene PDFs je Person -- nie geloescht, nur NAS + Backup
ssh -n -o BatchMode=yes "$NAS_SSH" "cd ${NAS_PATH} && [ -d einwilligungen/pdf ] && tar czf - einwilligungen/pdf 2>/dev/null" \
  | tar xzf - -C "$DEST" 2>/dev/null || true
# OFC_NACHRICHTEN N1: Anhaenge der Mitgliedermails (je Nachricht ein Ordner)
ssh -n -o BatchMode=yes "$NAS_SSH" "cd ${NAS_PATH} && [ -d fanclub/nachrichten/anhaenge ] && tar czf - fanclub/nachrichten/anhaenge 2>/dev/null" \
  | tar xzf - -C "$DEST" 2>/dev/null || true
# META_ZAHLEN MZ11: Staende je Beitrag/Story in Monatsdateien (append-only, nie geloescht -- Historie je Posting)
ssh -n -o BatchMode=yes "$NAS_SSH" "cd ${NAS_PATH} && [ -d meta_zahlen/beitraege ] && tar czf - meta_zahlen/beitraege 2>/dev/null" \
  | tar xzf - -C "$DEST" 2>/dev/null || true
# POSTINGS P2: Vorschaubilder je Beitrag/Video (je < 50 KB, nur einmal geladen, nie geloescht)
ssh -n -o BatchMode=yes "$NAS_SSH" "cd ${NAS_PATH} && [ -d meta_zahlen/bilder ] && tar czf - meta_zahlen/bilder 2>/dev/null" \
  | tar xzf - -C "$DEST" 2>/dev/null || true
# SKILL_WERKSTATT: freigegebene eigene Skills samt Versionen (nur NAS)
ssh -n -o BatchMode=yes "$NAS_SSH" "cd ${NAS_PATH} && [ -d skills_eigen ] && tar czf - skills_eigen 2>/dev/null" \
  | tar xzf - -C "$DEST" 2>/dev/null || true
# OFC_PORTAL MP3: offene (noch unbestaetigte/abgelaufene) Mitgliedsantraege -- kleine JSON-Dateien, nichts wird geloescht
ssh -n -o BatchMode=yes "$NAS_SSH" "cd ${NAS_PATH} && [ -d ofc_portal_daten/offen ] && tar czf - ofc_portal_daten/offen 2>/dev/null" \
  | tar xzf - -C "$DEST" 2>/dev/null || true
# KUNDENORDNER F1: Dateien fuer Kunden (auch grosse Videos) -- NICHT in jeden Zeitstempel-Stand (30 Kopien), sondern als
# fortlaufender Spiegel `$DEST_BASE/kundenordner/`: nur fehlende Dateien werden geholt (Namen tragen den Hash -> neue
# Inhalte = neue Namen). Auf der NAS geloeschte Dateien bleiben im Spiegel. rsync per SSH ist auf der NAS gesperrt -> tar.
SPIEGEL="${DEST_BASE}/kundenordner"
mkdir -p "$SPIEGEL"
ssh -n -o BatchMode=yes "$NAS_SSH" "cd ${NAS_PATH} && [ -d kundenordner ] && find kundenordner -type f -not -path '*/.upload/*' -printf '%s %P\n'" 2>/dev/null \
  | while read -r groesse pfad; do
      [ -f "$SPIEGEL/$pfad" ] && [ "$(stat -c %s "$SPIEGEL/$pfad")" = "$groesse" ] || printf '%s\n' "$pfad"
    done > "${DEST_BASE}/.kundenordner-neu"
if [ -s "${DEST_BASE}/.kundenordner-neu" ]; then
  ssh -o BatchMode=yes "$NAS_SSH" "cd ${NAS_PATH}/kundenordner && tar cf - -T -" < "${DEST_BASE}/.kundenordner-neu" 2>/dev/null \
    | tar xf - -C "$SPIEGEL" 2>/dev/null || true
fi
echo ">> Kundenordner-Spiegel: $(wc -l < "${DEST_BASE}/.kundenordner-neu" | tr -d ' ') neue Datei(en)."
rm -f "${DEST_BASE}/.kundenordner-neu"
# NACHTLAUF N3 (CEO 2026-12-07 „Backup ja“): Reel-Archiv je Datum (`reel_work/outbox/<Datum>/` mit Video, Metadaten,
# Kontaktbogen) als fortlaufender Spiegel `$DEST_BASE/reel_archiv/` -- wie die Kundenordner nur fehlende/geaenderte Dateien.
# Hebt die Ausnahme „Reel-Videos nicht ins Backup“ (CEO 2026-09-25) fuer das Archiv auf; die Freigabe-Ablage bleibt draussen.
REEL_SPIEGEL="${DEST_BASE}/reel_archiv"
mkdir -p "$REEL_SPIEGEL"
ssh -n -o BatchMode=yes "$NAS_SSH" "cd ${NAS_PATH} && [ -d reel_work/outbox ] && find reel_work/outbox -type f -printf '%s %P\n'" 2>/dev/null \
  | while read -r groesse pfad; do
      [ -f "$REEL_SPIEGEL/$pfad" ] && [ "$(stat -c %s "$REEL_SPIEGEL/$pfad")" = "$groesse" ] || printf '%s\n' "$pfad"
    done > "${DEST_BASE}/.reel-neu"
if [ -s "${DEST_BASE}/.reel-neu" ]; then
  ssh -o BatchMode=yes "$NAS_SSH" "cd ${NAS_PATH}/reel_work/outbox && tar cf - -T -" < "${DEST_BASE}/.reel-neu" 2>/dev/null \
    | tar xf - -C "$REEL_SPIEGEL" 2>/dev/null || true
fi
echo ">> Reel-Archiv-Spiegel: $(wc -l < "${DEST_BASE}/.reel-neu" | tr -d ' ') neue Datei(en)."
rm -f "${DEST_BASE}/.reel-neu"

FILES_OK=$(find "$DEST" -type f -name '*.jsonl' 2>/dev/null | wc -l | tr -d ' ')
LINES=$(find "$DEST" -type f -name '*.jsonl' -exec cat {} + 2>/dev/null | wc -l | tr -d ' ')
echo ">> ${FILES_OK} Stores, ${LINES} Events, ${BELEGE} Belege gesichert."

# --- Fehlschlag laut machen (2026-09-25) ------------------------------------------------------------------
# Frueher: NAS nicht erreichbar -> leerer Ordner, Exit 0 -- und die Aufbewahrung unten loeschte TROTZDEM den
# aeltesten GUTEN Stand. Dreissig Naechte ohne NAS haetten jede echte Kopie still vernichtet.
# Jetzt: leerer Lauf ODER geschrumpfte Historie (die Stores sind append-only) -> nichts rotieren, melden, Exit 1.
melde() {
  echo ">> FEHLER: $1" >&2
  [ "${BACKUP_MELDEN:-1}" = "0" ] && return 0
  local envf tok chat
  envf="$(cd "$(dirname "$0")/.." 2>/dev/null && pwd)/orchestrator/.env"
  [ -f "$envf" ] || return 0
  tok=$(grep -E '^TELEGRAM_BOT_TOKEN=' "$envf" | cut -d= -f2-)
  chat=$(grep -E '^TELEGRAM_ALLOWED_CHAT_ID=' "$envf" | cut -d= -f2-)
  { [ -n "$tok" ] && [ -n "$chat" ]; } || return 0
  curl -s -m 15 -o /dev/null "https://api.telegram.org/bot${tok}/sendMessage" \
    --data-urlencode "chat_id=${chat}" --data-urlencode "text=💾 NAS-Backup ($(hostname)): $1" || true
}
PREV=$(cd "$DEST_BASE" && ls -1d 20*/ 2>/dev/null | sort | grep -vx "${STAMP}/" | tail -1)
PREV_LINES=0
[ -n "$PREV" ] && PREV_LINES=$(find "$DEST_BASE/$PREV" -type f -name '*.jsonl' -exec cat {} + 2>/dev/null | wc -l | tr -d ' ')
if [ "$FILES_OK" -eq 0 ]; then
  rm -rf -- "${DEST_BASE:?}/${STAMP:?}"
  melde "kein einziger Store gesichert (NAS erreichbar?). Alte Backups bleiben unangetastet."
  exit 1
fi
PREV_BELEGE=0
[ -n "$PREV" ] && PREV_BELEGE=$(find "$DEST_BASE/$PREV/buchhaltung/belege" -type f 2>/dev/null | wc -l | tr -d ' ')
if [ "$BELEGE" -lt "$PREV_BELEGE" ]; then
  melde "Buchhaltungs-Belege geschrumpft (${BELEGE} statt ${PREV_BELEGE}) - Belege duerfen nie verschwinden. Nichts rotiert, alle Staende bleiben."
  exit 1
fi
if [ "$LINES" -lt "$PREV_LINES" ]; then
  melde "Historie geschrumpft (${LINES} statt ${PREV_LINES} Events) - append-only verletzt oder Abruf unvollstaendig. Nichts rotiert, alle Staende bleiben."
  exit 1
fi

# Aufbewahrung: die NEUESTE Kopie enthaelt die KOMPLETTE append-only-Historie -> aeltere Snapshots sind
# redundant. Wir behalten die letzten KEEP Backups (kein Datenverlust, kein unbegrenztes Wachstum).
KEEP="${BACKUP_KEEP:-30}"
cd "$DEST_BASE" || exit 0
COUNT=$(ls -1d */ 2>/dev/null | wc -l | tr -d ' ')
if [ "$COUNT" -gt "$KEEP" ]; then
  ls -1d */ | sort | head -n "$((COUNT - KEEP))" | xargs rm -rf
  echo ">> Aufbewahrung: aelteste $((COUNT - KEEP)) Backups entfernt (behalten: ${KEEP}; neuestes hat die volle Historie)."
fi
