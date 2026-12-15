#!/usr/bin/env bash
#
# sync-to-nas.sh -- Code-Sync Mac -> Synology DS923+ (LUNA 24/7).
#
# Schiebt NUR den Code vom Mac auf die NAS (tar-over-ssh) und startet danach den
# Telegram-Container neu. Die LIVE-DATEN auf der NAS (Produktions-Datenquelle)
# werden bewusst NICHT angefasst: sie sind aus dem tar-Archiv ausgeschlossen, also
# nie im Transfer enthalten -> koennen nicht ueberschrieben werden. Es wird auch
# nichts geloescht (tar entpackt nur, loescht keine NAS-only-Dateien/Worktrees).
# LUNA schreibt auf der NAS live Changelog/Antraege/Memory/Budget; diese duerfen
# nie vom Mac ueberschrieben werden.
#
# Warum tar-over-ssh statt rsync? macOS liefert "openrsync", das die Remote-Shell
# (-e / RSYNC_RSH / ~/.ssh/config) nicht zuverlaessig fuer Key-Auth nutzt. tar-over-ssh
# nutzt das normale ssh (Key via ~/.ssh/config: Host luna-nas) und braucht keine
# Zusatz-Tools. Bei kleinem Repo (Code ohne .venv/.git) ist das schnell genug.
#
# Voraussetzungen:
#   - SSH-Key ~/.ssh/luna_nas + Eintrag in ~/.ssh/config (Host luna-nas -> NAS, IdentityFile)
#   - tar auf Mac (bsdtar) und NAS (GNU tar) vorhanden
#   - docker auf der NAS nur per sudo erreichbar (Daemon-Socket gehoert root)
#
# Nutzung:
#   deploy/sync-to-nas.sh                 # Code syncen + Container neu starten (restart)
#   deploy/sync-to-nas.sh --build         # Code syncen + Image neu bauen (bei Dep-Aenderung)
#   deploy/sync-to-nas.sh --no-restart    # nur Code syncen, Container nicht anfassen
#   deploy/sync-to-nas.sh --dry-run       # nur lokal anzeigen, welche Dateien ins tar kaemen
#
# Das NAS-sudo-Passwort wird zur Laufzeit abgefragt (read -s) oder aus der
# Umgebungsvariable NAS_SUDO_PW gelesen -- es steht NIE im Repo.
#
set -euo pipefail

# --- Konfiguration --------------------------------------------------------
NAS_SSH="luna-nas"                              # Alias aus ~/.ssh/config (Key + User + Host)
# UMBENENNUNG U2 (CEO 2026-12-09): Ordner auf der NAS selbst finden -- `LUNA-OS` zuerst, sonst `ki-unternehmen`
# (gilt vor und nach dem Umzug; ueberschreibbar mit NAS_PATH=...).
nas_ordner() {
  ssh -n -o BatchMode=yes -o ConnectTimeout=10 "$NAS_SSH" \
    'for d in /volume1/docker/LUNA-OS /volume1/docker/ki-unternehmen; do if [ -d "$d/orchestrator" ] || [ -f "$d/antraege/log.jsonl" ]; then echo "$d"; break; fi; done' 2>/dev/null | head -1
}
NAS_PATH="${NAS_PATH:-$(nas_ordner)}"
NAS_PATH="${NAS_PATH:-/volume1/docker/ki-unternehmen}"
DOCKER="/usr/local/bin/docker"

# Repo-Root = Eltern-Ordner dieses Skripts (deploy/..).
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

