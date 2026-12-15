"""TikTok-Zugang fuer LUNA (SOCIAL_ZAHLEN_NETZ N6e, CEO-Go 2026-12-14, Weg A) -- auf dem MACO470, ohne Werte anzuzeigen.

Vorher (CEO, einmalig): developers.tiktok.com -> „Manage apps“ -> App anlegen (Name „LUNA-OS“), Plattform **Desktop**,
Produkte **Login Kit** und **Display API** hinzufuegen, Scopes `user.info.basic`, `user.info.stats`, `video.list`,
Redirect-URI `http://localhost:8798/callback/`. Zum Testen ohne Pruefung: Sandbox anlegen und das eigene TikTok-Konto als
„Target User“ eintragen; sonst „Submit for review“.

Ablauf:
- fragt Client Key und Client Secret ab, falls noch nicht in orchestrator/.env (Eingabe des Secrets verdeckt);
- zeigt einen TikTok-Link (PKCE: Challenge = hex(SHA-256(Verifier)), wie TikTok es fuer Desktop verlangt): im Browser auf
  dem MACO470 oeffnen, mit dem eigenen TikTok-Konto anmelden, zustimmen;
- prueft: alle drei Rechte erteilt, Profil mit Follower-Zahl abrufbar;
- alte .env nach ~/env-backups/ sichern, dann `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REFRESH_TOKEN` in die .env
  des MACO470 und der NAS schreiben (Werte nur ueber stdin, nie als Argument oder Ausgabe).

Nutzung:  .venv/bin/python deploy/tiktok_oauth.py [--port 8798] [--ohne-nas]
Widerruf: TikTok-App -> Einstellungen und Datenschutz -> Sicherheit -> Apps und Dienste -> „LUNA-OS“ entfernen.
"""
from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import http.server
import json
import secrets
import shutil
import subprocess
import sys
import urllib.parse
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from orchestrator.core.tiktok_zahlen import SCOPES, USER_FELDER  # noqa: E402
from orchestrator.core.twitch_zahlen import _http  # noqa: E402

ENV = ROOT / "orchestrator" / ".env"
NAS_ENVS = ("/volume1/docker/LUNA-OS/orchestrator/.env", "/volume1/docker/ki-unternehmen/orchestrator/.env")


def pkce() -> tuple[str, str]:
    """TikTok Desktop: Verifier 43-128 Zeichen aus [A-Za-z0-9-._~], Challenge = hex(SHA-256(Verifier)) (nicht base64url)."""
    v = secrets.token_urlsafe(64)[:96]
    return v, hashlib.sha256(v.encode("ascii")).hexdigest()


def env_wert(name: str, pfad: Path = ENV) -> str:
    for z in pfad.read_text(encoding="utf-8").splitlines():
        if z.startswith(name + "="):
            return z.split("=", 1)[1].strip()
    return ""


def zeilen_setzen(text: str, werte: dict) -> str:
    """Ersetzt bzw. ergaenzt genau die Zeilen `NAME=` der uebergebenen Schluessel; alles andere bleibt."""
    z = text.splitlines()
    n = [f"{l.split('=', 1)[0]}={werte[l.split('=', 1)[0]]}" if "=" in l and l.split("=", 1)[0] in werte else l for l in z]
    n += [f"{k}={v}" for k, v in werte.items() if not any(l.startswith(k + "=") for l in z)]
    return "\n".join(n) + "\n"


def env_setzen(werte: dict, pfad: Path = ENV) -> None:
    tmp = pfad.with_name(".env.neu")
    tmp.write_text(zeilen_setzen(pfad.read_text(encoding="utf-8"), werte), encoding="utf-8")
    shutil.copymode(pfad, tmp)
    tmp.replace(pfad)


def nas_skript() -> str:
    return f"""
import sys, os, json
p = next(x for x in {NAS_ENVS!r} if os.path.exists(x))
werte = json.loads(sys.stdin.read())
z = open(p, encoding="utf-8").read().splitlines()
n = [k + "=" + werte[k] if "=" in l and (k := l.split("=", 1)[0]) in werte else l for l in z]
n += [k + "=" + v for k, v in werte.items() if not any(l.startswith(k + "=") for l in z)]
tmp = p + ".neu"
open(tmp, "w", encoding="utf-8").write("\\n".join(n) + "\\n")
os.chmod(tmp, os.stat(p).st_mode)
os.replace(tmp, p)
print("NAS-.env aktualisiert (" + ", ".join(sorted(werte)) + ")")
"""


def nas_setzen(werte: dict) -> bool:
    code = base64.b64encode(nas_skript().encode()).decode()
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "luna-nas",
                        f"python3 -c \"import base64;exec(base64.b64decode('{code}'))\""],
                       input=json.dumps(werte), text=True, capture_output=True, timeout=60)
    print(r.stdout.strip() or f"FEHLER NAS: {r.stderr.strip()[:200]}")
    return r.returncode == 0


