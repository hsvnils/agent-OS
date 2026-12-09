"""YouTube-Zugang fuer LUNA (SOCIAL_ZAHLEN_NETZ N6c, CEO-Freigabe N6b 2026-12-08) -- auf dem MACO470, ohne Werte anzuzeigen.

Liest GOOGLE_OAUTH_CLIENT_ID/SECRET (Google-Projekt „LUNA“) aus orchestrator/.env und zeigt einen Google-Link. Der CEO
oeffnet ihn im Browser auf dem MACO470, meldet sich mit dem **Inhaber-Konto des YouTube-Kanals** an und stimmt den drei
Lese-Rechten zu (Analytics, Einnahmen, Videoliste -- `orchestrator/core/youtube_zahlen.SCOPES`). Danach:
- Wirkung pruefen: Kanal abrufen (muss der erwartete Kanal sein) und einen echten Analytics-Bericht der letzten 7 Tage;
- alte .env nach ~/env-backups/ sichern;
- Token als `YOUTUBE_OAUTH_REFRESH_TOKEN` in die .env des MACO470 und der NAS schreiben (eigener Schluessel, LUNAs
  Gmail-/Kalender-Zugang bleibt unberuehrt; Token nur ueber stdin, nie als Argument oder Ausgabe).

Nutzung:  .venv/bin/python deploy/youtube_oauth.py [--port 8799] [--ohne-nas]
          .venv/bin/python deploy/youtube_oauth.py --nur-nas   (Token aus der MACO470-.env auf die NAS uebertragen)
Widerruf: myaccount.google.com/permissions -> „LUNA“ entfernen.
"""
from __future__ import annotations

import argparse
import base64
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from orchestrator.core.youtube_zahlen import SCOPES, TOKEN_SCHLUESSEL  # noqa: E402

ENV = ROOT / "orchestrator" / ".env"
# UMBENENNUNG U2: Ordner auf der NAS selbst finden (`LUNA-OS` zuerst, sonst `ki-unternehmen`)
NAS_ENVS = ("/volume1/docker/LUNA-OS/orchestrator/.env", "/volume1/docker/ki-unternehmen/orchestrator/.env")
KANAL = "UCnVtM0CzbXtyh2YLzChHeMw"          # oeffentliche ID des Kanals „Hanserautisch“ (CEO 2026-12-08)


def nas_skript(schluessel: str) -> str:
    """Laeuft auf der NAS (Host-Python): ersetzt bzw. ergaenzt genau eine Zeile, Token kommt ueber stdin."""
    return f"""
import sys, os
p = next(x for x in {NAS_ENVS!r} if os.path.exists(x))
tok = sys.stdin.read().strip()
z = open(p, encoding="utf-8").read().splitlines()
n = [f"{schluessel}=" + tok if l.startswith("{schluessel}=") else l for l in z]
if not any(l.startswith("{schluessel}=") for l in z):
    n.append("{schluessel}=" + tok)
tmp = p + ".neu"
open(tmp, "w", encoding="utf-8").write("\\n".join(n) + "\\n")
os.chmod(tmp, os.stat(p).st_mode)
os.replace(tmp, p)
print("NAS-.env aktualisiert ({schluessel})")
"""


def env_wert(name: str, pfad: Path = ENV) -> str:
    for z in pfad.read_text(encoding="utf-8").splitlines():
        if z.startswith(name + "="):
            return z.split("=", 1)[1].strip()
    return ""


def env_setzen(tok: str, pfad: Path = ENV) -> None:
    z = pfad.read_text(encoding="utf-8").splitlines()
    n = [f"{TOKEN_SCHLUESSEL}={tok}" if l.startswith(TOKEN_SCHLUESSEL + "=") else l for l in z]
    if not any(l.startswith(TOKEN_SCHLUESSEL + "=") for l in z):
        n.append(f"{TOKEN_SCHLUESSEL}={tok}")
    tmp = pfad.with_name(".env.neu")
    tmp.write_text("\n".join(n) + "\n", encoding="utf-8")
    shutil.copymode(pfad, tmp)
    tmp.replace(pfad)