# --- Schutzliste: diese Pfade kommen NICHT ins tar-Archiv ------------------
# (Live-Daten der NAS-Produktion + lokale Artefakte/Secrets/Caches.)
TAR_EXCLUDES=(
  # --- NAS-Live-Daten (Produktions-Datenquelle, LUNA schreibt sie live) ---
  --exclude='./orchestrator/.env'
  --exclude='./orchestrator/.env.*'   # Varianten/Backups (auch .env.example -- liest zur Laufzeit niemand)
  --exclude='./.env.*'
  --exclude='./.env'
  --exclude='./orchestrator/state'
  --exclude='./lieferungen'           # Etappe 30: gelieferte Videos/Bilder (nur NAS, kein Backup laut CEO)
  --exclude='./kundenordner'          # KUNDENORDNER F1: Dateien fuer Kunden (nur NAS, Backup als Spiegel)
  --exclude='./sicherheit'            # PROMPT_INJECTION_SCHUTZ I4: Injection-Protokoll (nur NAS + Backup)
  --exclude='./todos'                 # TODOS_ROADMAP: eigene To-dos des CEO (nur NAS + Backup)
  --exclude='./reichweite'            # MONETARISIERUNG M3: Follower/Reichweiten je Plattform (nur NAS + Backup)
  --exclude='./meta_zahlen'           # META_ZAHLEN MZ1: Tageswerte der Facebook-Seite (nur NAS + Backup)
  --exclude='./twitch'                # SOCIAL_ZAHLEN_NETZ N7: Twitch-Messungen + Token (nur NAS)
  --exclude='./tiktok'                # SOCIAL_ZAHLEN_NETZ N6e: TikTok-Token (nur NAS)
  --exclude='./fanclub'               # OFC_ROADMAP O1: Fanclub-Speicher (nur NAS + Backup)
  --exclude='./app_kennzahlen'        # APP_KENNZAHLEN: Archiv der App-Kennzahlen (nur NAS + Backup)
  --exclude='./regeln'                # JARVIS J7: feste Regeln des CEO fuer LUNA (nur NAS + Backup)
  --exclude='./gedaechtnis'           # JARVIS J8: Suchverzeichnis der Bedeutungssuche (abgeleitet, nur NAS)
  --exclude='./wochenplan'            # JARVIS J9: Wochenplanung (nur NAS + Backup)
  --exclude='./mail_auftraege'        # Auftrag per weitergeleiteter Mail (nur NAS + Backup)
  --exclude='./netz_queue'            # NETZ_AGENT Q1: Warteschlange des Netz-Agenten (nur NAS)
  --exclude='./ofc_portal_daten'      # OFC_PORTAL MP3: Formular-Auftraege, offene Antraege, Auszug (nur NAS + Backup)
  --exclude='./sprache'               # JARVIS J2b: Sprachauftraege + MP3 der lokalen LUNA-Stimme (nur NAS)
  --exclude='./netz_agent/.env'       # NETZ_AGENT Q1: eigener Brave-Schluessel des Netz-Agenten (nur NAS)
  --exclude='./ig_inbox'
  --exclude='./reel_freigabe'
  --exclude='./reel_work'

  --exclude='./projekt_changelog.md'
  --exclude='./finance/budget.md'
  --exclude='./finance/kosten-log.jsonl'
  --exclude='./orchestrator/memory/log.jsonl'
  --exclude='./orchestrator/memory/log_dryrun.jsonl'
  --exclude='./antraege/log.jsonl'
  --exclude='./antraege/log_dryrun.jsonl'
  --exclude='./research/log.jsonl'
  --exclude='./watch/log.jsonl'
  --exclude='./notifications/log.jsonl'
  --exclude='./agenda/log.jsonl'
  --exclude='./aktivitaet/log.jsonl'
  --exclude='./brain/log.jsonl'
  --exclude='./trajektorien/log.jsonl'
  --exclude='./social/log.jsonl'
  --exclude='./investment/log.jsonl'
  --exclude='./investment/features.jsonl'
  --exclude='./approvals/log.jsonl'
  --exclude='./cutter_ops'          # Job-Cache + Worker-Herzschlag (schreibt die Web-App auf der NAS)
  --exclude='./entwicklung'
  --exclude='./crm'                 # CRM-Store + Sync-Cursor (Live-Daten, 2026-09-25 nachgezogen, BF-03)
  --exclude='./content_ops'         # Content-Caches (schreibt die Web-App auf der NAS)
  --exclude='./buchhaltung'         # Buchhaltung: Hash-Kette + Belege (GoBD, nie ueberschreiben)
  --exclude='./einwilligungen'      # Einwilligungen in Aufnahmen (Personendaten + unterschriebene PDFs, nur NAS)
  --exclude='./akquise'             # Akquise-Ideen (PARTNERLISTE P1, Live-Daten, nicht in der Kette)
  --exclude='./netzwerk'            # Netzwerk-Wache: Geraeteliste + Befunde (Live-Daten, nur NAS)
  --exclude='./radar'               # Modell-Radar: Hersteller-News, AA-Cache, Vorschlaege (Live-Daten)
  --exclude='./skills_werkstatt'    # Skill-Werkstatt: Ideen, Entwuerfe, Rueckmeldungen (Live-Daten)
  --exclude='./skills_eigen'        # freigegebene eigene Skills (nur NAS, nie ueberschreiben)
  --exclude='./nutzung'             # Nutzungs-Log (Leistungsbericht)
  --exclude='./agenten_nutzung'     # Fachagenten-Anfragen (AGENTEN_AUSBAU A1, Live-Daten)
  --exclude='./backoffice/log.jsonl'  # Backoffice-Auftraege (Live-Daten; der Code-Ordner backoffice/ wird deployt)
  --exclude='./orchestrator/channels/voice/selected_voice.json'
  # --- Mac-Altlasten, die nie auf die NAS gehoeren (Aufraeumen 2026-09-29) ---
  --exclude='._*'                   # AppleDouble-Metadateien (macOS-tar)
  --exclude='.DS_Store'
  --exclude='.obsidian'             # Obsidian-Einstellungen (vault/ schreibt LUNA selbst)
  --exclude='./mac/LunaOrb/.build'  # Swift-Build-Cache des Mac-Orbs (431 MB)
  --exclude='*.app'                 # gebaute Mac-Apps
  # --- Git + virtuelle Umgebungen + Worktrees ---
  --exclude='./.git'
  --exclude='./.venv'
  --exclude='./venv'
  --exclude='./.worktrees'
  # --- Caches / Build / Logs / OS-Muell ---
  --exclude='*__pycache__*'
  --exclude='*.pyc'
  --exclude='*.egg-info'
  --exclude='./.pytest_cache'
  --exclude='./orchestrator/logs'
  --exclude='*.log'
  --exclude='./.xmind-build'
  --exclude='*.DS_Store'
)