def code_abwarten(port: int, state: str) -> str:
    """Lokaler Empfang der TikTok-Weiterleitung (nur localhost, Pfad /callback/) -> Autorisierungs-Code oder ''."""
    ergebnis = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            q = urllib.parse.parse_qs(u.query)
            ok = u.path.rstrip("/") == "/callback" and q.get("state", [""])[0] == state and q.get("code")
            if ok:
                ergebnis["code"] = q["code"][0]
            elif u.path.rstrip("/") == "/callback":
                ergebnis["ende"] = True                       # Ablehnung/Fehler von TikTok -> nicht weiter warten
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(("Fertig -- zurueck ins Terminal." if ok else "Abgebrochen oder falscher Aufruf.").encode())

        def log_message(self, *a):
            pass

    with http.server.HTTPServer(("localhost", port), H) as s:
        for _ in range(10):                                  # z. B. /favicon.ico vorher ignorieren
            s.handle_request()
            if "code" in ergebnis or ergebnis.get("ende"):
                break
    return ergebnis.get("code", "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8798)
    ap.add_argument("--ohne-nas", action="store_true")
    a = ap.parse_args()
    key = env_wert("TIKTOK_CLIENT_KEY") or input("TikTok Client Key: ").strip()
    sec = env_wert("TIKTOK_CLIENT_SECRET") or getpass.getpass("TikTok Client Secret (Eingabe unsichtbar): ").strip()
    if not key or not sec:
        print("FEHLER: Client Key oder Secret fehlt.")
        return 1
    redirect, state = f"http://localhost:{a.port}/callback/", secrets.token_urlsafe(16)
    verifier, challenge = pkce()
    url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode(
        {"client_key": key, "response_type": "code", "scope": ",".join(SCOPES), "redirect_uri": redirect, "state": state,
         "code_challenge": challenge, "code_challenge_method": "S256"})
    print(f"Diesen Link im Browser auf dem MACO470 oeffnen, mit dem eigenen TikTok-Konto anmelden und zustimmen:\nLINK: {url}")
    code = code_abwarten(a.port, state)
    if not code:
        print("ABBRUCH: keine Zustimmung erhalten -- nichts geaendert.")
        return 2
    st, tok = _http("POST", "https://open.tiktokapis.com/v2/oauth/token/", {"Content-Type": "application/x-www-form-urlencoded"},
                    urllib.parse.urlencode({"client_key": key, "client_secret": sec, "code": code, "grant_type": "authorization_code",
                                            "redirect_uri": redirect, "code_verifier": verifier}).encode())
    if st != 200 or not tok.get("refresh_token"):
        print(f"FEHLER: Token-Tausch abgelehnt (HTTP {st}, {str(tok.get('error') or '')[:60]}) -- Key/Secret und Redirect-URI pruefen.")
        return 1
    fehlend = [s for s in SCOPES if s not in str(tok.get("scope") or "").split(",")]
    if fehlend:
        print(f"ABBRUCH: Rechte fehlen ({', '.join(fehlend)}) -- nichts geaendert. Bitte erneut starten und allen zustimmen.")
        return 2
    st, u = _http("GET", "https://open.tiktokapis.com/v2/user/info/?" + urllib.parse.urlencode({"fields": USER_FELDER}),
                  {"Authorization": f"Bearer {tok['access_token']}"})
    user = (u.get("data") or {}).get("user") or {}
    if st != 200 or not isinstance(user.get("follower_count"), int):
        print(f"ABBRUCH: Profil-Abfrage fehlgeschlagen (HTTP {st}) -- nichts geaendert.")
        return 2
    print(f"Konto: {user.get('display_name', '?')} -- Test: Profil ok ({user['follower_count']} Follower)")
    ziel = Path.home() / "env-backups" / f"orchestrator.env.{datetime.now():%Y%m%d-%H%M%S}.vor-tiktok"
    ziel.parent.mkdir(exist_ok=True)
    shutil.copy2(ENV, ziel)
    ziel.chmod(0o600)
    werte = {"TIKTOK_CLIENT_KEY": key, "TIKTOK_CLIENT_SECRET": sec, "TIKTOK_REFRESH_TOKEN": tok["refresh_token"]}
    env_setzen(werte)
    print(f"MACO470-.env aktualisiert (Sicherung: {ziel})")
    if not a.ohne_nas and not nas_setzen(werte):
        return 1
    print("Fertig. Jetzt den Telegram-Container neu erstellen (neue Schluessel -> force-recreate), dann sichert LUNA TikTok.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