def nas_setzen(tok: str) -> bool:
    code = base64.b64encode(nas_skript(TOKEN_SCHLUESSEL).encode()).decode()
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "luna-nas",
                        f"python3 -c \"import base64;exec(base64.b64decode('{code}'))\""],
                       input=tok, text=True, capture_output=True, timeout=60)
    print(r.stdout.strip() or f"FEHLER NAS: {r.stderr.strip()[:200]}")
    return r.returncode == 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8799)
    ap.add_argument("--ohne-nas", action="store_true")
    ap.add_argument("--nur-nas", action="store_true")
    ap.add_argument("--kanal", default=KANAL, help="Nur diesen Kanal akzeptieren")
    a = ap.parse_args()
    if a.nur_nas:
        tok = env_wert(TOKEN_SCHLUESSEL)
        return 0 if tok and nas_setzen(tok) else 1
    cid, sec = env_wert("GOOGLE_OAUTH_CLIENT_ID"), env_wert("GOOGLE_OAUTH_CLIENT_SECRET")
    if not cid or not sec:
        print("FEHLER: GOOGLE_OAUTH_CLIENT_ID/SECRET fehlen in orchestrator/.env")
        return 1
    from google_auth_oauthlib.flow import InstalledAppFlow
    konfig = {"installed": {"client_id": cid, "client_secret": sec, "redirect_uris": ["http://localhost"],
                            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                            "token_uri": "https://oauth2.googleapis.com/token"}}
    flow = InstalledAppFlow.from_client_config(konfig, SCOPES)
    print("Gleich erscheint ein Link. Im Browser auf dem MACO470 oeffnen und mit dem INHABER-Konto des YouTube-Kanals "
          "anmelden. Hinweis „App nicht ueberprueft“: Erweitert -> Weiter zu LUNA.")
    creds = flow.run_local_server(host="localhost", port=a.port, open_browser=False, prompt="consent",
                                  authorization_prompt_message="LINK: {url}",
                                  success_message="Fertig -- LUNA hat den YouTube-Lesezugang. Fenster kann zu.")
    if not creds.refresh_token:
        print("FEHLER: kein Refresh-Token erhalten (Zugriff neu zustimmen).")
        return 1
    fehlend = [s for s in SCOPES if s not in (creds.scopes or [])]
    if fehlend:
        print(f"ABBRUCH: nicht alle Rechte erteilt ({', '.join(s.rsplit('/', 1)[-1] for s in fehlend)}) -- nichts geaendert. "
              "Bitte erneut starten und alle Haken setzen.")
        return 2
    from googleapiclient.discovery import build
    k = build("youtube", "v3", credentials=creds, cache_discovery=False).channels().list(
        part="snippet", mine=True).execute()
    kanal = ((k.get("items") or [{}])[0])
    print(f"Kanal: {kanal.get('snippet', {}).get('title', '?')} ({kanal.get('id', '?')})")
    if a.kanal and kanal.get("id") != a.kanal:
        print("ABBRUCH: das ist nicht der erwartete Kanal -- nichts geaendert. Bitte mit dem Inhaber-Konto erneut bestaetigen.")
        return 2
    gestern = date.today() - timedelta(days=1)
    r = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False).reports().query(
        ids="channel==MINE", startDate=(gestern - timedelta(days=6)).isoformat(), endDate=gestern.isoformat(),
        metrics="views", dimensions="day").execute()
    print(f"Test: Analytics-Bericht ok ({len(r.get('rows') or [])} Tage)")
    ziel = Path.home() / "env-backups" / f"orchestrator.env.{datetime.now():%Y%m%d-%H%M%S}.vor-youtube"
    ziel.parent.mkdir(exist_ok=True)
    shutil.copy2(ENV, ziel)
    ziel.chmod(0o600)
    env_setzen(creds.refresh_token)
    print(f"MACO470-.env aktualisiert (Sicherung: {ziel})")
    if not a.ohne_nas and not nas_setzen(creds.refresh_token):
        return 1
    print("Fertig. Jetzt die NAS-Container neu erstellen (neuer Schluessel -> force-recreate), dann holt LUNA die Historie.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