# --- Argumente ------------------------------------------------------------
DO_BUILD=0
DO_RESTART=1
DRY_RUN=0
for arg in "$@"; do
  case "$arg" in
    --build)      DO_BUILD=1 ;;
    --no-restart) DO_RESTART=0 ;;
    --dry-run)    DRY_RUN=1 ;;
    -h|--help)    grep '^#' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Unbekanntes Argument: $arg" >&2; exit 2 ;;
  esac
done

# --no-mac-metadata gibt es NUR bei bsdtar (macOS). GNU tar (Linux/WSL, z. B. MACO470) kennt die Option
# nicht und bricht ab ("tar: Child returned status 1") -- aufgefallen beim ersten Deploy vom MACO470.
TAR_MAC_OPT=()
tar --version 2>/dev/null | grep -q bsdtar && TAR_MAC_OPT=(--no-mac-metadata)

# --- Dry-Run: nur lokal listen, was ins tar kaeme --------------------------
if [[ "$DRY_RUN" == "1" ]]; then
  echo ">> DRY-RUN -- Dateien, die uebertragen wuerden (NAS wird NICHT angefasst):"
  tar czf - ${TAR_MAC_OPT[@]+"${TAR_MAC_OPT[@]}"} "${TAR_EXCLUDES[@]}" -C "$REPO_ROOT" . | tar tzf - | sort
  echo ">> DRY-RUN Ende."
  exit 0
fi

# --- Code-Sync per tar-over-ssh -------------------------------------------
echo ">> Code-Sync  ${REPO_ROOT}  ->  ${NAS_SSH}:${NAS_PATH}"
# tar entpackt auf der NAS NUR die im Archiv enthaltenen (Code-)Dateien; Live-Daten
# fehlen im Archiv -> bleiben unberuehrt. Nichts wird geloescht.
# --no-mac-metadata: keine macOS-xattrs ins Archiv (sonst harmlose tar-Warnungen auf der NAS).
tar czf - ${TAR_MAC_OPT[@]+"${TAR_MAC_OPT[@]}"} "${TAR_EXCLUDES[@]}" -C "$REPO_ROOT" . \
  | ssh "$NAS_SSH" "tar xzf - -C ${NAS_PATH}"
echo ">> Code-Sync fertig."

if [[ "$DO_RESTART" == "0" ]]; then
  echo ">> --no-restart: Container nicht angefasst."
  exit 0
fi

# --- Container auf der NAS neu starten (braucht sudo) ----------------------
if [[ -n "${NAS_SUDO_PW:-}" ]]; then
  PW="$NAS_SUDO_PW"
else
  read -rs -p "NAS-sudo-Passwort (fuer Docker-Neustart): " PW; echo
fi

if [[ "$DO_BUILD" == "1" ]]; then
  echo ">> Image neu bauen + Container starten (docker compose up -d --build)..."
  REMOTE="cd ${NAS_PATH}/deploy && ${DOCKER} compose up -d --build"
else
  echo ">> Container neu starten (docker compose restart)..."
  REMOTE="cd ${NAS_PATH}/deploy && ${DOCKER} compose restart"
fi

# Passwort via stdin an sudo -S (nicht als Argument -> nicht in ps sichtbar).
printf '%s\n' "$PW" | ssh "$NAS_SSH" "sudo -S -p '' sh -c '${REMOTE}'"

echo ">> Status:"
printf '%s\n' "$PW" | ssh "$NAS_SSH" \
  "sudo -S -p '' ${DOCKER} ps --filter name=luna-telegram --format 'table {{.Names}}\t{{.Status}}'" 2>/dev/null || true
echo ">> Fertig."
