"""LUNA-OS -- Web-Arbeitsoberflaeche (Phase 16) als Desktop-aehnliches Browser-OS.

FastAPI-Backend ueber den bestehenden Stores. Aktionen laufen ueber dieselben Store-Methoden wie
LUNA selbst (freigeben/ablehnen/...), also mit Changelog + CEO-Tor -- die UI ist nur der bequeme Weg.
Live-Updates per Server-Sent-Events (Datei-mtime-Erkennung). Keine Veroeffentlichung/kein Auto-Merge.

Start lokal:  python -m orchestrator.channels.web   (-> http://127.0.0.1:8765)
"""
import asyncio
import json
import os
import secrets
import time
import uuid
from datetime import datetime
from functools import partial
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles

from ...core.antraege import Antraege
from ...core.auftraege import ARTEN as AUFTRAG_ARTEN, AuftragStore, kurz_id
from ...core.sprachauftraege import SprachStore
from ...core.entwicklungs_roadmap import EntwicklungsRoadmap
from ...core.brain import Brain
from ...core.crm import CrmStore
from ...core.buchhaltung import Buchhaltung
from ...core.kunden import DubletteFehler, KundenStore
from ...core.angebote import AngebotStore, mail_lesen, mail_text as angebot_mail_text, preisliste_pdf
from ...core.katalog import Katalog
from ...core.beauftragung import AuftragBuch, auftrag_mail_text
from ...core.rechnungen import RechnungStore, rechnung_mail_text
from ...core import eingangsbelege as _eb
from ...core import belegblatt
from ...core.eigenbelege import EigenbelegStore
from ...core.finanzen import KATEGORIE_NAMEN, Finanzen, journal_csv
from ...core.ig_inbox import IgInboxStore
from ...core.content_store import (AIINTEL_FELDER, AIINTEL_RECS, ContentStore, CUTTER_FELDER, CUTTER_STATUSES,
                                   DRAFT_FELDER, DRAFT_STATUSES, IDEA_FELDER, IDEA_STATUSES, SOURCE_FELDER,
                                   TREND_FELDER, TREND_STATUSES)
from ...core.briefing import Agenda
from ...core.insights import Insights
from ...core.notifications import Notifications
from ...core.reel_store import ReelStore
from ...core.research_tickets import ResearchTickets
from ...core.team_auth import (MODULE, MODUL_LABELS, TeamAuth, erlaubte_apps, hat_modul, maschine_darf,
                                 modul_fuer_pfad)
from ...core.sitzungen import COOKIE, LAUFZEIT_TAGE, Sitzungen, geraet_aus
from ...core.passkeys import PasskeyFehler, Passkeys
from ...governance.changelog_tool import append_changelog

ROOT = Path(__file__).resolve().parents[3]
STATIC = Path(__file__).resolve().parent / "static"

_changelog = partial(append_changelog, ROOT / "projekt_changelog.md")
entwicklungs_roadmap = EntwicklungsRoadmap(ROOT / "entwicklung" / "roadmap.jsonl", changelog=_changelog)
antraege = Antraege(ROOT / "antraege" / "log.jsonl", changelog=_changelog,
                    on_freigabe=entwicklungs_roadmap.aufnehmen)
notifications = Notifications(ROOT / "notifications" / "log.jsonl")
research = ResearchTickets(ROOT / "research" / "log.jsonl", changelog=_changelog)
agenda = Agenda(ROOT / "agenda" / "log.jsonl")
backoffice = AuftragStore(ROOT / "backoffice" / "log.jsonl")   # FRONTDESK_BACKOFFICE_ROADMAP.md
sprache = SprachStore(ROOT / "sprache" / "log.jsonl")          # JARVIS_ALLTAG J2b: lokale LUNA-Stimme
brain = Brain(ROOT / "brain" / "log.jsonl")


def _crm_projektor():
    """Write-Through-Projektor nach Supabase, sobald SUPABASE_URL + SERVICE_ROLE_KEY da sind (sonst None ->
    rein lokal). Liest die Keys aus orchestrator/.env (bzw. os.environ als Fallback)."""
    try:
        from ...core.crm_projection import SupabaseCrmProjection
        from ...governance.supabase import SupabaseAuth, SupabaseClient
        try:
            from ..telegram.bot import _load_secrets
            sec = _load_secrets()
        except Exception:
            sec = dict(os.environ)
        auth = SupabaseAuth.from_env(sec)
        return SupabaseCrmProjection(SupabaseClient(auth)) if auth.verfuegbar() else None
    except Exception:
        return None


crm_store = CrmStore(ROOT / "crm" / "log.jsonl", changelog=_changelog, projektor=_crm_projektor(),
                     notify=notifications.enqueue)   # Phase 23<->21: Injection im DM-Webhook meldet an CISO
buchhaltung = Buchhaltung((ROOT / "buchhaltung" / "log.jsonl").parent)   # Hash-Kette (KUNDEN_FINANZEN Etappe 1)
kunden_store = KundenStore(buchhaltung)                                     # Firmen K-/Ansprechpartner AP- (Etappe 2)
_GOOGLE = None


def _google_secrets() -> dict:
    try:
        from ..telegram.bot import _load_secrets
        return _load_secrets()
    except Exception:
        return dict(os.environ)


def _google():
    """Google Workspace fuer Angebote (Gmail-Entwurf mit Anhang, Kalender-Erinnerung) -- lazy, wie im Bot."""
    global _GOOGLE
    if _GOOGLE is None:
        from ...governance.google_workspace import GoogleAuth, GoogleWorkspace
        try:
            from ..telegram.bot import _load_secrets
            sec = _load_secrets()
        except Exception:
            sec = dict(os.environ)
        _GOOGLE = GoogleWorkspace(GoogleAuth.from_env(env=sec),
                                  standard_einladung=sec.get("GOOGLE_CALENDAR_DEFAULT_ATTENDEE", ""),
                                  zeitzone=sec.get("GOOGLE_CALENDAR_TIMEZONE", "Europe/Berlin"),
                                  kalender_id=sec.get("GOOGLE_CALENDAR_ID", ""),
                                  lese_kalender=sec.get("GOOGLE_CALENDAR_LESEN", ""))
        _GOOGLE.konto_adresse = sec.get("GOOGLE_ACCOUNT_EMAIL", "")
    return _GOOGLE


def _blatt(bauen) -> dict | None:
    """DIGITALER_BELEG: Belegblatt fuer die Detailansicht -- ein Fehler dabei darf die Ansicht nie verhindern."""
    try:
        return bauen(_firmendaten())
    except Exception as exc:
        print(f"[belegblatt] {exc.__class__.__name__}: {exc}", flush=True)
        return None


def _firmendaten() -> dict:
    """Eigene Firma (Briefkopf, Bank) -- liegt nur auf der NAS in buchhaltung/firmendaten.json (nie im Git)."""
    try:
        return json.loads((kunden_store.bh.dir / "firmendaten.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
ig_inbox_store = IgInboxStore(ROOT / "ig_inbox" / "log.jsonl")   # Collab-Radar: Voll-Postfach-Archiv + KI-Analyse
REEL_DIR = ROOT / "reel_freigabe"                                # Stufe C: eingereichte Reels (Video + Log)
REEL_ARCHIV = ROOT / "reel_work" / "outbox"                       # NACHTLAUF N2: jedes Reel dauerhaft je Datum (CEO 2026-12-07)
reel_store = ReelStore(REEL_DIR / "log.jsonl")


def _supabase_client():
    """SupabaseClient aus der .env (service_role). None nur bei Import-Fehler; ohne Keys -> Fall-B im Client."""
    try:
        from ...governance.supabase import SupabaseAuth, SupabaseClient
        try:
            from ..telegram.bot import _load_secrets
            sec = _load_secrets()
        except Exception:
            sec = dict(os.environ)
        return SupabaseClient(SupabaseAuth.from_env(sec))
    except Exception:
        return None


# content_ops (K1/K2): Supabase = DB, lokaler Cache-Fallback. Ein ContentStore je Tabelle.
_sb = _supabase_client()
trends_store = ContentStore(_sb, "trend_signals", TREND_FELDER, ROOT / "content_ops" / "trends_cache.jsonl",
                            statuses=TREND_STATUSES)
ideas_store = ContentStore(_sb, "ideas", IDEA_FELDER, ROOT / "content_ops" / "ideas_cache.jsonl",
                           statuses=IDEA_STATUSES)
drafts_store = ContentStore(_sb, "content_drafts", DRAFT_FELDER, ROOT / "content_ops" / "drafts_cache.jsonl",
                            statuses=DRAFT_STATUSES)
sources_store = ContentStore(_sb, "sources", SOURCE_FELDER, ROOT / "content_ops" / "sources_cache.jsonl")
aiinbox_store = ContentStore(_sb, "ai_intel_items", AIINTEL_FELDER, ROOT / "content_ops" / "aiinbox_cache.jsonl",
                             statuses=AIINTEL_RECS, status_feld="recommendation")
# K5: Cutter-Jobs (geteilt Mac<->LUNA-OS). Generischer ContentStore reicht (list/add/patch).
# Eigene Tabelle `luna_cutter_jobs` -- NICHT das alte HCC `cutter_jobs` (anderes Schema, wird in K6 gedroppt).
cutter_store = ContentStore(_sb, "luna_cutter_jobs", CUTTER_FELDER, ROOT / "cutter_ops" / "jobs_cache.jsonl",
                            statuses=CUTTER_STATUSES)
# Internes Lagebild (ohne Google); fuer das volle Lagebild (Termine/Mails) nutzt der Endpunkt die LUNA-ctx.
insights_intern = Insights(antraege=antraege, research=research, agenda=agenda)
# Investment (Phase 2, advisory): Engine + Store. MarketData wird lazy aus den .env-Keys gebaut.
from ...investment.store import InvestmentStore
inv_store = InvestmentStore(ROOT / "investment" / "log.jsonl")
# Walk-Forward-Lern-Loop: read-only auf dieselbe Datei, die der Bot schreibt (geteiltes Volume).
from ...investment.loop_store import LoopStore
loop_store = LoopStore(ROOT / "investment" / "features.jsonl")

OFFEN = ("eingereicht", "freigegeben", "in_umsetzung")
_RANG = {"eingereicht": 0, "freigegeben": 1, "in_umsetzung": 2}

# K4 -- Team-Auth + Rollen: CEO ist Superuser via env (LUNA_OS_USER/PASSWORD, auf dem NAS in .env), zusaetzlich
# Team-Nutzer aus der Supabase-Tabelle luna_os_users (Rollen + allowed_modules). Ohne Passwort UND ohne
# Nutzer-Tabelle bleibt LUNA-OS lokal offen (Dev). Sensible Module/Aktionen werden pro Pfad gated.
_USER = os.environ.get("LUNA_OS_USER", "ceo")
_PW = os.environ.get("LUNA_OS_PASSWORD", "")
_security = HTTPBasic(auto_error=False)
_team_auth = TeamAuth(_sb, changelog=_changelog)


def _ceo_user() -> dict:
    """Der env-CEO = Superuser (Rolle owner -> alle Module)."""
    return {"username": _USER, "display_name": "CEO", "role": "owner",
            "allowed_modules": list(MODULE), "is_active": True, "art": "ceo"}


def _login_erforderlich() -> bool:
    return bool(_PW) or _team_auth.verfuegbar()


def _resolve_user(cred: HTTPBasicCredentials | None) -> dict | None:
    if cred and _PW and secrets.compare_digest(cred.username, _USER) \
            and secrets.compare_digest(cred.password, _PW):
        return _ceo_user()
    if cred and _team_auth.verfuegbar():
        u = _team_auth.verify(cred.username, cred.password)
        if u:
            return u
    return None


# LUNA_OS_UI_ROADMAP Etappe 2/6: Menschen melden sich per Login-Formular oder Passkey an und bekommen ein
# Sitzungs-Cookie; Maschinen (Waechter, Cutter-Bruecke) bleiben bei HTTP-Basic. Sitzungen/Passkeys liegen als Datei
# unter orchestrator/state/ (NAS, nicht im Git, nicht gesynct).
_sitzungen = Sitzungen(ROOT / "orchestrator" / "state" / "luna_os_sitzungen.json")
_passkeys = Passkeys(ROOT / "orchestrator" / "state" / "luna_os_passkeys.json")
_OFFEN = ("/login", "/api/login", "/api/logout", "/api/passkey/login/start", "/api/passkey/login/ende",
          "/favicon.ico")


def _user_aus_sitzung(s: dict) -> dict | None:
    if s.get("art") == "ceo":
        return _ceo_user() if _PW and s.get("username") == _USER else None
    return _team_auth.nutzer(s.get("username", "")) if _team_auth.verfuegbar() else None


def _hosts(request: Request) -> set[str]:
    return {h.strip().lower() for kopf in (request.headers.get("host", ""), request.headers.get("x-forwarded-host", ""))
            for h in kopf.split(",") if h.strip()}


def _gleiche_herkunft(request: Request) -> bool:
    """Schutz gegen fremde Seiten (CSRF): aendernde Anfragen per Cookie nur von der eigenen Adresse."""
    import urllib.parse as _up
    quelle = request.headers.get("origin") or request.headers.get("referer") or ""
    return bool(quelle) and _up.urlsplit(quelle).netloc.lower() in _hosts(request)


def _ist_https(request: Request) -> bool:
    return request.url.scheme == "https" or \
        request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower() == "https"


def auth(request: Request, cred: HTTPBasicCredentials = Depends(_security)):
    # Webhook-Endpunkte (Instagram/Meta) sind von der Basic-Auth ausgenommen: Meta kann sich nicht per Login
    # authentifizieren. Sie sichern sich selbst -- GET ueber den Verify-Token, POST ueber die HMAC-Signatur.
    pfad = request.url.path
    if pfad.startswith("/api/webhook/") or pfad in _OFFEN:
        return
    if pfad.startswith("/teilen/"):   # KUNDENORDNER F2: Freigabe-Links pruefen Schluessel/Ablauf/Passwort selbst (CISO)
        return
    user = None
    token = request.cookies.get(COOKIE)
    s = _sitzungen.pruefen(token) if token else None
    if s:
        user = _user_aus_sitzung(s)
        if user and request.method not in ("GET", "HEAD", "OPTIONS") and not _gleiche_herkunft(request):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Anfrage von fremder Seite abgelehnt")
        if user:
            request.state.sitzung = s
    if user is None:
        user = _resolve_user(cred)
    if user is None:
        if not _login_erforderlich():
            request.state.user = _ceo_user()   # lokaler Dev ohne Passwort/Tabelle: offener Owner
            return
        if request.method == "GET" and not pfad.startswith("/api/") \
                and "text/html" in request.headers.get("accept", ""):
            import urllib.parse as _up
            raise HTTPException(status.HTTP_303_SEE_OTHER, "Login nötig",
                                headers={"Location": "/login?weiter=" + _up.quote(pfad)})
        # Das Basic-Fenster nur fuer Maschinen mit falschen Zugangsdaten; Menschen landen auf der Login-Seite.
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Login nötig",
                            headers={"WWW-Authenticate": "Basic"} if cred else None)
    request.state.user = user
    # Modul-Gating: sensible App-Endpunkte/Aktionen brauchen das passende Modul (Owner sieht alles).
    modul = modul_fuer_pfad(request.method, request.url.path)
    if modul and not hat_modul(user, modul):
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            f"Kein Zugriff auf Modul '{modul}'")
    if not maschine_darf(user, modul):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Maschinenkonto: nur die eigenen Endpunkte")


app = FastAPI(title="LUNA-OS", dependencies=[Depends(auth)])


def _md_strip(s: str) -> str:
    """Entfernt Markdown-Schmuck (**, *, #, __) und wandelt Tabellen in lesbaren Text -- fuer LUNA-OS."""
    import re as _re
    out = []
    for line in (s or "").splitlines():
        if _re.fullmatch(r"\s*\|?[\s:|-]+\|?\s*", line) and "-" in line:  # Tabellen-Trennzeile
            continue
        line = _re.sub(r"\*\*(.+?)\*\*", r"\1", line)
        line = _re.sub(r"__(.+?)__", r"\1", line)
        line = _re.sub(r"(?<!\w)\*(.+?)\*(?!\w)", r"\1", line)
        line = _re.sub(r"^\s{0,3}#{1,6}\s*", "", line).replace("**", "").replace("__", "")
        if line.strip().startswith("|") or " | " in line:               # Tabellen-Zeile -> 'a · b · c'
            line = _re.sub(r"\s*\|\s*", " · ", line.strip().strip("|")).strip(" ·")
        out.append(line)
    return "\n".join(out).strip()


def _antrag_dto(a):
    return {
        "id": a.get("antrag_id"),
        "titel": (_md_strip(a.get("titel") or "") or "(ohne Titel)")[:120],
        "beschreibung": _md_strip(a.get("beschreibung") or ""),
        "von": a.get("von", ""),
        "kategorie": a.get("kategorie", ""),
        "status": a.get("status", ""),
        "schritte": len(a.get("verlauf", [])),
    }


def _antrag_detail_dto(a):
    """Vollansicht eines Antrags inkl. Verlauf (Evidenz fuer eine schnelle Entscheidung)."""
    d = _antrag_dto(a)
    d["betroffen"] = (a.get("betroffen") or "").strip()
    d["verlauf"] = [{"ts": s.get("ts", ""), "event": s.get("event", ""),
                     "akteur": s.get("akteur", ""), "grund": s.get("grund", "")}
                    for s in a.get("verlauf", [])]
    return d


def _offene_antraege():
    offen = [a for a in antraege.list() if a.get("status") in OFFEN]
    offen.sort(key=lambda a: (_RANG.get(a.get("status"), 9), -len(a.get("verlauf", []))))
    return [_antrag_dto(a) for a in offen]


def _budget():
    p = ROOT / "finance" / "budget.md"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if "Monatsbudget" in line and ":" in line:
                return line.split(":", 1)[1].strip().strip("*").strip("`").strip()
    return "unbekannt"


def _state():
    return {
        "antraege": _offene_antraege(),
        "meldungen": [{"id": n["id"], "abteilung": n.get("abteilung", ""),
                       "text": n.get("text", ""), "ts": n.get("ts", "")}
                      for n in list(reversed(notifications.pending()))[:25]],
        "aktivitaet": [{"akteur": e.get("akteur", ""), "aktion": e.get("aktion", ""),
                        "ts": e.get("ts", "")} for e in _aktivitaet_letzte(25)],
        "research": [{"id": t.get("ticket_id"), "frage": (t.get("frage") or "")[:80],
                      "status": t.get("status"), "abteilung": t.get("abteilung", "")}
                     for t in research.list() if t.get("status") in ("offen", "in_arbeit")][:25],
        "finance": {"monatsbudget": _budget()},
        "ts": time.time(),
    }


def _aktivitaet_letzte(n):
    p = ROOT / "aktivitaet" / "log.jsonl"
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return list(reversed(out))[:n]


def _mtimes():
    s = 0.0
    for sub in ("antraege", "notifications", "aktivitaet", "research", "agenda"):
        f = ROOT / sub / "log.jsonl"
        if f.exists():
            s += f.stat().st_mtime
    return s


@app.get("/")
def index(request: Request):
    """LUNA-OS (V2 ist seit 2026-09-29 das einzige Design; alte `?ui=v1`-Lesezeichen landen ebenfalls hier)."""
    # BF-100: ohne Cache-Control hob Safari (iPhone-Web-App) die Startseite heuristisch auf -> alte ?v=-Nummern, neue
    # Knoepfe fehlten nach dem Deploy. no-cache = jedes Mal mit ETag nachfragen (meist 304, kostet fast nichts).
    return FileResponse(STATIC / "index-v2.html", headers={"Cache-Control": "no-cache"})


# -- Login, Sitzungen, Passkeys (LUNA_OS_UI_ROADMAP Etappen 2 + 6) --------------------------------------------------
def _client_ip(request: Request) -> str:
    """Absender fuer die Fehlversuch-Bremse. `X-Real-IP` setzt der Synology-Proxy selbst ($remote_addr, ueberschreibt
    Mitgeschicktes); `X-Forwarded-For` beginnt mit dem Wert des Absenders und ist daher faelschbar -> nie verwenden."""
    return (request.headers.get("x-real-ip") or "").strip() or (request.client.host if request.client else "?")


def _weiter(w: str | None) -> str:
    w = (w or "/").strip()
    return w if w.startswith("/") and not w.startswith("//") and "\\" not in w else "/"


def _sitzung_setzen(resp: Response, request: Request, username: str, art: str) -> None:
    token = _sitzungen.anlegen(username, art=art, geraet=geraet_aus(request.headers.get("user-agent", "")))
    resp.set_cookie(COOKIE, token, max_age=LAUFZEIT_TAGE * 86400, httponly=True, secure=_ist_https(request),
                    samesite="lax", path="/")


def _angemeldet(request: Request) -> dict | None:
    s = _sitzungen.pruefen(request.cookies.get(COOKIE, ""))
    return _user_aus_sitzung(s) if s else None


@app.get("/login")
def login_seite(request: Request):
    if _angemeldet(request):
        return RedirectResponse(_weiter(request.query_params.get("weiter")), status_code=303)
    return FileResponse(STATIC / "login.html", headers={"Cache-Control": "no-store"})


@app.post("/api/login")
async def login(request: Request):
    """Login-Formular (Schluesselbund fuellt es aus) -> Sitzungs-Cookie. Formular: Weiterleitung; JSON: Antwort."""
    import urllib.parse as _up
    roh = (await request.body()).decode("utf-8", "replace")
    formular = "json" not in request.headers.get("content-type", "")
    if formular:
        d = {k: v[0] for k, v in _up.parse_qs(roh).items()}
    else:
        try:
            d = json.loads(roh or "{}")
        except ValueError:
            d = {}
    username, pw = str(d.get("username") or "").strip(), str(d.get("password") or "")
    weiter = _weiter(d.get("weiter"))

    def fehler(code: str, text: str, st: int):
        if formular:
            return RedirectResponse(f"/login?fehler={code}&weiter={_up.quote(weiter)}", status_code=303)
        return JSONResponse({"ok": False, "hinweis": text}, status_code=st)

    if request.headers.get("origin") and not _gleiche_herkunft(request):
        return fehler("herkunft", "Anfrage von fremder Seite abgelehnt.", 403)
    schl = f"{_client_ip(request)}|{username.lower()}"
    rest = _sitzungen.gesperrt_s(schl)
    if rest:
        return fehler("gesperrt", f"Zu viele Fehlversuche -- bitte in {rest // 60 + 1} Minuten erneut.", 429)
    art = ""
    if _PW and secrets.compare_digest(username, _USER) and secrets.compare_digest(pw, _PW):
        art = "ceo"
    elif username and pw and _team_auth.verfuegbar() and _team_auth.verify(username, pw):
        art = "team"
    if not art:
        _sitzungen.fehlversuch(schl)
        return fehler("falsch", "Benutzername oder Passwort stimmt nicht.", 401)
    _sitzungen.erfolg(schl)
    resp = RedirectResponse(weiter, status_code=303) if formular else JSONResponse({"ok": True, "weiter": weiter})
    _sitzung_setzen(resp, request, username, art)
    # Einmaliges Angebot „beim naechsten Mal mit Face ID“ (liest die Oberflaeche, loescht es dann)
    resp.set_cookie("luna_pk_anbieten", "1", max_age=600, secure=_ist_https(request), samesite="lax", path="/")
    return resp


@app.post("/api/logout")
async def logout(request: Request):
    _sitzungen.beenden(request.cookies.get(COOKIE, ""))
    formular = "json" not in request.headers.get("content-type", "")
    resp = RedirectResponse("/login?abgemeldet=1", status_code=303) if formular else JSONResponse({"ok": True})
    resp.delete_cookie(COOKIE, path="/")
    return resp


def _ich(request: Request) -> tuple[str, str]:
    u = getattr(request.state, "user", None) or _ceo_user()
    s = getattr(request.state, "sitzung", None)
    return u.get("username") or _USER, (s or {}).get("art") or u.get("art") or "team"


@app.get("/api/sitzungen")
def sitzungen_liste(request: Request):
    name, _ = _ich(request)
    aktuell = (getattr(request.state, "sitzung", None) or {}).get("id")
    return {"sitzungen": [s | {"aktuell": s["id"] == aktuell} for s in _sitzungen.liste(name)],
            "passkeys": _passkeys.liste(name), "per_cookie": bool(aktuell)}


@app.post("/api/sitzungen/widerrufen")
async def sitzungen_widerrufen(request: Request):
    """{id} eine Sitzung oder {alle: true} alle anderen Geraete abmelden."""
    name, _ = _ich(request)
    body = await _json(request) or {}
    aktuell = (getattr(request.state, "sitzung", None) or {}).get("id")
    if body.get("alle"):
        n = _sitzungen.widerrufen(name, ausser_id=aktuell)
    else:
        n = _sitzungen.widerrufen(name, str(body.get("id") or "")) if body.get("id") else 0
    return {"ok": True, "abgemeldet": n}


def _rp(request: Request) -> tuple[str, str]:
    """(rp_id, origin) aus der Adresse, unter der LUNA-OS aufgerufen wird -- Passkeys nur ueber HTTPS."""
    if not _ist_https(request):
        raise HTTPException(400, "Face ID/Passkey geht nur über https://os.hanserautisch.synology.me")
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").split(",")[0].strip().lower()
    host = host[:-4] if host.endswith(":443") else host
    return host.split(":")[0], "https://" + host


@app.post("/api/passkey/registrieren/start")
def passkey_reg_start(request: Request):
    rp_id, _ = _rp(request)
    name, art = _ich(request)
    u = getattr(request.state, "user", None) or {}
    return _passkeys.registrierung_start(rp_id=rp_id, username=name, anzeigename=u.get("display_name") or name, art=art)


@app.post("/api/passkey/registrieren/ende")
async def passkey_reg_ende(request: Request):
    rp_id, origin = _rp(request)
    name, _ = _ich(request)
    body = await _json(request) or {}
    try:
        p = _passkeys.registrierung_ende(challenge_id=body.get("challenge_id", ""), credential=body.get("credential") or {},
                                         rp_id=rp_id, origin=origin, username=name,
                                         geraet=geraet_aus(request.headers.get("user-agent", "")))
    except PasskeyFehler as e:
        return JSONResponse({"ok": False, "hinweis": str(e)}, status_code=400)
    return {"ok": True, "passkey": p}


@app.post("/api/passkey/loeschen")
async def passkey_loeschen(request: Request):
    name, _ = _ich(request)
    body = await _json(request) or {}
    return {"ok": _passkeys.loeschen(name, str(body.get("id") or ""))}


@app.post("/api/passkey/login/start")
def passkey_login_start(request: Request):
    rp_id, _ = _rp(request)
    return _passkeys.login_start(rp_id=rp_id)


@app.post("/api/passkey/login/ende")
async def passkey_login_ende(request: Request):
    rp_id, origin = _rp(request)
    if not _gleiche_herkunft(request):
        return JSONResponse({"ok": False, "hinweis": "Anfrage von fremder Seite abgelehnt."}, status_code=403)
    schl = f"{_client_ip(request)}|passkey"
    rest = _sitzungen.gesperrt_s(schl)
    if rest:
        return JSONResponse({"ok": False, "hinweis": f"Zu viele Fehlversuche -- bitte in {rest // 60 + 1} Minuten erneut."},
                            status_code=429)
    body = await _json(request) or {}
    try:
        wer = _passkeys.login_ende(challenge_id=body.get("challenge_id", ""), credential=body.get("credential") or {},
                                   rp_id=rp_id, origin=origin)
    except PasskeyFehler as e:
        _sitzungen.fehlversuch(schl)
        return JSONResponse({"ok": False, "hinweis": str(e)}, status_code=401)
    if not _user_aus_sitzung(wer):                               # Nutzer deaktiviert / CEO-Passwort entfernt
        return JSONResponse({"ok": False, "hinweis": "Dieses Konto ist nicht mehr aktiv."}, status_code=401)
    _sitzungen.erfolg(schl)
    resp = JSONResponse({"ok": True, "weiter": _weiter(body.get("weiter"))})
    _sitzung_setzen(resp, request, wer["username"], wer["art"])
    return resp


@app.get("/api/state")
def state():
    return _state()


@app.get("/api/me")
def me(request: Request):
    """K4: der eingeloggte Nutzer + seine sichtbaren Apps (SSOT fuers Frontend-Gating)."""
    u = getattr(request.state, "user", None) or _ceo_user()
    # Feature-Flag fuer das 3D-Hologramm (Umschalter Orb<->Hologramm). Default an; per env LUNA_AVATAR=0 global aus.
    avatar_enabled = os.environ.get("LUNA_AVATAR", "1").strip().lower() not in ("0", "false", "no", "off")
    return {"username": u.get("username"), "display_name": u.get("display_name"),
            "role": u.get("role"), "allowed_modules": u.get("allowed_modules") or [],
            "apps": erlaubte_apps(u), "avatar_enabled": avatar_enabled}


# -- K4: Team-Verwaltung (nur Modul 'administration' -> owner/admin; Gating in auth) ------------------

@app.get("/api/team")
def team_liste():
    return {"verfuegbar": _team_auth.verfuegbar(), "users": _team_auth.liste(),
            "module": [{"id": m, "label": MODUL_LABELS.get(m, m)} for m in MODULE],
            "rollen": ["owner", "admin", "team", "content", "viewer"]}


@app.post("/api/team")
async def team_anlegen(request: Request):
    d = await request.json()
    r = _team_auth.anlegen((d.get("username") or "").strip(), d.get("passwort") or "",
                           role=(d.get("role") or "content"),
                           allowed_modules=d.get("allowed_modules"),
                           display_name=(d.get("display_name") or "").strip())
    return JSONResponse({**r, "users": _team_auth.liste()})


@app.post("/api/team/{username}/aktiv")
async def team_aktiv(username: str, request: Request):
    d = await request.json()
    r = _team_auth.setzen_aktiv(username, bool(d.get("aktiv", True)))
    return JSONResponse({**r, "users": _team_auth.liste()})


# -- K5: Cutter-Jobs (Modul content_ops). Mac-Cutter meldet ueber /report, holt offene Jobs ueber /queue. ----

_CUTTER_REPORT_FELDER = ("status", "clips_verwendet", "dauer_sek", "untertitel", "reel_datei",
                         "groesse_mb", "fehler")


@app.get("/api/cutter")
def cutter_liste():
    return {"verfuegbar": _sb is not None and _sb.verfuegbar(),
            "jobs": cutter_store.list(limit=100), "statuses": list(CUTTER_STATUSES)}


@app.post("/api/cutter/job")
async def cutter_job(request: Request):
    """Aus LUNA-OS einen Reel-Job anstossen -> Status `queued`; der Mac-Watcher holt ihn per /queue ab."""
    d = await request.json()
    projekt = (d.get("projekt") or "").strip()
    if not projekt:
        return JSONResponse({"ok": False, "hinweis": "Projekt-/Ordnername noetig."})
    r = cutter_store.add({"id": uuid.uuid4().hex, "projekt": projekt[:200],
                          "note": ((d.get("note") or "").strip()[:500] or None),
                          "status": "queued", "quelle": "luna-os"})
    return JSONResponse({**r, "jobs": cutter_store.list(limit=100)})


def _reel_job_einreihen(*, thema: str = "", spiel: str = "", alle_spiele: bool = False,
                        min_dauer: float = 15.0, max_dauer: float = 45.0) -> dict:
    """Legt einen manuellen Themen-Reel-Job in die Queue. **Der Web-Prozess baut NICHT selbst** — das macht
    der Cutter-Worker (MACO470). Parameter stecken als JSON im `note`-Feld (Job-Schema bleibt unangetastet).
    Mindestlaenge nie unter 15 s (globale Regel)."""
    min_d = max(15.0, float(min_dauer or 15))
    max_d = max(min_d, float(max_dauer or 45))
    ziel = "alle Spiele" if alle_spiele else (spiel or "?")
    note = json.dumps({"typ": "reel", "thema": (thema or None),
                       "spiel": (None if alle_spiele else (spiel or None)), "alle_spiele": bool(alle_spiele),
                       "min_dauer": min_d, "max_dauer": max_d}, ensure_ascii=False)
    return cutter_store.add({"id": uuid.uuid4().hex, "projekt": f"🎬 Reel · {thema or 'Auto'} · {ziel}"[:200],
                             "note": note[:500], "status": "queued", "quelle": "luna-os"})


@app.post("/api/cutter/reel")
async def cutter_reel(request: Request):
    """Manuellen Themen-Reel anfordern (Thema, Einzelspiel/alle Spiele, Min-/Max-Laenge) -> Job in die Queue."""
    d = await _json(request)
    thema = (d.get("thema") or "").strip()
    alle = bool(d.get("alle_spiele"))
    spiel = (d.get("spiel") or "").strip()
    if not alle and not spiel:
        return JSONResponse({"ok": False, "hinweis": "Spielordner-Namen angeben oder 'alle Spiele' waehlen."})
    r = _reel_job_einreihen(thema=thema, spiel=spiel, alle_spiele=alle,
                            min_dauer=_inum(d.get("min_dauer")) or 15,
                            max_dauer=_inum(d.get("max_dauer")) or 45)
    if r.get("ok"):
        _changelog("Cutter", f"Manueller Reel-Auftrag: {thema or 'Auto'} ({'alle Spiele' if alle else spiel})",
                   "CEO ueber LUNA-OS", "cutter")
    return JSONResponse({**r, "jobs": cutter_store.list(limit=100)})


WORKER_HERZ = ROOT / "cutter_ops" / "worker_herzschlag.json"


def _herzschlag(user: str) -> None:
    """Lebenszeichen des Cutter-Workers festhalten. Nur dieser Endpunkt wird vom Worker gepollt (die
    Weboberflaeche nutzt `/api/cutter`) -- der Zeitstempel ist damit ein echter Herzschlag und nicht bloss
    „irgendwer hat die Seite offen". Die Betriebs-Wacht schlaegt Alarm, wenn er veraltet."""
    try:
        WORKER_HERZ.parent.mkdir(parents=True, exist_ok=True)
        WORKER_HERZ.write_text(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"),
                                           "user": user or ""}), "utf-8")
    except OSError:
        pass                                    # ein fehlender Herzschlag darf den Worker nie ausbremsen


@app.get("/api/cutter/queue")
def cutter_queue(request: Request):
    """Vom Cutter-Worker (MACO470) gepollt: offene (queued) Jobs."""
    _herzschlag(_pref_user(request))
    return {"jobs": [j for j in cutter_store.list(limit=100) if j.get("status") == "queued"]}


def _performance_agent():
    from ...core.aktivitaet import Aktivitaet
    from ...core.kosten import KostenStore
    from ...core.nutzung import NutzungStore
    from ...core.agenten_profil import AgentenNutzung
    from ...core.performance_agent import PerformanceAgent
    return PerformanceAgent(reels=reel_store, antraege=antraege, cutter=cutter_store,
                            aktivitaet=Aktivitaet(ROOT / "aktivitaet" / "log.jsonl"),
                            kosten=KostenStore(ROOT / "finance" / "kosten-log.jsonl"),
                            nutzung=NutzungStore(ROOT / "nutzung" / "log.jsonl"),
                            fachagenten=AgentenNutzung(ROOT / "agenten_nutzung" / "log.jsonl"),
                            injection=_injection_protokoll())


def _injection_protokoll():
    from ...core.injection_protokoll import InjectionProtokoll
    return InjectionProtokoll(ROOT / "sicherheit" / "injection.jsonl")


@app.get("/api/performance")
def performance(wochen: int = 8):
    """Woechentlicher Leistungsbericht (CDO, regelbasiert, kein LLM): Freigabequoten, Pipeline-Erfolg,
    Durchsatz, Kosten, Reaktionszeiten, Nutzung/Feature-Friedhof -- Woche vs. Vorwoche + Wochen-Historie."""
    agent = _performance_agent()
    b = agent.bericht()
    b["historie"] = agent.historie(wochen=max(2, min(26, int(wochen))))
    return JSONResponse(b)


@app.post("/api/nutzung")
async def nutzung_log(request: Request):
    """App-Oeffnung protokollieren (Feature-Friedhof; nur ts+app+user, CEO-gewollt 2026-07-10)."""
    from ...core.nutzung import NutzungStore
    body = await _json(request)
    NutzungStore(ROOT / "nutzung" / "log.jsonl").log((body or {}).get("app") or "",
                                                     user=_pref_user(request) or "")
    return JSONResponse({"ok": True})


@app.post("/api/cutter/report")
async def cutter_report(request: Request):
    """Der Mac-Cutter meldet Job-Status. Mit job_id -> vorhandene Zeile (aus /queue) aktualisieren;
    ohne job_id -> neue Zeile (auto-verarbeiteter Ordner)."""
    d = await request.json()
    felder = {k: d[k] for k in _CUTTER_REPORT_FELDER if k in d}
    jid = (d.get("job_id") or "").strip()
    if jid:
        r = cutter_store.patch(jid, felder)
    else:
        r = cutter_store.add({"id": uuid.uuid4().hex, "projekt": (d.get("projekt") or "")[:200],
                              "quelle": "mac", **felder})
    return JSONResponse(r)


# -- Backoffice (FRONTDESK_BACKOFFICE_ROADMAP.md, Etappe 2): Warteschlange fuer das lokale LLM auf dem MACO470. ----
# Der Backoffice-Worker holt Auftraege per /naechster und meldet per /ergebnis. Meldung an den CEO: tagsueber einzeln
# (Outbox -> Telegram, voller Text per „zeig #xxxx"), zwischen 01 und 06 Uhr nur im Morgen-Briefing (CEO 2026-09-26).
BACKOFFICE_NACHT = (1, 6)


def _backoffice_nacht(jetzt: datetime | None = None) -> bool:
    if jetzt is None:
        try:
            from zoneinfo import ZoneInfo
            jetzt = datetime.now(ZoneInfo("Europe/Berlin"))
        except Exception:
            jetzt = datetime.now()
    return BACKOFFICE_NACHT[0] <= jetzt.hour < BACKOFFICE_NACHT[1]


@app.get("/api/backoffice")
def backoffice_liste(wartet: str = ""):
    if wartet:                                    # BF-98: Worker meldet, warum er gerade nichts holt (RAM-Waechter)
        backoffice.worker_melden(wartet)
    return {"auftraege": backoffice.list()[:100], "arten": list(AUFTRAG_ARTEN)}


@app.post("/api/backoffice/auftrag")
async def backoffice_auftrag(request: Request):
    d = await _json(request)
    try:
        aid = backoffice.anlegen(d.get("aufgabe") or "", art=d.get("art") or "sonstiges",
                                 von=_pref_user(request) or "CEO")
    except ValueError as exc:
        return JSONResponse({"ok": False, "hinweis": str(exc)})
    return JSONResponse({"ok": True, "id": aid, "kurz": kurz_id(aid)})


@app.get("/api/backoffice/naechster")
def backoffice_naechster():
    """Vom Backoffice-Worker gepollt: aeltesten offenen Auftrag holen (wird dabei in_arbeit)."""
    backoffice.aufraeumen(stunden=2)
    return {"auftrag": backoffice.naechster()}


@app.post("/api/backoffice/ergebnis")
async def backoffice_ergebnis(request: Request):
    d = await _json(request)
    aid = (d.get("id") or "").strip()
    a = backoffice.get(aid) if aid else None
    if a is None:
        return JSONResponse({"ok": False, "hinweis": "Unbekannter Auftrag."})
    meldung = "keine" if a.get("stumm") else ("briefing" if _backoffice_nacht() else "einzeln")
    titel = " ".join(a.get("aufgabe", "").split())[:80]
    if d.get("ok"):
        ergebnis = str(d.get("ergebnis") or "")
        backoffice.fertig(a["id"], ergebnis=ergebnis, modell=str(d.get("modell") or ""),
                          dauer_s=d.get("dauer_s") or 0, zweitmeinung=str(d.get("zweitmeinung") or ""),
                          meldung=meldung)
        text = f"Auftrag #{a['kurz']} erledigt: {titel}"
        detail = ergebnis + (f"\n\n--- Zweitmeinung (Gemini) ---\n{d['zweitmeinung']}" if d.get("zweitmeinung") else "")
    else:
        backoffice.fehlschlag(a["id"], grund=str(d.get("grund") or "unbekannt"), meldung=meldung)
        text = f"Auftrag #{a['kurz']} fehlgeschlagen: {titel} ({str(d.get('grund') or '')[:120]})"
        detail = str(d.get("grund") or "")
    if meldung == "einzeln":
        try:
            notifications.enqueue(text, abteilung="Backoffice", kategorie="backoffice", quelle="backoffice",
                                  detail=detail[:8000], dedup_stunden=0)
        except Exception:
            pass
    return JSONResponse({"ok": True, "meldung": meldung})


# -- Sprachauftraege (JARVIS_ALLTAG J2b): der Sprach-Arbeiter auf dem MACO470 spricht Texte mit der lokalen LUNA-Stimme.
# Er holt per /naechster und laedt die MP3 per /ergebnis hoch; der Bot verschickt sie (Telegram). Kein Cloud-Dienst.

@app.get("/api/sprache/naechster")
def sprache_naechster():
    sprache.aufraeumen(stunden=1)
    a = sprache.naechster()
    return {"auftrag": {"id": a["id"], "text": a.get("text", "")} if a else None}


@app.post("/api/sprache/ergebnis")
async def sprache_ergebnis(request: Request):
    import base64 as _b64
    d = await _json(request)
    sid = (d.get("id") or "").strip()
    if not sid or sprache.get(sid) is None:
        return JSONResponse({"ok": False, "hinweis": "Unbekannter Sprachauftrag."})
    if not d.get("ok"):
        sprache.fehlschlag(sid, grund=str(d.get("grund") or "unbekannt"))
        return JSONResponse({"ok": True})
    try:
        mp3 = _b64.b64decode(d.get("mp3_b64") or "", validate=True)
        ok = sprache.fertig(sid, mp3, modell=str(d.get("modell") or ""), dauer_s=d.get("dauer_s") or 0,
                            sprache_s=d.get("sprache_s") or 0)
    except ValueError as exc:
        sprache.fehlschlag(sid, grund=f"Ergebnis unbrauchbar: {exc}")
        return JSONResponse({"ok": False, "hinweis": str(exc)})
    return JSONResponse({"ok": ok})


# -- #2: Nutzer-Praeferenzen (pro Nutzer, geraeteuebergreifend) -- z. B. das Dashboard-Layout. --------
# Kernendpunkt (kein Modul-Gate): jeder eingeloggte Nutzer liest/schreibt NUR seine eigenen Prefs
# (Schluessel = username). Ohne Tabelle/Supabase -> leer (Frontend faellt auf localStorage/Default zurueck).

def _pref_user(request: Request) -> str:
    u = getattr(request.state, "user", None) or {}
    return u.get("username") or _USER


@app.get("/api/prefs")
def prefs_get(request: Request):
    import urllib.parse as _up
    uname = _pref_user(request)
    if _sb is not None and _sb.verfuegbar():
        r = _sb.select("luna_os_prefs", params="select=prefs&username=eq." + _up.quote(uname) + "&limit=1")
        if r.get("ok") and r.get("rows"):
            return {"prefs": r["rows"][0].get("prefs") or {}}
    return {"prefs": {}}


@app.post("/api/prefs")
async def prefs_set(request: Request):
    uname = _pref_user(request)
    d = await request.json()
    prefs = d.get("prefs") if isinstance(d.get("prefs"), dict) else {}
    if _sb is not None and _sb.verfuegbar():
        _sb.upsert("luna_os_prefs", {"username": uname, "prefs": prefs}, on_conflict="username")
    return JSONResponse({"ok": True})


@app.get("/api/betrieb/status")
def betrieb_status():
    """Fuer den Waechter auf dem MACO470 (BETRIEB_ROADMAP Etappe 3): Bot-Herzschlag + haengende Telegram-Meldungen."""
    from ...core.betriebswaechter import status as _status
    return _status(ROOT / "orchestrator" / "state" / "bot_herzschlag.json", ROOT / "notifications" / "log.jsonl",
                   tageslauf=ROOT / "meta_zahlen" / "tageslauf.json",     # SOCIAL_ZAHLEN_NETZ N3: Frische-Warnung
                   stories_lauf=ROOT / "meta_zahlen" / "stories_lauf.json")  # N4: Lebenszeichen des Story-Laufs


@app.get("/api/antraege/{antrag_id}")
def antrag_detail(antrag_id: str):
    a = antraege.get(antrag_id)
    if not a:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Antrag nicht gefunden")
    return _antrag_detail_dto(a)


@app.post("/api/antraege/{antrag_id}/freigeben")
async def freigeben(antrag_id: str):
    ok = antraege.freigeben(antrag_id)
    return JSONResponse({"ok": ok, "state": _state()})


@app.post("/api/antraege/{antrag_id}/ablehnen")
async def ablehnen(antrag_id: str, request: Request):
    body = await _json(request)
    ok = antraege.ablehnen(antrag_id, grund=body.get("grund", "Per Oberflaeche abgelehnt"))
    return JSONResponse({"ok": ok, "state": _state()})


@app.post("/api/antraege/{antrag_id}/loeschen")
async def loeschen(antrag_id: str):
    ok = antraege.status_setzen(antrag_id, "geloescht", akteur="CEO", grund="Per Oberflaeche geloescht")
    return JSONResponse({"ok": ok, "state": _state()})


def _innovation_pipe():
    """InnovationPipeline aus dem gecachten Kontext (Fachagenten via Gemini-Fallback). None ohne Kontext."""
    ctx = _ctx_cached()
    if ctx is None:
        return None
    from ...core.innovation import InnovationPipeline
    from ...governance.leak_guard import is_redactable_secret
    sec = [v for v in _CTX_CACHE["secrets"].values() if is_redactable_secret(v)]
    return InnovationPipeline(ctx.core, web=ctx.web, antraege=antraege, secrets=sec)


@app.post("/api/antraege/{antrag_id}/revidieren")
async def revidieren(antrag_id: str, request: Request):
    """CEO-Revision: Feedback (z. B. 'guenstiger/kostenlos') -> LUNA ueberarbeitet den Antrag und setzt
    ihn auf 'eingereicht' zurueck (Neufreigabe noetig)."""
    body = await _json(request)
    pipe = _innovation_pipe()
    if pipe is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Revision braucht den vollen LUNA-Kontext.")
    res = await asyncio.to_thread(pipe.revidiere, antrag_id, (body.get("feedback") or "").strip())
    return JSONResponse({"ok": bool(res.get("ok")), "res": res, "state": _state()})


@app.post("/api/antraege/neu-formatieren")
async def antraege_neu_formatieren():
    """Bringt alle offenen Antraege ins neue Format; freigegebene werden zurueckgesetzt (Neufreigabe)."""
    pipe = _innovation_pipe()
    if pipe is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Braucht den vollen LUNA-Kontext.")
    res = await asyncio.to_thread(pipe.neu_formatieren)
    return JSONResponse({"ok": True, "res": res, "state": _state()})


_CTX_CACHE: dict = {}
_SECRETS_CACHE: dict = {}
_LUNA_SESSION: dict = {}


def _secret(name: str) -> str:
    """Liest einen Wert aus orchestrator/.env (gecacht). Unabhaengig vom Anthropic-Zugang --
    damit z. B. ElevenLabs-TTS auch dann geht, wenn die volle LUNA mangels Anthropic-Key ausfaellt."""
    return _secrets_dict().get(name) or os.environ.get(name, "")


def _secrets_dict() -> dict:
    """Vollstaendiges (gecachtes) Secrets-Dict aus orchestrator/.env -- fuer Aufrufer, die mehrere Keys auf
    einmal brauchen (z. B. der manuelle Instagram-DM-Sync). Unabhaengig vom Anthropic-Zugang."""
    if "d" not in _SECRETS_CACHE:
        try:
            from ..telegram.bot import _load_secrets
            _SECRETS_CACHE["d"] = _load_secrets()
        except Exception:
            _SECRETS_CACHE["d"] = {}
    return _SECRETS_CACHE["d"]


def _ctx_cached():
    """Baut den vollen LUNA-Werkzeugkontext EINMAL (schwer) und cacht ihn. None ohne Anthropic-Key."""
    if "ctx" in _CTX_CACHE:
        return _CTX_CACHE["ctx"]
    try:
        from ..telegram.bot import _build_ctx, _load_config, _load_secrets
        cfg = _load_config()
        secrets = _load_secrets()
        if not secrets.get("ANTHROPIC_API_KEY"):
            _CTX_CACHE["ctx"] = None
            return None
        ctx, _ = _build_ctx(cfg, secrets)
        _CTX_CACHE.update(ctx=ctx, cfg=cfg, secrets=secrets)
        return ctx
    except Exception as exc:
        print(f"[luna] Voller Kontext nicht verfuegbar, Fallback auf einfachen LLM: {exc}", flush=True)
        _CTX_CACHE["ctx"] = None
        return None


def _make_conversation():
    """Frische HoaConversation aus dem gecachten Kontext (echte Tool-Schleife). None ohne Kontext.
    Frisch = kein geteilter Verlauf -> fuer Einmal-Aufgaben (z. B. Mehr-Info)."""
    ctx = _ctx_cached()
    if ctx is None:
        return None
    from ..telegram.bot import _fallbacks
    from ...core.hoa_conversation import HoaConversation
    cfg, secrets = _CTX_CACHE["cfg"], _CTX_CACHE["secrets"]
    model = cfg.get("voice", {}).get("llm_model", "claude-sonnet-5-5")
    return HoaConversation(ctx, model=model, api_key=secrets["ANTHROPIC_API_KEY"],
                           fallbacks=_fallbacks(secrets, cfg), effort=cfg.get("voice", {}).get("chat_effort", "low"))


def _luna_session():
    """Persistente LUNA-Gespraechssitzung fuer den Orb/Chat (haelt den Verlauf). None ohne Kontext."""
    if "conv" not in _LUNA_SESSION:
        _LUNA_SESSION["conv"] = _make_conversation()
    return _LUNA_SESSION["conv"]


def _elevenlabs_tts(text: str, voice_id: str, key: str):
    """Spricht Text mit ElevenLabs -> MP3-Bytes, None bei Fehler (JARVIS J2: gemeinsam mit dem Bot in core/alltag)."""
    from ...core.alltag import elevenlabs_tts
    return elevenlabs_tts(text, voice_id, key)


@app.post("/api/antraege/{antrag_id}/mehr-info")
async def mehr_info(antrag_id: str):
    a = antraege.get(antrag_id) or {}
    titel = (a.get("titel") or antrag_id)[:90]
    beschreibung = (a.get("beschreibung") or "(keine)")[:1500]
    conv = _make_conversation()
    if conv is not None:
        # Voll-agentisch: LUNA bewertet mit echten Werkzeugen (delegate an CTO/CFO, recherche_beauftragen).
        auftrag = (
            "Hole mehr Infos zu diesem offenen Antrag und bewerte ihn entscheidungsreif fuer den CEO. "
            "Konsultiere dazu den CTO (technische Machbarkeit) und den CFO (grobe Kosten) per 'delegate'; "
            "wenn externe Fakten fehlen, nutze 'recherche_beauftragen'. Fasse danach in max. 6 Saetzen "
            "zusammen: Nutzen, Machbarkeit, Kosten, klare Empfehlung (freigeben/ablehnen/nachschaerfen). "
            "Lege selbst KEINEN neuen Antrag an und entscheide nicht -- nur bewerten.\n\n"
            f"Antrag {antrag_id} -- Titel: {titel}\nBeschreibung: {beschreibung}")
        try:
            bewertung = (await asyncio.to_thread(conv.respond, auftrag)).strip()
        except Exception as exc:
            bewertung = f"(Agentische Bewertung fehlgeschlagen: {str(exc)[:160]})"
        tid = None  # delegate/recherche legen ihre eigenen Tickets an
    else:
        # Fallback (lokal/ohne Anthropic-Key): ein einfacher Gemini-Bewertungs-Call.
        prompt = ("Du bist ein erfahrener Berater (CTO/CFO-Sicht) eines Agenten-Unternehmens. Bewerte den "
                  "folgenden Antrag KURZ (max. 5 Saetze): Nutzen, technische Machbarkeit, grobe Kosten, "
                  "Empfehlung (freigeben/ablehnen/nachschaerfen). Antwort auf Deutsch.\n\n"
                  f"Titel: {titel}\nBeschreibung: {beschreibung}")
        bewertung = _llm([{"role": "user", "content": prompt}]) or "(Bewertung aktuell nicht verfügbar.)"
        tid = research.erstellen(f"Mehr Infos/Bewertung zum Antrag: {titel}", abteilung="Head of Agents")
    notifications.enqueue(f"Agenten-Bewertung zu '{titel}': {bewertung}",
                          abteilung="Berater/CTO/CFO", kategorie="bewertung", detail=bewertung)
    return JSONResponse({"ok": True, "ticket": tid, "bewertung": bewertung, "state": _state()})


LUNA_SYS = ("Du bist LUNA, der Head of Agents eines KI-Agenten-Unternehmens und Nils' persönlicher "
            "Assistent. Antworte kurz, hilfsbereit und auf Deutsch mit echten Umlauten (ä, ö, ü, ß -- "
            "niemals ae/oe/ue/ss). Du hilfst beim Bearbeiten von Anträgen, Meldungen und Aufgaben.")


def _cloud(quelle: str, *, timeout: float = 60):
    """CLAUDE_AKTIV C3: Claude (Anthropic-Schluessel gesetzt) sonst Gemini -- mit Kostenerfassung. -> (client, anbieter)."""
    from ...core.claude_api import cloud_client, kosten_protokoll
    from ...core.kosten import KostenStore
    return cloud_client(_google_secrets(), timeout=timeout,
                        protokoll=kosten_protokoll(KostenStore(ROOT / "finance" / "kosten-log.jsonl"), quelle))


def _cloud_auslesen(quelle: str) -> dict:
    """Parameter fuer `Postings.auslesen` (Client + schnelles Modell); ohne Zugang leer -> Fehlerhinweis im Formular."""
    from ...core.claude_api import modell
    client, anb = _cloud(quelle)
    return {"client": client, "modell": modell(anb, "schnell")} if client else {}


def _llm(messages):
    """Ein kurzer LLM-Aufruf: Claude Haiku 5.5 (CLAUDE_AKTIV C3), sonst Gemini, sonst OpenAI. Leck-geschuetzt. Leer bei Fehler."""
    from ...core.claude_api import modell as _modell
    client, anb = _cloud("web-kurz")
    if client is None and not os.environ.get("OPENAI_API_KEY"):
        return ""
    try:
        import openai

        from ...governance.leak_guard import is_redactable_secret, redact
        if client is None:
            client, model = openai.OpenAI(api_key=os.environ["OPENAI_API_KEY"]), "gpt-4o-mini"
        else:
            model = _modell(anb, "schnell")
        r = client.chat.completions.create(model=model, messages=messages, max_tokens=1600)
        out = (r.choices[0].message.content or "").strip()[:1600]
        sec = [v for v in os.environ.values() if is_redactable_secret(v)]
        return redact(out, sec)
    except Exception as exc:
        return f"(LLM-Fehler: {str(exc)[:120]})"


# -- Paket D L2: LUNA-Desktop (MACO470) -- Werkzeuge fuer das lokale Sprachmodell --------------------------------------
_DESKTOP = None


def _desktop():
    global _DESKTOP
    if _DESKTOP is None:
        from ...core.desktop_werkzeuge import DesktopWerkzeuge
        _DESKTOP = DesktopWerkzeuge(_ctx_cached)
    return _DESKTOP


@app.get("/api/desktop/werkzeuge")
async def desktop_werkzeuge():
    from ...core.desktop_werkzeuge import gruppen, specs
    return JSONResponse({"ok": True, "werkzeuge": specs(), "gruppen": gruppen()})


@app.post("/api/desktop/werkzeug")
async def desktop_werkzeug(request: Request):
    b = await request.json()
    args = b.get("args") if isinstance(b.get("args"), dict) else {}
    r = await asyncio.to_thread(_desktop().ausfuehren, str(b.get("name") or ""), args, str(b.get("zug") or ""))
    return JSONResponse(r, status_code=200 if r.get("ok") or "nicht verfuegbar" in r.get("fehler", "") else 403)


@app.post("/api/chat")
async def chat(request: Request):
    body = await _json(request)
    msg = (body.get("message") or "").strip()
    if not msg:
        return JSONResponse({"reply": ""})
    # Echte LUNA: volle HoaConversation (Persona + Tools + Verlauf). Der Orb spricht so mit der
    # gleichen LUNA wie Telegram. Fallback: einfacher Persona-LLM-Call ohne Anthropic-Key.
    conv = _luna_session()
    if conv is not None:
        try:
            reply = await asyncio.to_thread(conv.respond, msg[:2000])
            return JSONResponse({"reply": reply or "(keine Antwort)"})
        except Exception as exc:
            print(f"[luna chat] Fehler, Fallback auf einfachen LLM: {exc}", flush=True)
    messages = [{"role": "system", "content": LUNA_SYS}]
    for h in (body.get("history") or [])[-8:]:
        rolle = "assistant" if h.get("role") == "luna" else "user"
        messages.append({"role": rolle, "content": str(h.get("text", ""))[:1200]})
    messages.append({"role": "user", "content": msg[:2000]})
    return JSONResponse({"reply": _llm(messages) or "(Kein Modell verfügbar.)"})


@app.post("/api/tts")
async def tts(request: Request):
    """Spricht Text mit LUNAs ElevenLabs-Stimme (Premium). Liefert MP3. 503/502, wenn nicht
    verfuegbar -> das Frontend faellt dann auf die Browser-Stimme zurueck."""
    body = await _json(request)
    text = (body.get("text") or "").strip()
    if not text:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "kein Text")
    key = _secret("ELEVENLABS_API_KEY")
    if not key:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "TTS nicht konfiguriert")
    # LUNA-OS spricht mit der deutschen Stimme „Lola" (CEO-Wahl); per .env LUNA_OS_VOICE_ID ueberschreibbar.
    from ..voice.voices import GERMAN_VOICES
    lola = next((v["id"] for v in GERMAN_VOICES if v["name"] == "Lola"), GERMAN_VOICES[0]["id"])
    voice_id = _secret("LUNA_OS_VOICE_ID") or lola
    audio = await asyncio.to_thread(_elevenlabs_tts, text[:1500], voice_id, key)
    if not audio:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "TTS fehlgeschlagen")
    return Response(content=audio, media_type="audio/mpeg")


@app.post("/api/sehen")
async def sehen(request: Request):
    """LUNAs Augen: nimmt einen Screenshot (base64-PNG vom Orb) + optionale Frage und liefert eine
    Beschreibung via Vision-Modell (Gemini, gratis). Der Screenshot kommt vom Orb (Screen-Recording)."""
    import base64

    from runner.vision import bild_lesen
    body = await _json(request)
    b64 = (body.get("bild_base64") or "").strip()
    if not b64:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "kein Bild")
    try:
        img = base64.b64decode(b64)
    except Exception:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "ungueltiges Bild")
    res = await asyncio.to_thread(bild_lesen, img, (body.get("frage") or ""))
    return JSONResponse(res)


# ---- Second Brain (Wissensbasis) ----
def _brain_item_dto(e):
    return {"id": e.get("id"), "titel": e.get("titel") or (e.get("text", "")[:50]),
            "text": e.get("text", ""), "tags": e.get("tags", []), "quelle": e.get("quelle", "notiz"),
            "ts": e.get("ts", "")}


@app.get("/api/brain")
def brain_liste(q: str = ""):
    q = (q or "").strip()
    if q:
        # quellenuebergreifend, wenn die volle LUNA-ctx verfuegbar ist; sonst nur der Wissensspeicher.
        ctx = _ctx_cached()
        if ctx is not None:
            from ...core.hoa_tools import _brain_suchen
            res = _brain_suchen(q, ctx, [])
            return {"q": q, "treffer": res.get("treffer", [])}
        return {"q": q, "treffer": [{"quelle": "brain:" + e.get("quelle", "notiz"),
                                     "titel": e.get("titel") or e.get("text", "")[:50],
                                     "text": e.get("text", "")[:300], "ref": e.get("id", "")}
                                    for e in brain.suchen(q)]}
    return {"items": [_brain_item_dto(e) for e in brain.list(40)]}


@app.post("/api/brain")
async def brain_merken(request: Request):
    body = await _json(request)
    text = (body.get("text") or "").strip()
    if not text:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "kein Text")
    bid = brain.merken(text, titel=(body.get("titel") or ""), tags=body.get("tags") or [], quelle="ceo")
    _changelog("LUNA-OS", f"Wissen im Second Brain gemerkt ({bid})", "CEO ueber LUNA-OS", "brain")
    return JSONResponse({"ok": True, "id": bid, "items": [_brain_item_dto(e) for e in brain.list(40)]})


# Org-Hierarchie (stabil, aus governance/organigramm.md). Status wird live aus dem Aktivitaetsprotokoll
# hergeleitet: kuerzlich aktiv -> 'active', vorhanden aber ruhig -> 'standby', geplant/nicht aktiviert -> 'offline'.
_DEPARTMENTS = [
    ("berater", "01 · Berater", "Unternehmensberater / Innovation", []),
    ("cao", "02 · CAO", "Admin & Operations", []),
    ("cfo", "03 · CFO", "Finance", []),
    ("cro", "04 · CRO", "Revenue / Sponsoring", []),
    ("ciso", "05 · CISO", "Security", []),
    ("cbo", "06 · CBO", "Business Development", []),
    ("cpo", "07 · CPO", "Product", []),
    ("cto", "08 · CTO", "IT / Technik", [("backend", "Backend", "offline"),
                                         ("devops", "DevOps/Infra", "offline")]),
    ("cxo", "09 · CXO", "Experience", []),
    ("cco", "10 · CCO", "Content / Marketing", [("cutter", "Video-Cutter", "standby")]),
    ("cdo", "11 · CDO", "Data", []),
    ("chro", "12 · CHRO", "People", []),
    ("clo", "13 · CLO", "Legal", []),
    ("cko", "14 · CKO", "Knowledge", []),
    ("researcher", "15 · Researcher", "Web-Recherche", []),
    ("cio", "16 · CIO", "Investment", [("risk", "Risk-Agent", "standby")]),
    ("vid", "17 · VID", "Videograf-Berater", []),
    ("cmo", "18 · CMO", "Marketing Manager", []),
]


def _aktive_akteure(minuten: int = 90) -> set:
    """Kleingeschriebene Kuerzel der Akteure, die in den letzten N Minuten etwas getan haben."""
    from datetime import datetime, timedelta
    grenze = (datetime.now() - timedelta(minutes=minuten)).isoformat(timespec="seconds")
    aktiv = set()
    for e in _aktivitaet_letzte(200):
        if (e.get("ts") or "") >= grenze:
            aktiv.add((e.get("akteur") or "").strip().lower())
    return aktiv


@app.get("/api/agenten")
def agenten():
    """Org-Mindmap der Agenten mit Live-Status (active/standby/offline)."""
    aktiv = _aktive_akteure()

    def _status(key: str, default: str = "standby") -> str:
        aliases = {key}
        if key == "berater":
            aliases |= {"beratung", "innovation"}
        if key == "cio":
            aliases.add("investment")
        if key == "researcher":
            aliases.add("recherche")
        return "active" if any(al in a for a in aktiv for al in aliases) else default

    depts = []
    for key, name, rolle, subs in _DEPARTMENTS:
        st = _status(key)
        # Researcher gilt als aktiv, wenn offene Tickets laufen
        if key == "researcher" and [t for t in research.list() if t.get("status") in ("offen", "in_arbeit")]:
            st = "active"
        depts.append({"key": key, "name": name, "rolle": rolle, "status": st,
                      "subs": [{"key": sk, "name": sn, "status": ss} for sk, sn, ss in subs]})
    luna_active = bool(aktiv & {"head of agents", "luna", "ceo", "mac-aktuator", "cfo", "cto"}) or True
    return {
        "ceo": {"name": "CEO (Nils)", "rolle": "Auftraggeber", "status": "human"},
        "luna": {"name": "LUNA", "rolle": "Head of Agents", "status": "active" if luna_active else "standby"},
        "departments": depts,
        "stand": _now_iso(),
    }


def _agenten_nutzung():
    from ...core.agenten_profil import AgentenNutzung
    return AgentenNutzung(ROOT / "agenten_nutzung" / "log.jsonl")


@app.get("/api/agenten/{key}/profil")
def agent_profil(key: str):
    """Profil eines Agenten (AGENTEN_AUSBAU A1): Charta, Skills, Quellen mit Stand, Watcher-Themen + letzte Funde,
    Nutzung 30/90 Tage. Nur lesend; keine Inhalte der Anfragen."""
    from ...core.agenten_profil import profil
    try:
        return profil(ROOT, key, watch_log=ROOT / "watch" / "log.jsonl", nutzung=_agenten_nutzung())
    except KeyError:
        raise HTTPException(404, "Unbekannter Agent")


@app.get("/api/agenten-uebersicht")
def agenten_uebersicht():
    from ...core.agenten_profil import uebersicht
    return {"agenten": uebersicht(ROOT, watch_log=ROOT / "watch" / "log.jsonl", nutzung=_agenten_nutzung())}


def _now_iso():
    from datetime import datetime
    return datetime.now().isoformat(timespec="seconds")


@app.get("/api/overview")
def overview():
    """Command-Center-Uebersicht: reale Counts, Provider-Status (aus .env), Agentenliste."""
    offene = _offene_antraege()
    offene_research = [t for t in research.list() if t.get("status") in ("offen", "in_arbeit")]
    from ...core.claude_api import gemini_key
    providers = [{"name": n, "connected": bool(gemini_key(_secrets_dict()) if k == "GEMINI_API_KEY" else _secret(k))}
                 for n, k in (
        ("Claude", "ANTHROPIC_API_KEY"), ("Gemini", "GEMINI_API_KEY"), ("OpenAI", "OPENAI_API_KEY"),
        ("ElevenLabs", "ELEVENLABS_API_KEY"), ("Deepgram", "DEEPGRAM_API_KEY"), ("Brave", "BRAVE_API_KEY"),
        ("GitHub", "GITHUB_TOKEN"), ("Google", "GOOGLE_OAUTH_REFRESH_TOKEN"))]
    agenten = [
        {"name": "LUNA Core", "status": "active"},
        {"name": "Researcher", "status": "active" if offene_research else "standby"},
        {"name": "Berater", "status": "standby"},
        {"name": "CTO / IT", "status": "standby"},
        {"name": "CFO / Finance", "status": "standby"},
        {"name": "Self-Maintenance", "status": "active"},
    ]
    return {
        "counts": {
            "antraege": len(offene),
            "meldungen": len(notifications.pending()),
            "research": len(offene_research),
            "wissen": len(brain.list(100000)),
            "aktivitaet": len(_aktivitaet_letzte(100000)),
        },
        "providers": providers,
        "providers_connected": sum(1 for p in providers if p["connected"]),
        "agenten": agenten,
        "monatsbudget": _budget(),
    }


def _investment_engine():
    """Lazy InvestmentEngine aus den .env-Keys (Capability). Advisory, keine Trades."""
    _secret("X")  # befuellt _SECRETS_CACHE["d"]
    from ...investment.engine import InvestmentEngine
    from ...investment.providers import MarketData
    md = MarketData(secrets=_SECRETS_CACHE.get("d", {}))
    return InvestmentEngine(md, inv_store, brain=brain.merken)


def _paper_broker():
    """Alpaca-Paper-Broker aus den .env-Keys (Capability). Read-only genutzt; inert ohne Keys."""
    from ...investment.broker import AlpacaPaperBroker
    s = _secrets_dict()
    return AlpacaPaperBroker(s.get("ALPACA_API_KEY", ""), s.get("ALPACA_API_SECRET", ""))


def _letzte_shortlist():
    scr = inv_store.list("screening")
    return scr[-1].get("shortlist", []) if scr else []


@app.get("/api/investment")
def investment():
    eng = _investment_engine()
    st = eng.status()
    pause = inv_store.pause_info()                                     # VORSCHLAGSPAUSE P1
    return {
        "modus": st["modus"],
        "pause": pause,
        "provider": [{"name": p["name"], "konfiguriert": p.get("konfiguriert")} for p in st["provider"]],
        "fehlende_keys": [p["name"] for p in st["fehlende_keys"]],
        "watchlist": st["watchlist"],
        "scorecard": eng.scorecard(),
        "historie": inv_store.historie(),
        "shortlist": _letzte_shortlist()[:12],
        "vorschlaege": [{"symbol": s.get("symbol"), "aktion": s.get("aktion"), "grund": s.get("grund"),
                         "risiko_label": s.get("risiko_label"), "konfidenz": s.get("konfidenz"),
                         "quellen": s.get("quellen", []), "ts": s.get("ts")}
                        for s in reversed(inv_store.list("suggestions"))][:15] if not pause["pausiert"] else [],
        "insider": [{"symbol": s.get("symbol"), "cluster": s.get("cluster"), "betrag": s.get("betrag"),
                     "rolle": s.get("rolle"), "konfidenz": s.get("konfidenz"),
                     "filing_url": s.get("filing_url"), "datum": s.get("datum"), "ts": s.get("ts")}
                    for s in inv_store.insider_signals(15)],
    }


def _inum(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _investment_loop_payload() -> dict:
    """Lern-Loop-Daten fuer das Command-Center: Kennzahlen (gesamt/je Version/je Anlageklasse), Fehler-Verlauf,
    offene Prognosen und das Abweichungs-Register. Liest die vom Bot geschriebene Datei (geteiltes Volume)."""
    from ...investment.autonomy_policy import AutonomyPolicy
    from ...investment.forecaster import Forecaster
    from ...investment.insider import InsiderModel
    fc = Forecaster(loop_store)
    modus = inv_store.mode()
    devs = loop_store.list("inv_deviations")
    fcs = loop_store.list("inv_forecasts")
    feats = loop_store.list("inv_features")
    bewertet = {d.get("forecast_id") for d in devs}
    offen = [f for f in fcs if f.get("id") not in bewertet]
    return {
        "modell_version": Forecaster.MODELL_VERSION,
        "kennzahlen": fc.kennzahlen(),
        "verlauf": fc.verlauf(),
        "insider_kontrolle": InsiderModel(None, loop_store).markt_kontrolle(),

        "offene_prognosen": [
            {"symbol": f.get("symbol"), "asset": f.get("asset", "aktie"), "richtung": f.get("richtung"),
             "ziel_return_pct": _inum(f.get("ziel_return_pct")), "konfidenz": _inum(f.get("konfidenz")),
             "erstellt_am": f.get("erstellt_am"), "faellig_am": f.get("faellig_am")}
            for f in reversed(offen)][:20],
        "register": [
            {"symbol": d.get("symbol"), "asset": d.get("asset", "aktie"),
             "prognose_return_pct": _inum(d.get("prognose_return_pct")),
             "real_return_pct": _inum(d.get("real_return_pct")), "fehler_abs_pct": _inum(d.get("fehler_abs_pct")),
             "richtungstreffer": bool(d.get("richtungstreffer")),
             "besser_als_baseline": bool(d.get("besser_als_baseline")), "backtest": bool(d.get("backtest")),
             "faellig_am": d.get("faellig_am"), "modell_version": d.get("modell_version")}
            for d in reversed(devs)][:20],
        "panel": {"symbole": len({e.get("symbol") for e in feats}), "snapshots": len(feats),
                  "letzter": loop_store.last_datum("inv_features")},
        "leitplanken": {"modus": modus, "autonom_aktiv": modus in ("paper", "live"),
                        "konfiguration": AutonomyPolicy().konfiguration()},
    }


@app.get("/api/investment/loop")
def investment_loop():
    return _investment_loop_payload()


@app.post("/api/investment/sammeln")
async def investment_sammeln():
    """'Jetzt sammeln': Merkmals-/Preis-Snapshot der Watchlist+Universum + faellige Prognosen/Abgleich --
    fuellt den Walk-Forward-Loop sofort (statt bis 07:00 zu warten). Advisory, keine Trades."""
    eng = _investment_engine()

    def run():
        from ...investment.features import FeatureCollector
        from ...investment.forecaster import Forecaster
        from ...investment.universe import panel
        wl = eng.store.watchlist()
        r = FeatureCollector(eng.market, loop_store).collect(wl)
        fc = Forecaster(loop_store)
        p = fc.prognostizieren(panel(wl))
        a = fc.auswerten()
        return {"gesammelt": len(r.get("gesammelt", [])), "uebersprungen": len(r.get("uebersprungen", [])),
                "prognosen_neu": len(p.get("erstellt", [])), "ausgewertet": a.get("neu_bewertet", 0),
                "hinweise": r.get("hinweise", [])[:3]}

    res = await asyncio.to_thread(run)
    return JSONResponse({"ok": True, **res, "loop": _investment_loop_payload()})


@app.post("/api/investment/backfill")
async def investment_backfill(request: Request):
    """Historie-Backfill (echte Tageskurse seit `seit`) + rueckwirkender Backtest -> Register/KPIs sofort gefuellt.
    Backtest schaltet keine Autonomie frei (nur Live zaehlt). Advisory, keine Trades."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    seit = (body.get("seit") or "2026-01-01").strip()
    eng = _investment_engine()

    def run():
        from ...investment.backfill import Backfill
        from ...investment.features import BASELINES
        from ...investment.forecaster import Forecaster
        from ...investment.universe import panel
        ziele = panel(eng.store.watchlist()) + BASELINES
        bf = Backfill(eng.market, loop_store)
        h = bf.lade_historie(ziele, seit=seit)
        b = bf.backtest()
        Forecaster(loop_store).prognostizieren(panel(eng.store.watchlist()))   # aktuelle Prognose(n)
        from ...investment.insider import InsiderModel                          # v4 = Insider-Discovery, 30-Tage
        im = InsiderModel(eng.market, loop_store)
        iv = im.backtest(seit=seit)
        il = im.live_prognosen()
        return {"zeilen_neu": h.get("zeilen_neu", 0), "auswertungen_neu": b.get("auswertungen_neu", 0),
                "insider_auswertungen_neu": iv.get("auswertungen_neu", 0),
                "insider_wochen": iv.get("insider_wochen", 0),
                "insider_live_prognosen": len(il.get("erstellt", [])),
                "hinweise": (h.get("hinweise", []) + iv.get("hinweise", []))[:8]}

    res = await asyncio.to_thread(run)
    return JSONResponse({"ok": True, **res, "loop": _investment_loop_payload()})


@app.post("/api/investment/screen")
async def investment_screen():
    eng = _investment_engine()
    r = await asyncio.to_thread(eng.screen_und_vorschlagen)
    return JSONResponse({"ok": True, "erstellt": len(r.get("erstellt", [])),
                         "abgelehnt": len(r.get("vom_risk_abgelehnt", [])),
                         "hinweise": r.get("hinweise", []), "investment": investment()})


@app.post("/api/investment/insider-scan")
async def investment_insider_scan():
    """Insider-Screen (SEC Form 4) ueber die Watchlist -> Signale/Alerts. Advisory, keine Trades."""
    eng = _investment_engine()
    r = await asyncio.to_thread(eng.insider_scan)
    return JSONResponse({"ok": True, "signale": len(r.get("signale", [])),
                         "hinweise": r.get("hinweise", []), "investment": investment()})


# -- Collab-CRM: Instagram-Webhook (nur Empfang/Tracken -- kein Senden) --
def _instagram():
    _secret("X")  # befuellt _SECRETS_CACHE["d"]
    from ...governance.instagram import InstagramAuth, InstagramMessaging
    return InstagramMessaging(InstagramAuth.from_env(_SECRETS_CACHE.get("d", {})))


@app.get("/api/webhook/instagram")
async def instagram_verify(request: Request):
    """Meta-Verify-Handshake (GET): gibt hub.challenge zurueck, wenn der Verify-Token stimmt."""
    p = request.query_params
    challenge = _instagram().verify_challenge(p.get("hub.mode", ""), p.get("hub.verify_token", ""),
                                              p.get("hub.challenge", ""))
    if challenge is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Verify fehlgeschlagen.")
    return Response(content=challenge, media_type="text/plain")


@app.post("/api/webhook/instagram")
async def instagram_webhook(request: Request):
    """Eingehende Instagram-DMs -> CrmStore. HMAC-Signatur pflicht. Nur Empfang, kein Senden."""
    ig = _instagram()
    body = await request.body()
    if not ig.signatur_gueltig(body, request.headers.get("x-hub-signature-256", "")):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Signatur ungueltig.")
    try:
        payload = json.loads(body.decode("utf-8"))
    except Exception:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Payload kein JSON.")
    erfasst = 0
    for n in ig.nachrichten_aus_webhook(payload):
        absender = n.get("absender") or "unbekannt"
        r = crm_store.verarbeite_eingang(absender, n["text"], quelle="instagram", absender=absender,
                                         extern_id=n.get("extern_id", ""))
        if not r.get("mid"):
            continue
        erfasst += 1
        # Auch ins Collab-Radar-Voll-Archiv spiegeln (eingehend) -> Radar waechst in Echtzeit mit, unabhaengig
        # von der (fuer grosse Postfaecher unzuverlaessigen) Konversations-Enumeration.
        try:
            ig_inbox_store.nachricht_hinzu(absender, absender, richtung="ein", text=n.get("text", ""),
                                           medien=False, extern_id=n.get("extern_id", ""),
                                           ts_msg=str(n.get("ts") or ""))
        except Exception:
            pass
        if r.get("kategorie") == "kooperation":   # nur Kooperationsanfragen melden (kein Spam bei Privatem)
            try:
                notifications.enqueue(f"Neue Kooperations-DM von {r['firma']} (Instagram): {n['text'][:180]}",
                                      abteilung="CRO", kategorie="anliegen",
                                      detail="Collab-CRM -> pruefen/antworten (kein Auto-Senden).")
            except Exception:
                pass
            try:
                brain.merken(f"Instagram-Kooperationsanfrage von {r['firma']}: {n['text'][:240]}",
                             titel=f"Collab-Anfrage {r['firma']}", tags=["crm", "cro", "instagram"],
                             quelle="crm", ref="crm:" + (n.get("extern_id") or r["mid"]))
            except Exception:
                pass
    return JSONResponse({"ok": True, "erfasst": erfasst})


@app.get("/api/crm")
def crm():
    """Collab-CRM (CRO): Pipeline-Uebersicht, Firmen (nach letztem Kontakt) + offene To-dos. Nur Lesen."""
    firmen = crm_store.firmen()
    firmen.sort(key=lambda f: f.get("letzter_kontakt") or "", reverse=True)
    return {
        "uebersicht": crm_store.uebersicht(),
        "firmen": [{"firma": f.get("firma"), "status": f.get("status"), "nachrichten": f.get("nachrichten"),
                    "quelle": f.get("quelle"), "letzter_kontakt": f.get("letzter_kontakt")}
                   for f in firmen][:40],
        "todos": [{"id": t.get("id"), "firma": t.get("firma"), "vorschlag": t.get("vorschlag"),
                   "begruendung": t.get("begruendung"), "ts": t.get("ts")}
                  for t in crm_store.todos(nur_offen=True)][:40],
    }


@app.get("/api/crm/konversation")
def crm_konversation(firma: str):
    msgs = crm_store.konversation(firma)
    return {"firma": firma, "nachrichten": [{"richtung": m.get("richtung"), "text": m.get("text"),
            "kategorie": m.get("kategorie"), "ts": m.get("ts"), "quelle": m.get("quelle")}
            for m in msgs][-50:]}


@app.get("/api/crm/timeline")
def crm_timeline(firma: str = ""):
    """Phase 20: kanaluebergreifende Nachrichten-Timeline (Instagram/Mail/... chronologisch)."""
    return {"nachrichten": crm_store.timeline(firma=(firma or None), limit=120)}


@app.post("/api/crm/todo/{todo_id}/erledigen")
def crm_todo_erledigen(todo_id: str):
    crm_store.todo_erledigen(todo_id)
    return JSONResponse({"ok": True})


# -- Kunden-Stammdaten (KUNDEN_FINANZEN Etappe 2; Modul crm ueber den Pfad /api/crm) -----------------------------

def _von(request: Request) -> str:
    u = getattr(request.state, "user", None) or {}
    return "LUNA-OS:" + (u.get("username") or "ceo")


def _kunden_aktion(fn):
    """Fachfehler als {ok: false, hinweis} (200), damit die Oberflaeche den Grund anzeigen kann."""
    try:
        return {"ok": True} | fn()
    except DubletteFehler as exc:
        return {"ok": False, "hinweis": str(exc), "dublette": exc.nummern}
    except KeyError as exc:
        return {"ok": False, "hinweis": f"Nicht gefunden: {exc.args[0] if exc.args else ''}"}
    except ValueError as exc:
        return {"ok": False, "hinweis": str(exc)}


def _mit_aufraeumen(fn, von: str = "LUNA"):
    """Aktion ausfuehren und danach erledigte Kalender-Erinnerungen (Angebot angenommen/abgelehnt, Rechnung bezahlt/
    storniert) sofort aus LUNAs Kalender loeschen. Fehler beim Aufraeumen blockieren die Aktion nie (Bot holt nach)."""
    def tun():
        r = fn()
        try:
            from ...core.erinnerungen import erledigte_entfernen
            weg = erledigte_entfernen(kunden_store.bh, _google(), von=von)
        except Exception:
            weg = []
        if weg:
            r = dict(r) | {"hinweise": list(r.get("hinweise") or [])
                           + [f"{len(weg)} Kalender-Erinnerung(en) entfernt ({', '.join(sorted({x['bezug'] for x in weg}))})."]}
        return r
    return tun


@app.get("/api/crm/kunden")
def kunden_liste(suche: str = ""):
    """Firmen mit Firmenkundennummer + Collab-Firmen, die noch keiner Nummer zugeordnet sind."""
    zuordnung = kunden_store.collab_zuordnung()
    ohne = [{"firma": f.get("firma"), "status": f.get("status"), "nachrichten": f.get("nachrichten"),
             "quelle": f.get("quelle"), "letzter_kontakt": f.get("letzter_kontakt")}
            for f in crm_store.firmen() if (f.get("firma") or "").strip().lower() not in zuordnung]
    ohne.sort(key=lambda f: f.get("letzter_kontakt") or "", reverse=True)
    return {"firmen": kunden_store.firmen(suche=suche), "collab_ohne_nummer": ohne}


@app.get("/api/crm/kunden/{nummer}")
def kunden_detail(nummer: str):
    f = kunden_store.firma(nummer)
    if not f:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Firmenkundennummer")
    from ...core.firmendaten import NAMEN, luecken, offene_vorschlaege
    v = offene_vorschlaege(kunden_store.bh.eintraege()).get(f["nummer"]) or {}
    nummern = set(f.get("nummern") or [f["nummer"]])
    try:                                                          # KONTAKTE K2: offene To-dos dieser Firma
        todos = [a for g in _todo_namen(_aufgaben().liste(mit_erledigt=False)).values() for a in g
                 if a.get("kunde") in nummern]
    except Exception:
        todos = []
    from ...core.kontakt_mail import aktiv as _km_aktiv
    ap_mails: dict = {}                                           # KONTAKTE K4: Mails je Ansprechpartner (Akte)
    try:
        for x in _akte().akte(f["nummer"]):
            if x.get("ansprechpartner"):
                ap_mails[x["ansprechpartner"]] = ap_mails.get(x["ansprechpartner"], 0) + 1
    except KeyError:
        pass
    return {"firma": f, "buchungen": _firma_buchungen(f["nummer"]), "luecken": luecken(f), "feldnamen": NAMEN,
            "todos": todos, "kontakt_mail": _km_aktiv(), "ap_mails": ap_mails,
            "vorschlaege": v.get("vorschlaege") or {}, "vorschlag_quelle": v.get("quelle", ""),
            "vorschlag_ts": v.get("ts", "")}


def _akte():
    from ...core.firmenakte import Firmenakte
    return Firmenakte(kunden_store.bh, kunden_store)


@app.get("/api/crm/kunden/{nummer}/akte")
def kunden_akte(nummer: str):
    """Etappe 24: Dokumente und Mails der Firma (neueste zuerst)."""
    from ...core.firmenakte import ARTEN
    try:
        doks = _akte().akte(nummer)
        firma = (nummer or "").strip().upper()                     # Etappe 30: Lieferungen der Auftraege dieser Firma
        nrs = {x["nummer"] for x in _auftraege().liste() if x["firma"] == firma}
        from ...core.postings import kampagnen                         # P4: Kampagnen-Historie je Kunde
        return {"dokumente": doks, "arten": ARTEN, "lieferungen": _lieferungen().fuer_auftraege(nrs),
                "kampagnen": kampagnen(kunden_store.bh.eintraege(), firma)}
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Firma") from None


@app.get("/api/crm/kunden/{nummer}/mails/verlauf")
def kunden_mails_verlauf(nummer: str, ap: str = ""):
    """Chat-Verlauf der Mails einer Firma (optional nur eines Ansprechpartners), aelteste zuerst -- gleiches Layout wie der
    Fanclub-Verlauf (CEO 2026-12-09). Nur lesend aus der Firmenakte."""
    from ...core.geschaeft_verlauf import verlauf
    try:
        docs = _akte().akte(nummer)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Firma") from None
    sec = _google_secrets()
    eigene = _eigene_adressen() + [x for x in (sec.get("NILS_MAIL_USER", ""), sec.get("ALLINKL_MAIL_USER", "")) if "@" in x]
    return verlauf(kunden_store.bh, docs, eigene, ap=ap)


@app.post("/api/crm/akte/{did}/unterlage")
async def akte_unterlage_korrigieren(did: str, request: Request):
    """UNTERLAGEN U3: Art/Richtung/Ausblenden einer Akten-Datei korrigieren -- {"i": N, "art"?, "richtung"?, "ausgeblendet"?}."""
    from ...core.unterlagen import korrigieren
    body = await _json(request)
    try:
        return {"ok": True, "korrektur": korrigieren(kunden_store.bh, did, int(body.get("i", -1)), art=body.get("art"),
                                                     richtung=body.get("richtung"), ausgeblendet=body.get("ausgeblendet"),
                                                     von=_von(request))}
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekanntes Dokument") from None
    except (TypeError, ValueError) as exc:
        return {"ok": False, "hinweis": str(exc)}


@app.get("/api/crm/akte/nachholen")
def akte_nachholen_plan():
    """UNTERLAGEN U3 Trockenlauf: welche Anhaenge alter Akten-Mails als Einzeldateien abgelegt wuerden (liest nur)."""
    from ...core.unterlagen import nachhol_plan
    plan = nachhol_plan(kunden_store.bh)
    return {"plan": plan, "mails": len(plan), "dateien": sum(len(p["neu"]) for p in plan)}


@app.post("/api/crm/akte/nachholen")
async def akte_nachholen(request: Request):
    """UNTERLAGEN U3 produktiv: nur mit {"bestaetigt": true} (CEO-Go) -- legt die Anhaenge laut Trockenlauf ab."""
    from ...core.firmenakte import Firmenakte
    from ...core.unterlagen import nachholen
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Nur mit bestaetigt=true (nach Trockenlauf und CEO-Go)."}
    return {"ok": True, "ergebnis": nachholen(Firmenakte(kunden_store.bh, kunden_store), von=_von(request))}


@app.get("/api/crm/kunden/{nummer}/kennzahlen")
def kunden_kennzahlen(nummer: str, request: Request):
    """FIRMENSEITE F1: vier Kennzahlen fuer den Kopf der Firmenseite, nur lesend, Geldwerte je Nutzerrecht."""
    from ...core.buchhaltung import jetzt as _jetzt
    from ...core.firma_kennzahlen import kennzahlen
    e = kunden_store.bh.eintraege()
    firmen = kunden_store._falte(e)[0]
    haupt = kunden_store.haupt(firmen, nummer)
    if not haupt:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Firma")
    try:
        eigene = _eigene_adressen()
    except Exception:
        from ...core.eingangsbelege import BELEG_ABSENDER_STANDARD
        eigene = BELEG_ABSENDER_STANDARD.split(",")
    u = getattr(request.state, "user", None) or _ceo_user()
    return kennzahlen(e, firmen, haupt, je_jahr=_firma_buchungen(haupt)["je_jahr"], apps=erlaubte_apps(u),
                      heute=_jetzt().date().isoformat(), eigene=eigene)


@app.get("/api/crm/kunden/{nummer}/zeitachse")
def kunden_zeitachse(nummer: str, request: Request, gruppe: str = "", ab: int = 0):
    """FIRMENSEITE F5: alles mit der Firma auf einer Zeitachse (nur lesend), Filter je Gruppe, 50 Eintraege je Seite."""
    from ...core.zeitachse import GRUPPEN, zeitachse
    e = kunden_store.bh.eintraege()
    firmen = kunden_store._falte(e)[0]
    haupt = kunden_store.haupt(firmen, nummer)
    if not haupt:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Firma")
    try:
        eigene = _eigene_adressen()
    except Exception:
        from ...core.eingangsbelege import BELEG_ABSENDER_STANDARD
        eigene = BELEG_ABSENDER_STANDARD.split(",")
    u = getattr(request.state, "user", None) or _ceo_user()
    alle = zeitachse(e, firmen, haupt, apps=erlaubte_apps(u), eigene=eigene)
    je = {g: sum(1 for x in alle if x["gruppe"] == g) for g in GRUPPEN}
    liste = [x for x in alle if not gruppe or x["gruppe"] == gruppe]
    ab = max(0, int(ab or 0))
    return {"eintraege": liste[ab:ab + 50], "gesamt": len(liste), "ab": ab, "weiter": ab + 50 < len(liste),
            "gruppen": GRUPPEN, "anzahl": je}


@app.get("/api/crm/kunden/{nummer}/projekte")
def kunden_projekte(nummer: str, request: Request):
    """UNTERLAGEN U6: Vorgaenge der Firma (Angebot -> Auftrag -> Rechnung -> Mahnung), nur lesend, je Nutzerrecht."""
    from ...core.projekte import projekte
    e = kunden_store.bh.eintraege()
    firmen = kunden_store._falte(e)[0]
    haupt = kunden_store.haupt(firmen, nummer)
    if not haupt:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Firma")
    u = getattr(request.state, "user", None) or _ceo_user()
    return {"projekte": projekte(e, firmen, haupt, apps=erlaubte_apps(u))}


@app.get("/api/crm/kunden/{nummer}/unterlagen")
def kunden_unterlagen(nummer: str, request: Request):
    """UNTERLAGEN U1: jede Datei der Akte einzeln, erhalten/gesendet, nach Art sortiert (Regeln, keine KI)."""
    from ...core.unterlagen import ARTEN, RICHTUNGEN, ArtSpeicher, gesendete_belege, korrekturen, unterlagen
    try:
        doks = _akte().akte(nummer)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Firma") from None
    try:
        eigene = _eigene_adressen()
    except Exception:
        from ...core.eingangsbelege import BELEG_ABSENDER_STANDARD
        eigene = BELEG_ABSENDER_STANDARD.split(",")
    bh = kunden_store.bh
    e = bh.eintraege()
    firmen = kunden_store._falte(e)[0]
    haupt = kunden_store.haupt(firmen, nummer)
    u = getattr(request.state, "user", None) or _ceo_user()
    gesendet = gesendete_belege(e, firmen, haupt, apps=erlaubte_apps(u))          # U2
    return unterlagen(doks, basis=bh.dir, eigene=eigene, speicher=ArtSpeicher(bh.dir / "unterlagen_art.json"),
                      gesendet=gesendet, korr=korrekturen(e)) \
        | {"arten": ARTEN, "richtungen": RICHTUNGEN}


@app.post("/api/crm/kunden/{nummer}/akte")
async def kunden_akte_hochladen(nummer: str, request: Request):
    body = await _json(request)

    def tun():
        daten, name = _datei_b64(body.get("datei"))
        return _akte().hochladen(nummer, daten, name, titel=body.get("titel") or "", art=body.get("art") or "sonstiges",
                                 datum=body.get("datum") or "", bezug=body.get("bezug") or "", notiz=body.get("notiz") or "",
                                 von=_von(request))
    return _kunden_aktion(tun)


# -- Gespraechsleitfaden am Kunden (KUNDEN_CHECKLISTE C2) ---------------------------------------------------------------
def _leitfaden():
    from ...core.leitfaden import LeitfadenStore
    return LeitfadenStore(kunden_store.bh, kunden_store)


@app.get("/api/crm/leitfaden/fragen")
def leitfaden_fragen():
    from ...core.leitfaden import BLOECKE, EINLEITUNG, TITEL_LEITFADEN
    return {"titel": TITEL_LEITFADEN, "einleitung": EINLEITUNG,
            "bloecke": [{"buchstabe": b, "titel": t, "pflicht": p, "fragen": [{"id": fid, "frage": f} for fid, f, _ in fs]}
                        for b, t, p, fs in BLOECKE]}


@app.get("/api/crm/leitfaden/vorlage.{endung}")
def leitfaden_vorlage(endung: str):
    """Leere Checkliste zum Mitnehmen (PDF hochkant bzw. Word)."""
    from ...core.leitfaden import dokument_docx, dokument_pdf
    logo = kunden_store.bh.dir / "logo.jpg"
    if endung == "pdf":
        return Response(dokument_pdf(logo=logo), media_type="application/pdf",
                        headers={"Content-Disposition": 'inline; filename="Kunden-Checkliste.pdf"'})
    if endung == "docx":
        return Response(dokument_docx(logo=logo),
                        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        headers={"Content-Disposition": 'attachment; filename="Kunden-Checkliste.docx"'})
    raise HTTPException(status.HTTP_404_NOT_FOUND, "pdf oder docx")


@app.get("/api/crm/kunden/{nummer}/leitfaeden")
def kunden_leitfaeden(nummer: str):
    firma = (nummer or "").strip().upper()
    if not kunden_store.firma(firma):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Firma")
    return {"leitfaeden": _leitfaden().liste(firma)}


@app.post("/api/crm/kunden/{nummer}/leitfaeden")
async def kunden_leitfaden_neu(nummer: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _leitfaden().anlegen((nummer or "").strip().upper(), titel=body.get("titel") or "",
                                                       von=_von(request)))


@app.get("/api/crm/leitfaden/{lid}")
def leitfaden_detail(lid: str):
    st = _leitfaden()
    lf = st.get(lid)
    if not lf:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannter Leitfaden")
    f = kunden_store.firma(lf["firma"]) or {}
    return {"leitfaden": lf, "firma": {"nummer": lf["firma"], "name": f.get("name", "")},
            "vorgaenge": st.vorgaenge(lf["firma"])}


@app.post("/api/crm/leitfaden/{lid}")
async def leitfaden_speichern(lid: str, request: Request):
    """Laufendes Speichern: {"kopf": {...}} oder {"frage": "B1", "text": "...", "erledigt": true}."""
    body = await _json(request)

    def tun():
        st = _leitfaden()
        if body.get("kopf"):
            return st.kopf(lid, body["kopf"], von=_von(request))
        return st.antwort(lid, str(body.get("frage") or ""), text=body.get("text"),
                          erledigt=body.get("erledigt") if isinstance(body.get("erledigt"), bool) else None,
                          von=_von(request))
    return _kunden_aktion(tun)


@app.post("/api/crm/leitfaden/{lid}/abschliessen")
async def leitfaden_abschliessen(lid: str, request: Request):
    return _kunden_aktion(lambda: _leitfaden().abschliessen(lid, von=_von(request)))


@app.get("/api/crm/leitfaden/{lid}/uebernahme")
def leitfaden_uebernahme_vorschau(lid: str, vorgang: str):
    return _kunden_aktion(lambda: _leitfaden().uebernahme_vorschau(lid, vorgang, _konzept()))


@app.post("/api/crm/leitfaden/{lid}/uebernahme")
async def leitfaden_uebernehmen(lid: str, request: Request):
    body = await _json(request)

    def tun():
        if body.get("bestaetigt") is not True:
            raise ValueError("Übernahme braucht die Bestätigung aus der Vorschau.")
        felder = body.get("felder")
        return _leitfaden().uebernehmen(lid, str(body.get("vorgang") or ""), _konzept(),
                                        felder=[str(x) for x in felder] if isinstance(felder, list) else None,
                                        von=_von(request))
    return _kunden_aktion(tun)


@app.get("/api/crm/akte/offen")
def akte_offen():
    return {"mails": [{k: m.get(k) for k in ("id", "titel", "datum", "mail_von", "notiz", "kandidaten", "ts")}
                      for m in _akte().offene()]}


@app.post("/api/crm/akte/{did}/zuordnen")
async def akte_zuordnen(did: str, request: Request):
    """Mail ohne eindeutige Firma zuordnen; leere Firma = gehoert zu keiner Firma (erledigt)."""
    body = await _json(request)
    return _kunden_aktion(lambda: _akte().zuordnen(did, body.get("firma") or "", von=_von(request)))


@app.get("/api/crm/akte/{did}/datei")
def akte_datei(did: str, i: int = 0):
    a = _akte()
    from ...core.firmenakte import ohne_firma
    x = a.dokument(did) or next((m for m in a.offene() if m["id"] == did), None) \
        or ohne_firma(kunden_store.bh.eintraege()).get(did)
    if not x or not 0 <= i < len(x.get("dateien") or []):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekanntes Dokument")
    d = x["dateien"][i]
    endung = Path(d.get("name") or d["pfad"]).suffix.lower()
    mime = {".pdf": "application/pdf", ".eml": "message/rfc822", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
            ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif", ".txt": "text/plain; charset=utf-8",
            ".csv": "text/csv; charset=utf-8",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            }.get(endung, "application/octet-stream")
    art = "inline" if mime in ("application/pdf", "image/jpeg", "image/png", "image/webp", "image/gif") else "attachment"
    from urllib.parse import quote
    name = Path(d.get("name") or d["pfad"]).name                  # Anhaenge (2026-12-03) tragen Originalnamen mit Umlauten
    ascii_name = name.encode("ascii", "replace").decode().replace("?", "_").replace('"', "_")
    return Response((kunden_store.bh.dir / d["pfad"]).read_bytes(), media_type=mime,
                    headers={"Content-Disposition": f"{art}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}"})


_RECHERCHE_TEST = None                     # Tests: FirmenRecherche mit Fake-Suche/-Abruf (kein Netz)


def _recherche():
    """Etappe 22: Firmendaten-Recherche -- Suche und Impressums-Abruf ueber den Netz-Agenten (NETZ_AGENT Q3)."""
    from ...core.firmendaten import FirmenRecherche
    if _RECHERCHE_TEST is not None:
        return _RECHERCHE_TEST
    from ...core.netz_auftraege import such_funktion               # NETZ_AGENT Q3: Suche nur ueber den Netz-Agenten
    suche = such_funktion(anzahl=8)
    return FirmenRecherche(kunden_store, suche=suche)


@app.get("/api/suche")
def globale_suche(request: Request, q: str = ""):
    """GLOBALE_SUCHE G1: eine Suche ueber alle Geschaeftsdaten, nach Kategorien; nur Bereiche, die der Nutzer sehen darf."""
    from ...core.suche import suchen
    u = getattr(request.state, "user", None) or _ceo_user()
    return suchen(kunden_store.bh, kunden_store, q[:100], apps=erlaubte_apps(u))


@app.post("/api/crm/impressum-suche")
async def impressum_suche(request: Request):
    """IMPRESSUM_SUCHE I1: {"url": "…"} -> Kundendaten aus dem Impressum als Vorschlag (nichts gespeichert);
    nur oeffentliche Web-Adressen (Schutz vor Abrufen ins Heimnetz)."""
    from ...core.firmendaten import aus_impressum
    body = await _json(request)
    abruf = _RECHERCHE_TEST.abruf if _RECHERCHE_TEST is not None else None
    return _kunden_aktion(lambda: aus_impressum(str(body.get("url") or ""), abruf=abruf))


@app.post("/api/crm/kunden/{nummer}/recherche")
async def kunden_recherche(nummer: str, request: Request):
    """Oeffentliche Firmendaten (Impressum) suchen -> Vorschlaege fuer leere Felder; uebernommen wird nur per Klick."""
    return _kunden_aktion(lambda: _recherche().recherchieren(nummer, von=_von(request)))


@app.post("/api/crm/kunden/{nummer}/vorschlaege")
async def kunden_vorschlaege(nummer: str, request: Request):
    """{"felder": [...] (leer = alle), "verwerfen": false} -- Vorschlaege uebernehmen bzw. verwerfen."""
    from ...core.firmendaten import uebernehmen
    body = await _json(request)
    return _kunden_aktion(lambda: uebernehmen(kunden_store, nummer, body.get("felder") or None,
                                              verwerfen=bool(body.get("verwerfen")), von=_von(request)))


def _firma_buchungen(nummer: str) -> dict:
    """Etappe 14: alles, was unter dieser Nummer laeuft -- Belege, Zahlungen je Jahr, erkannte Abos."""
    from ...core.eigenbelege import EigenbelegStore as _EB
    e = kunden_store.bh.eintraege()
    belege = []
    for x in _eb.EingangStore._falte(e).values():
        fe = x.get("felder") or {}
        if fe.get("lieferant_firma") == nummer:
            belege.append({"nummer": x["nummer"], "datum": fe.get("rechnungsdatum", ""), "betrag_cent": fe.get("betrag_cent", 0),
                           "art": fe.get("art", "ausgabe"), "text": fe.get("leistung") or fe.get("rechnungsnummer") or "",
                           "status": "bezahlt" if x.get("bezahlt_am") else x["status"], "quelle": "beleg"})
    for x in _EB._falte(e).values():
        if x.get("firma") == nummer:
            belege.append({"nummer": x["nummer"], "datum": x["datum"], "betrag_cent": x["betrag_cent"], "art": x["art"],
                           "text": x["text"], "status": x["status"], "quelle": "eigenbeleg"})
    belege.sort(key=lambda b: (b["datum"], b["nummer"]), reverse=True)
    zeilen = _finanzen().journal(firma=nummer)
    je_jahr: dict = {}
    for z in zeilen:
        if z["storniert"]:
            continue
        j = je_jahr.setdefault(str(z["jahr"]), {"einnahmen_cent": 0, "ausgaben_cent": 0})
        j["einnahmen_cent" if z["art"] == "einnahme" else "ausgaben_cent"] += z["betrag_cent"]
    return {"belege": belege, "je_jahr": dict(sorted(je_jahr.items(), reverse=True)), "abo": _abo(belege)}


def _abo(belege: list[dict]) -> dict:
    """Abo erkennen: in mind. 2 verschiedenen Monaten der letzten 4 ein aehnlicher Betrag (±25 %) derselben Art."""
    heute = jetzt_iso()[:7]
    j, m = int(heute[:4]), int(heute[5:7])
    fenster = {f"{j - (m - i <= 0)}-{(m - i - 1) % 12 + 1:02d}" for i in range(4)}
    je_monat: dict = {}
    for b in belege:
        if b["status"] in ("storniert", "verworfen") or str(b["datum"])[:7] not in fenster:
            continue
        je_monat.setdefault(str(b["datum"])[:7], []).append(abs(int(b["betrag_cent"] or 0)))
    betraege = sorted(c for werte in je_monat.values() for c in werte if c)
    if len(je_monat) < 2 or not betraege:
        return {}
    mitte = betraege[len(betraege) // 2]
    passend = {mon for mon, werte in je_monat.items() if any(abs(c - mitte) <= 0.25 * mitte for c in werte)}
    return {"monatlich_cent": mitte, "monate": sorted(passend)} if len(passend) >= 2 else {}


@app.post("/api/crm/kunden")
async def kunden_anlegen(request: Request):
    body = await _json(request)
    collab = (body.get("collab") or "").strip()

    def tun():
        r = kunden_store.firma_anlegen(body.get("firma") or {}, von=_von(request),
                                       trotz_dublette=bool(body.get("trotz_dublette")))
        if collab:
            kunden_store.collab_zuordnen(r["nummer"], collab, von=_von(request))
        return r
    return _kunden_aktion(tun)


@app.post("/api/crm/kunden/{nummer}")
async def kunden_aendern(nummer: str, request: Request):
    body = await _json(request)
    def tun():
        r = kunden_store.firma_aendern(nummer, body.get("firma") or {}, von=_von(request))
        if "typ" in (r.get("geaendert") or {}):              # neue Rolle -> Nummer im passenden Kreis (Etappe 14)
            r["rollennummer"] = kunden_store.rollennummer_sichern(nummer, von=_von(request))
        return r
    return _kunden_aktion(tun)


@app.post("/api/crm/kunden/{nummer}/ansprechpartner")
async def kunden_ap_anlegen(nummer: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: kunden_store.ansprechpartner_anlegen(nummer, body.get("ansprechpartner") or {},
                                                                        von=_von(request)))


@app.post("/api/crm/ansprechpartner/{nummer}")
async def kunden_ap_aendern(nummer: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: kunden_store.ansprechpartner_aendern(nummer, body.get("ansprechpartner") or {},
                                                                        von=_von(request)))


@app.post("/api/crm/kunden/{nummer}/collab")
async def kunden_collab(nummer: str, request: Request):
    """Collab-Firma zuordnen ({"collab": name}) oder loesen ({"collab": name, "loesen": true})."""
    body = await _json(request)
    fn = kunden_store.collab_loesen if body.get("loesen") else kunden_store.collab_zuordnen
    return _kunden_aktion(lambda: fn(nummer, body.get("collab") or "", von=_von(request)))


# -- Angebote (KUNDEN_FINANZEN Etappe 3; Modul crm) ----------------------------------------------------------------

def _angebote() -> AngebotStore:
    return AngebotStore(kunden_store.bh, kunden_store, Katalog(kunden_store.bh))


# -- Beauftragung / Auftragsbestaetigung (KUNDEN_FINANZEN Etappe 4; Modul crm) -----------------------------------

def _auftraege() -> AuftragBuch:
    return AuftragBuch(kunden_store.bh, kunden_store, _angebote())


def heimadresse(fd: dict) -> str:
    return " ".join(x for x in (fd.get("strasse"), fd.get("plz"), fd.get("ort")) if x)


def _zeit():
    """Etappe 25: Zeiterfassung (nur intern) -- Start der Fahrten ist die Firmenadresse aus den Firmendaten."""
    from ...core.routen import Routen
    from ...core.zeiterfassung import Zeiterfassung
    return Zeiterfassung(kunden_store.bh, kunden_store, auftraege=_auftraege(),
                         routen=Routen(kunden_store.bh.dir / "geocache.json"), heimadresse=heimadresse(_firmendaten()))


def _mit_ms(x: dict | None) -> dict | None:
    """Etappe 29: Startzeit zusaetzlich als Epoch-ms -- der Timer im Browser stimmt so in jeder Geraete-Zeitzone
    (`start` ist deutsche Ortszeit ohne Zonenangabe)."""
    if not x or not x.get("start"):
        return x
    from zoneinfo import ZoneInfo
    try:
        return x | {"start_ms": int(datetime.fromisoformat(x["start"]).replace(tzinfo=ZoneInfo("Europe/Berlin")).timestamp() * 1000)}
    except ValueError:
        return x


@app.get("/api/finanzen/zeit")
def zeit_liste(auftrag: str = ""):
    """Zeiten + Nachkalkulation eines Auftrags (Modul finanzen, nur intern)."""
    z = _zeit()
    from ...core.zeiterfassung import ARBEITEN
    out = {"laufend": _mit_ms(z.laufend()), "taetigkeiten": z.taetigkeiten(), "arbeiten": ARBEITEN, "einstellungen": {k: v for k, v in z.einstellungen().items() if k != "monatsbrutto_cent"}}
    if auftrag:
        a = _auftraege().auftrag(auftrag)
        if not a:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannter Auftrag")
        out |= {"eintraege": z.fuer_auftrag(a["nummer"]), "nachkalkulation": z.nachkalkulation(a),
                "stundenzettel": z.stundenzettel(a["nummer"])}
    return out


@app.get("/api/finanzen/zeit/auswertung")
def zeit_auswertung(von: str = "", bis: str = "", format: str = ""):
    """PROJEKTZEITEN Z3: Zeiten je Kunde/Taetigkeit/Woche/Monat im Zeitraum (Standard: laufender Monat), CSV-Export."""
    from datetime import date as _date
    from ...core.zeiterfassung import auswertung, auswertung_csv
    heute = _date.fromisoformat(jetzt_iso()[:10])
    try:
        v = _date.fromisoformat(von[:10]) if von else heute.replace(day=1)
        b = _date.fromisoformat(bis[:10]) if bis else heute
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Datum: JJJJ-MM-TT")
    if b < v or (b - v).days > 731:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Zeitraum: bis nach von, hoechstens 2 Jahre")
    firmen = {f["nummer"]: f["name"] for f in kunden_store.firmen()}
    a = auswertung(kunden_store.bh.eintraege(), v.isoformat(), b.isoformat(), firmen)
    if format == "csv":
        return Response(auswertung_csv(a), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="Zeiten_{v.isoformat()}_{b.isoformat()}.csv"'})
    return a


@app.get("/api/finanzen/zeit/einstellungen")
def zeit_einstellungen():
    return _zeit().einstellungen()


@app.post("/api/finanzen/zeit/einstellungen")
async def zeit_einstellungen_setzen(request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _zeit().einstellen(body.get("monatsbrutto"), body.get("wochenstunden"), von=_von(request)))


@app.post("/api/finanzen/zeit/start")
async def zeit_start(request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _mit_ms(_zeit().starten(auftrag=body.get("auftrag") or "", firma=body.get("firma") or "",
                                                         adresse=body.get("adresse") or "", von=_von(request))))


@app.post("/api/finanzen/zeit/stopp")
async def zeit_stopp(request: Request):
    body = await _json(request) or {}
    return _kunden_aktion(lambda: _zeit().stoppen(taetigkeit=body.get("taetigkeit") or "", pause_min=body.get("pause_min"),
                                                  arbeit=body.get("arbeit") or "", von=_von(request)))


@app.post("/api/finanzen/zeit/{zid}/details")
async def zeit_details(zid: str, request: Request):
    """PROJEKTZEITEN Z1: Taetigkeit/Pause/Notiz nachtragen."""
    body = await _json(request) or {}
    return _kunden_aktion(lambda: _zeit().details_setzen(zid, taetigkeit=body.get("taetigkeit"), pause_min=body.get("pause_min"),
                                                         notiz=body.get("notiz"), position=body.get("position"),
                                                         arbeit=body.get("arbeit"), von=_von(request)))


@app.post("/api/finanzen/zeit/{zid}/korrigieren")
async def zeit_korrigieren(zid: str, request: Request):
    """PROJEKTZEITEN Z1: Ein/Aus/Pause korrigieren (mit Grund, Verlauf bleibt)."""
    body = await _json(request) or {}
    return _kunden_aktion(lambda: _zeit().korrigieren(zid, datum=body.get("datum") or "", von_uhr=body.get("von") or "",
                                                      bis_uhr=body.get("bis") or "", pause_min=body.get("pause_min"),
                                                      taetigkeit=body.get("taetigkeit"), grund=body.get("grund") or "",
                                                      arbeit=body.get("arbeit"), von=_von(request)))


@app.post("/api/finanzen/zeit/eintrag")
async def zeit_eintrag(request: Request):
    body = await _json(request)

    def tun():
        z = _zeit()
        r = z.eintragen(auftrag=body.get("auftrag") or "", firma=body.get("firma") or "", datum=body.get("datum") or "",
                        von_uhr=body.get("von") or "", bis_uhr=body.get("bis") or "", minuten=body.get("minuten"),
                        notiz=body.get("notiz") or "", adresse=body.get("adresse") or "",
                        taetigkeit=body.get("taetigkeit") or "", pause_min=body.get("pause_min"),
                        arbeit=body.get("arbeit") or "", arbeit_pflicht=True, von=_von(request))   # Z1: Grund Pflicht
        if body.get("km") not in (None, "") or body.get("km_berechnen"):
            r["fahrt"] = z.fahrt_erfassen(r["id"], km=body.get("km"), adresse=body.get("adresse") or "", von=_von(request))
        return r
    return _kunden_aktion(tun)


@app.get("/api/finanzen/zeit/{zid}/km")
def zeit_km(zid: str, adresse: str = ""):
    try:
        return _zeit().km_vorschlag(zid, adresse)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannter Zeiteintrag") from None


@app.post("/api/finanzen/zeit/{zid}/fahrt")
async def zeit_fahrt(zid: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _zeit().fahrt_erfassen(zid, km=body.get("km"), adresse=body.get("adresse") or "",
                                                       von=_von(request)))


@app.post("/api/finanzen/zeit/{zid}/zuordnen")
async def zeit_zuordnen(zid: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _zeit().zuordnen(zid, body.get("auftrag") or "", von=_von(request)))


@app.post("/api/finanzen/zeit/{zid}/stornieren")
async def zeit_stornieren(zid: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _zeit().stornieren(zid, body.get("grund") or "", von=_von(request)))


@app.get("/api/crm/auftraege")
def auftraege_liste():
    return {"auftraege": _auftraege().liste()}


@app.post("/api/crm/auftraege")
async def auftrag_anlegen(request: Request):
    """Etappe 31: Auftrag ohne Angebot (gleiche Felder wie ein Angebot + Leistungszeitraum/Notiz)."""
    body = await _json(request)
    return _kunden_aktion(lambda: _auftraege().anlegen(body.get("auftrag") or {}, leistung_von=body.get("leistung_von") or "",
                                                       leistung_bis=body.get("leistung_bis") or "", notiz=body.get("notiz") or "",
                                                       von=_von(request)))


@app.get("/api/crm/auftraege/{nummer}")
def auftrag_detail(nummer: str):
    a = _auftraege().auftrag(nummer)
    if not a:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Auftragsnummer")
    f = kunden_store.firma(a["firma"]) or {}
    ap = next((x for x in f.get("ansprechpartner_liste", []) if x["nummer"] == a.get("ansprechpartner")), None)
    from ...core import zahlungsbedingungen as zb
    entwuerfe, rechnungen = _rechnungen()._stand()                       # Etappe 18: Vorkasse-/Schlussrechnung zeigen
    re = [{k: r.get(k) for k in ("nummer", "art", "status", "faellig_am", "summe_cent")}
          for r in sorted(rechnungen.values(), key=lambda r: r["nummer"]) if r.get("auftrag") == a["nummer"]]
    re += [{"nummer": eid, "art": x.get("art") or "rechnung", "status": "entwurf"}
           for eid, x in entwuerfe.items() if x.get("auftrag") == a["nummer"]]
    return {"auftrag": a, "firma": {k: f.get(k) for k in ("nummer", "name", "rechnungsmail")}, "ansprechpartner": ap,
            "mail_an": (ap or {}).get("mail") or f.get("rechnungsmail") or "", "google": bool(_google().verfuegbar()),
            "firmendaten": bool(_firmendaten()), "rechnungen": re,
            "zahlung_text": zb.text(a.get("zahlung"), a["geld_cent"], ab_datum=a["datum"]),
            "blatt": _blatt(lambda fd: belegblatt.auftrag(_auftraege(), a, fd))}


@app.post("/api/crm/angebote/{nummer}/auftrag")
async def auftrag_aus_angebot(nummer: str, request: Request):
    """Auftrag AB- aus einem angenommenen Angebot; mit {"annehmen": true} wird ein versendetes Angebot vorher angenommen."""
    body = await _json(request)
    st = _angebote()

    def tun():
        a = st.angebot(nummer)
        if not a:
            raise KeyError(nummer)
        if body.get("annehmen") and a["status"] == "versendet":
            st.status_setzen(a["nummer"], "angenommen", grund=body.get("grund") or "Auftrag angelegt", von=_von(request))
        r = _auftraege().aus_angebot(a["nummer"], leistung_von=body.get("leistung_von") or "",
                                    leistung_bis=body.get("leistung_bis") or "", notiz=body.get("notiz") or "",
                                    von=_von(request))
        hinweise = []
        for c in (kunden_store.firma(a["firma"]) or {}).get("collab", []):      # CRM-Stufe „vereinbart“
            anzeige = next((f.get("firma") for f in crm_store.firmen() if (f.get("firma") or "").strip().lower() == c), c)
            try:
                crm_store.status_setzen(anzeige, "vereinbart")
            except Exception:
                hinweise.append(f"CRM-Stufe fuer {anzeige} nicht gesetzt.")
        return r | {"hinweise": hinweise}
    return _kunden_aktion(_mit_aufraeumen(tun, _von(request)))


@app.post("/api/crm/auftraege/{nummer}")
async def auftrag_aendern(nummer: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _auftraege().aendern(nummer, body.get("auftrag") or {}, von=_von(request)))


@app.post("/api/crm/angebote/{nummer}/entsperren")
async def angebot_entsperren(nummer: str, request: Request):
    """BELEG_BEARBEITBAR B2: versendetes Angebot mit Begruendung wieder bearbeiten (neue Fassung, alte Termine weg)."""
    body = await _json(request)
    return _kunden_aktion(_mit_aufraeumen(lambda: _angebote().entsperren(nummer, body.get("grund") or "", von=_von(request)),
                                          _von(request)))


@app.post("/api/crm/auftraege/{nummer}/entsperren")
async def auftrag_entsperren(nummer: str, request: Request):
    """BELEG_BEARBEITBAR B2: versendeten Auftrag mit Begruendung wieder bearbeiten (neue Fassung)."""
    body = await _json(request)
    return _kunden_aktion(lambda: _auftraege().entsperren(nummer, body.get("grund") or "", von=_von(request)))


@app.post("/api/crm/auftraege/{nummer}/status")
async def auftrag_status(nummer: str, request: Request):
    body = await _json(request)
    ziel = (body.get("status") or "").strip()
    if ziel not in ("erledigt", "storniert", "beauftragt"):          # erledigt = „Geliefert“, beauftragt = wieder oeffnen
        return {"ok": False, "hinweis": "Status muss geliefert, storniert oder wieder offen sein."}
    return _kunden_aktion(lambda: _auftraege().status_setzen(nummer, ziel, grund=body.get("grund") or "",
                                                             datum=body.get("datum") or "", von=_von(request)))


# -- Lieferungen (KUNDEN_FINANZEN Etappe 30): Dateien + Links je Auftrag, Upload in Stuecken ---------------------------
def _lieferungen():
    from ...core.lieferungen import Lieferungen
    return Lieferungen(kunden_store.bh, ROOT / "lieferungen", _auftraege())


@app.get("/api/crm/auftraege/{nummer}/lieferungen")
def lieferungen_liste(nummer: str):
    return {"lieferungen": _lieferungen().fuer_auftrag(nummer)}


@app.post("/api/crm/auftraege/{nummer}/lieferungen")
async def lieferung_anlegen(nummer: str, request: Request):
    body = await _json(request)
    links = body.get("links") or []
    links = [x for x in (links.splitlines() if isinstance(links, str) else links) if str(x).strip()]
    return _kunden_aktion(lambda: _lieferungen().anlegen(nummer, titel=body.get("titel") or "", datum=body.get("datum") or "",
                                                         links=links, notiz=body.get("notiz") or "", von=_von(request)))


@app.put("/api/crm/lieferungen/upload/{upload_id}/{teil}")
async def lieferung_stueck(upload_id: str, teil: int, request: Request):
    """Ein Stueck (max. 8 MB) einer grossen Datei -- der Rumpf ist das rohe Stueck (kein Multipart noetig)."""
    daten = await request.body()
    return _kunden_aktion(lambda: _lieferungen().stueck(upload_id, teil, daten))


@app.post("/api/crm/lieferungen/{lid}/fertig")
async def lieferung_fertig(lid: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _lieferungen().fertig(lid, body.get("upload_id") or "", body.get("name") or "",
                                                        groesse=int(body.get("groesse") or -1), von=_von(request)))


@app.get("/api/crm/lieferungen/{lid}/datei/{i}")
def lieferung_datei(lid: str, i: int):
    r = _lieferungen().datei(lid, i)
    if not r:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Datei nicht gefunden.")
    pfad, d = r
    return FileResponse(pfad, media_type=d.get("mime") or "application/octet-stream", filename=d.get("name") or pfad.name,
                        content_disposition_type="inline")


@app.post("/api/crm/lieferungen/{lid}/entfernen")
async def lieferung_entfernen(lid: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _lieferungen().entfernen(lid, body.get("grund") or "", von=_von(request)))


# -- Kundenordner (KUNDENORDNER_FREIGABE F1): Ordner je Firma + Projekt auf der NAS, Upload in Stuecken ----------------
def _kundenordner():
    from ...core.kundenordner import Kundenordner
    return Kundenordner(kunden_store.bh, ROOT / "kundenordner", kunden_store, _lieferungen())


@app.get("/api/crm/kunden/{nr}/ordner")
def kundenordner_liste(nr: str):
    return {"ordner": _kundenordner().fuer_firma(nr)}


@app.get("/api/crm/auftraege/{nummer}/ordner")
def kundenordner_zum_auftrag(nummer: str):
    """Ordner der Firma eines Auftrags (Auswahl fuer „Lieferung in den Kundenordner“)."""
    a = _auftraege().auftrag(nummer)
    return {"firma": a["firma"] if a else "", "ordner": _kundenordner().fuer_firma(a["firma"]) if a else []}


@app.post("/api/crm/kunden/{nr}/ordner")
async def kundenordner_anlegen(nr: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _kundenordner().anlegen(nr, body.get("name") or "", auftrag=body.get("auftrag") or "",
                                                          von=_von(request)))


@app.put("/api/crm/kundenordner/upload/{upload_id}/{teil}")
async def kundenordner_stueck(upload_id: str, teil: int, request: Request):
    daten = await request.body()
    return _kunden_aktion(lambda: _kundenordner().stueck(upload_id, teil, daten))


@app.post("/api/crm/kundenordner/{oid}/fertig")
async def kundenordner_fertig(oid: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _kundenordner().fertig(oid, body.get("upload_id") or "", body.get("name") or "",
                                                         groesse=int(body.get("groesse") or -1), von=_von(request)))


@app.get("/api/crm/kundenordner/{oid}/datei/{i}")
def kundenordner_datei(oid: str, i: int):
    r = _kundenordner().datei(oid, i)
    if not r:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Datei nicht gefunden.")
    pfad, d = r
    return FileResponse(pfad, media_type=d.get("mime") or "application/octet-stream", filename=d.get("name") or pfad.name,
                        content_disposition_type="attachment" if d.get("mime") == "image/svg+xml" else "inline")


@app.post("/api/crm/kundenordner/{oid}/datei/{i}/entfernen")
async def kundenordner_datei_entfernen(oid: str, i: int, request: Request):
    return _kunden_aktion(lambda: _kundenordner().datei_entfernen(oid, i, von=_von(request)))


@app.post("/api/crm/kundenordner/{oid}/lieferung")
async def kundenordner_lieferung(oid: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _kundenordner().lieferung_uebernehmen(oid, body.get("lieferung") or "", von=_von(request)))


# -- Freigabe-Links (KUNDENORDNER_FREIGABE F2, Weg A): /teilen/<schluessel> ohne Anmeldung, nur dieser eine Ordner -------
def _freigaben():
    from ...core.ordner_freigabe import Freigaben
    return Freigaben(kunden_store.bh, ROOT / "orchestrator" / "state" / "freigabe_links.json", _kundenordner())


@app.get("/api/crm/kundenordner/{oid}/freigaben")
def freigaben_liste(oid: str):
    return {"freigaben": _freigaben().fuer_ordner(oid)}


@app.post("/api/crm/kundenordner/{oid}/freigaben")
async def freigabe_anlegen(oid: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _freigaben().anlegen(oid, tage=int(body.get("tage") or 30), passwort=body.get("passwort") or "",
                                                       von=_von(request)))


@app.post("/api/crm/freigaben/{fid}/widerrufen")
async def freigabe_widerrufen(fid: str, request: Request):
    return _kunden_aktion(lambda: _freigaben().widerrufen(fid, von=_von(request)))


@app.get("/api/crm/freigaben/{fid}/versandvorschau")
def freigabe_versandvorschau(fid: str, vorlage: str = ""):
    """F3: Mail mit dem Freigabe-Link vorbereiten (Vorlage „Dateifreigabe“); das Passwort steht nie im Text."""
    from ...core.ordner_freigabe import basis_url, mail_vorschau
    tb = _tb("dateifreigabe", vorlage)

    def tun():
        v = mail_vorschau(_freigaben(), kunden_store, fid, basis=basis_url(_google_secrets()), firmendaten=_firmendaten(),
                          vorlage=tb["vorlage"], signatur=tb["signatur"])
        vs = _versand_absender()
        return v | {"absender": vs["absender"], "versand_kanal": vs["kanal"],
                    "bereit": vs["bereit"] if vs["bereit"] is not None else bool(_google().verfuegbar())} | tb["auswahl"]
    return _kunden_aktion(tun)


@app.post("/api/crm/freigaben/{fid}/senden")
async def freigabe_senden(fid: str, request: Request):
    """F3: Link per Mail -- Mail an Kunden = CEO-Tor: nur Modul finanzen (Owner), nur mit Bestaetigung."""
    u = getattr(request.state, "user", None) or _ceo_user()
    if not hat_modul(u, "finanzen"):
        return {"ok": False, "hinweis": "Mails an Kunden senden darf nur der CEO."}
    body = await _json(request)
    from ...core.ordner_freigabe import basis_url, mail_senden
    tb = _tb("dateifreigabe", body.get("vorlage") or "")
    return _kunden_aktion(lambda: mail_senden(_freigaben(), kunden_store, _versand_google(body), fid, body,
                                              basis=basis_url(_google_secrets()), firmendaten=_firmendaten(),
                                              vorlage=tb["vorlage"], signatur=tb["signatur"], absender_name=ABSENDER_NAME,
                                              eigene=_eigene_adressen(), von=_von(request)))


_TEILEN_KOPF = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex, nofollow",
                "X-Frame-Options": "DENY", "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; "
                                           "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"}
_TEILEN_TAKT: dict[str, list[float]] = {}      # IP -> Zeitpunkte der letzten Abrufe (Bremse je Minute)
_TEILEN_OK: dict[str, tuple[str, float]] = {}  # Passwort-Cookie -> (Freigabe, gueltig bis)
_TEILEN_GESEHEN: dict[tuple[str, str], float] = {}
TEILEN_PRO_MINUTE = 120
_TEILEN_COOKIE = "luna_teilen"


def _teilen_freigabe(request: Request, schluessel: str) -> dict:
    """Bremse + Schluessel + Passwort pruefen. Unbekannt/abgelaufen/widerrufen sieht von aussen gleich aus (404)."""
    import time as _t
    ip = _client_ip(request)
    jetzt_s = _t.time()
    takt = [x for x in _TEILEN_TAKT.get(ip, []) if jetzt_s - x < 60] + [jetzt_s]
    _TEILEN_TAKT[ip] = takt
    schl = f"teilen|{ip}"
    if len(takt) > TEILEN_PRO_MINUTE or _sitzungen.gesperrt_s(schl):
        raise HTTPException(429, "Zu viele Abrufe -- bitte später erneut.", headers=_TEILEN_KOPF)
    f = _freigaben().finde(schluessel)
    if not f:
        _sitzungen.fehlversuch(schl)
        raise HTTPException(404, "Dieser Link ist ungültig, abgelaufen oder wurde zurückgezogen.", headers=_TEILEN_KOPF)
    if f.get("passwort_hash"):
        ok = _TEILEN_OK.get(request.cookies.get(_TEILEN_COOKIE, ""))
        if not ok or ok[0] != f["fid"] or ok[1] < jetzt_s:
            f = f | {"gesperrt": True}
    return f


def _teilen_seite(titel: str, inhalt: str, status_code: int = 200) -> Response:
    from html import escape as _e
    html = f"""<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>{_e(titel)} · Hanserautisch</title><style>
:root{{color-scheme:light dark;--bg:#f4f6fb;--karte:#fff;--text:#14171f;--leise:#5d6577;--linie:#e3e7ef;--akzent:#2f6bff}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0d1017;--karte:#161b25;--text:#eef1f7;--leise:#9aa3b5;--linie:#262d3b;--akzent:#6d9bff}}}}
*{{box-sizing:border-box}}body{{margin:0;font:16px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--text);
padding:max(16px,env(safe-area-inset-top)) max(16px,env(safe-area-inset-right)) max(24px,env(safe-area-inset-bottom)) max(16px,env(safe-area-inset-left))}}
main{{max-width:760px;margin:0 auto}}.kopf{{display:flex;align-items:center;gap:10px;margin:8px 0 18px}}.marke{{font-weight:800;letter-spacing:.02em}}
.karte{{background:var(--karte);border:1px solid var(--linie);border-radius:18px;padding:18px;margin:12px 0}}h1{{font-size:22px;margin:0 0 4px;overflow-wrap:anywhere}}
.leise{{color:var(--leise);font-size:14px}}ul{{list-style:none;margin:0;padding:0}}li{{display:flex;gap:12px;align-items:center;padding:12px 0;border-top:1px solid var(--linie)}}
li:first-child{{border-top:0}}.name{{flex:1;min-width:0;overflow-wrap:anywhere}}a.knopf,button{{display:inline-block;background:var(--akzent);color:#fff;border:0;border-radius:999px;
padding:10px 16px;font:inherit;font-weight:600;text-decoration:none;cursor:pointer;white-space:nowrap}}a.leicht{{background:transparent;color:var(--akzent);border:1px solid var(--linie)}}
input{{font:inherit;padding:10px 12px;border-radius:12px;border:1px solid var(--linie);background:var(--bg);color:var(--text);width:100%;margin:8px 0 12px}}
.fehler{{color:#c0392b}}</style></head><body><main><div class="kopf"><span class="marke">HANSERAUTISCH</span><span class="leise">· Dateifreigabe</span></div>{inhalt}
<p class="leise">Nur ansehen und herunterladen. Fragen? Antworte einfach auf die Mail mit diesem Link.</p></main></body></html>"""
    return Response(html, status_code=status_code, media_type="text/html; charset=utf-8", headers=_TEILEN_KOPF)


def _groesse(b: int) -> str:
    return f"{b / 1048576:.1f} MB".replace(".", ",") if b > 1048576 else f"{max(1, round(b / 1024))} KB"


@app.exception_handler(HTTPException)
async def _http_fehler(request: Request, exc: HTTPException):
    """Fehlerseiten unter /teilen/ als lesbare Seite (statt JSON); alles andere wie gehabt."""
    from fastapi.exception_handlers import http_exception_handler
    if request.url.path.startswith("/teilen/") and exc.status_code in (404, 429):
        from html import escape as _e
        return _teilen_seite("Link nicht verfügbar", f'<div class="karte"><h1>{"Link nicht verfügbar" if exc.status_code == 404 else "Kurz warten"}</h1>'
                             f'<p class="leise">{_e(str(exc.detail))}</p></div>', exc.status_code)
    return await http_exception_handler(request, exc)


@app.get("/teilen/{schluessel}")
def teilen_seite(schluessel: str, request: Request):
    import time as _t
    from html import escape as _e
    f = _teilen_freigabe(request, schluessel)
    o = f["ordner"]
    if f.get("gesperrt"):
        fehler = request.query_params.get("fehler")
        return _teilen_seite(o["name"], f"""<div class="karte"><h1>{_e(o["name"])}</h1><p class="leise">Dieser Ordner ist mit einem Passwort geschützt.</p>
<form method="post" action="/teilen/{_e(schluessel)}"><input type="password" name="passwort" autocomplete="current-password" placeholder="Passwort" required autofocus>
{'<p class="fehler">Das Passwort stimmt nicht.</p>' if fehler else ''}<button type="submit">Öffnen</button></form></div>""")
    ip = _client_ip(request)
    schl = (f["fid"], ip)
    if _t.time() - _TEILEN_GESEHEN.get(schl, 0) > 1800:          # Seitenaufruf hoechstens alle 30 min je Adresse protokollieren
        _TEILEN_GESEHEN[schl] = _t.time()
        _freigaben().abruf(f, "seite", ip=ip)
    zeilen = "".join(f'<li><span>{"🎬" if str(d.get("mime", "")).startswith("video/") else "🖼️" if str(d.get("mime", "")).startswith("image/") else "📄"}</span>'
                     f'<span class="name">{_e(d["name"])}<br><span class="leise">{_groesse(d.get("groesse") or 0)}</span></span>'
                     f'<a class="knopf leicht" href="/teilen/{_e(schluessel)}/datei/{i}">Laden</a></li>' for i, d in enumerate(o["dateien"]))
    ablauf = ".".join(reversed(f["ablauf"].split("-")))
    return _teilen_seite(o["name"], f"""<div class="karte"><h1>{_e(o["name"])}</h1><p class="leise">{len(o["dateien"])} Datei(en) · verfügbar bis {ablauf}</p>
{'<p><a class="knopf" href="/teilen/' + _e(schluessel) + '/zip">Alle herunterladen (ZIP)</a></p>' if len(o["dateien"]) > 1 else ''}</div>
<div class="karte">{f"<ul>{zeilen}</ul>" if zeilen else '<p class="leise">Noch keine Dateien in diesem Ordner.</p>'}</div>""")


@app.post("/teilen/{schluessel}")
async def teilen_passwort(schluessel: str, request: Request):
    import time as _t
    import urllib.parse as _up
    f = _teilen_freigabe(request, schluessel)
    pw = (_up.parse_qs((await request.body()).decode("utf-8", "replace")).get("passwort") or [""])[0]
    if not _freigaben().passwort_ok(f, pw):
        _sitzungen.fehlversuch(f"teilen|{_client_ip(request)}")
        return RedirectResponse(f"/teilen/{schluessel}?fehler=1", status_code=303, headers=_TEILEN_KOPF)
    wert = secrets.token_urlsafe(32)
    for k in [k for k, v in _TEILEN_OK.items() if v[1] < _t.time()]:
        _TEILEN_OK.pop(k, None)
    _TEILEN_OK[wert] = (f["fid"], _t.time() + 12 * 3600)
    resp = RedirectResponse(f"/teilen/{schluessel}", status_code=303, headers=_TEILEN_KOPF)
    resp.set_cookie(_TEILEN_COOKIE, wert, max_age=12 * 3600, httponly=True, secure=_ist_https(request), samesite="lax",
                    path="/teilen/")
    return resp


def _teilen_offen(request: Request, schluessel: str) -> dict:
    f = _teilen_freigabe(request, schluessel)
    if f.get("gesperrt"):
        raise HTTPException(403, "Passwort nötig.", headers=_TEILEN_KOPF)
    return f


@app.get("/teilen/{schluessel}/datei/{i}")
def teilen_datei(schluessel: str, i: int, request: Request):
    f = _teilen_offen(request, schluessel)
    r = _kundenordner().datei(f["oid"], i)
    if not r:
        raise HTTPException(404, "Datei nicht gefunden.", headers=_TEILEN_KOPF)
    pfad, d = r
    _freigaben().abruf(f, "datei", datei=d["name"], ip=_client_ip(request))
    return FileResponse(pfad, media_type=d.get("mime") or "application/octet-stream", filename=d["name"],
                        content_disposition_type="attachment", headers=_TEILEN_KOPF)


@app.get("/teilen/{schluessel}/zip")
def teilen_zip(schluessel: str, request: Request):
    """Alle Dateien als ZIP -- gestreamt (auch bei grossen Videos kein Zwischenspeicher), ohne Kompression."""
    import zipfile
    from ...core.kundenordner import _slug
    f = _teilen_offen(request, schluessel)
    ko = _kundenordner()
    dateien = [r for r in (ko.datei(f["oid"], i) for i in range(len(f["ordner"]["dateien"]))) if r]
    _freigaben().abruf(f, "zip", datei=f"{len(dateien)} Dateien", ip=_client_ip(request))

    class _Puffer:
        def __init__(self):
            self.teile: list[bytes] = []
        def write(self, b):
            self.teile.append(bytes(b))
            return len(b)
        def flush(self):
            pass
        def holen(self) -> bytes:
            b, self.teile = b"".join(self.teile), []
            return b

    def gen():
        p = _Puffer()
        namen: set[str] = set()
        with zipfile.ZipFile(p, "w", zipfile.ZIP_STORED, allowZip64=True) as z:
            for pfad, d in dateien:
                n = d["name"]
                while n in namen:
                    n = "_" + n
                namen.add(n)
                with open(pfad, "rb") as quelle, z.open(n, "w", force_zip64=True) as ziel:
                    for block in iter(lambda: quelle.read(1024 * 1024), b""):
                        ziel.write(block)
                        yield p.holen()
                yield p.holen()
        yield p.holen()

    name = _slug(f["ordner"]["name"]) + ".zip"
    return StreamingResponse(gen(), media_type="application/zip",
                             headers=_TEILEN_KOPF | {"Content-Disposition": f'attachment; filename="{name}"'})


# -- Postings + Kennzahlen (PROJEKTBERICHT P1/P2): je Position so viele Postings wie die Menge ---------------------------
def _postings():
    from ...core.postings import Postings
    return Postings(kunden_store.bh, _auftraege(), ROOT / "lieferungen")


@app.get("/api/crm/auftraege/{nummer}/postings")
def postings_liste(nummer: str):
    from ...core.postings import FELDER, FORMATE, KONTAKT, PLATTFORMEN, konditionen, vergleich
    a = _auftraege().auftrag(nummer)
    if not a:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Auftragsnummer")
    ps = _postings().liste(a["nummer"])
    return {"postings": ps, "konditionen": konditionen(a), "vergleich": vergleich(ps),
            "felder": FELDER, "formate": FORMATE, "kontakt": KONTAKT, "plattformen": PLATTFORMEN}


@app.post("/api/crm/postings/{pid}/veroeffentlicht")
async def posting_veroeffentlicht(pid: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _postings().veroeffentlichen(pid, datum=body.get("datum") or "", link=body.get("link") or "",
                                                               plattform=body.get("plattform") or "", von=_von(request)))


@app.post("/api/crm/postings/{pid}/kennzahlen")
async def posting_kennzahlen(pid: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _postings().kennzahlen_setzen(pid, body.get("werte") or {},
                                                                quelle=body.get("quelle") or "formular",
                                                                messpunkt=int(body.get("messpunkt") or 7), von=_von(request)))


@app.post("/api/crm/postings/{pid}/30-tage-verzicht")
def posting_lang_verzicht(pid: str, request: Request):
    """Freiwilliger 30-Tage-Wert: „✓ Nicht noetig“ -- schliesst nur den Hinweis."""
    return _kunden_aktion(lambda: _postings().lang_verzichten(pid, von=_von(request)))


@app.get("/api/crm/postings/{pid}/meta-vorschlag")
def posting_meta_vorschlag(pid: str, messpunkt: int = 7):
    """META_ZAHLEN MZ6: Kennzahlen eines Kunden-Postings auf der eigenen Seite/dem eigenen Konto aus den gesicherten
    Meta-Zahlen (ueber den eingetragenen Link) -- nur Vorschlag, gespeichert wird mit „Kennzahlen speichern“."""
    from ...core.meta_zahlen import posting_vorschlag
    p = _postings().get(pid)
    if not p:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Posting nicht gefunden.")
    v = posting_vorschlag(_meta_zahlen(), p.get("link") or "", p["format"], p.get("datum") or "", 30 if messpunkt == 30 else 7)
    return {"vorschlag": v, "hinweis": "" if v else ("Kein Link am Posting." if not p.get("link") else
                                                     "Zu diesem Link hat LUNA keine Meta-Zahlen (anderes Konto oder noch nicht gesichert).")}


@app.post("/api/crm/postings/{pid}/bild")
async def posting_bild_hochladen(pid: str, request: Request):
    """P2: Insights-Screenshot am Posting ablegen (Rumpf = rohes Bild, Name im Kopf `X-Dateiname`) und von Gemini
    auslesen lassen -- die Werte kommen nur als Vorschlag zurueck, gespeichert wird erst mit „Kennzahlen speichern“."""
    from urllib.parse import unquote
    daten = await request.body()
    name = unquote(request.headers.get("x-dateiname") or "screenshot.jpg")

    def tun():
        ps = _postings()
        b = ps.bild_ablegen(pid, daten, name, von=_von(request))
        try:
            v = ps.auslesen(pid, **_cloud_auslesen("kennzahlen"))
            return {"bild": b, "vorschlag": v, "hinweis": "" if v else "Keine Zahlen erkannt -- bitte von Hand eintragen."}
        except Exception as exc:                          # Auslesen ist Komfort: Bild bleibt, Formular geht immer
            print(f"[postings] Auslesen fehlgeschlagen: {exc.__class__.__name__}", flush=True)   # keine Fehlertexte (Schluessel)
            return {"bild": b, "vorschlag": {}, "hinweis": "Auslesen gerade nicht moeglich -- bitte von Hand eintragen."}
    return _kunden_aktion(tun)


@app.get("/api/crm/postings/{pid}/bild/{i}")
def posting_bild(pid: str, i: int):
    f = _postings().bild_datei(pid, i)
    if not f:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bild nicht gefunden.")
    return FileResponse(f, content_disposition_type="inline")


# -- Vertragswerk: Vorlagen-Bibliothek (VERTRAGSWERK V1/V2) -- lesen: Modul crm; Versionen/Status: nur CEO (finanzen) --
def _vertraege():
    from ...core.vertraege import VertragStore
    return VertragStore(kunden_store.bh)


@app.get("/api/crm/vertraege")
def vertraege_liste():
    from ...core.vertraege import STATUS_TEXT
    return {"vorlagen": _vertraege().liste(), "status_text": STATUS_TEXT}


@app.get("/api/crm/vertraege/{art}")
def vertrag_vorlage(art: str, a: int = 0, b: int = 0):
    from ...core.vertraege import STATUS_TEXT
    vs = _vertraege()
    try:
        x = vs.vorlage(art)
        out = {"vorlage": x, "status_text": STATUS_TEXT}
        if a and b:
            out["vergleich"] = vs.vergleich(art, a, b)
        return out
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Vorlage/Version")


@app.get("/api/crm/vertraege-pruefung")
def vertraege_pruefung():
    """CLO_AUSBAU C4: Pruefbericht des CLO zu den Vertragsvorlagen (aus docs/recht, im Repo)."""
    from ...core.clo_pruefung import bericht_laden
    b = bericht_laden()
    if not b:
        return {"vorhanden": False}
    return {"vorhanden": True, "datum": b.get("datum"), "modell": b.get("modell"),
            "vorlagen": [{k: v[k] for k in ("art", "titel", "gesamt", "paragraphen", "fehlend")} for v in b.get("vorlagen") or []]}


@app.get("/api/crm/vertraege-pruefung.pdf")
def vertraege_pruefung_pdf():
    from ...core.clo_pruefung import bericht_laden, pdf
    b = bericht_laden()
    if not b:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "kein Pruefbericht")
    return Response(pdf(b, firmendaten=_firmendaten()), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="CLO-Pruefbericht_{b.get("datum", "")}.pdf"'})


@app.post("/api/crm/vertraege/{art}/{aktion}")
async def vertrag_aendern(art: str, aktion: str, request: Request):
    u = getattr(request.state, "user", None) or _ceo_user()
    if not hat_modul(u, "finanzen"):
        return {"ok": False, "hinweis": "Vorlagen aendern und pruefen darf nur der CEO (Modul Finanzen)."}
    body = await _json(request)
    vs, von = _vertraege(), _von(request)
    if aktion == "version":
        return _kunden_aktion(lambda: vs.version_anlegen(art, titel=body.get("titel") or "", paragraphen=body.get("paragraphen"),
                                                         quelle="CEO", hinweis=body.get("hinweis") or "", von=von))
    if aktion == "status":
        return _kunden_aktion(lambda: vs.status_setzen(art, int(body.get("version") or 0), str(body.get("status") or ""),
                                                       pruefer=body.get("pruefer") or "", datum=body.get("datum") or "",
                                                       notiz=body.get("notiz") or "", akte_id=body.get("akte_id") or "", von=von))
    if aktion == "clo-version":                                   # C4: Ueberarbeitung des CLO als neue Version (Entwurf)
        from ...core.clo_pruefung import QUELLE_V2, bericht_laden

        def tun():
            b = bericht_laden() or {}
            par = (b.get("version2") or {}).get(art)
            if not par:
                raise ValueError("Kein CLO-Pruefbericht fuer diese Vorlage.")
            x = vs.vorlage(art)
            if not x["versionen"]:
                raise ValueError("Erst die ersten Entwuerfe laden (Version 1).")
            if any(v.get("quelle") == QUELLE_V2 for v in x["versionen"]):
                raise ValueError("Die CLO-Ueberarbeitung ist schon als Version angelegt.")
            return vs.version_anlegen(art, titel=x["versionen"][-1]["titel"], paragraphen=par, quelle=QUELLE_V2,
                                      hinweis=f"CLO-Pruefung vom {b.get('datum', '')} -- Entwurf, anwaltliche Pruefung erforderlich", von=von)
        return _kunden_aktion(tun)
    if aktion == "entwuerfe" and art == "alle":
        return _kunden_aktion(lambda: {"angelegt": vs.entwuerfe_laden(von=von)})
    raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Aktion")


# -- Einwilligungen in Aufnahmen je Auftrag (EINWILLIGUNG_AUFNAHMEN E2/E3) -- nur NAS, nicht in Kette/Drive -------------
def _einwilligungen():
    from ...core.einwilligungen import EinwilligungStore
    return EinwilligungStore((ROOT / "einwilligungen" / "log.jsonl").parent)   # Log + pdf/<jahr>/ -- nur NAS (Backup, kein Drive)


def _darf_einwilligung(request: Request) -> bool:
    return hat_modul(getattr(request.state, "user", None) or _ceo_user(), "crm")


def _einwilligung_vorlage() -> dict:
    """Aktuelle Fassung der Vorlage `einwilligung` (in Kraft, sonst juengste); ohne Version der Entwurf aus dem Code."""
    from ...core.vertrag_entwuerfe import ENTWUERFE
    vs = _vertraege()
    try:
        x = vs.vorlage("einwilligung")
        v = vs.in_kraft("einwilligung") or (x["versionen"][-1] if x["versionen"] else None)
    except KeyError:
        v = None
    if v:
        return {"titel": v["titel"], "paragraphen": v["paragraphen"], "version": v["version"], "status": v.get("status", "")}
    e = ENTWUERFE["einwilligung"]
    return {"titel": e["titel"], "paragraphen": e["paragraphen"], "version": 0, "status": "entwurf"}


def _ew_mailtext(x: dict) -> tuple[str, str]:
    """Betreff + Text der Kopie (Textbaustein „Einwilligung (Kopie)“, Standard-Vorlage, Signatur)."""
    from datetime import date as _date
    from ...core.textbausteine import anrede_werte, rendern
    a = _auftraege().auftrag(x["auftrag"]) or {}
    tb = _tb("einwilligung")
    w = anrede_werte(x["person"]) | {"projekt": a.get("titel") or x["auftrag"],
                                      "datum": _date.fromisoformat(x["datum"]).strftime("%d.%m.%Y")}
    return rendern("einwilligung", w, _firmendaten() or {}, vorlage=tb["vorlage"], signatur=tb["signatur"])


def _ew_senden(eid: str, an: str, betreff: str, text: str, body: dict, von: str) -> dict:
    """Kopie der PDF an die Person senden und vermerken (ValueError mit Grund bei Fehlern)."""
    st = _einwilligungen()
    x = st.get(eid)
    if not x:
        raise KeyError(eid)
    if not an or "@" not in an or "." not in an.split("@")[-1] or not betreff or not text:
        raise ValueError("Empfaenger, Betreff und Text sind Pflicht.")
    g = _versand_google(body)
    if not g.verfuegbar():
        raise ValueError("Mailversand ist nicht verbunden.")
    name = f"Einwilligung_{x['person']['nachname']}_{x['datum']}.pdf".replace(" ", "_")
    r = g.mail_senden(an, betreff, text, bestaetigt=True, absender_name=ABSENDER_NAME,
                      anhaenge=[(name, st.pdf(eid), "application/pdf")])
    if not r.get("ok"):
        raise ValueError(r.get("hinweis") or "Senden fehlgeschlagen.")
    st.versendet(eid, an, von=von)
    return {"an": an}


@app.get("/api/crm/auftraege/{nummer}/einwilligungen")
def einwilligungen_liste(nummer: str, request: Request):
    from ...core.einwilligungen import STANDARD_ZWECKE, ZWECKE, _fuellen
    if not _darf_einwilligung(request):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "keine Berechtigung")
    a = _auftraege().auftrag(nummer)
    if not a:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Auftragsnummer")
    fd = _firmendaten() or {}
    kunde = (kunden_store.firma(a["firma"]) or {}).get("name", "")
    from ...core.einwilligungen import KONTAKT_STANDARD, firmen_anschrift
    werte = {"Auftragnehmer": fd.get("firma") or "Hanserautisch", "Kunde": kunde or "dem Auftraggeber",
             "Projekt": a.get("titel") or a["nummer"], "Ort": fd.get("ort", ""), "Kontakt": fd.get("mail") or KONTAKT_STANDARD,
             "Anschrift": firmen_anschrift(fd)}
    liste = [{k: x.get(k) for k in ("id", "ts", "datum", "person", "alter", "minderjaehrig", "eltern_name", "zwecke",
                                    "vorlage_version", "versendet", "widerruf")} for x in _einwilligungen().liste(a["nummer"])]
    return {"einwilligungen": liste, "vorlage": _einwilligung_vorlage(), "kunde": kunde, "projekt": a.get("titel") or a["nummer"],
            "ort": fd.get("ort", ""), "heute": jetzt_iso()[:10], "standard_zwecke": list(STANDARD_ZWECKE),
            "zwecke": {k: _fuellen(v, werte) for k, v in ZWECKE.items()}, "darf_senden": _darf_versenden(request), "werte": werte,
            "ansprechpartner": [{k: x.get(k, "") for k in ("nummer", "vorname", "nachname", "mail", "telefon", "rolle")}
                                for x in (kunden_store.firma(a["firma"]) or {}).get("ansprechpartner_liste", []) if x.get("aktiv")],
            "firmendaten": bool(fd)}


@app.post("/api/crm/auftraege/{nummer}/einwilligungen")
async def einwilligung_erteilen(nummer: str, request: Request):
    if not _darf_einwilligung(request):
        return {"ok": False, "hinweis": "Keine Berechtigung (Modul CRM)."}
    body = await _json(request)

    def tun():
        a = _auftraege().auftrag(nummer)
        if not a:
            raise KeyError(nummer)
        kunde = (kunden_store.firma(a["firma"]) or {}).get("name", "")
        out = _einwilligungen().erteilen(a, body, vorlage=_einwilligung_vorlage(), firmendaten=_firmendaten() or {},
                                         kunde=kunde, von=_von(request), logo=kunden_store.bh.dir / "logo.jpg",
                                         heute=__import__("datetime").date.fromisoformat(jetzt_iso()[:10]))
        kontakt = _ew_kontakt(a, body, _von(request))                      # Person am Kunden (Variante A)
        if kontakt:
            out["kontakt"] = kontakt
        an = str((body.get("person") or {}).get("mail") or "").strip()
        if body.get("kopie_senden") and an and _darf_versenden(request):   # Haken „Kopie an die Person senden“
            try:                                                           # Versandfehler blockieren das Speichern nie
                betreff, text = _ew_mailtext(_einwilligungen().get(out["id"]))
                out["kopie"] = {"ok": True} | _ew_senden(out["id"], an, betreff, text, body, _von(request))
            except (KeyError, ValueError) as exc:
                out["kopie"] = {"ok": False, "an": an, "hinweis": str(exc)}
        return out
    return _kunden_aktion(tun)


def _ew_kontakt(a: dict, body: dict, von: str) -> dict | None:
    """Person als Ansprechpartner am Kunden (CEO 2026-10-08, Variante A): geladener Kontakt bekommt fehlende Mail/
    Telefon ergaenzt, sonst auf Wunsch neu angelegt (Rolle „Mitwirkende/r“). Geburtsdatum und Privatanschrift gehen
    NIE in den Kundenstamm (Kette, nicht loeschbar) -- sie bleiben nur bei der Einwilligung. Fehler blockieren nie."""
    p = body.get("person") or {}
    ap_nr = str(body.get("ansprechpartner") or "").strip().upper()
    if not ap_nr and not body.get("als_kontakt"):
        return None
    name = lambda x: (str(x.get("vorname") or "").strip().lower(), str(x.get("nachname") or "").strip().lower())
    try:
        aps = (kunden_store.firma(a["firma"]) or {}).get("ansprechpartner_liste", [])
        ap = next((x for x in aps if x.get("nummer") == ap_nr), None) if ap_nr else \
            next((x for x in aps if name(x) == name(p)), None)                  # gleicher Name -> kein Doppel
        if ap is None and ap_nr:
            raise KeyError(f"Ansprechpartner {ap_nr} gehört nicht zu diesem Kunden.")
        neu = {k: str(p.get(k) or "").strip() for k in ("mail", "telefon")}
        if ap is None:
            r = kunden_store.ansprechpartner_anlegen(a["firma"], {"vorname": str(p.get("vorname") or "").strip(),
                                                                  "nachname": str(p.get("nachname") or "").strip(),
                                                                  "rolle": "Mitwirkende/r"} | {k: v for k, v in neu.items() if v}, von=von)
            return {"ok": True, "nummer": r["nummer"], "angelegt": True, "ergaenzt": []}
        ergaenzt = {k: v for k, v in neu.items() if v and not ap.get(k)}
        if ergaenzt:
            kunden_store.ansprechpartner_aendern(ap["nummer"], ergaenzt, von=von)
        return {"ok": True, "nummer": ap["nummer"], "angelegt": False, "ergaenzt": sorted(ergaenzt)}
    except (KeyError, ValueError) as exc:
        return {"ok": False, "hinweis": str(exc).strip("'\"") or "Kontakt nicht gefunden"}


@app.get("/api/crm/einwilligungen/person")
def einwilligung_person(request: Request, vorname: str = "", nachname: str = "", mail: str = ""):
    """Vorschlag aus der letzten Einwilligung derselben Person (Formular: nichts doppelt tippen)."""
    if not _darf_einwilligung(request):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "keine Berechtigung")
    return {"person": _einwilligungen().letzte_person(vorname=vorname, nachname=nachname, mail=mail)}


@app.get("/api/crm/einwilligungen/{eid}/pdf")
def einwilligung_pdf(eid: str, request: Request):
    if not _darf_einwilligung(request):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "keine Berechtigung")
    st = _einwilligungen()
    x = st.get(eid)
    if not x:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannt")
    name = f"Einwilligung_{x['person']['nachname']}_{x['person']['vorname']}_{x['datum']}.pdf".replace(" ", "_")
    from urllib.parse import quote
    return Response(st.pdf(eid), media_type="application/pdf",
                    headers={"Content-Disposition": f"inline; filename*=UTF-8''{quote(name)}"})


@app.get("/api/crm/einwilligungen/{eid}/versandvorschau")
def einwilligung_versandvorschau(eid: str, request: Request):
    x = _einwilligungen().get(eid)
    if not x or not _darf_einwilligung(request):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannt")
    betreff, text = _ew_mailtext(x)
    vs = _versand_absender()
    return {"an": x["person"].get("mail", ""), "adressen": [{"mail": x["person"]["mail"], "name": f"{x['person'].get('vorname', '')} {x['person'].get('nachname', '')}".strip(), "rolle": "Person"}] if x["person"].get("mail") else [], "betreff": betreff, "text": text, "absender": vs["absender"],
            "bereit": vs["bereit"] is not False}


@app.post("/api/crm/einwilligungen/{eid}/senden")
async def einwilligung_senden(eid: str, request: Request):
    """E3: Kopie der unterschriebenen Erklaerung an die Person -- nur per Klick (Modul Finanzen wie alle Kundenmails)."""
    if not _darf_versenden(request):
        return {"ok": False, "hinweis": "Mails an Kunden sendet nur der CEO (Modul Finanzen)."}
    body = await _json(request)

    def tun():
        if body.get("bestaetigt") is not True:
            raise ValueError("Senden braucht die ausdrueckliche Bestaetigung.")
        return _ew_senden(eid, _an(body), (body.get("betreff") or "").strip(),
                          (body.get("text") or "").strip(), body, _von(request))
    return _kunden_aktion(tun)


@app.post("/api/crm/einwilligungen/{eid}/widerruf")
async def einwilligung_widerruf(eid: str, request: Request):
    if not _darf_einwilligung(request):
        return {"ok": False, "hinweis": "Keine Berechtigung (Modul CRM)."}
    body = await _json(request)
    return _kunden_aktion(lambda: _einwilligungen().widerrufen(eid, datum=body.get("datum") or "", weg=body.get("weg") or "",
                                                               notiz=body.get("notiz") or "", von=_von(request)))


# -- Konzept-Mappe je Vorgang (KONZEPT_MAPPE K1-K3) --------------------------------------------------------------------
def _konzept():
    from ...core.konzept import KonzeptStore
    return KonzeptStore(kunden_store.bh, ROOT / "lieferungen")


@app.get("/api/crm/konzept/{beleg}")
def konzept_detail(beleg: str):
    """Mappe des Vorgangs, zu dem der Beleg gehoert (Angebot/Auftrag/Rechnung) + Leistungen fuer die Skripte."""
    from ...core import konzept as kz
    e = kunden_store.bh.eintraege()
    try:
        v = kz.vorgang_von(e, beleg)
        ks = _konzept()
        m, k = ks.mappe(v, e), ks.kontext(v, e)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "kein Vorgang zu diesem Beleg")
    return {"mappe": m, "kontext": k, "felder": {"briefing": kz.BRIEFING, "skript": kz.SKRIPT, "szene": kz.SZENE, "dreh": kz.DREH},
            "freigabe_text": kz.FREIGABE_TEXT, "google": bool(_google().verfuegbar())}


@app.post("/api/crm/konzept/{vorgang}/{teil}")
async def konzept_schreiben(vorgang: str, teil: str, request: Request):
    body = await _json(request)
    ks, von = _konzept(), _von(request)
    aktionen = {"briefing": lambda: ks.briefing(vorgang, body.get("felder") or {}, von=von),
                "idee": lambda: ks.idee(vorgang, body, von=von),
                "skript": lambda: ks.skript(vorgang, body, von=von),
                "szene": lambda: ks.szene(vorgang, body, von=von),
                "erledigt": lambda: ks.szene_erledigt(vorgang, str(body.get("id") or ""), bool(body.get("erledigt")), von=von),
                "entfernen": lambda: ks.szene_entfernen(vorgang, str(body.get("id") or ""), von=von),
                "dreh": lambda: ks.dreh(vorgang, body.get("felder") or {}, von=von),
                "freigabe": lambda: ks.freigabe(vorgang, str(body.get("status") or ""), notiz=body.get("notiz") or "",
                                                datum=body.get("datum") or "", von=von)}
    if teil not in aktionen:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannter Bereich")
    return _kunden_aktion(aktionen[teil])


# -- Content-Plan (CONTENT_PLAN_ROADMAP C1-C3) --------------------------------------------------------------------------
def _contentplan():
    from ...core.contentplan import ContentPlan
    return ContentPlan(kunden_store.bh)


@app.get("/api/contentplan")
def contentplan_lesen(von: str, bis: str):
    """Kalender: eigene Eintraege, Kunden-Postings, Drehtermine, Feiertage Hamburg, Anlaesse."""
    try:
        return _contentplan().zeitraum(von, bis)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))


@app.post("/api/contentplan")
async def contentplan_anlegen(request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _contentplan().anlegen(body, von=_von(request)))


@app.post("/api/contentplan/anlass")
async def contentplan_anlass(request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _contentplan().anlass(body, von=_von(request)))


@app.post("/api/contentplan/anlass/{aid}/entfernen")
def contentplan_anlass_entfernen(aid: str, request: Request):
    return _kunden_aktion(lambda: _contentplan().anlass_entfernen(aid, von=_von(request)))


@app.post("/api/contentplan/serie")
async def contentplan_serie(request: Request):
    """S1: wiederkehrender Content (woechentlich, alle 2 Wochen, monatlich; Ende optional)."""
    body = await _json(request)
    return _kunden_aktion(lambda: _contentplan().serie_anlegen(body, von=_von(request)))


@app.post("/api/contentplan/serie/{sid}/termin/{datum}")
async def contentplan_serie_termin(sid: str, datum: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _contentplan().serie_termin(sid, datum, body, von=_von(request)))


@app.post("/api/contentplan/serie/{sid}/ab/{datum}")
async def contentplan_serie_ab(sid: str, datum: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _contentplan().serie_ab(sid, datum, body, von=_von(request)))


@app.post("/api/contentplan/serie/{sid}/beenden")
async def contentplan_serie_beenden(sid: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _contentplan().serie_beenden(sid, str(body.get("ab") or ""), von=_von(request)))


@app.post("/api/contentplan/vorschlag")
def contentplan_vorschlag(body: dict):
    """C3: Wochenplan-Vorschlag vom CCO (Gemini) -- nur Entwurf, uebernommen wird je Eintrag per Klick."""
    import time
    import openai
    from ...core.agenten_profil import AgentenNutzung
    from ...core.charter_loader import load_subagent
    from ...core.contentplan import vorschlag
    from ...core.model_router import GEMINI_BASE_URL

    def tun():
        plan = _contentplan().zeitraum(str(body.get("von") or ""), str(body.get("bis") or ""))
        from ...core.claude_api import modell as _modell
        client, anb = _cloud("contentplan", timeout=55)            # CLAUDE_AKTIV C3: Claude Sonnet 5.5, sonst Gemini
        if client is None:
            raise ValueError("Kein Modell-Zugang konfiguriert.")
        t0, ok = time.monotonic(), False
        try:
            erg = {"vorschlaege": vorschlag(plan, system=load_subagent("agents/10_cco-content.md", "cco").system_prompt,
                                            client=client, modell=_modell(anb, "stark"))}
            ok = True
            return erg
        except ValueError:
            raise
        except Exception as exc:                          # ohne Fehlertext (koennte Schluessel enthalten)
            print(f"[contentplan] {exc.__class__.__name__}", flush=True)
            raise ValueError("Der CCO ist gerade nicht erreichbar -- bitte gleich noch einmal versuchen.") from None
        finally:
            try:
                AgentenNutzung(ROOT / "agenten_nutzung" / "log.jsonl").erfassen(
                    "cco", ok=ok, dauer_ms=int((time.monotonic() - t0) * 1000), quelle="konzept")
            except Exception:
                pass
    return _kunden_aktion(tun)


@app.post("/api/contentplan/{pid}")
async def contentplan_aendern(pid: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _contentplan().aendern(pid, body, von=_von(request)))


@app.post("/api/contentplan/{pid}/entfernen")
def contentplan_entfernen(pid: str, request: Request):
    return _kunden_aktion(lambda: _contentplan().entfernen(pid, von=_von(request)))


@app.post("/api/crm/postings/{pid}/geplant")
async def posting_geplant(pid: str, request: Request):
    """CONTENT_PLAN C2: geplantes Veroeffentlichungsdatum eines Kunden-Postings."""
    body = await _json(request)
    return _kunden_aktion(lambda: _postings().planen(pid, str(body.get("datum") or ""), von=_von(request)))


@app.post("/api/crm/konzept-videograf/{vorgang}")
def konzept_videograf(vorgang: str, body: dict):
    """VIDEOGRAF V3: Vorschlag des Videograf-Agenten (17) zu einer Idee/einem Skript -- nur Vorschlag, nichts gespeichert;
    Szenen uebernimmt der CEO einzeln (POST .../szene mit quelle). Synchron im Threadpool (Gemini, ~10-30 s)."""
    import time
    from ...core.agenten_profil import AgentenNutzung
    from ...core.charter_loader import load_subagent
    from ...core.model_router import GEMINI_BASE_URL
    from ...core.videograf import vorschlag

    def tun():
        import openai
        ks = _konzept()
        m = ks.mappe(vorgang)
        from ...core.claude_api import modell as _modell
        client, anb = _cloud("videograf", timeout=55)              # CLAUDE_AKTIV C3: Claude Sonnet 5.5, sonst Gemini
        if client is None:
            raise ValueError("Kein Modell-Zugang konfiguriert.")
        t0, ok = time.monotonic(), False
        try:
            erg = vorschlag(m, str(body.get("art") or ""), str(body.get("id") or ""),
                            system=load_subagent("agents/17_videograf.md", "vid").system_prompt, client=client,
                            slots=ks.kontext(vorgang).get("slots"), modell=_modell(anb, "stark"))
            ok = True
            return erg
        except (KeyError, ValueError):
            raise
        except Exception as exc:                          # Netz/Kontingent: ohne Fehlertext (koennte Schluessel enthalten)
            print(f"[videograf] {exc.__class__.__name__}", flush=True)
            raise ValueError("Der Videograf ist gerade nicht erreichbar -- bitte gleich noch einmal versuchen.") from None
        finally:
            try:
                AgentenNutzung(ROOT / "agenten_nutzung" / "log.jsonl").erfassen(
                    "vid", ok=ok, dauer_ms=int((time.monotonic() - t0) * 1000), quelle="konzept")
            except Exception:
                pass
    return _kunden_aktion(tun)


@app.post("/api/crm/konzept-ideen/{vorgang}")
def konzept_ideen(vorgang: str):
    """KUNDEN_CHECKLISTE C3: 3 Ideen mit Skript-Geruest aus dem Briefing (Content-Agent 10) -- nur Vorschlag, nichts
    gespeichert; der CEO uebernimmt einzelne Ideen per Klick (POST .../idee)."""
    import time
    from ...core.agenten_profil import AgentenNutzung
    from ...core.charter_loader import load_subagent
    from ...core.claude_api import modell as _modell
    from ...core.ideen_vorschlag import als_idee, fehlende, vorschlag

    def tun():
        ks = _konzept()
        m = ks.mappe(vorgang)
        offen = fehlende(m)
        if offen:
            raise ValueError("Briefing unvollständig – bitte erst ausfüllen: " + ", ".join(offen) + ".")
        client, anb = _cloud("konzept_ideen", timeout=90)
        if client is None:
            raise ValueError("Kein Modell-Zugang konfiguriert.")
        k = ks.kontext(vorgang)
        t0, ok = time.monotonic(), False
        try:
            erg = vorschlag(m, system=load_subagent("agents/10_cco-content.md", "cco").system_prompt, client=client,
                            modell=_modell(anb, "stark"), titel=k.get("titel", ""), slots=k.get("slots"))
            ok = True
            return {"ideen": [i | {"idee_felder": als_idee(i)} for i in erg["ideen"]], "quelle": erg["quelle"]}
        except (KeyError, ValueError):
            raise
        except Exception as exc:                          # Netz/Kontingent: ohne Fehlertext (koennte Schluessel enthalten)
            print(f"[konzept-ideen] {exc.__class__.__name__}", flush=True)
            raise ValueError("Der Content-Agent ist gerade nicht erreichbar -- bitte gleich noch einmal versuchen.") from None
        finally:
            try:
                AgentenNutzung(ROOT / "agenten_nutzung" / "log.jsonl").erfassen(
                    "cco", ok=ok, dauer_ms=int((time.monotonic() - t0) * 1000), quelle="konzept")
            except Exception:
                pass
    return _kunden_aktion(tun)


@app.post("/api/crm/konzept-bild/{vorgang}")
async def konzept_bild_hochladen(vorgang: str, request: Request, idee: str = ""):
    from urllib.parse import unquote
    daten = await request.body()
    name = unquote(request.headers.get("x-dateiname") or "bild.jpg")
    return _kunden_aktion(lambda: _konzept().bild(vorgang, daten, name, idee=idee, von=_von(request)))


@app.get("/api/crm/konzept-bild/{vorgang}/{i}")
def konzept_bild(vorgang: str, i: int):
    try:
        f = _konzept().bild_datei(vorgang, i)
    except KeyError:
        f = None
    if not f:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bild nicht gefunden.")
    return FileResponse(f, content_disposition_type="inline")


def _konzept_pdf(v: str, art: str, version: int = 0) -> tuple[bytes, str]:
    from ...core import konzept as kz
    ks = _konzept()
    e = kunden_store.bh.eintraege()
    m, k = ks.mappe(v, e), ks.kontext(v, e)
    f = kunden_store.firma(k["firma"]) or {}
    daten = kz.pdf(m, k, firmendaten=_firmendaten(), firma_name=f.get("name", ""), art=art,
                   logo=kunden_store.bh.dir / "logo.jpg", version=version)
    name = f"{'Konzept' if art == 'kunde' else 'Drehliste'}_{k['vorgang']}" + (f"_v{version}" if version > 1 else "") + ".pdf"
    return daten, name


@app.get("/api/crm/konzept-pdf/{vorgang}")
def konzept_pdf(vorgang: str, art: str = "kunde", archiv: int = 0):
    from ...core.firmenakte import Firmenakte
    try:
        m = _konzept().mappe(vorgang)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannter Vorgang")
    if archiv:
        vs = m["freigabe"]["versionen"][archiv - 1:archiv]
        doc = Firmenakte(kunden_store.bh, kunden_store).dokument(vs[0]["akte_id"]) if vs else None
        if not doc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "keine gesendete Fassung")
        daten, name = (kunden_store.bh.dir / doc["dateien"][0]["pfad"]).read_bytes(), doc["dateien"][0]["name"]
    else:
        if not _firmendaten():
            raise HTTPException(status.HTTP_409_CONFLICT, "Firmendaten fehlen (buchhaltung/firmendaten.json)")
        daten, name = _konzept_pdf(m["vorgang"], "dreh" if art == "dreh" else "kunde", len(m["freigabe"]["versionen"]) + 1)
    return Response(daten, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{name}"'})


def _konzept_empfaenger(k: dict) -> tuple[str, dict | None]:
    from ...core.angebote import AngebotStore
    f = kunden_store.firma(k["firma"]) or {}
    beleg = (AngebotStore._falte(kunden_store.bh.eintraege()).get(k["angebot"]) if k.get("angebot") else None) \
        or (_auftraege().auftrag(k["auftrag"]) if k.get("auftrag") else None) or {}
    ap = next((x for x in f.get("ansprechpartner_liste", []) if x["nummer"] == beleg.get("ansprechpartner")), None)
    return (ap or {}).get("mail") or f.get("rechnungsmail") or "", ap


@app.get("/api/crm/konzept-versand/{vorgang}")
def konzept_versandvorschau(vorgang: str, vorlage: str = ""):
    from ...core import konzept as kz
    ks = _konzept()
    try:
        m, k = ks.mappe(vorgang), ks.kontext(vorgang)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannter Vorgang")
    an, ap = _konzept_empfaenger(k)
    v = len(m["freigabe"]["versionen"]) + 1
    tb = _tb("konzept", vorlage)
    betreff, text = kz.mail_text(k, ap, _firmendaten(), v, vorlage=tb["vorlage"], signatur=tb["signatur"],
                                 kunde=_kunde_name(k.get("firma")))
    vs = _versand_absender()
    return {"an": an, "adressen": _adressen(k.get("firma")), "betreff": betreff, "text": text, "version": v, "pdf": f"Konzept_{k['vorgang']}" + (f"_v{v}" if v > 1 else "") + ".pdf",
            "absender": vs["absender"], "google": bool(_google().verfuegbar()) if vs["bereit"] is None else vs["bereit"], "versand_kanal": vs["kanal"]} | tb["auswahl"]


@app.post("/api/crm/konzept-versand/{vorgang}")
async def konzept_senden(vorgang: str, request: Request):
    """K3: Konzept zur Freigabe aus LUNAs Konto senden -- nur CEO (Modul finanzen), nur mit Bestaetigung; die gesendete
    Fassung liegt unveraenderlich in der Firmenakte (Art `konzept`)."""
    import hashlib as _hl
    from ...core.firmenakte import Firmenakte
    u = getattr(request.state, "user", None) or _ceo_user()
    if not hat_modul(u, "finanzen"):
        return {"ok": False, "hinweis": "Konzepte an Kunden senden darf nur der CEO (Modul Finanzen)."}
    body = await _json(request)

    def tun():
        if body.get("bestaetigt") is not True:
            raise ValueError("Senden braucht die ausdrueckliche Bestaetigung aus der Vorschau.")
        ks = _konzept()
        m, k = ks.mappe(vorgang), ks.kontext(vorgang)
        an, betreff, text = _an(body), (body.get("betreff") or "").strip(), (body.get("text") or "").strip()
        if not an or "@" not in an or not betreff or not text:
            raise ValueError("Empfaenger, Betreff und Text sind Pflicht.")
        if not _firmendaten():
            raise ValueError("Firmendaten fehlen (buchhaltung/firmendaten.json auf der NAS).")
        g = _versand_google(body)
        if not g.verfuegbar():
            raise ValueError("Google ist nicht verbunden -- Senden nicht moeglich.")
        v = len(m["freigabe"]["versionen"]) + 1
        pdf, name = _konzept_pdf(k["vorgang"], "kunde", v)
        r = g.mail_senden(an, betreff, text, bestaetigt=True, absender_name=ABSENDER_NAME, anhaenge=[(name, pdf, "application/pdf")])
        if not r.get("ok"):
            raise ValueError(r.get("hinweis") or "Senden fehlgeschlagen.")
        doc = Firmenakte(kunden_store.bh, kunden_store).hochladen(
            k["firma"], pdf, name, titel=f"Konzept {k['vorgang']}" + (f" (Version {v})" if v > 1 else ""), art="konzept",
            bezug=k["auftrag"] or k["vorgang"], notiz=f"zur Freigabe gesendet an {an}", von=_von(request))
        ks.freigabe(k["vorgang"], "beim_kunden", akte_id=doc["id"], an=an, version=v, sha256=_hl.sha256(pdf).hexdigest(),
                    message_id=r.get("id", ""), kanal=r.get("kanal", "gmail"), von=_von(request))
        return {"an": an, "version": v}
    return _kunden_aktion(tun)


# -- Belegverfolgung (BELEGVERFOLGUNG B1): verbundene Belege und Ereignisse als Zeitstrahl ----------------------------
@app.get("/api/crm/belege/{kennung}/verfolgung")
def beleg_verfolgung(kennung: str, request: Request):
    from ...core.belegverfolgung import kette
    u = getattr(request.state, "user", None) or _ceo_user()
    try:
        return kette(kunden_store.bh.eintraege(), kennung, finanzen=hat_modul(u, "finanzen"))
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannter Beleg")
    except PermissionError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(exc))


# -- Aus den Zahlen lernen (PROJEKTBERICHT P4) ------------------------------------------------------------------------
@app.get("/api/crm/katalog/ist-kontakte")
def katalog_ist_kontakte():
    """Gemessene Kontakte je Katalog-Artikel (Median) -- Vorschlag fuer die Katalog-Kontakte, aendert nichts."""
    from ...core.postings import ist_kontakte
    return {"artikel": ist_kontakte(kunden_store.bh.eintraege())}


@app.post("/api/crm/kundenpflege")
async def kundenpflege_erledigt(request: Request):
    """JARVIS_ALLTAG J4: Kundenpflege-Hinweis erledigt (gemeldet/gratuliert) -- zaehlt als Kontakt mit der Firma."""
    body = await _json(request)

    def tun():
        sl = str(body.get("schluessel") or "")
        art, _, rest = sl.partition(":")
        teil = rest.split(":")[0].upper()
        if art == "kp-kontakt":
            firma = teil
        elif art == "kp-geburtstag":
            firma = next((f["nummer"] for f in kunden_store.firmen() for ap in (kunden_store.firma(f["nummer"]) or {})
                          .get("ansprechpartner_liste", []) if ap["nummer"] == teil), "")
        elif art == "kp-jahrestag":
            firma = (_auftraege().auftrag(teil) or {}).get("firma", "")
        else:
            firma = ""
        if not firma or not kunden_store.firma(firma):
            raise ValueError("Unbekannter Kundenpflege-Hinweis.")
        kunden_store.bh.erfassen("kundenpflege_erledigt", {"schluessel": sl[:120], "firma": firma}, von=_von(request))
        return {"erledigt": sl}
    return _kunden_aktion(tun)


@app.post("/api/crm/auftraege/{nummer}/folge-erledigt")
async def auftrag_folge_erledigt(nummer: str, request: Request):
    body = await _json(request)

    def tun():
        a = _auftraege().auftrag(nummer)
        if not a:
            raise KeyError(nummer)
        kunden_store.bh.erfassen("auftrag_folge_erledigt", {"nummer": a["nummer"], "notiz": str(body.get("notiz") or "")[:300]},
                                 von=_von(request))
        return {"erledigt": a["nummer"]}
    return _kunden_aktion(tun)


@app.post("/api/crm/auftraege/{nummer}/kundenstimme-entwurf")
async def auftrag_kundenstimme_entwurf(nummer: str, request: Request):
    """Bitte um eine kurze Kundenstimme -- nur als **Gmail-Entwurf** in LUNAs Konto; gesendet wird von Hand (CEO-Tor)."""
    from ...core.projektbericht import kundenstimme_text
    u = getattr(request.state, "user", None) or _ceo_user()
    if not hat_modul(u, "finanzen"):
        return {"ok": False, "hinweis": "Nur der CEO (Modul Finanzen)."}

    def tun():
        det = auftrag_detail(nummer)
        a = det["auftrag"]
        if not det["mail_an"]:
            raise ValueError("Keine Mail-Adresse beim Ansprechpartner oder der Firma.")
        g = _google()
        if not g.verfuegbar():
            raise ValueError("Google ist nicht verbunden.")
        betreff, text = kundenstimme_text(a, det["ansprechpartner"], _firmendaten())
        r = g.mail_entwurf(det["mail_an"], betreff, text)
        if not r.get("ok"):
            raise ValueError(r.get("hinweis") or "Entwurf nicht angelegt.")
        kunden_store.bh.erfassen("auftrag_kundenstimme_entwurf", {"nummer": a["nummer"], "an": det["mail_an"]}, von=_von(request))
        return {"an": det["mail_an"]}
    return _kunden_aktion(tun)


# -- Projektbericht (PROJEKTBERICHT P3): Entwurf, PDF, Versand nach CEO-Klick, eingefroren in der Firmenakte -------------
def _bericht(nummer: str):
    from ...core.projektbericht import daten
    a = _auftraege().auftrag(nummer)
    if not a:
        raise KeyError(nummer)
    b = a.get("bericht") or {}
    sz = _zeit().stundenzettel(a["nummer"]) if (b.get("stunden") or b.get("km")) else None
    return a, daten(a, _postings().liste(a["nummer"]), stundenzettel=sz, mit_stunden=bool(b.get("stunden")),
                    mit_km=bool(b.get("km")))


def _bericht_pdf(a: dict, d: dict, version: int) -> bytes:
    from ...core.projektbericht import fazit_fuer, pdf
    f = kunden_store.firma(a["firma"]) or {}
    return pdf(d, firmendaten=_firmendaten(), firma_name=f.get("name", ""), logo=kunden_store.bh.dir / "logo.jpg",
               fazit=fazit_fuer(a.get("bericht") or {}, d), version=version)


@app.get("/api/crm/auftraege/{nummer}/bericht")
def bericht_detail(nummer: str):
    from ...core.projektbericht import fazit_veraltet, fazit_vorschlag
    try:
        a, d = _bericht(nummer)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Auftragsnummer")
    e = a.get("bericht") or {}
    return {"daten": d, "entwurf": e, "fazit_vorschlag": fazit_vorschlag(d), "fazit_veraltet": fazit_veraltet(e, d),
            "berichte": a.get("berichte") or [], "entfaellt": a.get("bericht_entfaellt") or "",
            "abschluss": a.get("abschluss") or {}, "abgeschlossen": bool(a.get("abgeschlossen")),
            "zeiten": bool(_zeit().stundenzettel(a["nummer"])["eintraege"])}


@app.post("/api/crm/auftraege/{nummer}/bericht")
async def bericht_speichern(nummer: str, request: Request):
    from ...core.projektbericht import entwurf_speichern, fazit_vorschlag
    body = await _json(request)

    def tun():
        try:
            vorschlag = fazit_vorschlag(_bericht(nummer)[1])
        except KeyError:
            vorschlag = None
        return entwurf_speichern(kunden_store.bh, _auftraege(), nummer, fazit=body.get("fazit") or "",
                                 stunden=bool(body.get("stunden")), km=bool(body.get("km")), von=_von(request),
                                 vorschlag=vorschlag)
    return _kunden_aktion(tun)


@app.post("/api/crm/auftraege/{nummer}/bericht/entfaellt")
async def bericht_entfaellt(nummer: str, request: Request):
    from ...core.projektbericht import entfaellt
    body = await _json(request)
    return _kunden_aktion(lambda: entfaellt(kunden_store.bh, _auftraege(), nummer, body.get("grund") or "", von=_von(request)))


@app.get("/api/crm/auftraege/{nummer}/bericht/pdf")
def bericht_pdf(nummer: str, archiv: int = 0):
    from ...core.firmenakte import Firmenakte
    from ...core.projektbericht import dateiname
    try:
        a, d = _bericht(nummer)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Auftragsnummer")
    if archiv:                                                    # gesendete Fassung aus der Firmenakte (unveraendert)
        b = (a.get("berichte") or [])[archiv - 1:archiv]
        doc = Firmenakte(kunden_store.bh, kunden_store).dokument(b[0]["akte_id"]) if b else None
        if not doc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "kein gesendeter Bericht")
        daten = (kunden_store.bh.dir / doc["dateien"][0]["pfad"]).read_bytes()
        name = doc["dateien"][0]["name"]
    else:
        if not _firmendaten():
            raise HTTPException(status.HTTP_409_CONFLICT, "Firmendaten fehlen (buchhaltung/firmendaten.json)")
        v = len(a.get("berichte") or []) + 1
        daten, name = _bericht_pdf(a, d, v), dateiname(a["nummer"], v)
    return Response(daten, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{name}"'})


@app.get("/api/crm/auftraege/{nummer}/bericht/versandvorschau")
def bericht_versandvorschau(nummer: str, vorlage: str = ""):
    from ...core.projektbericht import dateiname, mail_text
    det = auftrag_detail(nummer)
    a, d = _bericht(nummer)
    v = len(a.get("berichte") or []) + 1
    tb = _tb("bericht", vorlage)
    betreff, text = mail_text(d, det["ansprechpartner"], _firmendaten(), v, vorlage=tb["vorlage"], signatur=tb["signatur"],
                              kunde=_kunde_name(a.get("firma")))
    vs = _versand_absender()
    return {"an": det["mail_an"], "adressen": _adressen(a.get("firma")), "betreff": betreff, "text": text, "pdf": dateiname(a["nummer"], v), "version": v,
            "absender": vs["absender"], "google": det["google"] if vs["bereit"] is None else vs["bereit"], "versand_kanal": vs["kanal"],
            "fehlen": d["fehlen"]} | tb["auswahl"]


@app.post("/api/crm/auftraege/{nummer}/bericht/senden")
async def bericht_senden(nummer: str, request: Request):
    """Bericht aus LUNAs Konto senden -- nur CEO (Modul finanzen), nur mit Bestaetigung aus der Vorschau; das gesendete
    PDF wird unveraenderlich in der Firmenakte abgelegt (Bezug = Auftrag)."""
    from ...core.firmenakte import Firmenakte
    from ...core.projektbericht import dateiname
    u = getattr(request.state, "user", None) or _ceo_user()
    if not hat_modul(u, "finanzen"):
        return {"ok": False, "hinweis": "Berichte senden darf nur der CEO (Modul Finanzen)."}
    body = await _json(request)

    def tun():
        if body.get("bestaetigt") is not True:
            raise ValueError("Senden braucht die ausdrueckliche Bestaetigung aus der Vorschau.")
        a, d = _bericht(nummer)
        if a["status"] == "storniert":
            raise ValueError(f"{a['nummer']} ist storniert.")
        an = _an(body)
        betreff, text = (body.get("betreff") or "").strip(), (body.get("text") or "").strip()
        if not an or "@" not in an or not betreff or not text:
            raise ValueError("Empfaenger, Betreff und Text sind Pflicht.")
        if not _firmendaten():
            raise ValueError("Firmendaten fehlen (buchhaltung/firmendaten.json auf der NAS).")
        g = _versand_google(body)
        if not g.verfuegbar():
            raise ValueError("Google ist nicht verbunden -- Senden nicht moeglich.")
        v = len(a.get("berichte") or []) + 1
        pdf, name = _bericht_pdf(a, d, v), dateiname(a["nummer"], v)
        r = g.mail_senden(an, betreff, text, bestaetigt=True, absender_name=ABSENDER_NAME,
                          anhaenge=[(name, pdf, "application/pdf")])
        if not r.get("ok"):
            raise ValueError(r.get("hinweis") or "Senden fehlgeschlagen.")
        doc = Firmenakte(kunden_store.bh, kunden_store).hochladen(
            a["firma"], pdf, name, titel=f"Projektbericht {a['nummer']}" + (f" (Version {v})" if v > 1 else ""),
            art="bericht", bezug=a["nummer"], notiz=f"gesendet an {an}", von=_von(request))
        import hashlib as _hl
        kunden_store.bh.erfassen("auftrag_bericht_versendet", {"nummer": a["nummer"], "akte_id": doc["id"],
                                                                "sha256": _hl.sha256(pdf).hexdigest(), "an": an,
                                                                "betreff": betreff, "version": v,
                                                                "message_id": r.get("id", ""), "kanal": r.get("kanal", "gmail")},
                                 von=_von(request))
        return {"an": an, "version": v}
    return _kunden_aktion(tun)


@app.get("/api/crm/auftraege/{nummer}/pdf")
def auftrag_pdf(nummer: str, archiv: int = 0):
    ab = _auftraege()
    a = ab.auftrag(nummer)
    if not a:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Auftragsnummer")
    if archiv:
        if not a["pdfs"]:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "noch kein PDF abgelegt")
        daten = (kunden_store.bh.dir / a["pdfs"][-1]["pfad"]).read_bytes()
    else:
        fd = _firmendaten()
        if not fd:
            raise HTTPException(status.HTTP_409_CONFLICT, "Firmendaten fehlen (buchhaltung/firmendaten.json)")
        daten = ab.pdf(a["nummer"], fd)
    return Response(daten, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="Auftragsbestaetigung_{a["nummer"]}.pdf"'})


# -- Kooperationsvertrag je Auftrag (VERTRAGSWERK V3) -- Senden/Unterschrift nur CEO (Modul finanzen) -------------------
def _vertrag(nummer: str) -> dict:
    """Alles zum Vertrag eines Auftrags: Auftrag, Vorlage in Kraft, AGB-Fassung, Pruefung, naechste Version."""
    from ...core import agb_anhang, vertrag_auftrag as va
    ab = _auftraege()
    a = ab.auftrag(nummer)
    if not a:
        raise KeyError(nummer)
    vs = _vertraege()
    v, agb = vs.in_kraft("kooperation"), ab.agb(a) or agb_anhang.aktuell(vs)
    f, fd = kunden_store.firma(a["firma"]) or {}, _firmendaten() or {}
    ap = next((x for x in f.get("ansprechpartner_liste", []) if x["nummer"] == a.get("ansprechpartner")), None)
    p = va.pruefen(a, f, fd, v, agb, datum=jetzt_iso()[:10])
    ver, gleich = va.version(a, p["inhalt"])
    return {"a": a, "f": f, "ap": ap, "fd": fd, "v": v, "agb": agb, "p": p, "version": ver, "gleich": gleich}


def _vertrag_pdf(x: dict) -> tuple[str, bytes]:
    from ...core import vertrag_auftrag as va
    a = x["a"]
    name = va.dateiname(a["nummer"], x["version"])
    if x["gleich"]:                                               # unveraendert: genau das gesendete PDF
        return name, (kunden_store.bh.dir / _akte().dokument(a["vertraege"][-1]["akte_id"])["dateien"][0]["pfad"]).read_bytes()
    if not x["v"]:
        raise ValueError("Keine gepruefte Vorlage „Kooperationsvertrag“ im Vertragswerk.")
    ap = x["ap"] or {}
    return name, va.pdf(x["v"], x["p"]["werte"], x["fd"], logo=kunden_store.bh.dir / "logo.jpg",
                        kunde_name=" ".join(t for t in (ap.get("vorname"), ap.get("nachname")) if t))


def _vertrag_bereit(nummer: str) -> dict:
    x = _vertrag(nummer)
    if x["p"]["fehlt"]:
        raise ValueError("Vertrag kann nicht gesendet werden. Es fehlt: " + "; ".join(x["p"]["fehlt"]) + ".")
    return x


def _vertrag_agb(x: dict) -> list[tuple[str, bytes, str]]:
    from ...core import agb_anhang
    return agb_anhang.anhang(_vertraege(), x["agb"], x["fd"], kunden_store.bh.dir / "logo.jpg")


def _vertrag_vermerken(x: dict, pdf: bytes, *, an: str, betreff: str, r: dict, von: str, mit_ab: bool = False) -> dict:
    from ...core import vertrag_auftrag as va
    return va.vermerken(kunden_store.bh, _akte(), x["a"], pdf, x["p"], vorlage=x["v"], agb=x["agb"], mit_ab=mit_ab, von=von,
                        mail={"an": an, "betreff": betreff, "message_id": r.get("id", ""), "kanal": r.get("kanal", "gmail")})


@app.get("/api/crm/auftraege/{nummer}/vertrag")
def vertrag_stand(nummer: str, request: Request):
    from ...core import vertrag_auftrag as va
    try:
        x = _vertrag(nummer)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Auftragsnummer")
    a = x["a"]
    return {"fehlt": x["p"]["fehlt"], "hinweise": x["p"]["hinweise"], "vorlage": (x["v"] or {}).get("version"),
            "vertraege": a.get("vertraege") or [], "unterschrieben": a.get("vertrag_unterschrieben"),
            "erledigt": a.get("vertrag_erledigt"), "offen": va.offen(a), "geaendert": bool(a.get("vertraege")) and not x["gleich"],
            "version": x["version"], "darf": _darf_versenden(request)}


@app.get("/api/crm/auftraege/{nummer}/vertrag/pdf")
def vertrag_pdf(nummer: str):
    try:
        name, daten = _vertrag_pdf(_vertrag(nummer))
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Auftragsnummer")
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc))
    from urllib.parse import quote
    return Response(daten, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{name}"', "X-Dateiname": quote(name)})


@app.get("/api/crm/auftraege/{nummer}/vertrag/versandvorschau")
def vertrag_versandvorschau(nummer: str, vorlage: str = ""):
    from ...core import vertrag_auftrag as va
    try:
        x = _vertrag(nummer)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Auftragsnummer")
    a, tb, vs = x["a"], _tb("vertrag", vorlage), _versand_absender()
    betreff, text = va.mail_text(a, x["ap"], x["fd"], vorlage=tb["vorlage"], signatur=tb["signatur"], kunde=x["f"].get("name", ""))
    return {"an": (x["ap"] or {}).get("mail") or x["f"].get("rechnungsmail") or "", "adressen": _adressen(a.get("firma")),
            "betreff": betreff, "text": text, "pdf": va.dateiname(a["nummer"], x["version"]), "version": x["version"],
            "fehlt": x["p"]["fehlt"], "hinweise": x["p"]["hinweise"], "absender": vs["absender"],
            "google": bool(_google().verfuegbar()) if vs["bereit"] is None else vs["bereit"],
            "versand_kanal": vs["kanal"]} | _agb_vorschau("vertrag", a["nummer"]) | tb["auswahl"]


@app.post("/api/crm/auftraege/{nummer}/vertrag/senden")
async def vertrag_senden(nummer: str, request: Request):
    if not _darf_versenden(request):
        return {"ok": False, "hinweis": "Vertraege senden darf nur der CEO (Modul Finanzen)."}
    body = await _json(request)

    def tun():
        if body.get("bestaetigt") is not True:
            raise ValueError("Senden braucht die ausdrueckliche Bestaetigung aus der Vorschau.")
        x = _vertrag_bereit(nummer)
        an = _an(body)
        betreff, text = (body.get("betreff") or "").strip(), (body.get("text") or "").strip()
        if not an or "@" not in an or not betreff or not text:
            raise ValueError("Empfaenger, Betreff und Text sind Pflicht.")
        g = _versand_google(body)
        if not g.verfuegbar():
            raise ValueError("Google ist nicht verbunden -- Senden nicht moeglich.")
        name, pdf = _vertrag_pdf(x)
        r = g.mail_senden(an, betreff, text, bestaetigt=True, absender_name=ABSENDER_NAME,
                          anhaenge=[(name, pdf, "application/pdf")] + _vertrag_agb(x))
        if not r.get("ok"):
            raise ValueError(r.get("hinweis") or "Senden fehlgeschlagen.")
        return {"an": an} | _vertrag_vermerken(x, pdf, an=an, betreff=betreff, r=r, von=_von(request))
    return _kunden_aktion(tun)


@app.post("/api/crm/auftraege/{nummer}/vertrag/unterschrieben")
async def vertrag_unterschrieben(nummer: str, request: Request):
    from ...core import vertrag_auftrag as va
    if not _darf_versenden(request):
        return {"ok": False, "hinweis": "Nur der CEO (Modul Finanzen)."}
    body = await _json(request)

    def tun():
        daten, name = _datei_b64(body.get("datei"))
        return va.unterschrieben(kunden_store.bh, _akte(), _vertrag(nummer)["a"], daten, name,
                                 datum=body.get("datum") or jetzt_iso()[:10], von=_von(request))
    return _kunden_aktion(tun)


@app.post("/api/crm/auftraege/{nummer}/vertrag/erledigt")
async def vertrag_erledigt(nummer: str, request: Request):
    from ...core import vertrag_auftrag as va
    if not _darf_versenden(request):
        return {"ok": False, "hinweis": "Nur der CEO (Modul Finanzen)."}
    body = await _json(request)
    return _kunden_aktion(lambda: va.erledigt(kunden_store.bh, _vertrag(nummer)["a"], body.get("grund") or "", von=_von(request)))


@app.get("/api/crm/auftraege/{nummer}/versandvorschau")
def auftrag_versandvorschau(nummer: str, vorlage: str = "", vertrag: int = 0):
    from ...core import vertrag_auftrag as va
    from ...core.textbausteine import STANDARD
    d = auftrag_detail(nummer)
    tb = _tb("auftrag", vorlage)
    x = _vertrag(nummer)
    mit = bool(vertrag) and not x["p"]["fehlt"]
    if mit:                                                       # V3: Satz zum Vertrag vor dem Gruss
        roh = tb["vorlage"] or STANDARD["auftrag"]
        tb = tb | {"vorlage": roh | {"text": roh["text"].rstrip() + "\n\n" + va.AB_SATZ}}
    vt = {"vertrag": {"name": va.dateiname(x["a"]["nummer"], x["version"]), "url": f"/api/crm/auftraege/{x['a']['nummer']}/vertrag/pdf",
                      "fehlt": x["p"]["fehlt"], "hinweise": x["p"]["hinweise"], "mit": mit} if x["v"] else None}
    betreff, text = auftrag_mail_text(d["auftrag"], d["ansprechpartner"], _firmendaten(), vorlage=tb["vorlage"],
                                      signatur=tb["signatur"], kunde=_kunde_name(d["auftrag"].get("firma")))
    vs = _versand_absender()
    return {"an": d["mail_an"], "adressen": _adressen(d["auftrag"].get("firma")), "betreff": betreff, "text": text, "pdf": f"Auftragsbestaetigung_{d['auftrag']['nummer']}.pdf",
            "absender": vs["absender"], "google": d["google"] if vs["bereit"] is None else vs["bereit"], "versand_kanal": vs["kanal"]} | _agb_vorschau("vertrag" if mit else "auftrag", d["auftrag"]["nummer"]) | vt | tb["auswahl"]


@app.post("/api/crm/auftraege/{nummer}/senden")
async def auftrag_senden(nummer: str, request: Request):
    """Auftragsbestaetigung aus LUNAs Konto senden -- wie Angebote: nur CEO (Modul finanzen), nur mit Bestaetigung."""
    u = getattr(request.state, "user", None) or _ceo_user()
    if not hat_modul(u, "finanzen"):
        return {"ok": False, "hinweis": "Auftragsbestaetigungen senden darf nur der CEO (Modul Finanzen)."}
    body = await _json(request)
    ab = _auftraege()

    def tun():
        if body.get("bestaetigt") is not True:
            raise ValueError("Senden braucht die ausdrueckliche Bestaetigung aus der Vorschau.")
        a = ab.auftrag(nummer)
        if not a:
            raise KeyError(nummer)
        if a["status"] == "storniert":
            raise ValueError(f"{a['nummer']} ist storniert.")
        an = _an(body)
        betreff, text = (body.get("betreff") or "").strip(), (body.get("text") or "").strip()
        if not an or "@" not in an or not betreff or not text:
            raise ValueError("Empfaenger, Betreff und Text sind Pflicht.")
        fd = _firmendaten()
        if not fd:
            raise ValueError("Firmendaten fehlen (buchhaltung/firmendaten.json auf der NAS).")
        g = _versand_google(body)
        if not g.verfuegbar():
            raise ValueError("Google ist nicht verbunden -- Senden nicht moeglich.")
        pdf = ab.pdf(a["nummer"], fd)
        vt = _vertrag_bereit(a["nummer"]) if body.get("vertrag") is True else None      # V3: Vertrag mitsenden
        vt_name, vt_pdf = _vertrag_pdf(vt) if vt else ("", b"")
        beilagen = [(vt_name, vt_pdf, "application/pdf")] + _vertrag_agb(vt) if vt else _agb_anhang("auftrag", a["nummer"])
        r = g.mail_senden(an, betreff, text, bestaetigt=True, absender_name=ABSENDER_NAME,
                          anhaenge=[(f"Auftragsbestaetigung_{a['nummer']}.pdf", pdf, "application/pdf")]
                          + beilagen)
        if not r.get("ok"):
            raise ValueError(r.get("hinweis") or "Senden fehlgeschlagen.")
        ab.pdf_ablegen(a["nummer"], pdf, an=an, von=_von(request))
        ab.status_setzen(a["nummer"], "gesendet", mail={"an": an, "message_id": r.get("id", ""),
                                                        "thread_id": r.get("thread_id", ""), "betreff": betreff,
                                                        "kanal": r.get("kanal", "gmail")},
                         von=_von(request))
        if vt:
            _vertrag_vermerken(vt, vt_pdf, an=an, betreff=betreff, r=r, von=_von(request), mit_ab=True)
        roh = g.mail_roh(r["id"]) if r.get("id") else {}
        if roh.get("ok"):                                          # Original-Mail als Geschaeftsbrief archivieren
            kunden_store.bh.beleg_ablegen(roh["roh"], f"Mail_{a['nummer']}_aus_{r['id']}.eml", jahr=int(a["datum"][:4]),
                                          art="geschaeftsbrief", bezug=a["nummer"], von=_von(request))
        return {"an": an}
    return _kunden_aktion(tun)


# -- Ausgangsrechnungen (KUNDEN_FINANZEN Etappe 5; Modul finanzen ueber den Pfad /api/finanzen) -----------------

def _rechnungen() -> RechnungStore:
    return RechnungStore(kunden_store.bh, kunden_store, Katalog(kunden_store.bh))


@app.get("/api/finanzen/rechnungen")
def rechnungen_liste(jahr: int = 0):
    return _rechnungen().uebersicht(jahr or None)


@app.get("/api/finanzen/rechnungen/{kennung}")
def rechnung_detail(kennung: str):
    r = _rechnungen().get(kennung)
    if not r:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Rechnung/Entwurf")
    f = kunden_store.firma(r["firma"]) or {}
    ap = next((x for x in f.get("ansprechpartner_liste", []) if x["nummer"] == r.get("ansprechpartner")), None)
    from ...core.mahnungen import MahnStore
    ms = MahnStore(kunden_store.bh, kunden_store)
    mahn = [{k: m.get(k) for k in ("nummer", "stufe", "datum", "frist", "summe_cent", "versendet_am", "mail")}
            for m in ms.fuer_rechnung(r.get("nummer", ""))] if r.get("nummer") else []
    try:
        naechste = ms.berechnen(r["nummer"]) if r.get("nummer") else None
        mahnbar = ""
    except (ValueError, KeyError) as exc:
        naechste, mahnbar = None, str(exc)
    try:                                                 # ZAHLUNGSERINNERUNG Z1: moeglich, solange noch nicht gemahnt
        erinnerung = ms.berechnen(r["nummer"], erinnerung=True) if r.get("nummer") else None
    except (ValueError, KeyError):
        erinnerung = None
    from ...core.firmenakte import Firmenakte
    doks = [{k: x.get(k) for k in ("id", "titel", "art", "datum", "notiz")}
            for x in Firmenakte(kunden_store.bh, kunden_store).zu_bezug(r.get("nummer", ""))] if r.get("nummer") else []
    return {"rechnung": r, "firma": {k: f.get(k) for k in ("nummer", "name", "rechnungsmail", "verbraucher")}, "dokumente": doks,
            "ansprechpartner": ap, "mail_an": f.get("rechnungsmail") or (ap or {}).get("mail") or "",
            "google": bool(_google().verfuegbar()), "firmendaten": bool(_firmendaten()),
            "steuernummer": bool(_firmendaten().get("steuernummer")), "mahnungen": mahn,
            "mahnverfahren": MahnStore.mahnverfahren(kunden_store.bh.eintraege()).get(r.get("nummer", "")) if r.get("nummer") else None,
            "naechste_mahnung": naechste, "nicht_mahnbar": mahnbar, "naechste_erinnerung": erinnerung,
            "blatt": _blatt(lambda fd: belegblatt.rechnung(_rechnungen(), r, fd))}


@app.post("/api/finanzen/rechnungen")
async def rechnung_entwurf_neu(request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _rechnungen().entwurf_anlegen(body.get("rechnung") or {}, von=_von(request)))


def _datei_b64(d) -> tuple[bytes, str]:
    import base64 as _b64
    d = d or {}
    return (_b64.b64decode(str(d.get("daten") or ""), validate=True) if d.get("daten") else b""), str(d.get("name") or "")


@app.post("/api/finanzen/rechnungen/alt")
async def rechnung_alt(request: Request):
    """Etappe 19: Rechnung von vor LUNA mit Originalnummer + Original-PDF uebernehmen."""
    body = await _json(request)

    def tun():
        pdf, name = _datei_b64(body.get("datei"))
        return _rechnungen().alt_erfassen(body.get("rechnung") or {}, pdf, name, von=_von(request))
    return _kunden_aktion(tun)


@app.post("/api/finanzen/rechnungen/{nummer}/altmahnung")
async def rechnung_altmahnung(nummer: str, request: Request):
    """Etappe 19: vor LUNA verschickte Mahnung als erreichte Stufe erfassen (optional mit PDF)."""
    body = await _json(request)

    def tun():
        pdf, name = _datei_b64(body.get("datei"))
        return _mahn().alt_erfassen(nummer, datum=body.get("datum") or "", frist=body.get("frist") or "",
                                    summe=body.get("summe"), pdf=pdf or None, dateiname=name, von=_von(request))
    return _kunden_aktion(tun)


@app.post("/api/finanzen/rechnungen/{nummer}/mahnverfahren")
async def rechnung_mahnverfahren(nummer: str, request: Request):
    """Etappe 28: gerichtliches Mahnverfahren eingeleitet (z. B. von der Anwaeltin digital beantragt)."""
    body = await _json(request)
    return _kunden_aktion(lambda: _mahn().mahnverfahren_setzen(nummer, datum=body.get("datum") or "",
                                                               durch=body.get("durch") or "", notiz=body.get("notiz") or "",
                                                               akte=body.get("akte") or "", von=_von(request)))


@app.post("/api/finanzen/rechnungen/aus-auftrag/{nummer}")
async def rechnung_aus_auftrag(nummer: str, request: Request):
    """Rechnungsentwurf aus dem Auftrag; `{"vorkasse": true}` = Vorkasse-Rechnung (Etappe 18)."""
    body = await _json(request)

    def tun():
        a = _auftraege().auftrag(nummer)
        if not a:
            raise KeyError(nummer)
        vk = bool(body.get("vorkasse"))
        posts = _postings().liste(a["nummer"]) if a.get("abrechnung") and not vk else None   # TKP_ABRECHNUNG T2
        return _rechnungen().entwurf_aus_auftrag(a, vorkasse=vk, von=_von(request), postings=posts)
    return _kunden_aktion(tun)


@app.post("/api/finanzen/rechnungen/{eid}")
async def rechnung_entwurf_aendern(eid: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _rechnungen().entwurf_aendern(eid, body.get("rechnung") or {}, von=_von(request)))


@app.get("/api/finanzen/rechnungen/{eid}/projektzeiten")
def rechnung_projektzeiten(eid: str):
    """PROJEKTZEITEN Z2: Stundenzettel des Auftrags zur Auswahl + Verkaufs-Saetze (Auftrag vor Katalog)."""
    from ...core.projektabrechnung import saetze
    rs = _rechnungen()
    x = rs.get(eid)
    if not x or x.get("status") != "entwurf" or not x.get("auftrag"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "kein Rechnungsentwurf zu einem Auftrag")
    a = _auftraege().auftrag(x["auftrag"]) or {}
    return {"stundenzettel": _zeit().stundenzettel(x["auftrag"]), "saetze": saetze(a, rs.katalog),
            "aktuell": x.get("projektzeiten") or {}}


@app.post("/api/finanzen/rechnungen/{eid}/projektzeiten")
async def rechnung_projektzeiten_setzen(eid: str, request: Request):
    from ...core.projektabrechnung import setzen
    body = await _json(request)
    return _kunden_aktion(lambda: setzen(_rechnungen(), _zeit(), eid, zeiten=body.get("zeiten") or [], km=body.get("km") or [],
                                         darstellung=body.get("darstellung") or "zusammen", satz=body.get("satz") or "",
                                         km_satz=body.get("km_satz") or "", von=_von(request)))


@app.post("/api/finanzen/rechnungen/{eid}/verwerfen")
async def rechnung_entwurf_verwerfen(eid: str, request: Request):
    return _kunden_aktion(lambda: _rechnungen().entwurf_verwerfen(eid, von=_von(request)))


@app.get("/api/finanzen/rechnungen/{kennung}/pdf")
def rechnung_pdf(kennung: str):
    rs = _rechnungen()
    r = rs.get(kennung)
    if not r:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Rechnung/Entwurf")
    if r.get("status") == "entwurf":
        fd = _firmendaten()
        if not fd:
            raise HTTPException(status.HTTP_409_CONFLICT, "Firmendaten fehlen")
        daten, name = rs.vorschau_pdf(kennung, fd), f"Rechnung_Entwurf_{kennung}.pdf"
    else:
        daten = (kunden_store.bh.dir / r["belege"][0]["pfad"]).read_bytes()        # das festgeschriebene Original
        name = Path(r["belege"][0]["pfad"]).name.split("-", 1)[-1]
    return Response(daten, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{name}"'})


@app.post("/api/finanzen/rechnungen/{eid}/festschreiben")
async def rechnung_festschreiben(eid: str, request: Request):
    """Nummer + PDF + unveraenderlicher Eintrag; danach Kalender-Erinnerung zur Faelligkeit (LUNAs Kalender)."""
    body = await _json(request)
    rs = _rechnungen()

    def tun():
        if body.get("bestaetigt") is not True:
            raise ValueError("Festschreiben braucht die ausdrueckliche Bestaetigung (danach nicht mehr aenderbar).")
        fd = _firmendaten()
        if not fd:
            raise ValueError("Firmendaten fehlen (buchhaltung/firmendaten.json auf der NAS).")
        r = rs.festschreiben(eid, fd, von=_von(request))
        hinweise = []
        if r.get("warnung"):
            w = r["waechter"]
            hinweise.append(f"Kleinunternehmer-Grenze: {round(w['anteil'] * 100)} % von 100.000 € erreicht.")
        g = _google()
        if g.verfuegbar():
            x = rs.get(r["nummer"])
            name = (kunden_store.firma(x["firma"]) or {}).get("name", x["firma"])
            art = "Vorkasse" if x.get("art") == "anzahlung" else "Rechnung"      # Etappe 18: Payment-Check
            t = g.termin_anlegen(f"💶 Payment-Check: {art} {r['nummer']} ({eur_text(x['summe_cent'])}) – {name}",
                                 f"{r['faellig_am']}T09:00:00", f"{r['faellig_am']}T09:15:00",
                                 beschreibung=(f"{r['nummer']} · {eur_text(x['summe_cent'])}"
                                               + (f" · Auftrag {x['auftrag']}" if x.get("auftrag") else "")
                                               + "\nIst das Geld da? In LUNA-OS die Zahlung erfassen -- dann löscht LUNA "
                                                 "diesen Termin."),
                                 bestaetigt=True)
            if t.get("ok"):
                rs.erinnerung_merken(r["nummer"], {"datum": r["faellig_am"], "id": t.get("termin_id", "")}, von=_von(request))
            else:
                hinweise.append(f"Kalender: {t.get('hinweis') or 'Fehler'}")
        _teil_aufgaben(rs, r["nummer"], request, hinweise)
        _kneipen_aufgaben(rs, r["nummer"], request, hinweise)
        return {"nummer": r["nummer"], "faellig_am": r["faellig_am"], "hinweise": hinweise}
    return _kunden_aktion(tun)


def _teil_aufgaben(rs, nummer: str, request: Request, hinweise: list) -> None:
    """TEILRECHNUNG: zur Teilrechnung ein To-do „Rest abrechnen“ (mit Telegram-Erinnerung am Termin); zur Folgerechnung
    das To-do der Teilrechnung abhaken. Fehler hier verhindern das Festschreiben nicht (nur Hinweis)."""
    try:
        x = rs.get(nummer) or {}
        name = (kunden_store.firma(x.get("firma", "")) or {}).get("name", x.get("firma", ""))
        if x.get("teil"):
            t = x["teil"]
            a = _aufgaben().anlegen(f"Rest abrechnen: {nummer} – {name}", faellig=t["abrechnung_am"], kunde=x.get("firma", ""),
                                    notiz=f"Teilrechnung {nummer}: offen ist {', '.join(t['positionen'])}. Zahlen beim Kunden "
                                          "anfragen, dann in LUNA-OS bei der Rechnung „Folgerechnung erstellen“.",
                                    quelle="Teilrechnung", von=_von(request))
            rs.teil_aufgabe_merken(nummer, a["id"], von=_von(request))
            hinweise.append(f"To-do angelegt: Rest abrechnen am {t['abrechnung_am'][8:10]}.{t['abrechnung_am'][5:7]}."
                            f"{t['abrechnung_am'][:4]}.")
        elif x.get("folge_zu"):
            t = rs.get(x["folge_zu"]) or {}
            if t.get("teil_aufgabe"):
                _aufgaben().erledigen(t["teil_aufgabe"], von=_von(request))
                hinweise.append(f"To-do zur Teilrechnung {x['folge_zu']} erledigt.")
    except Exception as exc:                                       # noqa: BLE001 -- Festschreiben ist schon passiert
        hinweise.append(f"To-do: {exc}")


def _kneipen_aufgaben(rs, nummer: str, request: Request, hinweise: list) -> None:
    """MONETARISIERUNG M8: Kneipen-Listung -> To-dos „in der App listen“ und „Verlängerung anbieten“ (nur Hinweis bei Fehler)."""
    from ...core.buchhaltung import jetzt as _jetzt
    from ...core.kneipen import aufgaben
    try:
        x = rs.get(nummer) or {}
        name = (kunden_store.firma(x.get("firma", "")) or {}).get("name", x.get("firma", ""))
        neu = aufgaben(_aufgaben(), x, name, _jetzt().date(), von=_von(request))
        if neu:
            hinweise.append("Kneipen-Listung: " + "; ".join(f"To-do „{a['titel']}“" for a in neu) + ".")
    except Exception as exc:                                       # noqa: BLE001 -- Festschreiben ist schon passiert
        hinweise.append(f"Kneipen-To-do: {exc}")


@app.get("/api/finanzen/kneipen")
def kneipen_uebersicht():
    """M8: aktive und auslaufende Kneipen-Listungen (abgeleitet aus den Rechnungen)."""
    from ...core.buchhaltung import jetzt as _jetzt
    from ...core.kneipen import uebersicht
    rs = _rechnungen()
    _, rechnungen = rs._stand()
    return uebersicht(rechnungen, {f["nummer"]: f["name"] for f in kunden_store.firmen()}, _jetzt().date())


@app.post("/api/finanzen/rechnungen/{nummer}/folgerechnung")
async def rechnung_folgerechnung(nummer: str, request: Request):
    """TEILRECHNUNG: Entwurf der Folgerechnung ueber die spaeter abzurechnenden Positionen."""
    return _kunden_aktion(lambda: _rechnungen().folgerechnung(nummer, von=_von(request)))


def eur_text(c: int) -> str:
    from ...core.beleg_pdf import eur
    return eur(c)


@app.get("/api/finanzen/rechnungen/{nummer}/versandvorschau")
def rechnung_versandvorschau(nummer: str, vorlage: str = ""):
    from ...core.rechnungen import mail_art
    d = rechnung_detail(nummer)
    r = d["rechnung"]
    if r.get("status") == "entwurf":
        raise HTTPException(status.HTTP_409_CONFLICT, "Erst festschreiben, dann senden.")
    tb = _tb(mail_art(r), vorlage)
    betreff, text = rechnung_mail_text(r, d["ansprechpartner"], _firmendaten(), vorlage=tb["vorlage"], signatur=tb["signatur"],
                                       kunde=_kunde_name(r.get("firma")))
    vs = _versand_absender()
    return {"an": d["mail_an"], "adressen": _adressen(r.get("firma")), "betreff": betreff, "text": text, "pdf": Path(r["belege"][0]["pfad"]).name.split("-", 1)[-1],
            "absender": vs["absender"], "google": d["google"] if vs["bereit"] is None else vs["bereit"], "versand_kanal": vs["kanal"]} | tb["auswahl"]


@app.post("/api/finanzen/rechnungen/{nummer}/senden")
async def rechnung_senden(nummer: str, request: Request):
    """Festgeschriebene Rechnung (genau das archivierte PDF) aus LUNAs Konto senden -- nur mit Bestaetigung."""
    body = await _json(request)
    rs = _rechnungen()

    def tun():
        if body.get("bestaetigt") is not True:
            raise ValueError("Senden braucht die ausdrueckliche Bestaetigung aus der Vorschau.")
        r = rs.get(nummer)
        if not r or r.get("status") == "entwurf":
            raise KeyError(nummer)
        an = _an(body)
        betreff, text = (body.get("betreff") or "").strip(), (body.get("text") or "").strip()
        if not an or "@" not in an or not betreff or not text:
            raise ValueError("Empfaenger, Betreff und Text sind Pflicht.")
        g = _versand_google(body)
        if not g.verfuegbar():
            raise ValueError("Google ist nicht verbunden -- Senden nicht moeglich.")
        pfad = r["belege"][0]["pfad"]
        pdf = (kunden_store.bh.dir / pfad).read_bytes()
        s = g.mail_senden(an, betreff, text, bestaetigt=True, absender_name=ABSENDER_NAME,
                          anhaenge=[(Path(pfad).name.split("-", 1)[-1], pdf, "application/pdf")])
        if not s.get("ok"):
            raise ValueError(s.get("hinweis") or "Senden fehlgeschlagen.")
        rs.versendet(r["nummer"], {"an": an, "message_id": s.get("id", ""), "thread_id": s.get("thread_id", ""),
                                   "betreff": betreff, "kanal": s.get("kanal", "gmail")}, von=_von(request))
        roh = g.mail_roh(s["id"]) if s.get("id") else {}
        if roh.get("ok"):
            kunden_store.bh.beleg_ablegen(roh["roh"], f"Mail_{r['nummer']}_aus_{s['id']}.eml",
                                          jahr=int(r["rechnungsdatum"][:4]), art="geschaeftsbrief", bezug=r["nummer"],
                                          von=_von(request))
        return {"an": an}
    return _kunden_aktion(tun)


@app.post("/api/finanzen/rechnungen/{nummer}/ware-erhalten")
async def rechnung_ware_erhalten(nummer: str, request: Request):
    """Etappe 12 (Barter): Ware als Gegenleistung erhalten -- Wert (Marke/eigener Nachweis), Verwendung, Nachweis-Dateien."""
    import base64 as _b64
    body = await _json(request)

    def tun():
        nachweise = []
        for d in (body.get("nachweise") or [])[:5]:
            try:
                nachweise.append((_b64.b64decode(str(d.get("daten") or ""), validate=True), str(d.get("name") or "nachweis")))
            except (ValueError, TypeError):
                raise ValueError("Nachweis-Datei ungueltig.") from None
        return _rechnungen().ware_erhalten(
            nummer, datum=body.get("datum") or "", text=body.get("text") or "", wert_marke=body.get("wert_marke"),
            wert_nachweis=body.get("wert_nachweis"), verwendung=body.get("verwendung") or "content",
            kategorie=body.get("kategorie") or "", nutzungsdauer_jahre=body.get("nutzungsdauer_jahre"),
            nachweise=nachweise, von=_von(request))
    return _kunden_aktion(tun)


@app.post("/api/finanzen/rechnungen/{nummer}/ware-stornieren")
async def rechnung_ware_stornieren(nummer: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _rechnungen().ware_stornieren(nummer, body.get("grund") or "", von=_von(request)))


# -- Mahnungen (KUNDEN_FINANZEN Etappe 10; Modul finanzen) -------------------------------------------------------

def _mahn():
    from ...core.mahnungen import MahnStore
    return MahnStore(kunden_store.bh, kunden_store)


@app.get("/api/finanzen/mahnungen/{nummer}")
def mahnung_detail(nummer: str):
    """DIGITALER_BELEG D3: eine Mahnung als Belegblatt (Forderungsaufstellung wie im PDF) mit Bezug zur Rechnung."""
    m = _mahn().get(nummer)
    if not m:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Mahnung")
    r = _rechnungen().get(m["rechnung"]) or {}
    f = kunden_store.firma(m["firma"]) or {}
    return {"mahnung": {k: m.get(k) for k in ("nummer", "rechnung", "stufe", "datum", "frist", "summe_cent", "versendet_am",
                                              "mail", "alt", "erstellt")} | {"pdf": bool(m.get("belege"))},
            "rechnung": {k: r.get(k) for k in ("nummer", "status", "summe_cent", "bezahlt_cent", "faellig_am")},
            "firma": {k: f.get(k) for k in ("nummer", "name")}, "google": bool(_google().verfuegbar()),
            "blatt": _blatt(lambda fd: belegblatt.mahnung(_mahn(), m, fd))}


@app.get("/api/finanzen/rechnungen/{nummer}/mahnung-vorschau")
def mahnung_vorschau(nummer: str, frist_tage: int = 7, erinnerung: bool = False):
    return _kunden_aktion(lambda: _mahn().berechnen(nummer, frist_tage=frist_tage, erinnerung=erinnerung))


@app.post("/api/finanzen/rechnungen/{nummer}/mahnung")
async def mahnung_erstellen(nummer: str, request: Request):
    """Mahnung festschreiben (Nummer MA-, PDF). Versand danach getrennt mit Vorschau."""
    body = await _json(request)

    def tun():
        if body.get("bestaetigt") is not True:
            raise ValueError("Mahnung erstellen braucht die Bestaetigung aus der Vorschau.")
        fd = _firmendaten()
        if not fd:
            raise ValueError("Firmendaten fehlen.")
        return _mahn().erstellen(nummer, fd, frist_tage=int(body.get("frist_tage") or 7), von=_von(request),
                                 erinnerung=body.get("erinnerung") is True)
    return _kunden_aktion(tun)


@app.get("/api/finanzen/mahnungen/{nummer}/pdf")
def mahnung_pdf(nummer: str):
    m = _mahn().get(nummer)
    if not m or not m.get("belege"):                    # Mahnung vor LUNA ohne PDF (Etappe 19)
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Mahnung bzw. kein PDF hinterlegt")
    from ...core.mahnungen import dateiname
    return Response((kunden_store.bh.dir / m["belege"][0]["pfad"]).read_bytes(), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{dateiname(m)}"'})


@app.get("/api/finanzen/mahnungen/{nummer}/versandvorschau")
def mahnung_versandvorschau(nummer: str, vorlage: str = ""):
    from ...core.mahnungen import dateiname, empfaenger, mahnung_mail_text, textbaustein_art
    m = _mahn().get(nummer)
    if not m:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Mahnung")
    an, ap = empfaenger(kunden_store, m["firma"])
    tb = _tb(textbaustein_art(m), vorlage)
    betreff, text = mahnung_mail_text(m, ap, _firmendaten(), vorlage=tb["vorlage"], signatur=tb["signatur"],
                                      kunde=_kunde_name(m.get("firma")))
    vs = _versand_absender()
    return {"an": an, "adressen": _adressen(m["firma"]), "betreff": betreff, "text": text, "pdf": dateiname(m),
            "zusatz_pdf": (f"Rechnung {m['rechnung']}" if m.get("stufe") == 0 else ""),
            "absender": vs["absender"], "google": bool(_google().verfuegbar()) if vs["bereit"] is None else vs["bereit"], "versand_kanal": vs["kanal"]} | tb["auswahl"]


@app.post("/api/finanzen/mahnungen/{nummer}/senden")
async def mahnung_senden(nummer: str, request: Request):
    from ...core.mahnungen import senden
    body = await _json(request)

    def tun():
        if body.get("bestaetigt") is not True:
            raise ValueError("Senden braucht die ausdrueckliche Bestaetigung aus der Vorschau.")
        return senden(_mahn(), _versand_google(body), nummer, erneut=bool(body.get("erneut")), an=_an(body),
                      betreff=(body.get("betreff") or "").strip(), text=(body.get("text") or "").strip(),
                      von=_von(request), absender_name=ABSENDER_NAME)
    return _kunden_aktion(tun)


@app.post("/api/finanzen/rechnungen/{nummer}/bezahlt")
async def rechnung_bezahlt(nummer: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(_mit_aufraeumen(
        lambda: _rechnungen().bezahlt(nummer, datum=body.get("datum") or "", betrag=body.get("betrag"),
                                      notiz=body.get("notiz") or "", zuordnung_jahr=body.get("zuordnung_jahr"),
                                      nebenforderung=body.get("nebenforderung"), von=_von(request)), _von(request)))


@app.post("/api/finanzen/rechnungen/{nummer}/zahlung-stornieren")
async def rechnung_zahlung_stornieren(nummer: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _rechnungen().zahlung_stornieren(nummer, _index(body), body.get("grund") or "",
                                                                   von=_von(request)))


@app.post("/api/finanzen/rechnungen/{nummer}/stornieren")
async def rechnung_stornieren(nummer: str, request: Request):
    body = await _json(request)

    def tun():
        fd = _firmendaten()
        if not fd:
            raise ValueError("Firmendaten fehlen.")
        return _rechnungen().stornieren(nummer, fd, grund=body.get("grund") or "", korrektur=bool(body.get("korrektur")),
                                        von=_von(request))
    return _kunden_aktion(_mit_aufraeumen(tun, _von(request)))


# -- Eingangsrechnungen / Belege (KUNDEN_FINANZEN Etappe 6; Modul finanzen) ---------------------------------------

def _eingang() -> _eb.EingangStore:
    return _eb.EingangStore(kunden_store.bh)


def _lieferanten() -> list[dict]:
    """Auswahl fuer Belege: aktive Lieferanten/Partner (und Kunden) mit Anzeigenummer (Etappe 14)."""
    reihe = {"lieferant": 0, "partner": 1, "kunde": 2}
    return sorted(({"nummer": f["nummer"], "anzeige": f["anzeige"], "name": f["name"], "typ": f.get("typ") or "kunde"}
                   for f in kunden_store.firmen() if f["aktiv"]), key=lambda x: (reihe.get(x["typ"], 3), x["name"].lower()))


def _firma_vorschlag(felder: dict, vorschlag: dict) -> dict:
    nr = (felder or {}).get("lieferant_firma") or kunden_store.finde(
        (felder or {}).get("lieferant") or vorschlag.get("lieferant") or "", vorschlag.get("absender") or "")
    f = kunden_store.firma(nr) if nr else None
    return {"nummer": f["nummer"], "anzeige": f["anzeige"], "name": f["name"]} if f else {}


def _firma_fuer_beleg(firma: str, name: str, art: str, absender: str, von: str) -> str:
    """Stammdaten-Nummer fuer eine Buchung: gewaehlte Firma (jede ihrer Nummern) oder finden/anlegen (Etappe 14)."""
    if firma:
        f = kunden_store.firma(firma)
        if not f:
            raise ValueError(f"Unbekannte Stammdaten-Nummer: {firma}")
        if f.get("typ") != "kunde":
            kunden_store.rollennummer_sichern(f["nummer"], von=von)
        kunden_store.absender_lernen(f["nummer"], absender, von=von)
        return f["nummer"]
    return kunden_store.zuordnen(name, art=art, absender=absender, von=von)


@app.get("/api/finanzen/belege")
def belege_liste():
    st = _eingang()
    _eb.llm_ergebnisse_uebernehmen(st, backoffice)
    return {"belege": st.liste(), "kategorien": {k: v[0] for k, v in _eb.KATEGORIEN.items()},
            "kategorien_einnahme": _eb.EINNAHME_KATEGORIEN}


@app.get("/api/finanzen/belege/{nummer}")
def beleg_detail(nummer: str):
    st = _eingang()
    _eb.llm_ergebnisse_uebernehmen(st, backoffice)
    x = st.get(nummer)
    if not x:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannter Beleg")
    llm = backoffice.get(x["llm_auftrag"]) if x.get("llm_auftrag") else None
    from ...core.plattform import auszahlung as _auszahlung
    return {"beleg": {k: v for k, v in x.items() if k != "text"} | {"text": (x.get("text") or "")[:4000],
                                                                    "plattform": _auszahlung(x)},
            "kategorien": {k: v[0] for k, v in _eb.KATEGORIEN.items()}, "kategorien_einnahme": _eb.EINNAHME_KATEGORIEN,
            "lieferanten": _lieferanten(), "firma_vorschlag": _firma_vorschlag(x.get("felder") or {}, x.get("vorschlag") or {}),
            "ki_status": (llm or {}).get("status", "")}


@app.get("/api/finanzen/belege/{nummer}/datei")
def beleg_datei(nummer: str, i: int = 0):
    """Datei eines Belegs; i > 0 = weitere Dateien (Original-Mail .eml, Zahlungsnachweis)."""
    x = _eingang().get(nummer)
    if not x or not 0 <= i < len(x.get("belege") or []):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannter Beleg")
    b = x["belege"][i]
    name = x["dateiname"] if i == 0 else (b.get("name") or Path(b["pfad"]).name[17:] or "datei")
    endung = Path(name).suffix.lower()
    mime = (x.get("mime") if i == 0 else None) or _eb.ENDUNGEN.get(endung) or (
        "message/rfc822" if endung == ".eml" else "application/octet-stream")
    art = "attachment" if endung == ".eml" else "inline"
    import re as _re
    sicher = _re.sub(r'["\\\r\n?]', "_", name.encode("ascii", "replace").decode())   # Kopfzeile nur ASCII
    kopf = {"Content-Disposition": f'{art}; filename="{sicher}"', "X-Content-Type-Options": "nosniff"}
    if mime != "application/pdf":                  # Chrome zeigt PDFs in einer Sandbox nicht an; XML/Bilder abschotten
        kopf["Content-Security-Policy"] = "sandbox"
    return Response((kunden_store.bh.dir / b["pfad"]).read_bytes(), media_type=mime, headers=kopf)


@app.post("/api/finanzen/belege/hochladen")
async def belege_hochladen(request: Request):
    """Dateien als Base64 im JSON (kein Multipart noetig); je Datei auslesen, ablegen, KI-Vorschlag anfordern."""
    import base64 as _b64
    body = await _json(request)
    dateien = body.get("dateien") or []
    if not isinstance(dateien, list) or not dateien or len(dateien) > 10:
        return {"ok": False, "hinweis": "1 bis 10 Dateien je Upload."}
    st, ergebnisse = _eingang(), []
    for d in dateien:
        name = str((d or {}).get("name") or "beleg")
        try:
            daten = _b64.b64decode(str(d.get("daten") or ""), validate=True)
            rs = _eb.datei_importieren(st, daten, name, von=_von(request))     # auch .eml/.mbox (Beleg-Import)
            if not rs:
                ergebnisse.append({"name": name, "ok": False, "hinweis": "Keine Rechnung in der Mail erkannt."})
            for r in rs:
                if not r.get("doppelt"):
                    _eb.llm_beauftragen(st, backoffice, r["nummer"])
                ergebnisse.append({"name": name, "ok": True} | {k: r.get(k) for k in ("nummer", "doppelt", "text_quelle")})
        except (ValueError, TypeError) as exc:
            ergebnisse.append({"name": name, "ok": False, "hinweis": str(exc)[:200]})
    try:                                                    # Etappe 20: Euro-Betrag zum EZB-Kurs vorschlagen
        from ...core.wechselkurse import EzbKurse, kurse_ergaenzen
        kurse_ergaenzen(st, EzbKurse(kunden_store.bh.dir / "wechselkurse.json"))
    except Exception:
        pass
    try:                                                    # Fremdwaehrung -> Kalender „Euro-Betrag eintragen“
        _eb.fremdwaehrung_erinnern(st, _google())
    except Exception:
        pass
    return {"ok": any(e["ok"] for e in ergebnisse), "ergebnisse": ergebnisse}


@app.post("/api/finanzen/belege/{nummer}/posten")
async def beleg_posten(nummer: str, request: Request):
    """Etappe 27: Erzielt-Zeitraeume einer Plattform-Auszahlung von Hand (je Zeile „von-bis Betrag“)."""
    body = await _json(request)
    return _kunden_aktion(lambda: _eingang().posten_setzen(
        nummer, body.get("zeilen") or "", plattform=body.get("plattform") or "Facebook",
        zahlungs_id=body.get("zahlungs_id") or "", datum=body.get("datum") or "", waehrung=body.get("waehrung") or "USD",
        von=_von(request)))


@app.get("/api/finanzen/plattform")
def plattform_einnahmen(jahr: int | None = None):
    """Etappe 27: Plattform-Auszahlungen mit Erzielt-Zeitraum (Information; EUeR bleibt beim Zufluss)."""
    from ...core.meta_zahlen import abgleich, einnahmen_monate
    from ...core.plattform import auswertung
    from ...core.wechselkurse import EzbKurse
    st = _eingang()
    j = jahr or int(jetzt_iso()[:4])
    a = auswertung(list(st._falte(st.bh.eintraege()).values()), j)
    g = einnahmen_monate(_meta_zahlen(), j, EzbKurse(kunden_store.bh.dir / "wechselkurse.json"))   # META_ZAHLEN MZ4
    return a | {"geschaetzt": g, "abgleich": abgleich(a["erzielt"], g),
                "geschaetzt_hinweis": "Metas eigene Schätzung (USD, ohne Boni) – keine Buchung; maßgeblich ist die Auszahlung."}


@app.post("/api/finanzen/belege/{nummer}/zweck")
async def beleg_zweck(nummer: str, request: Request):
    """Begruendung/Zweck des Kaufs nachtragen oder aendern (betriebliche Veranlassung, CEO 2026-09-30)."""
    body = await _json(request)
    return _kunden_aktion(lambda: _eingang().zweck_setzen(nummer, body.get("zweck") or "", von=_von(request)))


@app.post("/api/finanzen/belege/{nummer}/buchen")
async def beleg_buchen(nummer: str, request: Request):
    body = await _json(request)

    def tun():
        felder = dict(body.get("felder") or {})
        st = _eingang()
        x = st.get(nummer)
        if not x:
            raise KeyError(nummer)
        if not str(felder.get("lieferant") or "").strip():
            raise ValueError("Lieferant fehlt.")
        # Etappe 14: jeder Beleg haengt an einer Stammdaten-Nummer (gewaehlt, gefunden oder neu angelegt)
        felder["lieferant_firma"] = _firma_fuer_beleg(felder.get("lieferant_firma") or "", felder.get("lieferant") or "",
                                                      felder.get("art") or "ausgabe",
                                                      (x.get("vorschlag") or {}).get("absender") or "", _von(request))
        erst = x["status"] == "zu_pruefen"
        r = st.buchen(nummer, felder, von=_von(request))
        z = body.get("bezahlt") or {}
        if erst and z.get("datum"):                    # CEO 2026-11-06: Bezahlt-Hinweis vom Beleg gleich mitbuchen
            try:
                r["zahlung"] = st.bezahlt(nummer, z["datum"], notiz=z.get("notiz") or "laut Beleg", von=_von(request))
            except ValueError as exc:                  # Buchung bleibt, Zahlung dann von Hand
                r["zahlung_hinweis"] = f"Gebucht, Zahlung aber nicht erfasst: {exc}"
        return r
    return _kunden_aktion(_mit_aufraeumen(tun, _von(request)))


@app.post("/api/finanzen/belege/{nummer}/bezahlt")
async def beleg_bezahlt(nummer: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _eingang().bezahlt(nummer, body.get("datum") or "", betrag=body.get("betrag"),
                                                     zuordnung_jahr=body.get("zuordnung_jahr"),
                                                     notiz=body.get("notiz") or "", von=_von(request)))


@app.post("/api/finanzen/belege/{nummer}/zahlung-stornieren")
async def beleg_zahlung_stornieren(nummer: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _eingang().zahlung_stornieren(nummer, _index(body), body.get("grund") or "",
                                                                von=_von(request)))


def _index(body: dict) -> int:
    try:
        return int(body.get("index"))
    except (TypeError, ValueError):
        raise ValueError("Zahlung fehlt.") from None


# -- To-dos fuer die Hauptseite (CEO 2026-09-28): Tagesbetrieb gesammelt; Antraege/Freigaben bewusst NICHT hier ------

def _todos_fuer(u: dict) -> list[dict]:
    from ...core.todos import geschaefts_todos
    out = geschaefts_todos(kunden_store.bh, kunden_store, finanzen=hat_modul(u, "finanzen"), crm=hat_modul(u, "crm"))
    heute = jetzt_iso()[:10]
    if hat_modul(u, "crm"):
        for t in crm_store.todos():
            f = str(t.get("faellig") or "")[:10]
            out.append({"id": f"crm:{t['id']}", "bereich": "CRM", "icon": "🤝", "titel": t.get("vorschlag") or "To-do",
                        "detail": t.get("firma") or "", "act": "go:crm", "act_id": "", "faellig": f,
                        "dringend": bool(f) and f <= heute,
                        "erledigen": {"pfad": f"/api/crm/todo/{t['id']}/erledigen", "label": "✓ Erledigt"}})
    if hat_modul(u, "finanzen"):                               # Bestellbestaetigungen ohne Buchung -> als Eigenbeleg buchen
        from ...core.bestellung import todos as _best_todos
        try:
            out += _best_todos(kunden_store.bh.eintraege())
        except Exception as exc:
            print(f"[bestellung] todos: {exc.__class__.__name__}", flush=True)
    if hat_modul(u, "crm"):                                    # V2: Vorstellungen ohne Antwort -> nachfassen
        from datetime import date as _date
        from ...core.vorstellung import todos as _vs_todos
        try:
            out += _vs_todos(kunden_store.bh, kunden_store, _date.fromisoformat(heute))
        except Exception as exc:
            print(f"[vorstellung] todos: {exc.__class__.__name__}", flush=True)
    if hat_modul(u, "administration"):                         # TODOS_ROADMAP T1: eigene To-dos, faellig bis heute
        try:
            g = _aufgaben().liste(heute=heute, mit_erledigt=False)
            for a in g["ueberfaellig"] + g["heute"]:
                out.append({"id": f"auf:{a['id']}", "bereich": "To-dos", "icon": "✅", "titel": a["titel"],
                            "detail": (a["uhrzeit"] + " Uhr" if a["uhrzeit"] else "") + (" · " + a["notiz"][:80] if a["notiz"] else ""),
                            "act": "go:aufgaben", "act_id": "", "faellig": a["faellig"], "dringend": True,
                            "erledigen": {"pfad": f"/api/aufgaben/{a['id']}/erledigen", "label": "✓ Erledigt"}})
        except Exception as exc:
            print(f"[aufgaben] todos: {exc.__class__.__name__}", flush=True)
    if hat_modul(u, "content_ops"):
        wartet = reel_store.liste(status="wartet")
        if wartet:
            out.append({"id": "reels", "bereich": "Content", "icon": "🎬", "titel": f"{len(wartet)} Reel(s) zur Freigabe",
                        "detail": "prüfen, Caption anpassen, freigeben oder ablehnen", "act": "go:reel", "act_id": "",
                        "faellig": "", "dringend": False, "stufe": "woche", "erledigen": None})
    out.sort(key=lambda t: (not t["dringend"], t["faellig"] or "9999", t["titel"]))
    return out


# -- Eigene To-dos (TODOS_ROADMAP T1/T2; Modul administration ueber den Pfad /api/aufgaben) ------------------------------
def _aufgaben():
    from ...core.aufgaben import AufgabenStore
    return AufgabenStore(ROOT / "todos" / "log.jsonl")


def _aufgabe_mit_kalender(fn, von: str):
    """Aktion ausfuehren, danach den Kalendertermin des To-dos abgleichen (LUNAs eigener Termin, ohne Rueckfrage)."""
    from ...core.aufgaben import kalender_abgleichen

    def tun():
        st = _aufgaben()
        a = fn(st)
        hinweis = kalender_abgleichen(st, _google(), st.get(a["id"]) or a, von=von)
        return {"aufgabe": st.get(a["id"]) or a, **({"hinweis_kalender": hinweis} if hinweis else {})}
    return _kunden_aktion(tun)


def _todo_namen(gruppen: dict) -> dict:
    """KONTAKTE K2: Firma und Ansprechpartner eines To-dos mit Namen (fuer Anzeige und Sprung zur Firma)."""
    firmen, aps = {}, {}
    try:
        st, ap = kunden_store._stand()
        firmen = {n: f["name"] for f in st.values() for n in f.get("nummern") or [f["nummer"]]}
        aps = {a["nummer"]: " ".join(x for x in (a.get("vorname"), a.get("nachname")) if x) for a in ap.values()}
    except Exception:
        pass
    for liste in gruppen.values():
        for a in liste:
            a["kunde_name"] = firmen.get(a.get("kunde") or "", "")
            a["ansprechpartner_name"] = aps.get(a.get("ansprechpartner") or "", "")
    return gruppen


@app.get("/api/aufgaben")
def aufgaben_liste():
    return {"gruppen": _todo_namen(_aufgaben().liste()), "google": bool(_google().verfuegbar())}


@app.post("/api/aufgaben")
async def aufgabe_neu(request: Request):
    b = await _json(request)
    er = None if b.get("erinnerung") is None else str(b.get("erinnerung") or "")
    return _aufgabe_mit_kalender(lambda st: st.anlegen(str(b.get("titel") or ""), faellig=str(b.get("faellig") or ""),
                                                       uhrzeit=str(b.get("uhrzeit") or ""), erinnerung=er,
                                                       notiz=str(b.get("notiz") or ""), kunde=str(b.get("kunde") or ""),
                                                       ansprechpartner=str(b.get("ansprechpartner") or ""),
                                                       quelle="LUNA-OS", von=_von(request),
                                                       wiederholung=str(b.get("wiederholung") or "")), _von(request))


@app.get("/api/aufgaben/vorlagen")
def aufgaben_vorlagen():
    """MONETARISIERUNG M6: Vorlagen fuer wiederkehrende Datenlieferungen (Stand: schon aktiv?)."""
    from ...core.daten_rhythmus import vorlagen
    return {"vorlagen": vorlagen(_aufgaben())}


@app.post("/api/aufgaben/vorlagen")
async def aufgaben_vorlagen_anlegen(request: Request):
    """Gewaehlte Vorlagen als wiederkehrende To-dos anlegen (inkl. Kalendertermin, wie jedes To-do)."""
    from datetime import date as _date
    from ...core.aufgaben import kalender_abgleichen
    from ...core.daten_rhythmus import vorlagen_anlegen
    b = await _json(request)

    def tun():
        st = _aufgaben()
        neu = vorlagen_anlegen(st, [str(i) for i in b.get("ids") or []], _date.fromisoformat(jetzt_iso()[:10]),
                               von=_von(request))
        hinweise = [h for h in (kalender_abgleichen(st, _google(), a, von=_von(request)) for a in neu) if h]
        return {"angelegt": [a["titel"] for a in neu], **({"hinweis_kalender": hinweise[0]} if hinweise else {})}
    return _kunden_aktion(tun)


@app.post("/api/aufgaben/{aid}")
async def aufgabe_aendern(aid: str, request: Request):
    b = await _json(request)
    felder = {k: b[k] for k in ("titel", "notiz", "faellig", "uhrzeit", "erinnerung", "kunde", "ansprechpartner",
                                "wiederholung") if k in b}
    return _aufgabe_mit_kalender(lambda st: st.aendern(aid, felder, von=_von(request)), _von(request))


@app.post("/api/aufgaben/{aid}/erledigen")
async def aufgabe_erledigen(aid: str, request: Request):
    b = await _json(request)
    return _aufgabe_mit_kalender(lambda st: st.erledigen(aid, b.get("erledigt") is not False, von=_von(request)), _von(request))


@app.post("/api/aufgaben/{aid}/loeschen")
async def aufgabe_loeschen(aid: str, request: Request):
    def fn(st):
        a = st.loeschen(aid, von=_von(request))
        return a | {"status": "geloescht"}
    return _aufgabe_mit_kalender(fn, _von(request))


# -- Feste Regeln des CEO fuer LUNA (JARVIS J7; Modul administration ueber den Pfad /api/regeln) ------------------------
def _regeln():
    from ...core.regeln import RegelStore
    return RegelStore(ROOT / "regeln" / "log.jsonl")


@app.get("/api/regeln")
def regeln_liste():
    from ...core.regeln import MAX_AKTIV
    return _regeln().liste() | {"max": MAX_AKTIV}


@app.post("/api/regeln/{rid}")
async def regel_entscheiden(rid: str, request: Request):
    """{aktion: bestaetigen | ablehnen | loeschen} -- bestaetigen nur hier oder per Telegram-Knopf des CEO."""
    b = await _json(request)
    return _kunden_aktion(lambda: {"regel": _regeln().entscheiden(rid, str(b.get("aktion") or ""), von=_von(request))})


@app.get("/api/todos")
def todos_liste(request: Request):
    u = getattr(request.state, "user", None) or _ceo_user()
    out = _todos_fuer(u)
    return {"todos": out, "anzahl": len(out), "dringend": sum(1 for t in out if t["dringend"])}


@app.get("/api/handlungsbedarf")
def handlungsbedarf(request: Request):
    """LUNA_OS_UI_ROADMAP Etappe 3: alles, was der CEO tun muss, aus allen Bereichen, nach Dringlichkeit (Glocke)."""
    from datetime import date as _date
    from ...core.handlungsbedarf import zusammenstellen
    from ...investment.approvals import ApprovalStore
    u = getattr(request.state, "user", None) or _ceo_user()
    admin = hat_modul(u, "administration")
    inv = None
    if hat_modul(u, "invest") and not inv_store.vorschlaege_pausiert():     # VORSCHLAGSPAUSE P1: Glocke ohne Investment
        try:
            inv = ApprovalStore(ROOT / "approvals" / "log.jsonl").offen()
        except Exception:
            inv = None
    app_st = None
    if u.get("role") == "owner":                   # APP_KENNZAHLEN (CEO E1/E4): nur der CEO, nur der Stoerungstext
        try:
            from ...core import app_kennzahlen as _ak
            app_st = _ak.stoerung(_app_archiv())
        except Exception:
            app_st = None
    ofc_an = ofc_kue = ofc_hsv_offen = ofc_loe = ofc_mails = 0
    ofc_mails_bis = ""
    if u.get("role") == "owner":                   # OFC_PORTAL MP3: neue Mitgliedsantraege aus dem Formular (nur CEO)
        try:
            from ...core.ofc_antrag import offene_formular_anfragen
            from ...core.ofc_bereich import kuendigungen_offen
            _st = _ofc_store().stand()
            ofc_an, ofc_kue = offene_formular_anfragen(_st), len(kuendigungen_offen(_st))
        except Exception:
            ofc_an = ofc_kue = 0
        try:
            from ...core.ofc_hsv import offene_bewerbungen
            ofc_hsv_offen = offene_bewerbungen(_ofc_store())
        except Exception:
            ofc_hsv_offen = 0
        try:
            from ...core.ofc_loeschung import faellig as _lf
            ofc_loe = len(_lf(_ofc_store().stand()))
        except Exception:
            ofc_loe = 0
        try:                                       # OFC_NACHRICHTEN N3 (E-N7): neue Mails von Mitgliedern, ohne Namen
            from ...core import ofc_nachrichten as _on
            ofc_mails_bis = _on._bis("", None)
            ofc_mails = sum(x["neu"] for x in _on.uebersicht(_on.NachrichtenStore(ROOT / "fanclub")).values())
        except Exception:
            ofc_mails, ofc_mails_bis = 0, ""
    return zusammenstellen(_todos_fuer(u), antraege=antraege.list(status="eingereicht") if admin else None,
                           investment=inv, betrieb=betrieb_status() if admin else None,
                           heute=_date.fromisoformat(jetzt_iso()[:10]), app_stoerung=app_st, ofc_anfragen=ofc_an,
                           ofc_kuendigungen=ofc_kue, ofc_hsv=ofc_hsv_offen,
                           ofc_loeschung=ofc_loe, ofc_mails=ofc_mails, ofc_mails_bis=ofc_mails_bis)


@app.post("/api/finanzen/hinweis-quittieren")
async def finanz_hinweis_quittieren(request: Request):
    """CFO-Finanzcheck: „✓ Abgeglichen“ (Monat) / „✓ Kommt diesen Monat nicht“ (wiederkehrender Posten) -- protokolliert."""
    import re as _re
    from ...core.todos import QUITTUNG
    body = await _json(request)
    sl = str(body.get("schluessel") or "").strip().lower()[:160]

    def tun():
        if not _re.fullmatch(r"(monat:\d{4}-\d{2}|fehlt:.{1,120}:\d{4}-\d{2})", sl):
            raise ValueError("Unbekannter Hinweis.")
        kunden_store.bh.erfassen(QUITTUNG, {"schluessel": sl}, von=_von(request))
        return {"quittiert": sl}
    return _kunden_aktion(tun)


@app.post("/api/crm/angebote/{nummer}/nachgefasst")
async def angebot_nachgefasst(nummer: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(_mit_aufraeumen(lambda: _angebote().nachgefasst(nummer, notiz=body.get("notiz") or "",
                                                                          von=_von(request)), _von(request)))


# -- Finanzen: Uebersicht, Journal, EUeR, Anlagen, Eigenbelege (KUNDEN_FINANZEN Etappe 7; Modul finanzen) -----------

def _finanzen() -> Finanzen:
    return Finanzen(kunden_store.bh, kunden_store)


@app.get("/api/finanzen/uebersicht")
def finanzen_uebersicht(jahr: int = 0, zeitraum: str = "jahr"):
    try:
        return _finanzen().uebersicht(jahr or None, zeitraum or "jahr")
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))


@app.get("/api/finanzen/posten")
def finanzen_posten(jahr: int = 0, zeitraum: str = "jahr", art: str = "", kategorie: str = "", gegenpartei: str = ""):
    """Drill-down (Etappe 8): die Zeilen hinter einer Zahl im Cockpit; `summe_cent` = die angezeigte Zahl."""
    from ...core.finanzen import kennzahlen
    j = jahr or int(jetzt_iso()[:4])
    try:
        z = _finanzen().posten(j, zeitraum or "jahr", art=art, kategorie=kategorie, gegenpartei=gegenpartei)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))
    return {"jahr": j, "zeitraum": zeitraum, "zeilen": z, "kennzahlen": kennzahlen(z)}


@app.get("/api/finanzen/saeulen")
def finanzen_saeulen(jahr: int = 0):
    """MONETARISIERUNG M1: Einnahmen, Ausgaben und Stunden je Erloes-Saeule (zusaetzliche Sicht, EUeR unveraendert)."""
    from ...core.meta_zahlen import einnahmen_monate
    from ...core.saeulen import Saeulen
    from ...core.wechselkurse import EzbKurse
    j = jahr or int(jetzt_iso()[:4])
    g = einnahmen_monate(_meta_zahlen(), j, EzbKurse(kunden_store.bh.dir / "wechselkurse.json"))   # META_ZAHLEN MZ4
    monate = [0] * 12
    for m in g:
        monate[int(m["monat"][5:]) - 1] = m["eur_cent"] or 0
    return Saeulen(kunden_store.bh, kunden_store).auswertung(j) | {"geschaetzt": {"S2a": {
        "name": "Facebook (Meta-Schätzung, nicht gebucht)", "monate": monate, "summe_eur_cent": sum(monate),
        "summe_usd_cent": sum(m["usd_cent"] for m in g), "kurs_fehlt": sum(m["kurs_fehlt"] for m in g)}}}


@app.post("/api/finanzen/saeulen/zuordnen")
async def finanzen_saeulen_zuordnen(request: Request):
    """[{bezug, saeule}] bestaetigen oder aendern (saeule "" = zuruecknehmen) -- immer durch einen Menschen."""
    from ...core.saeulen import Saeulen
    body = await _json(request)
    return _kunden_aktion(lambda: Saeulen(kunden_store.bh, kunden_store).zuordnen(
        body.get("zuordnungen") or [], von=_von(request)))


@app.post("/api/finanzen/saeulen/stunden")
async def finanzen_saeulen_stunden(request: Request):
    """Geschaetzte Stunden ohne Auftrag je Monat, Person und Saeule (0 = loeschen)."""
    from ...core.saeulen import Saeulen
    b = await _json(request)
    return _kunden_aktion(lambda: Saeulen(kunden_store.bh, kunden_store).stunden(
        b.get("jahr"), b.get("monat"), b.get("person") or "", b.get("saeule") or "", b.get("stunden"), von=_von(request)))


@app.get("/api/finanzen/saeulen/soll")
def finanzen_saeulen_soll(gate: str = ""):
    """S22 (CEO 2026-12-09): Soll/Ist je Saeule gegen ein Gate (Vorgabe: naechstes Gate mit Geldzielen), Ist letzter Monat
    und Durchschnitt der letzten 3 abgeschlossenen Monate. Schutz wie alle /api/finanzen-Pfade (Modul finanzen)."""
    from ...core.plan import Plan
    return Plan(kunden_store.bh, kunden_store).soll_ist(str(gate or "")[:10])


@app.get("/api/finanzen/plan")
def finanzen_plan():
    """MONETARISIERUNG M2: Plan, Gate-Leiter mit Kontinuitaet, Ampel je Saeule, Kooperationen Soll/Ist."""
    from ...core.plan import Plan
    return Plan(kunden_store.bh, kunden_store).auswertung()


@app.post("/api/finanzen/plan")
async def finanzen_plan_speichern(request: Request):
    """Ganzen Plan speichern (neue Fassung, die alte bleibt im Verlauf)."""
    from ...core.plan import Plan
    b = await _json(request)
    return _kunden_aktion(lambda: Plan(kunden_store.bh, kunden_store).speichern(
        b.get("plan") or {}, notiz=b.get("notiz") or "", von=_von(request)))


@app.post("/api/finanzen/plan/kriterium")
async def finanzen_plan_kriterium(request: Request):
    """Ein Kriterium eines Gates abhaken oder wieder oeffnen."""
    from ...core.plan import Plan
    b = await _json(request)
    return _kunden_aktion(lambda: Plan(kunden_store.bh, kunden_store).kriterium(
        str(b.get("gate") or ""), int(b.get("index") or 0), bool(b.get("erledigt")), von=_von(request)))


def _reichweite():
    from ...core.reichweite import Reichweite
    return Reichweite(ROOT / "reichweite" / "log.jsonl")


@app.get("/api/reichweite")
def reichweite_uebersicht():
    """MONETARISIERUNG M3: Follower und Reichweiten je Plattform mit Verlauf (Modul content_ops); M4: Posting-Rhythmus."""
    from ...core.posting_rhythmus import auswertung
    st = _reichweite()
    return st.uebersicht() | {"rhythmus": auswertung(st, reel_store)}


@app.post("/api/reichweite/soll")
async def reichweite_soll(request: Request):
    """M4: Soll je Plattform und Format (gilt ab der laufenden Woche)."""
    from ...core.posting_rhythmus import soll_setzen
    b = await _json(request)
    return _kunden_aktion(lambda: {"soll": soll_setzen(_reichweite(), str(b.get("plattform") or ""),
                                                       str(b.get("format") or ""), b.get("min"), b.get("max"),
                                                       von=_von(request))})


@app.post("/api/reichweite")
async def reichweite_erfassen(request: Request):
    b = await _json(request)
    return _kunden_aktion(lambda: {"eintrag": _reichweite().erfassen(
        str(b.get("plattform") or ""), str(b.get("woche") or ""), b.get("werte") or {}, quelle="hand",
        notiz=str(b.get("notiz") or ""), von=_von(request))})


@app.post("/api/reichweite/entfernen")
async def reichweite_entfernen(request: Request):
    b = await _json(request)
    return _kunden_aktion(lambda: _reichweite().entfernen(str(b.get("plattform") or ""), str(b.get("woche") or ""),
                                                          von=_von(request)) or {})


@app.post("/api/reichweite/import")
async def reichweite_import(request: Request):
    """CSV-Export: ohne `speichern` nur Vorschau (Trockenlauf), mit `speichern: true` werden die Wochen geschrieben."""
    import base64
    from ...core.reichweite import PLATTFORMEN, import_vorschau
    b = await _json(request)

    def tun():
        plattform = str(b.get("plattform") or "")
        if plattform not in PLATTFORMEN:
            raise ValueError("Bitte die Plattform wählen.")
        try:
            roh = base64.b64decode(str(b.get("datei") or ""), validate=True)
        except ValueError:
            raise ValueError("Datei nicht lesbar.") from None
        if not roh or len(roh) > 5_000_000:
            raise ValueError("Bitte eine CSV-Datei bis 5 MB wählen.")
        v = import_vorschau(roh, b.get("zuordnung") or None)
        if b.get("speichern") is True:
            return {"gespeichert": _reichweite().import_speichern(plattform, v, von=_von(request)), "vorschau": v}
        return {"vorschau": v}
    return _kunden_aktion(tun)


@app.post("/api/reichweite/instagram")
async def reichweite_instagram(request: Request):
    """Instagram jetzt abrufen (eigenes Konto, vorhandener Zugang) -- sonst macht das der Bot montags um 05:00."""
    from ...core.reichweite import instagram_uebernehmen
    from ...core.social_kit import MetaInsights
    from ...governance.instagram_token import ig_reader_aus_env

    def tun():
        env = _google_secrets()
        r = ig_reader_aus_env(env)
        if not r.verfuegbar:
            raise ValueError("Instagram-Zugang fehlt (INSTAGRAM_IG_USER_ID + Token in der NAS-.env).")
        mi = MetaInsights(r.token, r.own_id)
        e = instagram_uebernehmen(_reichweite(), mi.hole(), von=_von(request))
        if not e:
            raise ValueError("Instagram hat keine Werte geliefert (Zugang oder Rechte prüfen).")
        from ...core import meta_zahlen as mz
        from ...core.posting_rhythmus import instagram_abrufen
        voll = None                                       # META_ZAHLEN MZ3: alle Zahlen sichern (Tage, Wochen, Beitraege)
        ig, tok = mz.instagram_aus_env(env)
        if tok:
            voll = mz.instagram_lauf(_meta_zahlen(), _reichweite(), ig, tok, von=_von(request))
            mz.engagement_sichern(_meta_zahlen(), von=_von(request))      # MZ8
        return {"eintrag": e, "beitraege_wochen": instagram_abrufen(_reichweite(), mi, von=_von(request)), "voll": voll}
    return _kunden_aktion(tun)


@app.post("/api/reichweite/instagram/rueckblick")
async def reichweite_instagram_rueckblick(request: Request):
    """META_ZAHLEN Rueckblick (CEO 2026-12-06): nur der Meta-Lauf fuer Instagram mit `tage` (1-730, Standard 30; ueber 30
    Tage gleichzeitig mit 6 Abrufen und mit allen vollen Wochen des Zeitraums);
    `probe: true` = Trockenlauf (schreibt nichts). Ohne die uebrigen Schritte des Abruf-Knopfs."""
    from ...core import meta_zahlen as mz
    b = await _json(request)

    def tun():
        try:
            tage = int(b.get("tage") or 30)
        except (TypeError, ValueError):
            raise ValueError("Rückblick bitte als Zahl in Tagen.") from None
        if not 1 <= tage <= mz.IG_MAX_TAGE:
            raise ValueError(f"Instagram liefert Tageswerte für höchstens {mz.IG_MAX_TAGE} Tage.")
        ig, tok = mz.instagram_aus_env(_google_secrets())
        if not tok:
            raise ValueError("Instagram-Zugang fehlt (INSTAGRAM_IG_USER_ID + Token in der NAS-.env).")
        probe = b.get("probe") is True
        r = mz.instagram_lauf(_meta_zahlen(), _reichweite(), ig, tok, tage=tage, probe=probe, von=_von(request),
                              wochen=max(2, tage // 7), parallel=6 if tage > 30 else 1)
        if not probe:
            mz.engagement_sichern(_meta_zahlen(), von=_von(request))
        return r
    return _kunden_aktion(tun)


@app.post("/api/reichweite/facebook/alle-beitraege")
async def reichweite_facebook_alle_beitraege(request: Request):
    """META_ZAHLEN Rueckblick (CEO 2026-12-06): Endwerte aller noch nicht gesicherten Facebook-Reels und -Beitraege.
    `probe: true` = Trockenlauf. Ohne Engagement je Follower (heutige Followerzahl waere fuer alte Beitraege falsch)."""
    from ...core import meta_zahlen as mz
    b = await _json(request)

    def tun():
        pid, tok = mz.seite_aus_env(_google_secrets())
        if not tok:
            raise ValueError("Facebook-Zugang fehlt (Seiten-Token/Rechte in der NAS-.env prüfen).")
        meta = _meta_zahlen()
        res = mz.fb_alle_beitraege(pid, tok, bekannt=set(meta.letzte("beitrag", "facebook")), parallel=6,
                                   max_abrufe=int(b.get("max") or 5000))
        neu, _ = mz._beitrag_ereignisse(meta, "facebook", res["beitraege"], datetime.now().date(), None)
        if b.get("probe") is not True:
            meta.eintragen(neu, von=_von(request))
        jahre, formate = {}, {}
        for e in neu:
            jahre[e["datum"][:4]] = jahre.get(e["datum"][:4], 0) + 1
            formate[e["format"]] = formate.get(e["format"], 0) + 1
        return {"probe": b.get("probe") is True, "gesamt": res["gesamt"], "neu": len(neu), "je_jahr": jahre,
                "je_format": formate, "ohne_zahlen": res["ohne_zahlen"], "fehler": res["fehler"],
                "abgebrochen": res["abgebrochen"], "begrenzt": res["begrenzt"]}
    return _kunden_aktion(tun)


@app.post("/api/reichweite/instagram/alle-beitraege")
async def reichweite_instagram_alle_beitraege(request: Request):
    """META_ZAHLEN Rueckblick (CEO 2026-12-06): Endwerte aller noch nicht gesicherten Instagram-Beitraege (bis 2016).
    `probe: true` = Trockenlauf. Engagement je Follower bleibt bei alten Beitraegen leer (heutige Followerzahl waere falsch)."""
    from ...core import meta_zahlen as mz
    b = await _json(request)

    def tun():
        ig, tok = mz.instagram_aus_env(_google_secrets())
        if not tok:
            raise ValueError("Instagram-Zugang fehlt (INSTAGRAM_IG_USER_ID + Token in der NAS-.env).")
        meta = _meta_zahlen()
        res = mz.ig_alle_beitraege(ig, tok, bekannt=set(meta.letzte("beitrag", "instagram")), parallel=6,
                                   max_abrufe=int(b.get("max") or 3000))
        neu, _ = mz._beitrag_ereignisse(meta, "instagram", res["beitraege"], datetime.now().date(), None)
        if b.get("probe") is not True:
            meta.eintragen(neu, von=_von(request))
        jahre = {}
        for e in neu:
            jahre[e["datum"][:4]] = jahre.get(e["datum"][:4], 0) + 1
        return {"probe": b.get("probe") is True, "gesamt": res["gesamt"], "neu": len(neu), "je_jahr": jahre,
                "ohne_zahlen": res["ohne_zahlen"], "fehler": res["fehler"], "abgebrochen": res["abgebrochen"],
                "begrenzt": res["begrenzt"]}
    return _kunden_aktion(tun)


def _meta_zahlen():
    from ...core.meta_zahlen import MetaZahlen
    return MetaZahlen(ROOT / "meta_zahlen" / "log.jsonl")


@app.get("/api/reichweite/meta")
def reichweite_meta(request: Request):
    """META_ZAHLEN MZ5: verdichtete Meta-Zahlen fuer die Anzeige (Tageskurven, Top-Beitraege, Zielgruppe, Stories,
    geschaetzte Einnahmen, aktive Waechter-Meldungen); MZ7: `dashboard` fuer die Startseite Social-Media. Nur lesend.
    Einnahmen nur mit Recht „finanzen“."""
    from ...core import meta_zahlen as mz
    from ...core.team_auth import erlaubte_apps
    meta = _meta_zahlen()
    u = mz.uebersicht(meta, waechter=mz.Waechter(ROOT / "meta_zahlen" / "waechter.json"))
    u["dashboard"] = mz.dashboard(meta)
    u["ausbau"] = mz.dashboard_ausbau(meta, rw=_reichweite())                                       # MZ9
    u["nachfuehrung"] = mz.Pruefplan(ROOT / "meta_zahlen" / "pruefplan.json").zusammenfassung()   # MZ10
    from ...core import social_luecken as _sl                                                      # SOCIAL_ZAHLEN_NETZ N5
    from zoneinfo import ZoneInfo
    u["abdeckung"] = _sl.abdeckung(meta, datetime.now(ZoneInfo("Europe/Berlin")).date())      # Container laeuft in UTC
    u["stories_lauf"] = _sl.stories_status(ROOT / "meta_zahlen" / "stories_lauf.json")
    if "finanzen" not in erlaubte_apps(getattr(request.state, "user", None) or _ceo_user()):
        u["facebook"].pop("einnahmen_30t_usd_cent", None)
        u["facebook"].pop("einnahmen_tage", None)
        u["dashboard"].pop("einnahmen", None)
        u["ausbau"].pop("geld_je_1000", None)
    return u


@app.get("/api/reichweite/postings")
def reichweite_postings(plattform: str = "", art: str = "", tage: str = "30", sort: str = "datum", suche: str = "",
                        seite: int = 0):
    """POSTINGS P3: alle Beitraege aller Kanaele mit einheitlichen Zahlen, gefiltert und sortiert. Nur lesend."""
    from zoneinfo import ZoneInfo
    from ...core import social_postings as sp
    return sp.liste(_meta_zahlen(), plattform=plattform, art=art, tage=None if tage in ("", "alle") else int(tage),
                    sort=sort, suche=suche[:80], seite=seite, heute=datetime.now(ZoneInfo("Europe/Berlin")).date())


@app.get("/api/reichweite/bild/{plattform}/{mid}")
def reichweite_bild(plattform: str, mid: str):
    """POSTINGS P2/P3: gesichertes Vorschaubild eines eigenen Beitrags (Dateiname wird bereinigt, kein Pfad-Ausbruch)."""
    if plattform not in ("instagram", "facebook", "youtube"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unbekannte Plattform")
    pfad = _meta_zahlen().bild_pfad(plattform, mid)
    if not pfad.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kein Vorschaubild")
    return FileResponse(pfad, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})


@app.get("/api/reichweite/beitrag/{plattform}/{mid}")
def reichweite_beitrag_verlauf(plattform: str, mid: str):
    """MZ10: alle gesicherten Staende eines Beitrags (Verlauf fuer Diagramme je Posting)."""
    from ...core.meta_zahlen import beitrag_verlauf
    v = beitrag_verlauf(_meta_zahlen(), plattform, mid)
    if not v:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Beitrag nicht gefunden.")
    return v


@app.post("/api/reichweite/facebook")
async def reichweite_facebook(request: Request):
    """META_ZAHLEN MZ1: Facebook-Seite jetzt abrufen (eigene Seite, `read_insights`) -- sonst taeglich der Bot um 05:00.
    `probe: true` = Trockenlauf (zeigt, was geschrieben wuerde); `tage` = Rueckblick (Standard 16, hoechstens 365);
    `einnahmen_tage` = eigener Rueckblick fuer die Einnahmen (Standard wie `tage`)."""
    from ...core import meta_zahlen as mz
    b = await _json(request)

    def tun():
        pid, tok = mz.seite_aus_env(_google_secrets())
        if not tok:
            raise ValueError("Facebook-Zugang fehlt (Seiten-Token/Rechte in der NAS-.env prüfen).")
        try:
            tage = int(b.get("tage") or 16)
        except (TypeError, ValueError):
            raise ValueError("Rückblick bitte als Zahl in Tagen.") from None
        try:
            ein_tage = int(b.get("einnahmen_tage") or 0) or None
        except (TypeError, ValueError):
            raise ValueError("Rückblick der Einnahmen bitte als Zahl in Tagen.") from None
        r = mz.facebook_lauf(_meta_zahlen(), _reichweite(), pid, tok, tage=tage, probe=b.get("probe") is True,
                             von=_von(request), einnahmen_tage=ein_tage)
        if not r["probe"]:                                # MZ8: Engagement-Rate des Tages mitschreiben
            mz.engagement_sichern(_meta_zahlen(), von=_von(request))
        return r
    return _kunden_aktion(tun)


@app.get("/api/finanzen/ki-kosten")
def finanzen_ki_kosten(jahr: int = 0):
    """KI-Verbrauch (geschaetzt) je Monat/Anbieter + Monatsbudget -- nur Anzeige, nicht in der EUeR."""
    from ...core.kosten import KostenStore
    j = jahr or int(jetzt_iso()[:4])
    return KostenStore(ROOT / "finance" / "kosten-log.jsonl").jahr(j) | {"budget": _budget()}


@app.get("/api/finanzen/journal")
def finanzen_journal(jahr: int = 0, format: str = "", firma: str = "", kalkulatorisch: int = 0):
    j = jetzt_iso()[:4]
    zeilen = _finanzen().journal(jahr or int(j), firma=firma)
    if format == "csv":
        text = journal_csv(zeilen)
        if kalkulatorisch and not firma:                    # Etappe 26: Zusatz, getrennt von den echten Buchungen
            from ...core.zeiterfassung import kalkulatorisch as _kalk, kalkulatorisch_csv
            firmen = {f["nummer"]: f["name"] for f in kunden_store.firmen()}
            text += ("\n\nKalkulatorische Kosten (eigene Arbeitszeit, Fahrten) -- KEINE Betriebsausgaben, nicht in der EUeR\n"
                     + kalkulatorisch_csv(_kalk(kunden_store.bh.eintraege(), jahr or int(j), None, firmen)))
        return Response("\ufeff" + text, media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="Journal_{jahr or j}.csv"'})
    return {"jahr": jahr or int(j), "zeilen": zeilen}


@app.get("/api/finanzen/euer")
def finanzen_euer(jahr: int = 0):
    return _finanzen().euer(jahr or int(jetzt_iso()[:4]))


@app.get("/api/finanzen/wiso")
def finanzen_wiso(jahr: int = 0):
    """EUeR in der Gliederung von WISO Steuer (Seiten, Feldnamen, Einzelposten) -- Eingabehilfe, gleiche Summen wie die EUeR."""
    from ...core.wiso import ansicht
    return ansicht(_finanzen(), jahr or int(jetzt_iso()[:4]))


@app.post("/api/finanzen/wiso/feld")
async def finanzen_wiso_feld(request: Request):
    """Buchung in ein anderes WISO-Feld legen: {"bezug", "von_feld", "feld"} (additiv, Betraege unveraendert)."""
    from ...core.wiso import umsortieren
    b = await _json(request)
    return _kunden_aktion(lambda: umsortieren(kunden_store.bh, _finanzen().journal(), str(b.get("bezug") or ""),
                                              str(b.get("von_feld") or ""), str(b.get("feld") or ""), von=_von(request)))


@app.get("/api/finanzen/anlagen")
def finanzen_anlagen(jahr: int = 0):
    j = jahr or int(jetzt_iso()[:4])
    return {"jahr": j, "anlagen": _finanzen().anlagen(j)}


@app.get("/api/finanzen/abschluss")
def finanzen_abschluss(jahr: int = 0):
    """Etappe 9: Abschluss-Pruefung + EUeR je amtlicher Zeile (Eingabehilfe fuer ELSTER)."""
    from ...core import jahresabschluss as ja
    j = jahr or int(jetzt_iso()[:4])
    return {"jahr": j, "jahre": ja.jahre_mit_daten(kunden_store.bh),
            "pruefung": ja.abschluss_check(kunden_store.bh, kunden_store, j), "euer": ja.euer_zeilen(_finanzen(), j),
            "verlustvortrag": ja.verlustvortrag_hinweis(kunden_store.bh, _finanzen(), j)}


@app.post("/api/finanzen/verlustvortrag")
async def finanzen_verlustvortrag(request: Request):
    """Verbleibenden Verlust eines Jahres erfassen/korrigieren (neuer Eintrag, der letzte gilt; protokolliert)."""
    from ...core.beleg_pdf import cent
    from ...core.finanzen import VERLUSTVORTRAG
    body = await _json(request)

    def tun():
        try:
            jahr = int(body.get("jahr"))
        except (TypeError, ValueError):
            raise ValueError("Jahr fehlt.") from None
        if not 2000 <= jahr < int(jetzt_iso()[:4]):
            raise ValueError("Verlustvortrag nur fuer abgeschlossene Jahre.")
        try:
            c = cent(body.get("betrag") or 0)
        except ValueError:
            raise ValueError("Betrag ungueltig.") from None
        if c < 0:
            raise ValueError("Betrag als positive Zahl (Hoehe des Verlusts) angeben.")
        kunden_store.bh.erfassen(VERLUSTVORTRAG, {"jahr": jahr, "betrag_cent": c, "notiz": str(body.get("notiz") or "")[:300]},
                                 von=_von(request))
        return {"jahr": jahr, "betrag_cent": c}
    return _kunden_aktion(tun)


@app.get("/api/finanzen/abschluss/export")
def finanzen_export(jahr: int = 0, kalkulatorisch: int = 0):
    """Export fuer Finanzamt/Steuerberater (ZIP: Tabellen + index.xml, Kassenbuch, Belege, EUeR-PDF). Mit
    `kalkulatorisch=1` zusaetzlich `kalkulatorisch.csv` (nicht im index.xml, EUeR unveraendert)."""
    from ...core.jahresabschluss import export_zip
    j = jahr or int(jetzt_iso()[:4])
    daten = export_zip(kunden_store.bh, kunden_store, j, _firmendaten() or {}, kalkulatorisch=bool(kalkulatorisch))
    return Response(daten, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="Buchhaltung_{j}.zip"'})


@app.get("/api/finanzen/abschluss/euer.pdf")
def finanzen_euer_pdf(jahr: int = 0):
    from ...core.jahresabschluss import euer_pdf
    j = jahr or int(jetzt_iso()[:4])
    return Response(euer_pdf(_finanzen(), j, _firmendaten() or {}), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="EUER_{j}.pdf"'})


@app.get("/api/finanzen/eigenbelege")
def eigenbelege_liste():
    return {"eigenbelege": EigenbelegStore(kunden_store.bh).liste(), "kategorien": KATEGORIE_NAMEN}


@app.post("/api/finanzen/eigenbelege")
async def eigenbeleg_anlegen(request: Request):
    body = await _json(request)
    def tun():
        b = dict(body.get("buchung") or {})
        if not (b.get("firma") or str(b.get("gegenpartei") or "").strip()):
            raise ValueError("Bitte angeben, von wem bzw. an wen (Gegenpartei) -- jeder Beleg braucht eine Stammdaten-Nummer.")
        EigenbelegStore.pruefen(b)                           # erst pruefen, dann ggf. Firma anlegen
        if b.get("nachweis"):
            from ...core.bestellung import _gebucht, mails
            e = kunden_store.bh.eintraege()
            if b["nachweis"] not in mails(e):
                raise ValueError("Nachweis-Mail nicht gefunden.")
            if b["nachweis"] in _gebucht(e):
                raise ValueError(f"Diese Bestellung ist schon gebucht ({_gebucht(e)[b['nachweis']]}).")
        b["firma"] = _firma_fuer_beleg(b.get("firma") or "", b.get("gegenpartei") or "", b.get("art") or "ausgabe", "",
                                       _von(request))
        if not str(b.get("gegenpartei") or "").strip():
            b["gegenpartei"] = kunden_store.firma(b["firma"])["name"]
        return EigenbelegStore(kunden_store.bh).anlegen(b, von=_von(request))
    return _kunden_aktion(tun)



@app.get("/api/finanzen/bestellung/{akte_id}/vorschlag")
def bestellung_vorschlag(akte_id: str):
    """Bestellbestaetigung (Mail in der Akte) -> Eigenbeleg-Vorschlag; gebucht wird nur per Klick."""
    from ...core.bestellung import mails, vorschlag
    m = mails(kunden_store.bh.eintraege()).get(akte_id)
    if not m:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "keine Bestellbestaetigung")
    eml = next((d for d in m.get("dateien") or [] if str(d.get("name", "")).lower().endswith(".eml")), None)
    if not eml:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Original-Mail fehlt")
    v = vorschlag((kunden_store.bh.dir / eml["pfad"]).read_bytes(), kunden_store)
    return v | {"nachweis": akte_id, "titel": m.get("titel", ""), "datei": f"/api/crm/akte/{akte_id}/datei"}


@app.post("/api/finanzen/bestellung/{akte_id}/keine-ausgabe")
async def bestellung_keine_ausgabe(akte_id: str, request: Request):
    from ...core.bestellung import keine_ausgabe
    return _kunden_aktion(lambda: keine_ausgabe(kunden_store.bh, akte_id, von=_von(request)))


@app.post("/api/finanzen/eigenbelege/{nummer}/stornieren")
async def eigenbeleg_stornieren(nummer: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: EigenbelegStore(kunden_store.bh).stornieren(nummer, body.get("grund") or "",
                                                                              von=_von(request)))


@app.post("/api/finanzen/belege/{nummer}/reaktivieren")
async def beleg_reaktivieren(nummer: str, request: Request):
    """Verwerfen zuruecknehmen (mit Grund) -> wieder „zu pruefen“."""
    body = await _json(request)
    return _kunden_aktion(lambda: _eingang().reaktivieren(nummer, body.get("grund") or "", von=_von(request)))


@app.post("/api/finanzen/belege/{nummer}/verwerfen")
async def beleg_verwerfen(nummer: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(_mit_aufraeumen(lambda: _eingang().verwerfen(nummer, body.get("grund") or "", von=_von(request)),
                                          _von(request)))


# -- Abos / wiederkehrende Zahlungen (KUNDEN_FINANZEN Etappe 15) --------------------------------------------------

def _abos():
    from ...core.abos import AboStore
    return AboStore(kunden_store.bh)


@app.get("/api/finanzen/abos")
def abos_liste():
    from ...core.abos import TURNUS
    liste = _abos().liste()
    namen = {f["nummer"]: f for f in kunden_store.firmen()}
    for a in liste:
        f = namen.get(a["firma"]) or {}
        a["firma_name"], a["firma_nr"] = f.get("name", ""), f.get("anzeige", a["firma"])
        if a.get("rechnung_von"):                                  # Rechnung kommt von einem anderen (z. B. Apple)
            rv = namen.get(a["rechnung_von"]) or {}
            a["rechnung_von_name"], a["rechnung_von_nr"] = rv.get("name", ""), rv.get("anzeige", a["rechnung_von"])
    aktiv = [a for a in liste if a["status"] == "aktiv"]
    aus = sum(a["monatlich_cent"] for a in aktiv if a["art"] == "ausgabe")
    ein = sum(a["monatlich_cent"] for a in aktiv if a["art"] == "einnahme")
    return {"abos": liste, "turnus": {k: v[0] for k, v in TURNUS.items()}, "kategorien": KATEGORIE_NAMEN,
            "summe": {"ausgaben_monat_cent": aus, "ausgaben_jahr_cent": aus * 12, "einnahmen_monat_cent": ein},
            "firmen": _lieferanten()}


@app.post("/api/finanzen/abos")
async def abo_anlegen(request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _abos().anlegen(body.get("abo") or {}, kunden_store, von=_von(request)))


@app.post("/api/finanzen/abos/{nummer}")
async def abo_aendern(nummer: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _abos().aendern(nummer, body.get("abo") or {}, kunden_store, von=_von(request)))


@app.post("/api/finanzen/abos/{nummer}/beenden")
async def abo_beenden(nummer: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _abos().beenden(nummer, body.get("ende") or jetzt_iso()[:10], body.get("grund") or "",
                                                   von=_von(request)))


@app.post("/api/finanzen/abos/{nummer}/buchen")
async def abo_buchen(nummer: str, request: Request):
    """Faelligkeit buchen -- `faellig` (oder `schluessel` aus dem To-do der Hauptseite), optional `datum`/`betrag`."""
    body = await _json(request)
    return _kunden_aktion(lambda: _abos().buchen(nummer, body.get("faellig") or body.get("schluessel") or "", kunden_store,
                                                  datum=body.get("datum") or "", betrag=body.get("betrag"),
                                                  von=_von(request)))


@app.post("/api/finanzen/abos/{nummer}/ueberspringen")
async def abo_ueberspringen(nummer: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _abos().ueberspringen(nummer, body.get("faellig") or "", body.get("grund") or "",
                                                         von=_von(request)))


@app.post("/api/finanzen/stammdaten/zuordnen")
async def stammdaten_zuordnen(request: Request):
    """Etappe 14, einmalig/nachholend: jeder gebuchte Beleg und Eigenbeleg bekommt seine Stammdaten-Nummer (finden oder
    anlegen), jede Lieferanten-/Partnerfirma ihre L-/P-Nummer. `probe: true` = nur anzeigen, nichts schreiben."""
    from ...core.eigenbelege import EigenbelegStore as _EB
    body = await _json(request)
    probe, von = bool(body.get("probe")), _von(request)

    def tun():
        e = kunden_store.bh.eintraege()
        plan = []
        for x in sorted(_eb.EingangStore._falte(e).values(), key=lambda b: b["nummer"]):
            fe = x.get("felder") or {}
            if x["status"] == "gebucht" and not fe.get("lieferant_firma"):
                vor = kunden_store.finde(fe.get("lieferant", ""), (x.get("vorschlag") or {}).get("absender", ""))
                plan.append({"beleg": x["nummer"], "name": fe.get("lieferant", ""), "art": fe.get("art", "ausgabe"),
                             "absender": (x.get("vorschlag") or {}).get("absender", ""), "firma": vor})
        ohne = []
        for x in sorted(_EB._falte(e).values(), key=lambda b: b["nummer"]):
            if not x.get("firma"):
                if not x.get("gegenpartei"):
                    ohne.append(x["nummer"])
                    continue
                plan.append({"beleg": x["nummer"], "name": x["gegenpartei"], "art": x["art"], "absender": "",
                             "firma": kunden_store.finde(x["gegenpartei"])})
        rollen = [f["nummer"] for f in kunden_store.firmen() if f.get("typ") in ("lieferant", "partner")
                  and f["anzeige"] == f["nummer"] and not f["nummer"].startswith(("L-", "P-"))]
        if probe:
            return {"probe": True, "plan": plan, "ohne_gegenpartei": ohne, "rollennummern_fuer": rollen}
        for nr in rollen:                                   # zuerst die vorhandenen Firmen (L-00001 ... in Anlagereihenfolge)
            kunden_store.rollennummer_sichern(nr, von=von)
        erg = []
        for pz in plan:
            nr = kunden_store.zuordnen(pz["name"], art=pz["art"], absender=pz["absender"], von=von) if not pz["firma"] \
                else _firma_fuer_beleg(pz["firma"], pz["name"], pz["art"], pz["absender"], von)
            (_eingang() if pz["beleg"].startswith("ER-") else _EB(kunden_store.bh)).firma_verknuepfen(pz["beleg"], nr, von=von)
            erg.append({"beleg": pz["beleg"], "firma": kunden_store.firma(nr)["anzeige"]})
        return {"zugeordnet": erg, "ohne_gegenpartei": ohne,
                "rollennummern": {nr: kunden_store.firma(nr)["anzeige"] for nr in rollen}}
    return _kunden_aktion(tun)


@app.post("/api/finanzen/belege/{nummer}/als-nachweis")
async def beleg_als_nachweis(nummer: str, request: Request):
    """Beleg ist nur die Zahlungsquittung zu einem anderen Beleg: Datei dorthin, dieser wird verworfen."""
    body = await _json(request)
    return _kunden_aktion(_mit_aufraeumen(lambda: _eingang().als_nachweis(nummer, body.get("zu") or "", von=_von(request)),
                                          _von(request)))


@app.post("/api/finanzen/belege/{nummer}/neu-auslesen")
async def beleg_neu_auslesen(nummer: str, request: Request):
    return _kunden_aktion(lambda: {"auftrag": _eb.llm_beauftragen(_eingang(), backoffice, nummer.upper())})


@app.get("/api/crm/katalog")
def katalog_lesen(request: Request):
    """Leistungskatalog (Formate, Pakete, Zuschlaege, Texte) fuer Angebots-Editor und Preisliste (Etappe 3b)."""
    k = Katalog(kunden_store.bh)
    u = getattr(request.state, "user", None) or _ceo_user()
    from ...core.katalog import OMR
    from ...core.postings import ist_kontakte                       # P4: gemessene Kontakte als Vorschlag
    return {"katalog": k.laden(), "gespeichert": k.pfad.exists(), "darf_aendern": hat_modul(u, "finanzen"), "omr": OMR,
            "ist_kontakte": ist_kontakte(kunden_store.bh.eintraege())}


@app.get("/api/finanzen/lager")
def lager_liste():
    """Etappe 21: Bestaende physischer Ware (Zugaenge minus Verkaeufe laut Rechnungen)."""
    from ...core.lager import Lager
    return {"artikel": Lager(kunden_store.bh, Katalog(kunden_store.bh)).uebersicht()}


@app.post("/api/finanzen/lager/{artikel}/bewegung")
async def lager_bewegung(artikel: str, request: Request):
    """Zugang/Korrektur erfassen (Modul finanzen)."""
    from ...core.lager import Lager
    body = await _json(request)
    return _kunden_aktion(lambda: Lager(kunden_store.bh, Katalog(kunden_store.bh)).bewegung(
        artikel, body.get("menge"), grund=body.get("grund") or "", datum=body.get("datum") or "",
        beleg=body.get("beleg") or "", von=_von(request)))


@app.post("/api/crm/katalog")
async def katalog_speichern(request: Request):
    """Katalog speichern -- Preise sind Geschaeftsdaten: nur mit Modul finanzen (Owner)."""
    u = getattr(request.state, "user", None) or _ceo_user()
    if not hat_modul(u, "finanzen"):
        return {"ok": False, "hinweis": "Preise aendern darf nur, wer das Modul Finanzen hat."}
    body = await _json(request)
    return _kunden_aktion(lambda: Katalog(kunden_store.bh).speichern(body.get("katalog") or {}, von=_von(request)))


@app.get("/api/crm/katalog/preisliste.pdf")
def katalog_preisliste(ids: str = "", firma: str = "", ap: str = ""):
    """Preisliste im Hanserautisch-Look (ohne Nummer, ohne Buchhaltungseintrag)."""
    fd = _firmendaten()
    if not fd:
        raise HTTPException(status.HTTP_409_CONFLICT, "Firmendaten fehlen (buchhaltung/firmendaten.json)")
    f = kunden_store.firma(firma) if firma else None
    a = next((x for x in (f or {}).get("ansprechpartner_liste", []) if x["nummer"] == ap.strip().upper()), None)
    auswahl = [i for i in ids.split(",") if i.strip()] or None
    try:
        daten = preisliste_pdf(Katalog(kunden_store.bh).laden(), fd, logo=kunden_store.bh.dir / "logo.jpg",
                               ids=auswahl, firma=f, ap=a)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))
    except ImportError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "PDF-Bibliothek fehlt -- Docker-Image neu bauen")
    name = "Preisliste_Hanserautisch" + (f"_{f['nummer']}" if f else "") + ".pdf"
    return Response(daten, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{name}"'})


@app.get("/api/crm/angebote")
def angebote_liste(firma: str = ""):
    return {"angebote": _angebote().liste(firma=firma)}


@app.get("/api/crm/angebote/{nummer}")
def angebot_detail(nummer: str):
    a = _angebote().angebot(nummer)
    if not a:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Angebotsnummer")
    f = kunden_store.firma(a["firma"]) or {}
    ap = next((x for x in f.get("ansprechpartner_liste", []) if x["nummer"] == a.get("ansprechpartner")), None)
    return {"angebot": a, "firma": {k: f.get(k) for k in ("nummer", "name", "rechnungsmail", "collab")},
            "ansprechpartner": ap, "mail_an": (ap or {}).get("mail") or f.get("rechnungsmail") or "",
            "google": bool(_google().verfuegbar()), "firmendaten": bool(_firmendaten()),
            "blatt": _blatt(lambda fd: belegblatt.angebot(_angebote(), a, fd))}


@app.post("/api/crm/angebote")
async def angebot_anlegen(request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _angebote().anlegen(body.get("angebot") or {}, von=_von(request)))


@app.post("/api/crm/angebote/{nummer}")
async def angebot_aendern(nummer: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _angebote().aendern(nummer, body.get("angebot") or {}, von=_von(request)))


@app.get("/api/crm/angebote/{nummer}/pdf")
def angebot_pdf(nummer: str, archiv: int = 0):
    """PDF-Vorschau (aktueller Stand) oder mit ?archiv=1 das zuletzt abgelegte (verschickte) PDF."""
    st = _angebote()
    a = st.angebot(nummer)
    if not a:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Angebotsnummer")
    if archiv:
        if not a["pdfs"]:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "noch kein PDF abgelegt")
        daten = (kunden_store.bh.dir / a["pdfs"][-1]["pfad"]).read_bytes()
    else:
        fd = _firmendaten()
        if not fd:
            raise HTTPException(status.HTTP_409_CONFLICT, "Firmendaten fehlen (buchhaltung/firmendaten.json)")
        try:
            daten = st.pdf(a["nummer"], fd)
        except ImportError:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "PDF-Bibliothek fehlt -- Docker-Image neu bauen")
    return Response(daten, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="Angebot_{a["nummer"]}.pdf"'})


def _angebot_pdf_ablegen(st: AngebotStore, a: dict, *, an: str, entwurf_id: str, von: str) -> dict:
    return st.pdf_ablegen(a["nummer"], st.pdf(a["nummer"], _firmendaten()), an=an, entwurf_id=entwurf_id, von=von)


@app.post("/api/crm/angebote/{nummer}/mailentwurf")
async def angebot_mailentwurf(nummer: str, request: Request):
    """PDF erzeugen + ablegen, Gmail-**Entwurf** mit Anhang anlegen. Senden macht der CEO in Gmail."""
    body = await _json(request)
    st = _angebote()

    def tun():
        a = st.angebot(nummer)
        if not a:
            raise KeyError(nummer)
        if a["status"] != "entwurf":
            raise ValueError(f"{a['nummer']} ist bereits {a['status']}.")
        fd = _firmendaten()
        if not fd:
            raise ValueError("Firmendaten fehlen (buchhaltung/firmendaten.json auf der NAS).")
        d = angebot_detail(a["nummer"])
        an = _an(body, d["mail_an"])
        if not an:
            raise ValueError("Keine Mail-Adresse: beim Ansprechpartner oder als Rechnungs-Mail der Firma eintragen.")
        g = _google()
        if not g.verfuegbar():
            raise ValueError("Google ist nicht verbunden -- Mail-Entwurf nicht moeglich.")
        pdf = st.pdf(a["nummer"], fd)
        betreff, text = angebot_mail_text(a, d["firma"], d["ansprechpartner"], fd)
        r = g.mail_entwurf(an, betreff, text, anhaenge=[(f"Angebot_{a['nummer']}.pdf", pdf, "application/pdf")]
                           + _agb_anhang("angebot", a["nummer"]))
        if not r.get("ok"):
            raise ValueError(r.get("hinweis") or "Gmail-Entwurf fehlgeschlagen.")
        abl = st.pdf_ablegen(a["nummer"], pdf, an=an, entwurf_id=r.get("entwurf_id", ""), von=_von(request))
        return {"an": an, "entwurf_id": r.get("entwurf_id"), "pdf": abl["pfad"]}
    return _kunden_aktion(tun)


@app.post("/api/crm/angebote/{nummer}/versendet")
async def angebot_versendet(nummer: str, request: Request):
    """CEO hat das Angebot verschickt: Inhalt einfrieren, Kalender-Erinnerungen (Nachfassen, vor Ablauf), CRM-Stufe."""
    from datetime import date as _date, timedelta as _td
    st = _angebote()

    def tun():
        a = st.angebot(nummer)
        if not a:
            raise KeyError(nummer)
        if a["status"] != "entwurf":
            raise ValueError(f"{a['nummer']} ist bereits {a['status']}.")
        hinweise = []
        pdf = next((p["pfad"] for p in reversed(a["pdfs"]) if p.get("inhalt") == a["inhalt"]), "")
        if not pdf:
            if not _firmendaten():
                raise ValueError("Firmendaten fehlen (buchhaltung/firmendaten.json auf der NAS).")
            pdf = _angebot_pdf_ablegen(st, a, an="", entwurf_id="", von=_von(request))["pfad"]
            if st.agb(a):                                        # selbst verschickt: die Beilage nicht vergessen
                hinweise.append("Das Angebot verweist auf die AGB – bitte das AGB-PDF mitschicken (Vorschau „Senden“).")
            if a["pdfs"]:
                hinweise.append("Inhalt wurde nach dem letzten Mail-Entwurf geaendert -- aktueller Stand wurde abgelegt.")
        termine, weitere = _als_versendet(st, a, pdf=pdf, von=_von(request))
        return {"termine": termine, "hinweise": hinweise + weitere}
    return _kunden_aktion(tun)


def _als_versendet(st: AngebotStore, a: dict, *, pdf: str, von: str, mail: dict | None = None) -> tuple[list, list]:
    """Gemeinsam fuer „Als versendet markieren" und „Jetzt senden": Erinnerungen, Status (friert ein), CRM-Stufe."""
    from datetime import date as _date
    termine, hinweise = _angebot_erinnerungen(a, _date.fromisoformat(jetzt_iso()[:10]))
    st.status_setzen(a["nummer"], "versendet", termine=termine, pdf=pdf, mail=mail, von=von)
    for c in (kunden_store.firma(a["firma"]) or {}).get("collab", []):   # CRM-Stufe „angebot“
        anzeige = next((f.get("firma") for f in crm_store.firmen() if (f.get("firma") or "").strip().lower() == c), c)
        try:
            crm_store.status_setzen(anzeige, "angebot")
        except Exception:
            hinweise.append(f"CRM-Stufe fuer {anzeige} nicht gesetzt.")
    return termine, hinweise


ABSENDER_NAME = "Hanserautisch – LUNA"


class _MailProgramm:
    """TEXTBAUSTEINE T3: Versand ueber das eigene Mail-Programm des CEO -- LUNA verschickt nichts; der Rest des
    Senden-Ablaufs (PDF-Ablage, Firmenakte, Status, Erinnerungen) laeuft wie beim Gmail-Weg."""
    def verfuegbar(self) -> bool:
        return True

    def mail_senden(self, an, betreff, text, **kw) -> dict:
        return {"ok": True, "id": "", "thread_id": "", "kanal": "mail-programm"}

    def mail_roh(self, mid) -> dict:
        return {}


def _adressen(firma: str | None) -> list[dict]:
    """EMPFAENGER_MEHRERE: Mailadressen der Firma zum Anhaken im Versanddialog (Ansprechpartner, Rechnungs-Mail)."""
    from ...core.empfaenger import vorschlaege
    try:
        return vorschlaege(kunden_store, firma or "")
    except Exception:
        return []


def _an(body: dict, ersatz: str = "", *, pruefen: bool = True) -> str:
    """EMPFAENGER_MEHRERE: An/CC/BCC aus dem Dialog -> geprueft, als ein Text („a, b · CC: c · BCC: d“) fuer Versand und
    Verlauf. Ohne Angaben im Dialog gilt `ersatz` (Vorbelegung). ValueError nennt die falsche Adresse."""
    from ...core.empfaenger import aus_body
    b = body or {}
    if not any(str(b.get(k) or "").strip() for k in ("an", "cc", "bcc")):
        return (ersatz or "").strip()
    try:
        return aus_body(b)
    except ValueError:
        if pruefen:
            raise
        return str(b.get("an") or "").strip()


def _versand_google(body: dict):
    """Versandweg fuer Kundenmails: eigenes Mail-Programm (Klick im Dialog), sonst der Schalter KUNDENVERSAND in der
    .env -- All-Inkl (luna@hanserautisch.de, MAILVERSAND_ALLINKL M1) oder Gmail. Kein automatischer Rueckfall."""
    if (body or {}).get("kanal") == "mail-programm":
        return _MailProgramm()
    from ...governance.allinkl_mail import kundenversand, versandweg
    sec = _google_secrets()
    return versandweg(sec, None) if kundenversand(sec) == "allinkl" else _google()


def _versand_absender() -> dict:
    """Fuer die Versanddialoge: von welcher Adresse geht die Kundenmail raus, und ist der Weg bereit?"""
    from ...governance.allinkl_mail import AllInklMail, kundenversand
    sec = _google_secrets()
    if kundenversand(sec) == "allinkl":
        a = AllInklMail(sec)
        return {"kanal": "allinkl", "absender": a.absender(ABSENDER_NAME) if a.adresse else ABSENDER_NAME,
                "bereit": a.verfuegbar()}
    konto = (sec.get("GOOGLE_ACCOUNT_EMAIL") or "").strip()
    return {"kanal": "gmail", "absender": f"{ABSENDER_NAME} <{konto}>" if konto else ABSENDER_NAME, "bereit": None}


@app.get("/api/finanzen/kundenversand")
def kundenversand_status():
    """MAILVERSAND_ALLINKL M1: welcher Versandweg gilt, und meldet sich das All-Inkl-Postfach an (SMTP + IMAP, ohne
    Versand)? Liefert nie Zugangsdaten, nur fehlende Schluessel-Namen und Fehlerklassen."""
    from ...governance.allinkl_mail import AllInklMail, kundenversand
    sec = _google_secrets()
    a = AllInklMail(sec)
    out = {"kanal": kundenversand(sec), "absender": _versand_absender()["absender"], "fehlend": a.fehlend()}
    if a.verfuegbar():
        out["pruefung"] = a.verbindung_pruefen()
    return out


@app.get("/api/crm/antworten/trocken")
def antworten_trocken(tage: int = 30):
    """KONTAKTE K3 Dry-Run: welche Mails im Postfach luna@ wuerden als Antwort zugeordnet (Beleg, Vorstellung,
    freie Mail an Ansprechpartner)? Liest nur (BODY.PEEK), schreibt, legt ab und meldet nichts."""
    def tun():
        from ...core.mail_antworten import antworten_pruefen
        from ...governance.allinkl_mail import AllInklMail
        a = AllInklMail(_google_secrets())
        if not a.verfuegbar():
            raise ValueError("Postfach luna@hanserautisch.de ist nicht eingerichtet.")
        t = max(1, min(int(tage), 90))
        treffer = [x | {"postfach": "luna"} for x in antworten_pruefen(kunden_store.bh, kunden_store, a,
                                                                       eigene=_eigene_adressen(), tage=t, trocken=True)]
        n = _nils_mail()                                              # K5: nils@ nur Antworten auf LUNAs Kontakt-Mails
        if n is not None:
            treffer += [x | {"postfach": "nils"} for x in antworten_pruefen(
                kunden_store.bh, kunden_store, n, eigene=_eigene_adressen(), tage=t, trocken=True, nur_kontakt=True)]
        return {"treffer": [{k: x.get(k, "") for k in ("nummer", "art", "ansprechpartner", "von", "datum", "betreff",
                                                       "postfach")} for x in treffer]}
    return _kunden_aktion(tun)


@app.post("/api/finanzen/kundenversand/testmail")
async def kundenversand_testmail(request: Request):
    """Eine Testmail ueber All-Inkl an eine Adresse des CEO (Gate M1) -- nur mit Bestaetigung, Modul finanzen."""
    body = await _json(request)

    def tun():
        from ...governance.allinkl_mail import AllInklMail
        if body.get("bestaetigt") is not True:
            raise ValueError("Testmail braucht die ausdrueckliche Bestaetigung.")
        an = (body.get("an") or "").strip()
        if "@" not in an:
            raise ValueError("Empfaenger fehlt.")
        a = AllInklMail(_google_secrets())
        r = a.mail_senden(an, "LUNA-Testmail ueber All-Inkl",
                          "Diese Testmail kommt ueber das Postfach luna@hanserautisch.de (All-Inkl).\n"
                          "Bitte pruefen: Absender, Zustellung (nicht im Spam) und Kopie im Ordner Gesendet.\n\nLUNA",
                          bestaetigt=True, absender_name=ABSENDER_NAME)
        if not r.get("ok"):
            raise ValueError(r.get("hinweis") or "Senden fehlgeschlagen.")
        kunden_store.bh.erfassen("kundenversand_testmail", {"nummer": "TESTMAIL", "an": an, "message_id": r["id"],
                                                            "kanal": "allinkl"}, von=_von(request))   # M2: Antwort testbar
        return {"an": an, "id": r["id"], "gesendet_ordner": r.get("gesendet_ordner", "")}
    return _kunden_aktion(tun)


def _tb(art: str, vid: str = "") -> dict:
    """TEXTBAUSTEINE T2: gewaehlte (sonst Standard-)Vorlage, Signatur und Auswahl fuer den Versanddialog."""
    from ...core.textbausteine import TextbausteinStore
    st = TextbausteinStore(kunden_store.bh)
    v = st.vorlage(art, vid)
    return {"vorlage": v, "signatur": st.laden()["signatur"], "auswahl": {"art": art, "vorlage": v["id"],
                                                                         "vorlagen": st.auswahl(art)}}


# -- Vorstellungs-Mails (SERIEN_UND_VORSTELLUNG V1/V2) ------------------------------------------------------------------
def _eigene_adressen() -> list[str]:
    from ...core.eingangsbelege import BELEG_ABSENDER_STANDARD
    sec = _google_secrets()
    return [x.strip() for x in ([sec.get("ALLINKL_ABSENDER", ""), sec.get("GOOGLE_ACCOUNT_EMAIL", "")]
            + str(sec.get("BELEG_ABSENDER", BELEG_ABSENDER_STANDARD)).split(",")) if "@" in x]


@app.get("/api/crm/vorstellung/vorschau")
def vorstellung_vorschau(firma: str = "", name: str = "", vorname: str = "", nachname: str = "", vorlage: str = "",
                         nachfassen: int = 0, partner: int = 0):
    """V1: Betreff/Text aus der Vorlage „Vorstellung“ (bzw. „Nachfassen“), Empfaenger-Vorschlag, Absender, Anlaesse, UWG-Hinweis."""
    from ...core.katalog import Katalog
    from ...core.vorstellung import ANLAESSE, HINWEIS_UWG, _ereignisse, werte
    art = "vorstellung_nachfassen" if nachfassen else ("partnerschaft" if partner else "vorstellung")   # P3: Partner-Idee
    tb = _tb(art, vorlage)
    f, ap, an, gesendet = {"name": name.strip()}, {"vorname": vorname.strip(), "nachname": nachname.strip()}, "", ""
    if firma:
        f = kunden_store.firma(firma)
        if not f:
            raise HTTPException(404, "Firma nicht gefunden")
        aps = [a for a in f.get("ansprechpartner_liste") or [] if a.get("aktiv") and a.get("mail")]
        ap = aps[0] if aps else None
        an = (ap or {}).get("mail") or f.get("rechnungsmail") or ""
        ev = _ereignisse(kunden_store.bh.eintraege()).get(f["nummer"])
        gesendet = ev["gesendet"][0]["ts"][:10] if ev else ""
    from ...core.textbausteine import rendern
    w = werte(f, ap, Katalog(kunden_store.bh).laden().get("texte"), gesendet_am=gesendet or jetzt_iso()[:10])
    betreff, text = rendern(art, w, _firmendaten(), vorlage=tb["vorlage"], signatur=tb["signatur"])
    vs = _versand_absender()
    return {"an": an, "adressen": _adressen(f.get("nummer")) if firma else [], "betreff": betreff, "text": text, "absender": vs["absender"], "versand_kanal": vs["kanal"],
            "bereit": vs["bereit"] if vs["bereit"] is not None else bool(_google().verfuegbar()),
            "anlaesse": ANLAESSE, "hinweis_uwg": HINWEIS_UWG, "bisher": gesendet,
            "firma": {k: f.get(k) for k in ("nummer", "name", "typ")} if firma else None} | tb["auswahl"]


@app.post("/api/crm/vorstellung/senden")
async def vorstellung_senden(request: Request):
    """V1: Vorstellungs-/Nachfass-Mail senden -- Oeffentlichkeit = CEO-Tor: nur Modul finanzen (Owner), nur mit Bestaetigung."""
    u = getattr(request.state, "user", None) or _ceo_user()
    if not hat_modul(u, "finanzen"):
        return {"ok": False, "hinweis": "Mails an Firmen senden darf nur der CEO."}
    body = await _json(request)

    def tun():
        from ...core.vorstellung import senden
        r = senden(kunden_store.bh, kunden_store, _versand_google(body), body, absender_name=ABSENDER_NAME,
                   eigene=_eigene_adressen(), von=_von(request))
        if body.get("idee"):                                         # PARTNERLISTE P3: Idee -> angeschrieben
            try:
                r["idee"] = _ideen().angeschrieben(str(body["idee"]), r["firma"], r["an"])["id"]
            except KeyError:
                pass                                                 # Idee inzwischen geloescht -- Mail ist trotzdem raus
        return r
    return _kunden_aktion(tun)


# -- Mail an Ansprechpartner (KONTAKTE K4): Absender luna@, Senden nur nach CEO-Klick, Antwort-Erkennung ueber K3 ---------
@app.get("/api/crm/kontakt/mail/vorschau")
def kontakt_mail_vorschau(firma: str, ap: str = ""):
    """K4 Dry-Run/Vorbelegung: Empfaenger, Anrede + Signatur, Absender-Auswahl (nils@ bis K5 gesperrt), Akte fuer Anhaenge."""
    from ...core.kontakt_mail import absender_liste, aktiv, vorschlag
    from ...core.textbausteine import TextbausteinStore
    try:
        v = vorschlag(kunden_store, firma, ap, signatur=TextbausteinStore(kunden_store.bh).laden()["signatur"])
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Firma") from None
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None
    vs = _versand_absender()
    akte = [{k: x.get(k, "") for k in ("id", "titel", "datum", "art")} for x in _akte().akte(v["firma"]["nummer"])
            if x.get("dateien")][:40]
    return v | {"aktiv": aktiv(), "adressen": _adressen(v["firma"]["nummer"]), "akte": akte,
                "absender": absender_liste(vs["kanal"] == "allinkl" and bool(vs["bereit"]), _nils_mail()),
                "nils_name": _nils_name(),
                "bereit": vs["kanal"] == "allinkl" and bool(vs["bereit"]), "absender_anzeige": vs["absender"]}


def _nils_mail():
    """KONTAKTE K5: Zugang nils@ (None, wenn nicht eingerichtet)."""
    from ...governance.allinkl_mail import NilsMail
    n = NilsMail(_google_secrets())
    return n if n.verfuegbar() else None


def _nils_name() -> str:
    sec = _google_secrets()
    return (sec.get("NILS_MAIL_NAME") or (_firmendaten() or {}).get("inhaber") or "").strip()


@app.get("/api/crm/nils/abgleich")
def nils_abgleich_vorschau(tage: int = 30):
    """NILS_MAIL_ABGLEICH Trockenlauf: welche Geschaeftsmails von nils@ in die Akte kaemen (nichts wird abgelegt).
    Liefert nur Richtung, Firma, Betreff, Datum, Partner-Adresse -- keinen Mailinhalt."""
    from ...core.nils_abgleich import abgleich
    n = _nils_mail()
    if n is None:
        return {"ok": False, "hinweis": "Postfach nils@ nicht eingerichtet."}
    r = abgleich(kunden_store.bh, kunden_store, n, eigene=_eigene_adressen(), tage=max(1, min(int(tage), 90)), trocken=True)
    return r | {"anzahl": len(r.get("neu", []))}


@app.get("/api/crm/kontakt/nils/pruefen")
def kontakt_nils_pruefen():
    """K5 Dry-Run: nur Anmeldung an SMTP + IMAP von nils@ (kein Versand, kein Lesen von Mails)."""
    from ...governance.allinkl_mail import NilsMail
    r = NilsMail(_google_secrets()).verbindung_pruefen()
    return {k: v for k, v in r.items() if k in ("ok", "smtp", "imap", "gesendet_ordner", "fehlend", "smtp_fehler", "imap_fehler")}


@app.get("/api/crm/kontakt/verlauf")
def kontakt_verlauf(firma: str, ap: str):
    """K4: Mails am Ansprechpartner (gesendet + Antworten) aus der Firmenakte."""
    from ...core.kontakt_mail import verlauf
    try:
        return {"verlauf": verlauf(_akte(), firma, ap)}
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Firma") from None


@app.post("/api/crm/kontakt/mail/entwurf")
async def kontakt_mail_entwurf(request: Request):
    """K4: LUNA formuliert aus den Stichworten des CEO den Hauptteil -- nur die Stichworte gehen an das Modell."""
    from ...core.claude_api import modell as _modell
    from ...core.kontakt_mail import entwurf
    body = await _json(request)

    def tun():
        client, anb = _cloud("kontakt-mail", timeout=45)
        if client is None:
            raise ValueError("Kein Modell-Zugang konfiguriert.")
        try:
            return {"text": entwurf(str(body.get("stichworte") or ""), client=client, modell=_modell(anb, "schnell"))}
        except ValueError:
            raise
        except Exception as exc:                          # ohne Fehlertext (koennte Schluessel enthalten)
            print(f"[kontakt-mail] {exc.__class__.__name__}", flush=True)
            raise ValueError("LUNA ist gerade nicht erreichbar -- bitte gleich noch einmal versuchen.") from None
    return _kunden_aktion(tun)


@app.post("/api/crm/kontakt/mail/senden")
async def kontakt_mail_senden(request: Request):
    """K4: Oeffentlichkeit = CEO-Tor -- nur Modul finanzen (Owner), nur mit Bestaetigung; danach Akte + Kennung (K3)."""
    u = getattr(request.state, "user", None) or _ceo_user()
    if not hat_modul(u, "finanzen"):
        return {"ok": False, "hinweis": "Mails an Ansprechpartner senden darf nur der CEO."}
    body = await _json(request)

    def tun():
        from ...core.kontakt_mail import NILS_FEHLT, senden
        if str(body.get("absender") or "luna").strip().lower() == "nils":     # K5: Absender nils@
            versand, name = _nils_mail(), _nils_name()
            if versand is None:
                raise ValueError(NILS_FEHLT)
        else:
            versand, name = _versand_google({}), ABSENDER_NAME
        return senden(kunden_store.bh, kunden_store, versand, body, absender_name=name,
                      eigene=_eigene_adressen(), von=_von(request))
    return _kunden_aktion(tun)


# -- Akquise-Ideen (PARTNERLISTE P1-P3): Merkzettel, nicht in der Kette, loeschbar ---------------------------------------
def _ideen():
    from ...core.akquise import IdeenStore
    return IdeenStore(ROOT / "akquise")


# -- Skill-Werkstatt (SKILL_WERKSTATT S1-S4): Anzeige, Entwurf starten, Freigabe, Rueckmeldungen ---------------------------
def _werkstatt():
    from ...core.skill_werkstatt import Werkstatt
    return Werkstatt(ROOT / "skills_werkstatt", ROOT / "skills_eigen", ROOT)


def _backoffice_store():
    from ...core.auftraege import AuftragStore
    return AuftragStore(ROOT / "backoffice" / "log.jsonl")


@app.get("/api/skills")
def skills_uebersicht():
    from ...core.skill_werkstatt import ABTEILUNGEN
    w = _werkstatt()
    rm = w.rueckmeldungen()
    skills = [s | {"rueckmeldungen": len(rm.get(f"{s['abteilung']}/{s['name']}", [])),
                   "offen": len([r for r in rm.get(f"{s['abteilung']}/{s['name']}", []) if not r.get("verarbeitet")]),
                   "zurueck_moeglich": (ROOT / "skills_eigen" / s["abteilung"] / s["ordner"] / "SKILL.md").exists()}
              for s in w.skills()]
    eintraege = sorted(w.eintraege().values(), key=lambda e: e["verlauf"][-1]["ts"], reverse=True)
    ideen = sorted((w.radar().get("ideen") or {}).values(), key=lambda x: -x["sterne"])[:80]
    return {"skills": skills, "werkstatt": [{k: v for k, v in e.items() if k not in ("aufgabe", "jobs")} for e in eintraege],
            "radar": ideen, "radar_stand": w.radar().get("ts", ""), "abteilungen": ABTEILUNGEN}


@app.post("/api/skills/werkstatt")
async def skills_idee(request: Request):
    body = await _json(request)
    from ...core.skill_werkstatt import entwurf_starten
    def tun():
        e = _werkstatt().idee(abteilung=str(body.get("abteilung") or ""), titel=str(body.get("titel") or "").strip(),
                              warum=str(body.get("warum") or "").strip() or "Wunsch des CEO", quelle="CEO", jetzt=jetzt_iso()[:19])
        if not e:
            raise ValueError("Diese Idee gibt es schon.")
        if not e["titel"]:
            raise ValueError("Bitte kurz beschreiben, was der Skill koennen soll.")
        if body.get("gleich_bauen"):
            e = entwurf_starten(_werkstatt(), _backoffice_store(), e["id"])
        return {"eintrag": {k: v for k, v in e.items() if k not in ("aufgabe", "jobs")}}
    return _kunden_aktion(tun)


@app.get("/api/skills/werkstatt/{wid}")
def skills_eintrag(wid: str):
    e = _werkstatt().eintraege().get(wid)
    if not e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannt")
    return {k: v for k, v in e.items() if k not in ("aufgabe", "jobs")}


@app.post("/api/skills/werkstatt/{wid}/{aktion}")
async def skills_aktion(wid: str, aktion: str, request: Request):
    from ...core.skill_werkstatt import entwurf_starten
    def tun():
        w = _werkstatt()
        if aktion == "bauen":
            e = entwurf_starten(w, _backoffice_store(), wid)
        elif aktion == "aktivieren":
            e = w.aktivieren(wid, von=_von(request))
        elif aktion == "verwerfen":
            if wid not in w.eintraege():
                raise KeyError(wid)
            e = w.status(wid, "verworfen", f"verworfen ({_von(request)})")
        else:
            raise ValueError("Unbekannte Aktion.")
        return {"eintrag": {k: v for k, v in e.items() if k not in ("aufgabe", "jobs")}}
    return _kunden_aktion(tun)


@app.post("/api/skills/rueckmeldung")
async def skills_rueckmeldung(request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _werkstatt().rueckmeldung(str(body.get("skill") or ""), gut=bool(body.get("gut")),
                                                           text=str(body.get("text") or ""), von=_von(request)))


@app.post("/api/skills/zurueck")
async def skills_zurueck(request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: _werkstatt().zurueck(str(body.get("abteilung") or ""), str(body.get("ordner") or "")))


# -- Modell-Radar (MODELL_RADAR R1-R3): nur Anzeige -- abgefragt wird vom Bot ----------------------------------------
@app.get("/api/modell-radar")
def modell_radar_uebersicht(tage: int = 60):
    from datetime import datetime as _dt, timedelta as _td
    from ...core import modell_radar as mr
    from ..telegram.bot import _load_config
    sec = _google_secrets()
    r = mr.Radar(ROOT / "radar")
    unsere = mr.genutzte_modelle(_load_config(), sec)
    aa = (r.aa() or {}).get("modelle") or []
    grenze = (_dt.now() - _td(days=max(1, min(tage, 400)))).isoformat()
    news = sorted([x for x in r.news().values() if x.get("gesehen", "") >= grenze or x["stufe"] == "rot"],
                  key=lambda x: (x.get("bestand", False), x.get("gesehen", "")), reverse=False)
    news = sorted(news, key=lambda x: x.get("gesehen", ""), reverse=True)[:300]
    vor = {f"{v['einsatz']}|{v['modell']}": v for v in mr.vorschlaege(unsere, aa)} if aa else {}
    tabelle = [u | {"aa": mr.aa_finden(u["modell"], aa) if aa else None,
                    "alternativen": [v["regel"] + ":" + v["neu"]["name"] for k, v in vor.items() if k == f"{u['einsatz']}|{u['modell']}"]}
               for u in unsere]
    st = r.stand()
    quellen = [{"id": q["id"], "hersteller": q["hersteller"], "art": q["art"]} | ((st.get("quellen") or {}).get(q["id"]) or {})
               for q in mr.QUELLEN] + ([{"id": "artificialanalysis", "hersteller": "Artificial Analysis", "art": "api"}
                                       | ((st.get("quellen") or {}).get("artificialanalysis") or {}) | {"ts": (r.aa() or {}).get("ts", "")}]
                                      if sec.get("ARTIFICIALANALYSIS_API_KEY") else [])
    lokal_modell = next((u["modell"] for u in unsere if u["einsatz"].startswith("Lokal")), "")
    oll = r._lesen("ollama.json")
    lokal = (mr.lokale_kandidaten(lokal_modell, oll.get("liste") or [], aa, max_b=float(sec.get("LOCAL_LLM_MAX_B") or 0) or None)
             if lokal_modell else None)
    if lokal is not None:
        lokal |= {"stand": oll.get("ts", ""), "tests": sorted(({k: v for k, v in t.items() if k != "jobs"} for t in mr.LokalTests(r).alle().values()),
                                                         key=lambda t: t["start"], reverse=True)[:10]}
    return {"news": news, "modelle": tabelle, "quellen": quellen, "aa_aktiv": bool(sec.get("ARTIFICIALANALYSIS_API_KEY")), "lokal": lokal,
            "aa_stand": (r.aa() or {}).get("ts", ""), "vorschlaege": list(r.vorschlaege_gemerkt().values()),
            "hersteller": mr.HERSTELLER, "quelle_aa": mr.AA_QUELLE}


@app.post("/api/modell-radar/lokal-test")
async def modell_radar_lokal_test(request: Request):
    """R4: Probelauf altes gegen neues lokales Modell ueber das Backoffice (Klick des CEO = Freigabe fuer den Download)."""
    body = await _json(request)
    from ...core import modell_radar as mr
    from ..telegram.bot import _load_config
    def tun():
        unsere = mr.genutzte_modelle(_load_config(), _google_secrets())
        alt = next((u["modell"] for u in unsere if u["einsatz"].startswith("Lokal")), "")
        if not alt:
            raise ValueError("Kein lokales Modell eingerichtet (LOCAL_LLM_MODEL).")
        t = mr.LokalTests(mr.Radar(ROOT / "radar")).starten(_backoffice_store(), alt=alt, neu=str(body.get("modell") or "").strip(),
                                                            faelle=mr.pruffaelle_fuer_modelltest(ROOT / "skills_eigen"),
                                                            jetzt=jetzt_iso()[:19])
        return {"test": {k: v for k, v in t.items() if k != "jobs"}}
    return _kunden_aktion(tun)


@app.post("/api/skills/radar")
def skills_radar_jetzt():
    """Skill-Radar sofort pruefen (statt bis zum naechsten Monat zu warten) -- nur Metadaten, nichts uebernommen."""
    from ...core.skill_werkstatt import GITHUB_THEMEN
    from ...governance.github_watch import GitHubWatch
    def tun():
        gh = GitHubWatch(_google_secrets())
        repos = [r for t in GITHUB_THEMEN for r in gh.trending(t, min_stars=20, aktiv_seit_tage=365, max_results=30)]
        if not repos:
            raise ValueError("GitHub hat nichts geliefert (Limit erreicht?) -- bitte spaeter erneut.")
        neu = _werkstatt().radar_merken(repos, jetzt_iso()[:19])
        return {"gefunden": len(repos), "neu": len(neu), "schluessel_ungueltig": gh.schluessel_ungueltig}
    return _kunden_aktion(tun)


# -- Netzwerk-Wache (NETZWERK_WACHE N1-N3): Uebersicht, Geraete benennen -- abgefragt wird nur vom Bot ----------------
def _netzwerk():
    from ...core.netzwerk import Wache
    return Wache(ROOT / "netzwerk")


@app.get("/api/netzwerk")
def netzwerk_uebersicht():
    from ...core.netzwerk import ampel, einstellungen
    e = einstellungen(_google_secrets())
    w = _netzwerk()
    z = w.zustand()
    geraete = sorted(w.geraete().values(), key=lambda g: (g.get("bekannt") is not False, g.get("bekannt") is True,
                                                          (g.get("name") or "").lower()))
    return {"einstellungen": {k: e[k] for k in ("aktiv", "fritz", "dsm", "host")} | {"ports_soll": sorted(e["ports_soll"])},
            "ampel": ampel(z), "bereiche": z.get("bereiche") or {}, "internet_weg_seit": z.get("internet_weg_seit", ""),
            "geraete": geraete}


@app.post("/api/netzwerk/geraete/{mac}")
async def netzwerk_geraet(mac: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: {"geraet": _netzwerk().geraet_setzen(
        mac, bekannt=body.get("bekannt") if "bekannt" in body else None, name=body.get("name"))})


@app.post("/api/netzwerk/geraete/{mac}/loeschen")
async def netzwerk_geraet_loeschen(mac: str, request: Request):
    def tun():
        _netzwerk().geraet_loeschen(mac)
        return {}
    return _kunden_aktion(tun)


@app.get("/api/crm/ideen")
def ideen_liste():
    from datetime import date as _date
    from ...core.akquise import ARTEN, STATUS, mit_stand
    from ...core.vorstellung import liste
    vs = liste(kunden_store.bh, kunden_store, _date.fromisoformat(jetzt_iso()[:10]))
    return {"ideen": mit_stand(_ideen().liste(), vs, kunden_store), "arten": ARTEN, "status": STATUS}


@app.post("/api/crm/ideen")
async def ideen_anlegen(request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: {"idee": _ideen().anlegen(body.get("idee") or {}, quelle="LUNA-OS", von=_von(request),
                                                             kunden=kunden_store, trotz_dublette=bool(body.get("trotz_dublette")))})


@app.post("/api/crm/ideen/{iid}")
async def ideen_aendern(iid: str, request: Request):
    body = await _json(request)
    return _kunden_aktion(lambda: {"idee": _ideen().aendern(iid, body.get("idee") or {}, von=_von(request))})


@app.post("/api/crm/ideen/{iid}/loeschen")
async def ideen_loeschen(iid: str, request: Request):
    return _kunden_aktion(lambda: _ideen().loeschen(iid))


@app.post("/api/crm/ideen/{iid}/suchen")
async def ideen_suchen(iid: str, request: Request):
    """P2 „🔎 Daten suchen“: Website + Impressum (Brave) -- nur Vorschlag, uebernommen wird per Klick."""
    def tun():
        x = _ideen().get(iid)
        if not x:
            raise KeyError(iid)
        return _recherche().fuer_idee(x["name"], x.get("web") or "")
    return _kunden_aktion(tun)


@app.get("/api/crm/vorstellungen")
def vorstellungen_liste():
    from datetime import date as _date
    from ...core.vorstellung import NACHFASSEN_TAGE, liste
    return {"vorstellungen": liste(kunden_store.bh, kunden_store, _date.fromisoformat(jetzt_iso()[:10])),
            "nachfassen_tage": NACHFASSEN_TAGE}


@app.post("/api/crm/vorstellungen/{nummer}/erledigt")
async def vorstellung_erledigt(nummer: str, request: Request):
    body = await _json(request)
    from ...core.vorstellung import erledigt
    return _kunden_aktion(lambda: erledigt(kunden_store.bh, nummer, str(body.get("grund") or ""), von=_von(request)))


def _kunde_name(firma: str) -> str:
    return (kunden_store.firma(firma) or {}).get("name", "") if firma else ""


_MAIL_ARTEN = ("angebot", "auftrag", "rechnung", "mahnung", "bericht", "konzept", "vertrag")


def _agb_version(art: str, nummer: str) -> dict | None:
    """VERTRAGSWERK V4: festgeschriebene bzw. geltende AGB-Version zu Angebot/Auftrag (andere Belege: keine)."""
    if art == "vertrag":
        return _vertrag(nummer)["agb"]
    st = {"angebot": _angebote, "auftrag": _auftraege}.get(art)
    if not st:
        return None
    st = st()
    a = st.angebot(nummer) if art == "angebot" else st.auftrag(nummer)
    if not a:
        raise KeyError(nummer)
    return st.agb(a)


def _agb_anhang(art: str, nummer: str) -> list[tuple[str, bytes, str]]:
    from ...core import agb_anhang
    return agb_anhang.anhang(_vertraege(), _agb_version(art, nummer), _firmendaten(), kunden_store.bh.dir / "logo.jpg")


def _agb_vorschau(art: str, nummer: str) -> dict:
    """Zweite Anhang-Zeile der Versandvorschau (leer ohne gepruefte AGB)."""
    from ...core import agb_anhang
    agb = _agb_version(art, nummer)
    return {"agb": {"name": agb_anhang.dateiname(agb), "text": f"AGB (Stand {agb_anhang.stand_de(agb['stand'])})",
                    "url": f"/api/crm/agb/{art}/{nummer}/pdf"} if agb else None}


@app.get("/api/crm/agb/{art}/{nummer}/pdf")
def agb_pdf(art: str, nummer: str):
    from urllib.parse import quote
    try:
        anh = _agb_anhang(art, nummer)
    except KeyError:
        anh = []
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc))
    if not anh:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "keine AGB zu diesem Beleg")
    return Response(anh[0][1], media_type="application/pdf", headers={
        "Content-Disposition": f'inline; filename="{anh[0][0]}"', "X-Dateiname": quote(anh[0][0])})


def _beleg_pdf(art: str, nummer: str) -> tuple[str, bytes]:
    """PDF genau wie beim Senden (Gmail-Weg) -- fuer Teilen-Menue und .eml-Entwurf (TEXTBAUSTEINE T3)."""
    fd = _firmendaten()
    if art in ("angebot", "auftrag", "bericht", "konzept") and not fd:
        raise ValueError("Firmendaten fehlen (buchhaltung/firmendaten.json auf der NAS).")
    if art == "angebot":
        st = _angebote()
        a = st.angebot(nummer)
        if not a:
            raise KeyError(nummer)
        return f"Angebot_{a['nummer']}.pdf", (st.gesendetes_pdf(a) if a["status"] != "entwurf" else st.pdf(a["nummer"], fd))
    if art == "auftrag":
        ab = _auftraege()
        a = ab.auftrag(nummer)
        if not a:
            raise KeyError(nummer)
        return f"Auftragsbestaetigung_{a['nummer']}.pdf", ab.pdf(a["nummer"], fd)
    if art in ("rechnung", "mahnung"):
        x = (_rechnungen() if art == "rechnung" else _mahn()).get(nummer)
        if not x or x.get("status") == "entwurf" or not x.get("belege"):
            raise KeyError(nummer)
        pfad = x["belege"][0]["pfad"]
        from ...core.mahnungen import dateiname
        name = Path(pfad).name.split("-", 1)[-1] if art == "rechnung" else dateiname(x)
        return name, (kunden_store.bh.dir / pfad).read_bytes()
    if art == "vertrag":
        return _vertrag_pdf(_vertrag_bereit(nummer))
    if art == "bericht":
        from ...core.projektbericht import dateiname
        a, d = _bericht(nummer)
        v = len(a.get("berichte") or []) + 1
        return dateiname(a["nummer"], v), _bericht_pdf(a, d, v)
    if art == "konzept":
        ks = _konzept()
        m, k = ks.mappe(nummer), ks.kontext(nummer)
        pdf, name = _konzept_pdf(k["vorgang"], "kunde", len(m["freigabe"]["versionen"]) + 1)
        return name, pdf
    raise KeyError(art)


def _darf_versenden(request: Request) -> bool:
    return hat_modul(getattr(request.state, "user", None) or _ceo_user(), "finanzen")


@app.get("/api/crm/mailentwurf/{art}/{nummer}/pdf")
def mailentwurf_pdf(art: str, nummer: str, request: Request):
    """TEXTBAUSTEINE T3: PDF fuer das Teilen-Menue (iPhone/Mac -> Apple Mail)."""
    from urllib.parse import quote
    if art not in _MAIL_ARTEN or not _darf_versenden(request):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannt")
    try:
        name, pdf = _beleg_pdf(art, nummer)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannter Beleg")
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc))
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f"inline; filename*=UTF-8''{quote(name)}", "X-Dateiname": quote(name)})


@app.post("/api/crm/mailentwurf/{art}/{nummer}/eml")
async def mailentwurf_eml(art: str, nummer: str, request: Request):
    """TEXTBAUSTEINE T3: Mail-Entwurf (.eml, „ungesendet“) mit PDF fuer Outlook (MACO470). LUNA verschickt nichts."""
    from urllib.parse import quote
    from ...core.textbausteine import eml
    if art not in _MAIL_ARTEN or not _darf_versenden(request):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannt")
    body = await _json(request)
    betreff, text = (body.get("betreff") or "").strip(), (body.get("text") or "").strip()
    if not betreff or not text:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Betreff und Text sind Pflicht.")
    try:
        anhang = _beleg_pdf(art, nummer)
        if art == "auftrag" and body.get("vertrag") is True:
            vt = _vertrag_bereit(nummer)
            agb = [_vertrag_pdf(vt)] + [x[:2] for x in _vertrag_agb(vt)]
        else:
            agb = [x[:2] for x in _agb_anhang(art, nummer)]
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannter Beleg")
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc))
    name = anhang[0].rsplit(".", 1)[0] + ".eml"
    return Response(eml(_an(body, pruefen=False), betreff, text, anhang, *agb), media_type="message/rfc822",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


@app.get("/api/crm/textbausteine")
def textbausteine_lesen(request: Request):
    """TEXTBAUSTEINE T1: Vorlagen je Belegart, Signatur, erlaubte Platzhalter (Einstellungen)."""
    from ...core.textbausteine import ARTEN, PLATZHALTER, TextbausteinStore
    return {"textbausteine": TextbausteinStore(kunden_store.bh).laden(), "arten": ARTEN, "platzhalter": PLATZHALTER,
            "darf_aendern": _darf_versenden(request)}


@app.post("/api/crm/textbausteine")
async def textbausteine_speichern(request: Request):
    from ...core.textbausteine import TextbausteinStore
    if not _darf_versenden(request):
        return {"ok": False, "hinweis": "Textbausteine ändert nur der CEO (Modul Finanzen)."}
    body = await _json(request)
    return _kunden_aktion(lambda: TextbausteinStore(kunden_store.bh).speichern(body.get("textbausteine") or {}, von=_von(request)))


@app.get("/api/crm/angebote/{nummer}/versandvorschau")
def angebot_versandvorschau(nummer: str, vorlage: str = ""):
    """Was „Jetzt senden" verschicken wuerde: Empfaenger, Betreff, Text, PDF (vom CEO in LUNA-OS anpassbar)."""
    d = angebot_detail(nummer)
    a = d["angebot"]
    tb = _tb("angebot", vorlage)
    betreff, text = angebot_mail_text(a, d["firma"], d["ansprechpartner"], _firmendaten(), vorlage=tb["vorlage"],
                                      signatur=tb["signatur"])
    vs = _versand_absender()
    return {"an": d["mail_an"], "adressen": _adressen(a.get("firma")), "betreff": betreff, "text": text, "pdf": f"Angebot_{a['nummer']}.pdf",
            "absender": vs["absender"], "google": d["google"] if vs["bereit"] is None else vs["bereit"], "versand_kanal": vs["kanal"],
            "status": a["status"]} | _agb_vorschau("angebot", a["nummer"]) | tb["auswahl"]


@app.get("/api/crm/angebote/{nummer}/mail/{message_id}")
def angebot_mail(nummer: str, message_id: str):
    """Eine Mail zum Angebot (gesendet oder Kundenantwort) zum Aufklappen im Verlauf -- aus dem Archiv (.eml),
    sonst live aus LUNAs Gmail (noch nicht archiviert)."""
    a = _angebote().angebot(nummer)
    if not a:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannte Angebotsnummer")
    bekannt = {(a.get("versendet_mail") or {}).get("message_id")} | {x.get("message_id") for x in a.get("antworten", [])}
    if message_id not in bekannt:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mail gehoert nicht zu diesem Angebot")
    arch = (a.get("mail_archiv") or {}).get(message_id)
    if arch:
        return mail_lesen((kunden_store.bh.dir / arch["pfad"]).read_bytes()) | {"archiviert": True}
    r = _google().mail_roh(message_id)
    if not r.get("ok"):
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, r.get("hinweis") or "Mail nicht abrufbar")
    return mail_lesen(r["roh"]) | {"archiviert": False}


@app.post("/api/crm/angebote/{nummer}/senden")
async def angebot_senden(nummer: str, request: Request):
    """Angebot aus LUNAs Google-Konto an den Kunden senden -- Oeffentlichkeit = CEO-Tor: nur mit Modul finanzen (Owner)
    und nur mit ausdruecklicher Bestaetigung aus der Vorschau. Danach automatisch „versendet" (Erinnerungen, CRM)."""
    u = getattr(request.state, "user", None) or _ceo_user()
    if not hat_modul(u, "finanzen"):
        return {"ok": False, "hinweis": "Angebote an Kunden senden darf nur der CEO (Modul Finanzen)."}
    body = await _json(request)
    st = _angebote()

    def tun():
        if body.get("bestaetigt") is not True:
            raise ValueError("Senden braucht die ausdrueckliche Bestaetigung aus der Vorschau.")
        a = st.angebot(nummer)
        if not a:
            raise KeyError(nummer)
        erneut = bool(body.get("erneut"))                         # TEXTBAUSTEINE T5: Nachfassen/erneut senden
        if erneut and a["status"] == "entwurf":
            raise ValueError(f"{a['nummer']} ist noch nicht versendet -- bitte normal senden.")
        if not erneut and a["status"] != "entwurf":
            raise ValueError(f"{a['nummer']} ist bereits {a['status']}.")
        an = _an(body)
        betreff, text = (body.get("betreff") or "").strip(), (body.get("text") or "").strip()
        if not an or "@" not in an or not betreff or not text:
            raise ValueError("Empfaenger, Betreff und Text sind Pflicht.")
        fd = _firmendaten()
        if not fd:
            raise ValueError("Firmendaten fehlen (buchhaltung/firmendaten.json auf der NAS).")
        g = _versand_google(body)
        if not g.verfuegbar():
            raise ValueError("Google ist nicht verbunden -- Senden nicht moeglich.")
        pdf = st.gesendetes_pdf(a) if erneut else st.pdf(a["nummer"], fd)
        agb = _agb_anhang("angebot", a["nummer"])                 # V4: gleiche Version wie im PDF
        r = g.mail_senden(an, betreff, text, bestaetigt=True, absender_name=ABSENDER_NAME,
                          anhaenge=[(f"Angebot_{a['nummer']}.pdf", pdf, "application/pdf")] + agb)
        if not r.get("ok"):
            raise ValueError(r.get("hinweis") or "Senden fehlgeschlagen.")
        if erneut:
            mail = {"an": an, "message_id": r.get("id", ""), "thread_id": r.get("thread_id", ""), "betreff": betreff,
                    "kanal": r.get("kanal", "gmail")}
            st.erneut_gesendet(a["nummer"], mail, von=_von(request))
            roh = g.mail_roh(mail["message_id"]) if mail["message_id"] else {}
            if roh.get("ok"):
                st.mail_archivieren(a["nummer"], mail["message_id"], roh["roh"], richtung="aus", von=_von(request))
            return {"an": an, "erneut": True, "termine": [], "hinweise": []}
        abl = st.pdf_ablegen(a["nummer"], pdf, an=an, entwurf_id="", von=_von(request))   # genau das gesendete PDF
        mail = {"an": an, "message_id": r.get("id", ""), "thread_id": r.get("thread_id", ""), "betreff": betreff,
                "kanal": r.get("kanal", "gmail")}
        termine, hinweise = _als_versendet(st, st.angebot(a["nummer"]), pdf=abl["pfad"], von=_von(request), mail=mail)
        roh = g.mail_roh(mail["message_id"]) if mail["message_id"] else {}
        if roh.get("ok"):                                         # Original-Mail sofort archivieren (sonst im Poll)
            st.mail_archivieren(a["nummer"], mail["message_id"], roh["roh"], richtung="aus", von=_von(request))
        return {"an": an, "termine": termine, "hinweise": hinweise}
    return _kunden_aktion(tun)


def _angebot_erinnerungen(a: dict, basis, *, nur_fehlende: bool = False) -> tuple[list, list]:
    """Kalender-Erinnerungen 09:00: Nachfassen (basis + N Tage) und Tag vor Ablauf. Rueckgabe (termine, hinweise).
    `nur_fehlende`: bereits angelegte (gleicher Titel) auslassen; Tage in der Vergangenheit auf heute ziehen."""
    from datetime import date as _date, timedelta as _td
    heute = _date.fromisoformat(jetzt_iso()[:10])
    name = (kunden_store.firma(a["firma"]) or {}).get("name", a["firma"])
    wuensche = [(max(basis + _td(days=int(a.get("nachfassen_tage") or 7)), heute),
                 f"Angebot {a['nummer']} nachfassen: {name}")]
    ablauf = _date.fromisoformat(a["gueltig_bis"]) - _td(days=1)
    if ablauf > heute and ablauf != wuensche[0][0]:
        wuensche.append((ablauf, f"Angebot {a['nummer']} läuft morgen ab: {name}"))
    if nur_fehlende:
        da = {t.get("titel") for t in a.get("versendet_termine") or []}
        wuensche = [w for w in wuensche if w[1] not in da]
    termine, hinweise, g = [], [], _google()
    for tag, titel in wuensche:
        if not g.verfuegbar():
            hinweise.append("Google nicht verbunden -- keine Kalender-Erinnerung angelegt.")
            break
        r = g.termin_anlegen(titel, f"{tag.isoformat()}T09:00:00", f"{tag.isoformat()}T09:15:00",
                             beschreibung=f"{a['nummer']} · {name} · {a.get('titel') or ''}\nLUNA-OS -> Angebote",
                             bestaetigt=True)
        if r.get("ok"):
            termine.append({"datum": tag.isoformat(), "titel": titel, "id": r.get("termin_id", "")})
        else:
            hinweise.append(f"Kalender: {r.get('hinweis') or 'Fehler'}")
    return termine, hinweise


@app.post("/api/crm/angebote/{nummer}/erinnerungen")
async def angebot_erinnerungen_nachholen(nummer: str, request: Request):
    """Fehlende Kalender-Erinnerungen eines versendeten Angebots nachholen (z. B. nach Google-Ausfall, BF-33)."""
    from datetime import date as _date
    st = _angebote()

    def tun():
        a = st.angebot(nummer)
        if not a:
            raise KeyError(nummer)
        if a["status"] != "versendet":
            raise ValueError(f"{a['nummer']} ist {a['status']} -- Erinnerungen nur fuer versendete Angebote.")
        basis = _date.fromisoformat(str(a.get("versendet_am") or jetzt_iso())[:10])
        termine, hinweise = _angebot_erinnerungen(a, basis, nur_fehlende=True)
        if termine:
            st.erinnerungen_ergaenzen(a["nummer"], termine, von=_von(request))
        elif not hinweise:
            hinweise.append("Alle Erinnerungen sind bereits im Kalender.")
        return {"termine": termine, "hinweise": hinweise}
    return _kunden_aktion(tun)


@app.post("/api/crm/angebote/{nummer}/status")
async def angebot_status(nummer: str, request: Request):
    body = await _json(request)
    ziel = (body.get("status") or "").strip()
    if ziel not in ("angenommen", "abgelehnt"):
        return {"ok": False, "hinweis": "Status muss angenommen oder abgelehnt sein."}
    return _kunden_aktion(_mit_aufraeumen(lambda: _angebote().status_setzen(nummer, ziel, grund=body.get("grund") or "",
                                                                            von=_von(request)), _von(request)))


def jetzt_iso() -> str:
    from ...core.buchhaltung import jetzt
    return jetzt().isoformat()


@app.post("/api/crm/sync")
async def crm_sync():
    """Manueller Instagram-DM-Abruf -- macht dasselbe wie der automatische Poll: pollt die DM-Threads des
    EIGENEN Kontos ueber die Graph Conversations-API und speist neue EINGEHENDE Kooperations-DMs in den
    CRM-Pfad (Klassifikation + To-do + Notifier). Nur Empfang/Lesen -- kein Senden (Oeffentlichkeit = CEO-Tor).
    Gibt {ok, gesehen, neu} bzw. {ok:false, hinweis/api_fehler}."""
    from ...governance.instagram_token import ig_reader_aus_env
    from ...governance.leak_guard import is_redactable_secret
    from ...core.crm_instagram import CrmInstagramTracker
    sec_dict = _secrets_dict()
    reader = ig_reader_aus_env(sec_dict)
    sec = [v for v in sec_dict.values() if isinstance(v, str) and is_redactable_secret(v)]
    tracker = CrmInstagramTracker(crm=crm_store, reader=reader, secrets=sec, notify=notifications.enqueue)
    res = await asyncio.to_thread(tracker.lauf)
    return JSONResponse(res)


# -- Reel-Pipeline Stufe C: 1-Tap-Freigabe (Mac reicht ein -> CEO gibt frei; Auto-Posten = CEO-Tor) --
@app.post("/api/reel/einreichen")
async def reel_einreichen(request: Request):
    """Der Mac-Cutter reicht ein fertiges Reel ein (Video als base64 im JSON -> keine multipart-Dependency).
    Wird als 'wartet' registriert; der CEO gibt es in der Reels-App frei. Kein Auto-Posten."""
    import base64 as _b64
    body = await request.json()
    b64 = body.get("video_b64") or ""
    if not b64:
        return JSONResponse({"ok": False, "fehler": "Kein Video (video_b64)."}, status_code=400)
    try:
        daten = _b64.b64decode(b64)
    except Exception:
        return JSONResponse({"ok": False, "fehler": "video_b64 ungueltig."}, status_code=400)
    rid = uuid.uuid4().hex[:12]
    REEL_DIR.mkdir(parents=True, exist_ok=True)
    ziel = REEL_DIR / f"{rid}.mp4"
    ziel.write_bytes(daten)
    bogen = None                                       # CUTTER_ARBEITSWEISE W3: Kontaktbogen (JPEG, optional)
    try:
        roh = _b64.b64decode(body.get("kontaktbogen_b64") or "")
        if roh[:3] == b"\xff\xd8\xff" and len(roh) <= 8 * 1024 * 1024:
            bogen = REEL_DIR / f"{rid}_bogen.jpg"
            bogen.write_bytes(roh)
    except Exception:
        bogen = None
    reel_store.einreichen(rid=rid, datum=str(body.get("datum", "")), thema=str(body.get("thema", "")),
                          caption=str(body.get("caption", "")), video=str(ziel),
                          spiele=body.get("spiele") or [], dauer_sek=body.get("dauer_sek"),
                          clips=body.get("clips") or [], kontaktbogen=str(bogen) if bogen else None,
                          art=str(body.get("art") or "")[:20] or None)
    archiv = _reel_archivieren(rid, str(body.get("datum", "")), daten, bogen, body.get("metadata_json"))
    thema = str(body.get("thema", ""))
    datum = str(body.get("datum", ""))
    try:
        notifications.enqueue(
            f"Neues Reel ({thema}, {datum}) wartet auf Freigabe -> LUNA-OS App Reels.",
            abteilung="CBO", kategorie="anliegen", nach_briefing=True,      # CEO 2026-12-14: nachts kein Hinweis; Video ab 9 Uhr
            detail="Auto-Reel-Pipeline: in der Reels-App ansehen und Freigeben/Ablehnen (Auto-Posten = CEO-Tor).")
    except Exception:
        pass
    return JSONResponse({"ok": True, "id": rid, "archiv": archiv})


def _reel_archivieren(rid: str, datum: str, video: bytes, bogen: Path | None, metadata_json) -> str | None:
    """NACHTLAUF N2 (CEO 2026-12-07: „Auf der NAS müssen die Videos natürlich dann gesichert werden (inkl. Datum)“):
    jedes eingereichte Reel landet dauerhaft in `reel_work/outbox/<Datum>/` (wie frueher der NAS-Nachtlauf) mit
    `reel.mp4`, `metadata.json` und `kontaktbogen.jpg`. Hat der NAS-Lauf genau dieses Reel dort schon abgelegt (gleicher Inhalt),
    wird nichts doppelt geschrieben; liegt an dem Tag schon ein anderes Reel, kommt `<Datum>_<id>/`. Das Aufraeumen der
    Freigabe-Ablage (14 Tage) beruehrt das Archiv nicht. Wirft nie -> Ordner oder None."""
    import re as _re
    try:
        tag = datum if _re.fullmatch(r"\d{4}-\d{2}-\d{2}", datum or "") else datetime.now().date().isoformat()
        ordner = REEL_ARCHIV / tag
        vorhanden = ordner / "reel.mp4"
        if vorhanden.exists():
            if vorhanden.stat().st_size == len(video) and vorhanden.read_bytes() == video:
                return str(ordner)                         # dasselbe Video schon da (NAS hat selbst geschnitten)
            ordner = REEL_ARCHIV / f"{tag}_{rid}"
        ordner.mkdir(parents=True, exist_ok=True)
        (ordner / "reel.mp4").write_bytes(video)
        if bogen and Path(bogen).exists():
            (ordner / "kontaktbogen.jpg").write_bytes(Path(bogen).read_bytes())
        if isinstance(metadata_json, str) and len(metadata_json) < 2_000_000:
            try:
                json.loads(metadata_json)
                (ordner / "metadata.json").write_text(metadata_json, encoding="utf-8")
            except ValueError:
                pass
        return str(ordner)
    except OSError:
        return None


@app.get("/api/reel")
def reel_liste():
    """Eingereichte Reels (neueste zuerst) fuer die Reels-App."""
    return {"reels": reel_store.liste(limit=60)}


@app.get("/api/entwicklungs-roadmap")
def entwicklungs_roadmap_liste():
    """Read-only: die Entwicklungs-Roadmap (aus freigegebenen Antraegen) fuer die LUNA-OS-Ansicht.
    Schreiben passiert nur ueber den Freigabe-Hook / die CLI -- die Web-Ansicht ist rein lesend."""
    return {"items": entwicklungs_roadmap.list()}


@app.get("/api/reel/bremse")
def reel_bremse():
    """REELS_ROADMAP: Nachtlauf fragt vor dem Schnitt, ob schon genug Reels warten (ab 10 -> nicht schneiden)."""
    return reel_store.bremse()


@app.post("/api/reel/uebersprungen")
async def reel_uebersprungen(request: Request):
    """Nachtlauf meldet eine gebremste Nacht -- die Betriebs-Wacht wertet das nicht als Ausfall."""
    body = await _json(request)
    reel_store.uebersprungen(grund=body.get("grund") or "Bremse", wartet=body.get("wartet"))
    return {"ok": True}


@app.get("/api/reel/{rid}/video")
def reel_video(rid: str):
    """Liefert das eingereichte Reel-Video (Inline-Vorschau in der Reels-App)."""
    r = reel_store.holen(rid)
    if not r or not r.get("video") or not Path(r["video"]).exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Video nicht gefunden.")
    return FileResponse(r["video"], media_type="video/mp4")


def _reel_posten(rid: str) -> None:
    """Stufe D: freigegebenes Reel als Facebook-Reel veroeffentlichen (Hintergrund). Status -> gepostet|fehler.
    Gemeinsamer Weg mit dem Telegram-Knopf: `core/reel_posten.py`."""
    from ...core.reel_posten import posten
    res = posten(reel_store, rid, _secrets_dict())
    if res.get("ok"):
        try:
            notifications.enqueue(f"Reel auf Facebook veroeffentlicht (video_id {res.get('video_id')}).",
                                  abteilung="CBO", kategorie="info")
        except Exception:
            pass


@app.post("/api/reel/{rid}/freigeben")
async def reel_freigeben(rid: str, request: Request, hintergrund: BackgroundTasks):
    """CEO-Freigabe -> Status 'freigegeben' (optional angepasster Caption-Text) und startet den FB-Upload
    (Stufe D) im Hintergrund. Auto-Posten passiert NUR nach dieser Freigabe (CEO-Tor)."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    caption = (body or {}).get("caption")
    ok = reel_store.status_setzen(rid, "freigegeben", **({"caption": caption} if caption is not None else {}))
    if ok:
        hintergrund.add_task(_reel_posten, rid)
    return JSONResponse({"ok": ok})


@app.post("/api/reel/{rid}/posten")
def reel_posten(rid: str, hintergrund: BackgroundTasks):
    """Upload erneut anstossen (z. B. nach Fehler). Nur fuer bereits eingereichte Reels."""
    if not reel_store.holen(rid):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Reel nicht gefunden.")
    hintergrund.add_task(_reel_posten, rid)
    return JSONResponse({"ok": True, "status": "upload_gestartet"})


@app.post("/api/reel/{rid}/ablehnen")
async def reel_ablehnen(rid: str, request: Request):
    """CEO-Ablehnung -> Status 'abgelehnt' (wird nicht gepostet). Mit `{neu:true}` wird gleich ein NEUER
    Reel-Job (gleiches Thema/Spiel) in die Queue gelegt -> der Worker baut einen Ersatz."""
    body = await _json(request)
    ok = reel_store.status_setzen(rid, "abgelehnt")
    neu_job = False
    if ok and bool((body or {}).get("neu")):
        r = reel_store.holen(rid) or {}
        spiele = r.get("spiele") or []
        einzel = spiele[0] if (len(spiele) == 1 and spiele[0] not in ("alle Spiele", "?", "")) else ""
        job = _reel_job_einreihen(thema=(r.get("thema") or ""), spiel=einzel, alle_spiele=(not einzel),
                                  min_dauer=15, max_dauer=(_inum(r.get("dauer_sek")) or 45))
        neu_job = bool(job.get("ok"))
        if neu_job:
            _changelog("Cutter", f"Reel abgelehnt -> Ersatz angefordert ({r.get('thema') or 'Auto'})",
                       "CEO ueber LUNA-OS", "cutter")
    return JSONResponse({"ok": ok, "neu_job": neu_job})


def _radar_kompakt(k: dict) -> dict:
    a = k.get("analyse") or {}
    return {"contact_id": k.get("contact_id"), "name": k.get("name"),
            "nachrichten": k.get("nachrichten"), "ein": k.get("ein"), "aus": k.get("aus"),
            "letzte_ts": k.get("letzte_ts"), "letzte_richtung": k.get("letzte_richtung"),
            "letzter_text": k.get("letzter_text"), "analysiert": bool(a),
            "collab": bool(a.get("collab")), "zusammenfassung": a.get("zusammenfassung") or "",
            "stand": a.get("stand") or "", "offene_todos": a.get("offene_todos") or [],
            "warten_auf": a.get("warten_auf") or "", "gesehen_ts": k.get("gesehen_ts"),
            "reminder_ts": k.get("reminder_ts")}


@app.get("/api/collab-radar")
def collab_radar(nur_collab: int = 0):
    """Collab-Radar (Phase 3): Kontakte aus dem Voll-Postfach-Archiv mit KI-Analyse -- collab ja/nein,
    Zusammenfassung, Stand, offene To-dos, wer am Zug. Nur Lesen. `nur_collab=1` filtert auf Kooperationen."""
    kontakte = ig_inbox_store.kontakte()
    kontakte.sort(key=lambda k: k.get("letzte_ts") or "", reverse=True)
    alle = [_radar_kompakt(k) for k in kontakte]
    uebersicht = {
        "kontakte": len(alle),
        "collab": sum(1 for k in alle if k["collab"]),
        "warten_auf_uns": sum(1 for k in alle if k["collab"] and k["warten_auf"] == "uns"),
        "offene_todos": sum(len(k["offene_todos"]) for k in alle if k["collab"]),
        "unanalysiert": sum(1 for k in alle if not k["analysiert"]),
    }
    liste = [k for k in alle if k["collab"]] if nur_collab else alle
    return {"uebersicht": uebersicht, "kontakte": liste[:100]}


@app.get("/api/collab-radar/verlauf")
def collab_radar_verlauf(contact_id: str):
    """Voller Gespraechs-Verlauf eines Kontakts (ein/aus, Medien-Marker), chronologisch."""
    msgs = ig_inbox_store.verlauf(contact_id)
    return {"contact_id": contact_id, "nachrichten": [
        {"richtung": m.get("richtung"), "text": ("[Medien]" if m.get("medien") else m.get("text")),
         "ts": m.get("ts_msg") or m.get("ts")} for m in msgs][-80:]}


# content_ops -- Trends (K2)
@app.get("/api/trends")
def trends():
    return {"trends": trends_store.list(100)}


@app.post("/api/trends/{trend_id}/status")
async def trends_status(trend_id: str, request: Request):
    body = await _json(request)
    r = await asyncio.to_thread(trends_store.status_setzen, trend_id, (body.get("status") or "").strip())
    return JSONResponse({"ok": bool(r.get("ok")), "res": r, "trends": trends_store.list(100)})


@app.get("/api/ideas")
def ideas():
    return {"ideas": ideas_store.list(100)}


@app.post("/api/ideas/{idea_id}/status")
async def ideas_status(idea_id: str, request: Request):
    body = await _json(request)
    r = await asyncio.to_thread(ideas_store.status_setzen, idea_id, (body.get("status") or "").strip())
    return JSONResponse({"ok": bool(r.get("ok")), "res": r, "ideas": ideas_store.list(100)})


@app.get("/api/drafts")
def drafts():
    return {"drafts": drafts_store.list(100)}


@app.post("/api/drafts/{draft_id}/status")
async def drafts_status(draft_id: str, request: Request):
    body = await _json(request)
    r = await asyncio.to_thread(drafts_store.status_setzen, draft_id, (body.get("status") or "").strip())
    return JSONResponse({"ok": bool(r.get("ok")), "res": r, "drafts": drafts_store.list(100)})


@app.get("/api/sources")
def sources():
    return {"sources": sources_store.list(200)}


@app.post("/api/sources/{source_id}/aktiv")
async def sources_aktiv(source_id: str, request: Request):
    body = await _json(request)
    aktiv = bool(body.get("is_active"))
    r = await asyncio.to_thread(sources_store.patch, source_id, {"is_active": aktiv})
    return JSONResponse({"ok": bool(r.get("ok")), "res": r, "sources": sources_store.list(200)})


def _ohne_html_codes(items):
    """BF-120 (UI_FEINSCHLIFF F6): der HCC-Bestand in `ai_intel_items` enthaelt Texte mit HTML-Codes (`&#x2014;`, `&#039;`);
    LUNA-OS maskiert Text selbst -> die Codes erschienen woertlich. Beim Ausliefern in echte Zeichen umwandeln (Daten bleiben)."""
    import html as _html
    return [{k: _html.unescape(v) if isinstance(v, str) else v for k, v in (it or {}).items()} for it in items or []]


@app.get("/api/ai-inbox")
def ai_inbox():
    return {"items": _ohne_html_codes(aiinbox_store.list(100))}


@app.post("/api/ai-inbox/{item_id}/recommendation")
async def ai_inbox_recommendation(item_id: str, request: Request):
    body = await _json(request)
    r = await asyncio.to_thread(aiinbox_store.status_setzen, item_id, (body.get("recommendation") or "").strip())
    return JSONResponse({"ok": bool(r.get("ok")), "res": r, "items": _ohne_html_codes(aiinbox_store.list(100))})


@app.get("/api/investment/detail")
async def investment_detail(symbol: str, asset: str = "aktie"):
    eng = _investment_engine()
    d = await asyncio.to_thread(eng.detail, symbol, asset)
    d["kurs_historie"] = loop_store.kurs_serie(symbol)   # eigene angesammelte Kurs-Historie (Loop)
    return JSONResponse(d)


@app.get("/api/investment/suche")
async def investment_suche(q: str = ""):
    eng = _investment_engine()
    return JSONResponse(await asyncio.to_thread(eng.market.suche, q))


@app.post("/api/investment/watchlist")
async def investment_watchlist(request: Request):
    body = await _json(request)
    sym = (body.get("symbol") or "").strip()
    if not sym:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "kein Symbol")
    inv_store.watchlist_add(sym, asset=(body.get("asset") or "aktie"))
    _changelog("CIO", f"Watchlist ergaenzt: {sym.upper()}", "CEO ueber LUNA-OS", "investment")
    return JSONResponse({"ok": True, "investment": investment()})


@app.post("/api/investment/watchlist/remove")
async def investment_watchlist_remove(request: Request):
    body = await _json(request)
    sym = (body.get("symbol") or "").strip()
    if not sym:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "kein Symbol")
    inv_store.watchlist_remove(sym)
    _changelog("CIO", f"Watchlist entfernt: {sym.upper()}", "CEO ueber LUNA-OS", "investment")
    return JSONResponse({"ok": True, "investment": investment()})


# -- Depot-Ansichten: Paper (Alpaca-Sim, read-only) + echtes Depot (manuelles Transaktions-Ledger). --
@app.get("/api/investment/portfolio")
async def investment_portfolio():
    """Paper-Depot: Gesamtwert + Positionen (Aktien/ETF/Krypto) aus dem Alpaca-Paper-Konto."""
    from ...investment.portfolio import paper_portfolio
    return JSONResponse(await asyncio.to_thread(paper_portfolio, _paper_broker()))


@app.get("/api/investment/depot")
async def investment_depot():
    """Echtes Depot: aus dem Transaktions-Ledger gefaltete Netto-Positionen, live bewertet. Plus Buchungsliste."""
    from ...investment.portfolio import real_portfolio, depot_hinweise
    market = _investment_engine().market
    agg = inv_store.real_positionen()
    cfg = inv_store.settings()

    def _bauen():
        dp = real_portfolio(agg["positionen"], market, realisiert=agg["realisiert"])
        dp["transaktionen"] = list(reversed(inv_store.real_trades()))[:50]   # neueste zuerst
        dp["hinweise"] = depot_hinweise(dp["positionen"], stop_pct=cfg["depot_stop_pct"],
                                        target_pct=cfg["depot_target_pct"])   # rein beratend (LUNA)
        return dp
    return JSONResponse(await asyncio.to_thread(_bauen))


@app.post("/api/investment/depot/trade")
async def investment_depot_trade(request: Request):
    """Bucht einen Kauf/Verkauf ins echte Depot (manuell, keine echte Ausfuehrung)."""
    body = await _json(request)
    sym = (body.get("symbol") or "").strip()
    if not sym:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "kein Symbol")
    klasse = (body.get("klasse") or "aktie").strip().lower()
    if klasse not in ("aktie", "etf", "krypto"):
        klasse = "aktie"
    side = "verkauf" if str(body.get("side", "kauf")).lower().startswith("verk") else "kauf"
    rid = inv_store.real_trade(sym, side=side, klasse=klasse, stueck=_inum(body.get("stueck")),
                               preis=_inum(body.get("preis")), gebuehr=_inum(body.get("gebuehr")),
                               kurs_id=(body.get("kurs_id") or "").strip(),
                               waehrung=(body.get("waehrung") or "USD").strip(),
                               datum=(body.get("datum") or "").strip())
    _changelog("CIO", f"Echtes Depot: {side} gebucht {sym.upper()} ({klasse})", "CEO ueber LUNA-OS", "investment")
    return JSONResponse({"ok": True, "id": rid})


@app.post("/api/investment/depot/storno")
async def investment_depot_storno(request: Request):
    """Storniert eine einzelne Buchung im echten Depot."""
    body = await _json(request)
    eid = (body.get("id") or "").strip()
    if not eid:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "keine id")
    inv_store.real_storno(eid)
    _changelog("CIO", f"Echtes Depot: Buchung storniert {eid}", "CEO ueber LUNA-OS", "investment")
    return JSONResponse({"ok": True})


def _investment_engine_mit_broker():
    """Engine inkl. Paper-Broker fuer Order-Ausfuehrung (paper_order). Risk-Agent per Default."""
    from ...investment.engine import InvestmentEngine
    from ...investment.providers import MarketData
    return InvestmentEngine(MarketData(secrets=_secrets_dict()), inv_store, broker=_paper_broker())


@app.post("/api/investment/paper-order")
async def investment_paper_order(request: Request):
    """Manuelle Paper-Order (CEO). Zweistufig: ohne bestaetigt -> Schaetzwert+Risk zurueck; mit bestaetigt -> ausfuehren.
    PAPER = Spielgeld, kein Echtgeld-Tor. Autonomes Handeln durch LUNA bleibt separat gated."""
    body = await _json(request)
    sym = (body.get("symbol") or "").strip()
    if not sym:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "kein Symbol")
    side = "sell" if str(body.get("side", "buy")).lower().startswith(("s", "verk")) else "buy"
    asset = "krypto" if (body.get("asset") or "aktie").strip().lower() == "krypto" else "aktie"
    qty = _inum(body.get("qty"))
    bestaetigt = bool(body.get("bestaetigt"))
    eng = _investment_engine_mit_broker()
    res = await asyncio.to_thread(eng.paper_order, sym, qty, side, asset=asset, bestaetigt=bestaetigt)
    if bestaetigt and res.get("ok"):
        _changelog("CIO", f"Paper-Order {side} {qty} {sym.upper()}", "CEO ueber LUNA-OS", "investment")
    return JSONResponse(res)


# -- Einstellungen (in der Weboberflaeche anpassbar; geteilte SSOT fuer Web + Telegram-Bot). --
_SETTING_STUNDE = {"briefing_morgen_stunde", "briefing_abend_stunde"}
_SETTING_STUNDE_OPT = {"ruhezeit_von", "ruhezeit_bis"}          # Stunde ODER None (= aus)
_SETTING_BOOL = {"depot_alerts", "alert_investment", "alert_crm", "alert_security", "alert_content", "vorschlaege_pausiert",
                 "briefing_audio", "abfahrt_erinnerung", "wochenplanung", "wochenrueckblick"}
_SETTING_TAGE = {"kundenpflege_tage"}                           # ganze Tage 0-365 (0 = aus)


def _coerce_setting(key: str, wert):
    """Bringt einen Einstellwert in den richtigen Typ + Wertebereich. Wirft ValueError bei Unfug."""
    if key in _SETTING_BOOL:
        return bool(wert) if not isinstance(wert, str) else wert.strip().lower() in ("1", "true", "an", "ja", "on")
    if key in _SETTING_STUNDE:
        return max(0, min(23, int(float(wert))))
    if key in _SETTING_TAGE:
        return max(0, min(365, int(float(wert or 0))))
    if key in _SETTING_STUNDE_OPT:
        if wert in (None, "", "aus"):
            return None
        return max(0, min(23, int(float(wert))))
    return max(0.0, float(wert))                                # pct / Betrag


# -- OFC (Fanclub HSVInside, OFC_ROADMAP O0): nur CEO, nur lesend, getrennt von der Buchhaltung ---------------------------
def _nur_ceo(request: Request) -> None:
    u = getattr(request.state, "user", None) or _ceo_user()
    if u.get("role") != "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "nur fuer den CEO")


def _ofc_postfach():
    from ...governance.allinkl_mail import HsvInsideMail
    return HsvInsideMail(_google_secrets())


@app.get("/api/ofc/postfach/pruefen")
def ofc_postfach_pruefen(request: Request):
    """O0: nur Anmeldung + INBOX nur lesend oeffnen -- keine Mail wird gelesen."""
    _nur_ceo(request)
    r = _ofc_postfach().verbindung_pruefen()
    return {k: v for k, v in r.items() if k in ("ok", "imap", "fehlend", "imap_fehler")}


def _ofc_postfach_nils():
    """OFC_NACHRICHTEN N0b: zweites Postfach nils@hsvinside.de -- nur lesen/zaehlen, nie senden oder verschieben."""
    from ...governance.allinkl_mail import HsvInsideNilsMail
    return HsvInsideNilsMail(_google_secrets())


@app.get("/api/ofc/nachrichten/pruefen")
def ofc_nachrichten_pruefen(request: Request, postfach: str = "nils"):
    """N0b: nur Anmeldung + INBOX nur lesend oeffnen -- keine Mail wird gelesen; nennt fehlende Schluessel (ohne Werte)."""
    _nur_ceo(request)
    pf = _ofc_postfach_nils() if postfach == "nils" else _ofc_postfach()
    r = pf.verbindung_pruefen()
    return {k: v for k, v in r.items() if k in ("ok", "imap", "fehlend", "imap_fehler")} | {"postfach": postfach}


@app.get("/api/ofc/nachrichten/person/{pid}")
def ofc_nachrichten_person(request: Request, pid: str):
    """OFC_NACHRICHTEN N3: Mailverlauf einer Person (aelteste zuerst) -- nur CEO."""
    _nur_ceo(request)
    from ...core import ofc_nachrichten as on
    if pid not in (_ofc_store().stand().get("verzeichnis") or {}):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Eintrag nicht gefunden.")
    return on.person(on.NachrichtenStore(ROOT / "fanclub"), pid)


@app.post("/api/ofc/nachrichten/person/{pid}/gesehen")
async def ofc_nachrichten_gesehen(request: Request, pid: str, bis: str = ""):
    """N3: Verlauf angesehen oder „✓ Gelesen“ -> Mails dieser Person nicht mehr „neu“ (Glocke, Liste). `bis` = Stand der Anzeige."""
    _nur_ceo(request)
    if pid not in (_ofc_store().stand().get("verzeichnis") or {}):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Eintrag nicht gefunden.")
    from ...core import ofc_nachrichten as on
    return on.gesehen(on.NachrichtenStore(ROOT / "fanclub"), pid, bis=bis)


@app.post("/api/ofc/nachrichten/gesehen")
async def ofc_nachrichten_alle_gesehen(request: Request, bis: str = ""):
    """CEO 2026-12-18: alle neuen Mails von Mitgliedern als gelesen markieren (Glocke, Mitgliederliste) -- nur CEO."""
    _nur_ceo(request)
    from ...core import ofc_nachrichten as on
    return on.alle_gesehen(on.NachrichtenStore(ROOT / "fanclub"), bis=bis)


@app.get("/api/ofc/nachrichten/anhang/{nid}/{datei}")
def ofc_nachrichten_anhang(request: Request, nid: str, datei: str):
    """N3: gespeicherter Anhang einer Mitgliedermail -- nur CEO, kein Pfad-Ausbruch, Typ nicht raten lassen."""
    _nur_ceo(request)
    import mimetypes
    from ...core import ofc_nachrichten as on
    p = on.anhang(on.NachrichtenStore(ROOT / "fanclub"), nid, datei)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Anhang nicht gefunden.")
    typ = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
    if typ not in ("application/pdf", "image/jpeg", "image/png", "image/gif", "image/webp", "text/plain"):
        typ = "application/octet-stream"                     # Office u. a. nur als Download
    import urllib.parse as _up
    return Response(p.read_bytes(), media_type=typ, headers={
        "Content-Disposition": ("inline" if typ != "application/octet-stream" else "attachment") + "; filename*=UTF-8''" + _up.quote(p.name),
        "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store", "Content-Security-Policy": "sandbox"})


@app.get("/api/ofc/nachrichten/stand")
def ofc_nachrichten_stand(request: Request):
    """N1: gespeicherte Nachrichten -- nur Zahlen (je Postfach/Richtung, Personen, Anhaenge)."""
    _nur_ceo(request)
    from ...core import ofc_nachrichten as on
    return on.stand(on.NachrichtenStore(ROOT / "fanclub"))


@app.post("/api/ofc/nachrichten/abholen")
async def ofc_nachrichten_abholen(request: Request):
    """N1: sofort einen Lauf (wie im 15-Minuten-Takt) -- nur CEO, nur mit Bestaetigung; Antwort nur Zahlen."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    try:
        r = _ofc_nachrichten_lauf(_ofc_store(), _ofc_postfach())
    except Exception as exc:                                  # ohne Fehlertext (koennte Zugangsdaten enthalten)
        return {"ok": False, "hinweis": f"Nicht lesbar ({exc.__class__.__name__})."}
    return {"ok": True, "neu": r}


@app.get("/api/ofc/nachrichten/bestand")
def ofc_nachrichten_bestand(request: Request, postfach: str = "moin"):
    """OFC_NACHRICHTEN N0 (CEO-Go 2026-12-09): nur Zahlen -- wie viele Mails in moin@ (alle Ordner mit Gesendet) von oder an
    Adressen aus dem Verzeichnis (E-Mail + PayPal, alle Status). Nur Kopfzeilen, nichts gespeichert, keine Namen/Adressen."""
    _nur_ceo(request)
    p = _ofc_postfach_nils() if postfach == "nils" else _ofc_postfach()
    if not p.verfuegbar():
        return {"ok": False, "hinweis": ("Postfach nils@hsvinside.de ist nicht eingerichtet (fehlt: " + ", ".join(p.fehlend()) + ")."
                                         if postfach == "nils" else "Postfach moin@ ist nicht eingerichtet."), "postfach": postfach}
    st = _ofc_store().stand()
    adressen = {str(x.get(k) or "") for x in (st.get("verzeichnis") or {}).values() for k in ("email", "paypal")}
    try:
        return p.kopf_zaehlung(adressen) | {"adressen": sum(1 for a in adressen if "@" in a), "postfach": postfach}
    except Exception as exc:                                  # ohne Fehlertext (koennte Zugangsdaten enthalten)
        return {"ok": False, "hinweis": f"Postfach nicht lesbar ({exc.__class__.__name__})."}


@app.get("/api/ofc/analyse/postfach")
def ofc_analyse_postfach(request: Request, tage: int = 90):
    """O0 Dry-Run: Mails von PayPal/Eventim/HSV nach Typ, gefundene Felder, maskierte Muster -- nichts gespeichert."""
    _nur_ceo(request)
    from ...core.ofc import mail_analyse
    p = _ofc_postfach()
    if not p.verfuegbar():
        return {"ok": False, "hinweis": "Postfach moin@ ist nicht eingerichtet (fehlt in der .env: " + ", ".join(p.fehlend()) + ")."}
    try:
        return mail_analyse(p, tage=max(1, min(int(tage), 365)))
    except Exception as exc:                                  # ohne Fehlertext (koennte Zugangsdaten enthalten)
        return {"ok": False, "hinweis": f"Postfach nicht lesbar ({exc.__class__.__name__})."}


def _ofc_store():
    from ...core.ofc_store import OfcStore
    return OfcStore(ROOT / "fanclub")


def _ofc_mitglieder_daten():
    """Mitgliederliste fuer alle OFC-Funktionen. OFC_MITGLIEDER MV3: aus dem LUNA-Verzeichnis, sobald es existiert (Rueckweg
    `OFC_MITGLIEDER_QUELLE=google`); sonst wie bisher aus der Google-Tabelle. None, wenn nicht lesbar."""
    from ...core import ofc_verzeichnis as _vz
    st = _ofc_store().stand()
    if _vz.quelle(st) == "luna":
        d = _vz.als_mitgliederliste(st)
        return d if d.get("ok") else None
    return _ofc_tabelle_daten()


def _ofc_tabelle_daten():
    """OFC-Kasse KA1: Mitgliederliste aus der Google-Tabelle (nur lesend, 5 Minuten im Speicher) -- None, wenn nicht lesbar."""
    try:
        from ...core.ofc_mitglieder import lesen
        d = lesen(_google().auth)
        return d if d.get("ok") else None
    except Exception:
        return None


@app.get("/api/ofc/analyse/wallet")
def ofc_analyse_wallet(request: Request, tage: int = 120):
    """OFC_TICKETVERSAND TV0 (Dry-Run): Wallet-Links in den HSV-Mails zaehlen -- nur lesend, nichts gespeichert; der Bericht
    enthaelt keine Links, Namen oder Mailtexte (nur Zaehlungen, Hosts, maskierte Muster)."""
    _nur_ceo(request)
    from ...core.ofc_wallet import analyse
    p = _ofc_postfach()
    if not p.verfuegbar():
        return {"ok": False, "hinweis": "Postfach moin@ ist nicht eingerichtet."}
    m = _ofc_mitglieder_daten()
    try:
        return analyse(p, tage=max(1, min(int(tage), 365)), mitglieder=m["mitglieder"] if m else None,
                       tickets=_ofc_store().stand()["tickets"])
    except Exception as exc:                                  # ohne Fehlertext (koennte Zugangsdaten enthalten)
        return {"ok": False, "hinweis": f"Analyse fehlgeschlagen ({exc.__class__.__name__})."}


@app.get("/api/ofc/uebersicht")
def ofc_uebersicht(request: Request):
    """O1: Spiele der Saison mit Karten, Namen, Status und Hinweisen (E8: Hinweise nur hier, keine Telegram-Nachricht)."""
    _nur_ceo(request)
    from ...core.ofc import nas_ordner
    from ...core.ofc_store import uebersicht
    return uebersicht(_ofc_store()) | {"saison_ordner": nas_ordner().name}


@app.get("/api/ofc/spiel/{sid}")
def ofc_spiel(request: Request, sid: str):
    _nur_ceo(request)
    from ...core.ofc_store import spiel_detail
    d = spiel_detail(_ofc_store(), sid)
    if not d:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Spiel nicht gefunden")
    return d


@app.get("/api/ofc/spiel/{sid}/datei")
def ofc_datei(request: Request, sid: str, name: str):
    """Ticket-PDF oder Rechnung eines Spiels anzeigen -- nur Dateien, die LUNA dem Spiel zugeordnet hat."""
    _nur_ceo(request)
    from ...core.ofc_store import datei_pfad
    p = datei_pfad(_ofc_store(), sid, name)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Datei nicht gefunden")
    return Response(p.read_bytes(), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{p.name}"', "Cache-Control": "no-store"})


@app.get("/api/ofc/import/vorschau")
def ofc_import_vorschau(request: Request):
    """O1 Dry-Run: was der Import aus dem Saison-Ordner neu anlegen/aendern wuerde -- schreibt nichts."""
    _nur_ceo(request)
    from ...core.ofc_store import import_plan
    plan = import_plan(_ofc_store())
    return {k: v for k, v in plan.items() if k != "ereignisse"}


@app.post("/api/ofc/import")
async def ofc_import(request: Request):
    """O1: Import uebernehmen (nur mit Bestaetigung). Schreibt nur in LUNAs Speicher `fanclub/`, nie auf die Freigabe."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Import braucht die Bestaetigung."}
    from ...core.ofc_store import import_anwenden
    return import_anwenden(_ofc_store(), von=_von(request))


def _ofc_post_starten():
    """O3: Fanclub-Postfach alle 15 Minuten auf neue HSV-Bestellungen pruefen (nur wo der Fanclub-Ordner eingehaengt ist)."""
    try:
        from ...core.ofc_post import starten
        from ...core.ofc_eingang import lauf as eingang_lauf
        from ...core.ofc_zahlung import lauf as zahl_lauf
        from ...core.ofc_ausgleich import lauf as ausgleich_lauf
        from ...core.ofc_bewegung import lauf as bewegung_lauf                # KA7: nach dem Ausgleich (der hat Vorrang)
        from ...core.ofc_ablage import lauf as ablage_lauf             # zuletzt: erst verarbeiten, dann ablegen
        starten(_ofc_store, _ofc_postfach, weitere=(zahl_lauf, ausgleich_lauf, bewegung_lauf, lambda st, pf: eingang_lauf(st, pf, mitglieder=_ofc_mitglieder_daten()),
                                                    _ofc_ticket_auto, _ofc_beitrag_lauf, _ofc_nachrichten_lauf, _ofc_hsv_taeglich,
                                                    _ofc_zustellung_lauf, ablage_lauf))
    except Exception:
        pass


def _ofc_nachrichten_lauf(st, pf):
    """OFC_NACHRICHTEN N1: Mails von Mitgliedern aus moin@ und nils@hsvinside.de am Mitglied speichern (Schalter OFC_NACHRICHTEN)."""
    from ...core import ofc_nachrichten as on
    return on.lauf(on.NachrichtenStore(ROOT / "fanclub"), {"moin": pf, "nils": _ofc_postfach_nils()}, st.stand())


def _ofc_beitrag_lauf(st, pf):
    """OFC_BEITRAGSLAUF B2: gestartete Zahlungsaufforderungen fortsetzen (hoechstens 30 Mails je Stunde)."""
    from ...core.ofc_beitragslauf import lauf_alle

    def melden(text):                                              # B4: Trockenlauf 07.01. und Abschluss per Telegram
        notifications.enqueue(text, abteilung="OFC", kategorie="ofc", quelle="ofc_beitrag", dedup_stunden=0)
    lauf_alle(st, pf, _ofc_mitglieder_daten(), melden=melden)


def _ofc_zustellung_lauf(st, pf):
    """Zustellfehler (CEO 2026-12-02): Fehlermeldungen des Mailservers im 15-Minuten-Takt auswerten."""
    from ...core.ofc_zustellung import lauf
    lauf(st, pf)


def _ofc_hsv_aufgabe(titel: str, faellig: str, notiz: str) -> None:
    """MP9: To-do fuer den CEO, wenn der HSV ein neues Bewerbungsformular freischaltet."""
    _aufgaben().anlegen(titel, faellig=faellig, uhrzeit="18:00", notiz=notiz, quelle="OFC", von="LUNA")


def _ofc_hsv_taeglich(st, pf):
    """MP9: einmal am Tag (ab 07:00) HSV-OFC-Seite ueber den Netz-Agenten und HSV-Mails pruefen (`OFC_HSV_AN`)."""
    from ...core import ofc_hsv
    if ofc_hsv.an() and ofc_hsv.faellig(st):
        ofc_hsv.lauf(st, pf, aufgabe=_ofc_hsv_aufgabe)


app.router.on_startup.append(_ofc_post_starten)


def _bestellt_ueber_mit_verbindungen() -> dict:
    """E14 + MP8/E22: Vorschlag Besteller je Begleitperson -- aus Begleitkarten und aktiven Verbindungen."""
    from ...core.ofc_bewerbung import aktive, stand
    from ...core.ofc_store import bestellt_ueber
    store = _ofc_store()
    return bestellt_ueber(store.stand() | {"verbindungen_aktiv": aktive(stand(store))})


@app.get("/api/ofc/hsv")
def ofc_hsv_uebersicht(request: Request):
    """MP9: Bewerbungsstand je Spieltag (HSV-Seite, Mails, Hand-Stand, bestellte Karten) -- nur CEO.
    MP7: dazu je Spieltag die Bewerbungen der Mitglieder und ihre Frist."""
    _nur_ceo(request)
    from datetime import datetime as _dt
    from ...core import ofc_bewerbung as ob7, ofc_hsv
    store = _ofc_store()
    u = ofc_hsv.uebersicht(store)
    sp = {x["kennung"]: x for x in ob7.spieltage(store, _dt.now())}
    bew = ob7.stand(store)["bewerbungen"].values()
    for z in u["spieltage"]:
        s = sp.get(z["kennung"], {})
        z["mitglieder"] = {"offen": s.get("offen", False), "geoeffnet": s.get("geoeffnet", False), "frist": s.get("frist", ""),
                           "von_hand": s.get("von_hand", False), "hinweis": s.get("hinweis", ""),
                           "bewerbungen": sum(1 for x in bew if x["kennung"] == z["kennung"] and x.get("status") in ("beworben", "zugeteilt")),
                           "zugeteilt": sum(1 for x in bew if x["kennung"] == z["kennung"] and x.get("status") == "zugeteilt")}
    return u | {"an": ofc_hsv.an(), "texte_mp78": ob7.texte_frei(store.stand())}


@app.get("/api/ofc/hsv/{kennung}/bewerbungen")
def ofc_hsv_bewerbungen(request: Request, kennung: str):
    """MP7: Bewerbungen der Mitglieder fuer einen Spieltag (Name, HSV-Nr., Besteller, Karten der Saison) -- nur CEO."""
    _nur_ceo(request)
    from ...core.ofc_bewerbung import liste
    return liste(_ofc_store(), kennung.strip().upper()[:4])


@app.get("/api/ofc/hsv/{kennung}/bewerbungen.csv")
def ofc_hsv_bewerbungen_csv(request: Request, kennung: str):
    """MP7: Liste fuer das HSV-Formular (Download im Browser des CEO)."""
    _nur_ceo(request)
    from ...core.ofc_bewerbung import csv_liste
    import re as _re
    k = _re.sub(r"[^0-9A-Z]", "", kennung.upper())[:4]
    return Response(csv_liste(_ofc_store(), k), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="HSVInside-Bewerbungen-{k}.csv"'})


@app.post("/api/ofc/hsv/{kennung}/bewerbungen")
async def ofc_hsv_vergeben(request: Request, kennung: str):
    """MP7/E21: Vergabe durch den CEO (zugeteilt/abgesagt), optional Mails je Besteller (nur mit freigegebenen Texten)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Speichern braucht die Bestätigung."}
    from ...core import ofc_bewerbung as ob7, ofc_hsv
    k = kennung.strip().upper()[:4]
    r = ob7.vergeben(_ofc_store(), k, body.get("zuteilung") if isinstance(body.get("zuteilung"), dict) else {}, von=_von(request))
    if body.get("mail") is True:
        z = next((x for x in ofc_hsv.uebersicht(_ofc_store())["spieltage"] if x["kennung"] == k), {})
        spiel = f"{z.get('titel', k)}: {'Heimspiel' if z.get('heim') else 'Auswärtsspiel'} gegen {z.get('gegner', '')}".strip()
        r["mail"] = ob7.vergabe_mails(_ofc_store(), _ofc_postfach(), k, spiel, von=_von(request))
    _ofc_bereich_auszug()
    return r


@app.post("/api/ofc/hsv/{kennung}/mitglieder")
async def ofc_hsv_mitglieder(request: Request, kennung: str):
    """MP7/E20: Bewerbung fuer Mitglieder oeffnen/schliessen (`offen` true/false/null = wie HSV) und Frist/Hinweis setzen."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Speichern braucht die Bestätigung."}
    from ...core.ofc_bewerbung import spiel_setzen
    r = spiel_setzen(_ofc_store(), kennung, offen=body.get("offen") if "offen" in body else None,
                     frist=str(body["frist"]) if "frist" in body else None, hinweis=body.get("hinweis") if "hinweis" in body else None,
                     von=_von(request))
    _ofc_bereich_auszug()
    return r


def _ofc_bereich_auszug() -> None:
    try:
        from ...core import ofc as _ofc
        from ...core.ofc_bereich import auszug_mitglieder
        auszug_mitglieder(_ofc_store(), _ofc_portal_ordner(), saison=_ofc.nas_ordner())
    except Exception:
        pass


@app.post("/api/ofc/bereich/verbindung/{vid}/loesen")
async def ofc_bereich_verbindung_loesen(request: Request, vid: str):
    """MP8: Verbindung durch den CEO loesen (Hinweis-Mail an beide nur mit freigegebenen Texten)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Lösen braucht die Bestätigung."}
    from ...core import ofc_bewerbung as ob7
    r = ob7.verbindung_aktion(_ofc_store(), "", vid[:20], "loesen", von=_von(request))
    if r.get("ok"):
        v = r.pop("verbindung")
        for durch in (v["besteller"], v["mitglied"]):
            ob7.verbindung_mail(_ofc_store(), _ofc_postfach(), v | {"durch": durch}, "geloest")
        _ofc_bereich_auszug()
    return {"ok": bool(r.get("ok")), "hinweis": "" if r.get("ok") else "Keine aktive Verbindung."}


@app.get("/api/ofc/loeschung")
def ofc_loeschung_liste(request: Request):
    """MP10: faellige Loeschungen (E28/E29) -- nur Nummer, Name, Grund, faellig ab."""
    _nur_ceo(request)
    from ...core.ofc_loeschung import faellig
    return {"ok": True, "faellig": faellig(_ofc_store().stand())}


@app.get("/api/ofc/loeschung/{pid}")
def ofc_loeschung_vorschau(request: Request, pid: str, auf_wunsch: int = 0):
    """MP10: Trockenlauf -- was wuerde unkenntlich gemacht (Zaehlungen, Feldnamen); `auf_wunsch=1`: Loeschung auf Bitte."""
    _nur_ceo(request)
    from ...core.ofc_loeschung import vorschau
    return vorschau(_ofc_store(), pid[:20], portal=_ofc_portal_ordner(), auf_wunsch=bool(auf_wunsch))


@app.post("/api/ofc/loeschung/{pid}")
async def ofc_loeschung_ausfuehren(request: Request, pid: str):
    """MP10: Loeschen nach Bestaetigung des CEO (CEO-Tor Loeschen)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Löschen braucht die Bestätigung."}
    from ...core.ofc_loeschung import loeschen
    r = loeschen(_ofc_store(), pid[:20], portal=_ofc_portal_ordner(), von=_von(request), auf_wunsch=body.get("auf_wunsch") is True)
    if r.get("ok"):
        _ofc_bereich_auszug()
    return r


@app.get("/api/ofc/bereich/e18")
def ofc_bereich_e18(request: Request):
    """E18: Info-Mail an alle Mitglieder -- Stand und eine Vorschau (Adresse maskiert)."""
    _nur_ceo(request)
    from datetime import date as _d
    from ...core import ofc_bereich as ob
    st = _ofc_store().stand()
    alle = ob.e18_empfaenger(st, _d.today())
    vor = []
    for bsp in (next((x for x in alle if x["tickets"]), None), next((x for x in alle if x["art"] == "mitglied" and not x["tickets"]), None),
                next((x for x in alle if x["art"] == "anfrage"), None)):
        if bsp:
            betreff, text = ob.m14(st, bsp)
            vor.append({"gruppe": {"anfrage": "offene Anfrage"}.get(bsp["art"], "Gold/Förder" if bsp["tickets"] else "Standard"),
                        "an": ob._maskiert(bsp["an"]), "betreff": betreff, "text": text})
    return {"ok": True, **ob.e18_status(st, _d.today()), "vorschauen": vor}


@app.post("/api/ofc/bereich/e18")
async def ofc_bereich_e18_aktion(request: Request):
    """E18: `text_frei` (Freigabe M14), `start` (Versand beginnt, 30 je Stunde), `stop`."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    a = body.get("aktion")
    werte = {"text_frei": {"texte_e18": True}, "text_zurueck": {"texte_e18": False}, "start": {"e18_versand": "an"},
             "stop": {"e18_versand": "aus"}}.get(a)
    if not werte:
        return {"ok": False, "hinweis": "Unbekannte Aktion."}
    st = _ofc_store().stand()
    if a == "start" and (st.get("einstellungen") or {}).get("texte_e18") is not True:
        return {"ok": False, "hinweis": "Erst den Text freigeben."}
    _ofc_store().erfassen("ofc_einstellung", werte, von=_von(request))
    return {"ok": True}


@app.post("/api/ofc/bereich/texte_mp78")
async def ofc_bereich_texte(request: Request):
    """MP7/MP8: Freigabe der Mailtexte M10/M11/M13 (CEO) -- vorher gehen keine dieser Mails raus."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True or not isinstance(body.get("frei"), bool):
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    _ofc_store().erfassen("ofc_einstellung", {"texte_mp78": body["frei"]}, von=_von(request))
    return {"ok": True, "frei": body["frei"]}


@app.post("/api/ofc/hsv/pruefen")
async def ofc_hsv_pruefen(request: Request):
    """MP9: jetzt pruefen (Seite ueber den Netz-Agenten + HSV-Mails der letzten `tage`, hoechstens 365)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Prüfen braucht die Bestätigung."}
    from ...core import ofc_hsv
    tage = max(1, min(int(body.get("tage") or 60), 365))
    return await asyncio.to_thread(ofc_hsv.lauf, _ofc_store(), _ofc_postfach(), aufgabe=_ofc_hsv_aufgabe, tage=tage,
                                   von=_von(request))


@app.get("/api/ofc/hsv/mails/vorschau")
def ofc_hsv_mails_vorschau(request: Request, tage: int = 365):
    """MP9: welche HSV-Mails (ohne Ticket-PDF) LUNA wie erkennt -- Betreff und erkannte Felder, kein Mailtext, speichert nichts."""
    _nur_ceo(request)
    from ...core import ofc_hsv
    p = _ofc_postfach()
    if not p.verfuegbar():
        return {"ok": False, "hinweis": "Postfach moin@ ist nicht eingerichtet."}
    try:
        return ofc_hsv.mails_vorschau(p.posteingang(tage=max(1, min(int(tage), 365)), max_mails=500, nur=ofc_hsv.MAIL_DOMAINS))
    except Exception as exc:
        return {"ok": False, "hinweis": f"Postfach nicht lesbar ({exc.__class__.__name__})."}


@app.post("/api/ofc/hsv/stand/{kennung}")
async def ofc_hsv_stand(request: Request, kennung: str):
    """MP9: Stand eines Spieltags von Hand (angefragt/zugesagt/Bestellfenster/abgesagt)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Speichern braucht die Bestätigung."}
    from ...core.ofc_hsv import hand_setzen
    return hand_setzen(_ofc_store(), kennung, {k: body[k] for k in ("angefragt", "zugesagt", "bestell_ab", "bestell_bis", "abgesagt")
                                               if k in body}, von=_von(request))


def _ofc_portal_ordner():
    return ROOT / "ofc_portal_daten"


def _ofc_portal_starten():
    """OFC_PORTAL MP3: Auftraege des Formular-Containers alle 3 Sekunden abarbeiten (nur mit `OFC_PORTAL_AN=1`)."""
    from ...core import ofc_antrag
    if not ofc_antrag.an():
        return

    def schleife():
        import time as _t
        while True:
            try:
                from ...core import ofc as _ofc
                ofc_antrag.lauf(_ofc_store(), _ofc_postfach(), _ofc_portal_ordner(), logo=_ofc_satzung_ordner() / "logo.png",
                                saison=_ofc.nas_ordner())
            except Exception:
                pass
            _t.sleep(3)

    import threading
    threading.Thread(target=schleife, name="ofc-portal", daemon=True).start()


app.router.on_startup.append(_ofc_portal_starten)


@app.get("/api/ofc/bereich")
def ofc_bereich_status(request: Request):
    """OFC_PORTAL MP2: Mitgliederbereich -- nur Zaehlungen (Auszug, Sitzungen, Anmelde-Links) und die WhatsApp-Links."""
    _nur_ceo(request)
    from ...core import ofc_antrag, ofc_bereich
    st = _ofc_store().stand()
    return ofc_bereich.status(_ofc_store(), _ofc_portal_ordner()) | {"an": ofc_antrag.an(), "url": ofc_antrag.portal_url(),
                                                                       "kuendigungen": ofc_bereich.kuendigungen_offen(st),
                                                                       "mailwechsel": ofc_bereich.mailwechsel_offen(_ofc_portal_ordner()),
                                                                       "verbindungen": _verbindungen_liste(st),
                                                                       "texte_mp78": (st.get("einstellungen") or {}).get("texte_mp78") is True}


def _verbindungen_liste(st: dict) -> list[dict]:
    from ...core import ofc_bewerbung as ob7
    b = ob7.stand(_ofc_store())
    return sorted(({"vid": v["id"], "besteller": v["besteller"], "besteller_name": ob7._name(ob7._person(st, v["besteller"])),
                    "mitglied": v["mitglied"], "mitglied_name": ob7._name(ob7._person(st, v["mitglied"])), "status": v["status"],
                    "seit": v.get("geaendert", "")} for v in b["verbindungen"].values() if v.get("status") in ("aktiv", "angefragt")),
                  key=lambda v: (v["status"] != "aktiv", v["besteller"]))


@app.get("/api/ofc/bereich/kuendigung/{pid}")
def ofc_bereich_kuendigung_vorschau(request: Request, pid: str):
    """MP5: Vorschau der Bestaetigungsmail M9 und wie viele unbezahlte Karten an den Fanclub zurueckgehen -- sendet nichts."""
    _nur_ceo(request)
    from ...core.ofc_bereich import kuendigung_vorschau
    return kuendigung_vorschau(_ofc_store(), pid)


@app.post("/api/ofc/bereich/kuendigung/{pid}/{aktion}")
async def ofc_bereich_kuendigung(request: Request, pid: str, aktion: str):
    """MP5: `bestaetigen` (Archiv, Karten frei, M9 wenn `mail`) oder `ablehnen` (mit Grund, ohne Mail)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    from ...core import ofc_bereich as ob
    if aktion == "bestaetigen":
        r = ob.kuendigung_bestaetigen(_ofc_store(), _ofc_postfach(), pid, mail=body.get("mail") is not False, von=_von(request))
    elif aktion == "ablehnen":
        r = ob.kuendigung_ablehnen(_ofc_store(), pid, str(body.get("grund") or ""), von=_von(request))
    else:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unbekannte Aktion")
    if r.get("ok"):
        try:
            from ...core import ofc as _ofc
            ob.auszug_mitglieder(_ofc_store(), _ofc_portal_ordner(), saison=_ofc.nas_ordner())
        except Exception:
            pass
    return r


@app.post("/api/ofc/bereich/mailwechsel/{kennung}/sperren")
async def ofc_bereich_mailwechsel_sperren(request: Request, kennung: str):
    """MP4 (M7): offenen Wechsel der E-Mail-Adresse sperren -- der Bestaetigungslink gilt dann nicht mehr."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Sperren braucht die Bestätigung."}
    from ...core.ofc_bereich import mailwechsel_sperren
    import re as _re
    return mailwechsel_sperren(_ofc_portal_ordner(), _re.sub(r"[^0-9a-f]", "", kennung)[:16])


@app.post("/api/ofc/bereich/whatsapp")
async def ofc_bereich_whatsapp(request: Request):
    """E17 (CEO 2026-12-01): WhatsApp-Einladungslinks (Gruppe fuer alle, Ticketinfos fuer Gold/Foerder) -- nur auf der NAS."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Speichern braucht die Bestätigung."}
    from ...core.ofc_bereich import whatsapp_setzen
    return whatsapp_setzen(_ofc_store(), str(body.get("gruppe") or ""), str(body.get("tickets") or ""), von=_von(request))


@app.get("/api/ofc/post/vorschau")
def ofc_post_vorschau(request: Request):
    """O3 Dry-Run: welche Bestellungen/Dateien aus den HSV-Mails angelegt wuerden -- schreibt nichts."""
    _nur_ceo(request)
    from ...core.ofc_post import HSV_DOMAINS, TAGE, oeffentlich, post_plan
    p = _ofc_postfach()
    if not p.verfuegbar():
        return {"ok": False, "hinweis": "Postfach moin@ ist nicht eingerichtet."}
    try:
        return oeffentlich(post_plan(_ofc_store(), p.posteingang(tage=TAGE, nur=HSV_DOMAINS)))
    except Exception as exc:
        return {"ok": False, "hinweis": f"Postfach nicht lesbar ({exc.__class__.__name__})."}


@app.post("/api/ofc/post")
async def ofc_post_abholen(request: Request):
    """O3: Bestellungen aus dem Postfach anlegen (nur mit Bestaetigung; Dateien nur neu, nie ueberschreiben)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Abholen braucht die Bestätigung."}
    from ...core.ofc_post import lauf
    return lauf(_ofc_store(), _ofc_postfach(), von=_von(request))


@app.get("/api/ofc/post/status")
def ofc_post_status(request: Request):
    _nur_ceo(request)
    from ...core.ofc_post import letzter_lauf
    return letzter_lauf()


@app.get("/api/ofc/mail_ablage/vorschau")
def ofc_mail_ablage_vorschau(request: Request):
    """Mail-Ablage (CEO 2026-11-30): nur Zaehlungen -- wie viele Mails im Posteingang erledigt/offen/unbekannt sind."""
    _nur_ceo(request)
    from ...core.ofc_ablage import vorschau
    try:
        return vorschau(_ofc_store(), _ofc_postfach())
    except Exception as exc:
        return {"ok": False, "hinweis": f"Postfach-Abruf fehlgeschlagen ({exc.__class__.__name__})."}


@app.post("/api/ofc/spiel/{sid}/verwerfen")
async def ofc_spiel_verwerfen(request: Request, sid: str):
    """O3 Rueckweg: falsch erkanntes Spiel im Reiter ausblenden (Ereignis; der Ordner auf der NAS bleibt)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Verwerfen braucht die Bestätigung."}
    from ...core.ofc_store import spiel_verwerfen
    return spiel_verwerfen(_ofc_store(), sid, verworfen=body.get("zurueck") is not True, von=_von(request))


@app.get("/api/ofc/zahlungen")
def ofc_zahlungen(request: Request):
    """O4: eigene PayPal-Zahlungen (Eventim/HSV) mit Zuordnung und „Später bezahlen“-Status."""
    _nur_ceo(request)
    from ...core.ofc_zahlung import zahlungs_status
    st = _ofc_store().stand()
    spiele = sorted(({"id": sid, "spiel": s.get("spiel") or sid, "spieltag": s.get("spieltag") or ""}
                     for sid, s in st["spiele"].items() if not s.get("verworfen")), key=lambda x: x["spieltag"] or "9999")
    return {"zahlungen": list(reversed(zahlungs_status(st))), "spiele": spiele}


@app.get("/api/ofc/zahlungen/vorschau")
def ofc_zahlungen_vorschau(request: Request):
    """O4 Dry-Run: neue eigene PayPal-Zahlungen aus dem Postfach und ihre Zuordnung -- speichert nichts."""
    _nur_ceo(request)
    from ...core.ofc_zahlung import PAYPAL_DOMAINS, TAGE, oeffentlich, zahl_plan
    p = _ofc_postfach()
    if not p.verfuegbar():
        return {"ok": False, "hinweis": "Postfach moin@ ist nicht eingerichtet."}
    try:
        return oeffentlich(zahl_plan(_ofc_store(), p.posteingang(tage=TAGE, nur=PAYPAL_DOMAINS)))
    except Exception as exc:
        return {"ok": False, "hinweis": f"Postfach nicht lesbar ({exc.__class__.__name__})."}


@app.post("/api/ofc/zahlungen/abholen")
async def ofc_zahlungen_abholen(request: Request):
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Übernehmen braucht die Bestätigung."}
    from ...core.ofc_zahlung import lauf
    return lauf(_ofc_store(), _ofc_postfach(), von=_von(request))


@app.post("/api/ofc/zahlung/{zid}/zuordnen")
async def ofc_zahlung_zuordnen(request: Request, zid: str):
    """O4: Zahlung per Klick einem Spiel zuordnen, loesen (spiel leer) oder ignorieren (kein Ticketkauf)."""
    _nur_ceo(request)
    body = await _json(request)
    from ...core.ofc_zahlung import zuordnen
    return zuordnen(_ofc_store(), zid, str(body.get("spiel") or ""), ignorieren=body.get("ignorieren") is True, von=_von(request))


@app.post("/api/ofc/spiel/{sid}/eigene_zahlung")
async def ofc_eigene_zahlung_hand(request: Request, sid: str):
    """E1: eigene Zahlung von Hand vermerken (privat/bar ausgelegt oder vom Fanclub-Konto) -- nur mit Text."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Vermerken braucht die Bestätigung."}
    from ...core.ofc_zahlung import hand_vermerken
    return hand_vermerken(_ofc_store(), sid, weg=str(body.get("weg") or ""), datum=str(body.get("datum") or ""),
                          betrag_cent=body.get("betrag_cent"), notiz=str(body.get("notiz") or ""), von=_von(request))


@app.post("/api/ofc/zahlung/{zid}/hand")
async def ofc_zahlung_hand_aendern(request: Request, zid: str):
    """E1: Hand-Zahlung aendern oder zuruecknehmen -- nur mit Grund, nichts geloescht."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Ändern braucht die Bestätigung."}
    from ...core.ofc_zahlung import hand_aendern
    kw = {k: body[k] for k in ("weg", "datum", "betrag_cent", "notiz") if k in body}
    return hand_aendern(_ofc_store(), zid, grund=str(body.get("grund") or ""), zuruecknehmen=body.get("zuruecknehmen") is True,
                        von=_von(request), **kw)


@app.get("/api/ofc/zahlung/{zid}/erstattung")
def ofc_auslage_kandidaten(request: Request, zid: str):
    """E2: Abgaenge der Kasse, die die Erstattung dieser Auslage sein koennen."""
    _nur_ceo(request)
    from ...core.ofc_zahlung import erstattung_kandidaten
    return erstattung_kandidaten(_ofc_store().stand(), zid)


@app.post("/api/ofc/zahlung/{zid}/erstattung")
async def ofc_auslage_erstatten(request: Request, zid: str):
    """E2: Auslage mit einer Kassenbuchung als erstattet verbinden; loesen nur mit Grund."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    from ...core.ofc_zahlung import erstattung_setzen
    return erstattung_setzen(_ofc_store(), zid, str(body.get("buchung") or ""), grund=str(body.get("grund") or ""),
                             von=_von(request))


@app.get("/api/ofc/auslagen")
def ofc_auslagen(request: Request):
    """E2: von Hand vermerkte Auslagen (privat/bar bezahlt) mit Status offen/erstattet."""
    _nur_ceo(request)
    from ...core.ofc_zahlung import auslagen
    a = auslagen(_ofc_store().stand())
    return {"auslagen": a, "offen_cent": sum(x["betrag_cent"] for x in a if not x["erstattet"])}


@app.get("/api/ofc/eingaenge")
def ofc_eingaenge(request: Request):
    """O5: Zahlungseingaenge der Mitglieder mit Zuordnung, offene Tickets (zum Zuordnen) und Saldo je Zahler."""
    _nur_ceo(request)
    from ...core.ofc_eingang import _offen, bezahlt_stand
    st = _ofc_store().stand()
    offen = _offen(st)
    tickets = sorted(({"ticketnr": nr, "name": t.get("name") or "", "spiel": t["spiel"],
                       "spiel_titel": (st["spiele"].get(t["spiel"]) or {}).get("spiel") or t["spiel"],
                       "spieltag": (st["spiele"].get(t["spiel"]) or {}).get("spieltag") or "",
                       "preis_cent": t.get("preis_cent") or 0, "offen_cent": offen.get(nr, 0), "bezahlt": nr not in offen}
                      for nr, t in st["tickets"].items()
                      if not (st["spiele"].get(t["spiel"]) or {}).get("verworfen")), key=lambda x: (x["spieltag"] or "9999", x["ticketnr"]))
    es = sorted(st.get("eingaenge", {}).values(), key=lambda e: (e.get("datum") or "", e["id"]), reverse=True)
    saldo = bezahlt_stand(st)["saldo"]
    return {"eingaenge": es, "tickets": tickets,
            "saldo": sorted(({"name": k, "saldo_cent": v} for k, v in saldo.items() if v), key=lambda x: x["name"].casefold())}


@app.get("/api/ofc/eingaenge/vorschau")
def ofc_eingaenge_vorschau(request: Request):
    """O5 Dry-Run: neue Zahlungseingaenge aus dem Postfach mit Vorschlaegen -- speichert nichts."""
    _nur_ceo(request)
    from ...core.ofc_eingang import TAGE, eingang_plan
    from ...core.ofc_zahlung import PAYPAL_DOMAINS
    p = _ofc_postfach()
    if not p.verfuegbar():
        return {"ok": False, "hinweis": "Postfach moin@ ist nicht eingerichtet."}
    try:
        return eingang_plan(_ofc_store(), p.posteingang(tage=TAGE, nur=PAYPAL_DOMAINS), _ofc_mitglieder_daten())
    except Exception as exc:
        return {"ok": False, "hinweis": f"Postfach nicht lesbar ({exc.__class__.__name__})."}


@app.post("/api/ofc/eingaenge/abholen")
async def ofc_eingaenge_abholen(request: Request):
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Übernehmen braucht die Bestätigung."}
    from ...core.ofc_eingang import lauf
    return lauf(_ofc_store(), _ofc_postfach(), von=_von(request), mitglieder=_ofc_mitglieder_daten())


@app.post("/api/ofc/eingang/{eid}/zuordnen")
async def ofc_eingang_zuordnen(request: Request, eid: str):
    """O5: Eingang per Klick Tickets zuordnen (auch mehrere Spiele / Teilzahlung), loesen oder ignorieren."""
    _nur_ceo(request)
    body = await _json(request)
    from ...core.ofc_eingang import eingang_zuordnen
    tks = body.get("tickets") or []
    if not isinstance(tks, list):
        return {"ok": False, "hinweis": "Tickets als Liste angeben."}
    return eingang_zuordnen(_ofc_store(), eid, [str(x) for x in tks], ignorieren=body.get("ignorieren") is True, von=_von(request))


@app.post("/api/ofc/eingang/{eid}/art")
async def ofc_eingang_art(request: Request, eid: str):
    """OFC-Kasse KA1: Eingang per Klick als Beitrag (Mitglied + Jahr), Merch, Spende oder Sonstiges einordnen."""
    _nur_ceo(request)
    body = await _json(request)
    from ...core.ofc_eingang import eingang_art
    bt = body.get("beitrag") or []
    if not isinstance(bt, list) or not all(isinstance(x, dict) for x in bt):
        return {"ok": False, "hinweis": "Beitrag als Liste {nummer, jahr} angeben."}
    return eingang_art(_ofc_store(), eid, str(body.get("art") or ""), beitrag=bt,
                       mitglieder=_ofc_mitglieder_daten() if bt else None, von=_von(request))


# -- APP_KENNZAHLEN AK1/AK2: Kennzahlen der Hanserautisch-App (nur CEO; Zahlen gehen an kein KI-Modell) ----------
def _app_archiv():
    from ...core.app_kennzahlen import Archiv
    return Archiv(ROOT / "app_kennzahlen")


@app.get("/api/app-kennzahlen/status")
def app_kennzahlen_status(request: Request):
    """Nur Zaehlungen und Zeitpunkte (letzter Abruf, Zeilen je Kennzahl, unbekannte Kennzahlen) -- keine Werte."""
    _nur_ceo(request)
    from ...core.app_kennzahlen import status as _st
    return _st(_app_archiv())


@app.get("/api/app-kennzahlen")
def app_kennzahlen(request: Request, zeitraum: str = "30"):
    """Tagesreihen fuer die Kachel „Hanserautisch-App“ (7, 30, saison, alles); fehlende Tage = 0 ab Messbeginn."""
    _nur_ceo(request)
    from ...core.app_kennzahlen import auswertung, status as _st
    d = auswertung(_app_archiv(), zeitraum if zeitraum in ("7", "30", "saison", "alles") else "30")
    s = _st(_app_archiv())
    d["status"] = {k: s[k] for k in ("token", "zeilen", "tage", "erster_tag", "letzter_tag", "datenstand", "letzter_abruf")}
    return d


@app.post("/api/app-kennzahlen/abrufen")
def app_kennzahlen_abrufen(request: Request):
    """„Jetzt abrufen“: faelligen Zeitraum von der App holen (nur lesend); Rueckgabe nur Zaehlungen."""
    _nur_ceo(request)
    from ...core.app_kennzahlen import abholen
    erg = abholen(_app_archiv(), art="manuell")
    return {k: erg.get(k) for k in ("ok", "status", "von", "bis", "zeilen", "neu", "aktualisiert", "verworfen", "fehler")}


@app.get("/api/app-kennzahlen/live")
def app_kennzahlen_live(request: Request):
    """AK6: „Heute live“ -- letzter Live-Stand (vorlaeufig), Alter, veraltet, Takt, Verlauf heute. Nur CEO, kein KI-Modell."""
    _nur_ceo(request)
    from ...core.app_kennzahlen import live_ansicht
    return live_ansicht(_app_archiv())


@app.get("/api/app-kennzahlen/live/status")
def app_kennzahlen_live_status(request: Request):
    """AK5: nur Zaehlungen und Zeitpunkte des Live-Abrufs -- keine Werte."""
    _nur_ceo(request)
    from ...core.app_kennzahlen import live_status
    return live_status(_app_archiv())


@app.post("/api/app-kennzahlen/live/einstellung")
async def app_kennzahlen_live_einstellung(request: Request):
    """AK6/L1-L2: Takt (5-60 Minuten) setzen oder den Live-Abruf nach einem 401 wieder starten -- nur mit Bestaetigung."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    from ...core.app_kennzahlen import live_einstellen
    try:
        takt = int(body["takt_min"]) if body.get("takt_min") not in (None, "") else None
    except (TypeError, ValueError):
        return {"ok": False, "hinweis": "Takt als ganze Zahl (Minuten)."}
    return live_einstellen(_app_archiv().pfad.parent, takt_min=takt, freigeben=bool(body.get("freigeben")))


@app.post("/api/app-kennzahlen/live/abgleich")
async def app_kennzahlen_live_abgleich(request: Request):
    """AK6/L5: Ergebnis von luna_live_kennzahlen_v1() gegen den Live-Stand (deterministisch, ohne Modell)."""
    _nur_ceo(request)
    body = await _json(request)
    from ...core.app_kennzahlen import live_abgleich
    return live_abgleich(_app_archiv(), str(body.get("text") or "")[:200_000])


@app.post("/api/app-kennzahlen/abgleich")
async def app_kennzahlen_abgleich(request: Request):
    """Kontroll-Abgleich: Ergebnis der Supabase-Kontrollabfrage fuer einen Stichtag gegen das Archiv (deterministisch)."""
    _nur_ceo(request)
    body = await _json(request)
    from ...core.app_kennzahlen import abgleich
    return abgleich(_app_archiv(), str(body.get("datum") or ""), str(body.get("text") or "")[:200_000])


@app.get("/api/ofc/kasse")
def ofc_kasse(request: Request, jahr: int = 0):
    """OFC-Kasse KA3: Kassenbuch (PayPal) -- Buchungen aus Eingaengen, eigenen Zahlungen und Handbuchungen, Kassenstand."""
    _nur_ceo(request)
    from ...core.ofc_kasse import kassenbuch
    return kassenbuch(_ofc_store().stand(), jahr=jahr or None)


@app.post("/api/ofc/kasse/buchung")
async def ofc_kasse_buchung(request: Request):
    """KA3: Handbuchung (z. B. Gebuehr, Auslage) mit optionalem Beleg -- nur mit Bestaetigung."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    from ...core.ofc_kasse import buchung_anlegen, vormerkung_ersetzen
    try:
        beleg, name = _datei_b64(body.get("beleg"))
        betrag = int(body.get("betrag_cent"))
    except (ValueError, TypeError):
        return {"ok": False, "hinweis": "Betrag oder Beleg ungültig."}
    if body.get("ersetzt"):                                              # ersetzt einen vorgemerkten Kauf (KA4c von Hand)
        return vormerkung_ersetzen(_ofc_store(), str(body["ersetzt"]), datum=str(body.get("datum") or ""), betrag_cent=betrag,
                                   kategorie=str(body.get("kategorie") or ""), text=str(body.get("text") or ""),
                                   transaktionscode=str(body.get("transaktionscode") or ""), von=_von(request))
    return buchung_anlegen(_ofc_store(), datum=str(body.get("datum") or ""), betrag_cent=betrag,
                           kategorie=str(body.get("kategorie") or ""), text=str(body.get("text") or ""),
                           beleg=beleg, beleg_name=name, von=_von(request))


@app.post("/api/ofc/kasse/storno")
async def ofc_kasse_storno(request: Request):
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    from ...core.ofc_kasse import storno
    return storno(_ofc_store(), str(body.get("id") or ""), zurueck=body.get("zurueck") is True, von=_von(request))


@app.post("/api/ofc/kasse/kategorie")
async def ofc_kasse_kategorie(request: Request):
    _nur_ceo(request)
    body = await _json(request)
    from ...core.ofc_kasse import kategorie_setzen
    return kategorie_setzen(_ofc_store(), str(body.get("quelle") or ""), str(body.get("kategorie") or ""), von=_von(request))


@app.post("/api/ofc/kasse/anfangsbestand")
async def ofc_kasse_anfangsbestand(request: Request):
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    from ...core.ofc_kasse import anfangsbestand_setzen
    try:
        betrag = int(body.get("betrag_cent"))
    except (ValueError, TypeError):
        return {"ok": False, "hinweis": "Betrag ungültig."}
    return anfangsbestand_setzen(_ofc_store(), str(body.get("datum") or ""), betrag, von=_von(request))


@app.post("/api/ofc/kasse/import/vorschau")
async def ofc_kasse_import_vorschau(request: Request):
    """KA4 Dry-Run: PayPal-CSV lesen und mit der Kasse abgleichen -- speichert nichts (auch nicht die Datei)."""
    _nur_ceo(request)
    body = await _json(request)
    from ...core.ofc_kasse_import import csv_lesen, import_plan
    try:
        roh, _name = _datei_b64(body.get("datei"))
    except (ValueError, TypeError):
        return {"ok": False, "hinweis": "Datei nicht lesbar."}
    gel = csv_lesen(roh)
    if not gel.get("ok") or not gel.get("zeilen"):
        return gel | {"zeilen": []}
    return import_plan(_ofc_store().stand(), gel["zeilen"]) | {"format": gel["format"]}


@app.post("/api/ofc/kasse/import")
async def ofc_kasse_import(request: Request):
    """KA4: PayPal-CSV uebernehmen (nur mit Bestaetigung) -- neue Zeilen + Gebuehren als Buchungen, Datei in `fanclub/importe/`."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    from ...core.ofc_kasse_import import import_anwenden
    try:
        roh, name = _datei_b64(body.get("datei"))
    except (ValueError, TypeError):
        return {"ok": False, "hinweis": "Datei nicht lesbar."}
    r = import_anwenden(_ofc_store(), roh, name or "paypal.csv", anfangsbestand_uebernehmen=body.get("anfangsbestand") is True,
                        von=_von(request))
    return {k: v for k, v in r.items() if k != "zeilen"}


@app.get("/api/ofc/kasse/importe")
def ofc_kasse_importe(request: Request):
    _nur_ceo(request)
    from ...core.ofc_kasse_import import importe
    return {"importe": importe(_ofc_store().stand())}


@app.post("/api/ofc/kasse/import/{iid}/storno")
async def ofc_kasse_import_storno(request: Request, iid: str):
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    from ...core.ofc_kasse_import import import_storno
    return import_storno(_ofc_store(), iid, von=_von(request))


def _ofc_kassenbericht(jahr: int) -> dict:
    from datetime import date as _date
    from ...core.ofc_beitraege import jahr_stand
    from ...core.ofc_kasse import kassenbericht
    jahr = jahr or _date.today().year
    if not 2020 <= jahr <= 2100:
        return {"ok": False, "hinweis": "Jahr ungültig."}
    st = _ofc_store().stand()
    m = _ofc_mitglieder_daten()
    return kassenbericht(st, jahr, beitraege=jahr_stand(st, m, jahr) if m else None)


@app.get("/api/ofc/kasse/bericht")
def ofc_kasse_bericht(request: Request, jahr: int = 0):
    """KA5: Kassenbericht je Geschaeftsjahr (Kalenderjahr) -- reine Auswertung, schreibt nichts."""
    _nur_ceo(request)
    return _ofc_kassenbericht(jahr)


@app.get("/api/ofc/kasse/bericht.pdf")
def ofc_kasse_bericht_pdf(request: Request, jahr: int = 0):
    _nur_ceo(request)
    from ...core.ofc_kasse import bericht_pdf
    b = _ofc_kassenbericht(jahr)
    if not b.get("ok"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, b.get("hinweis") or "Fehler")
    return Response(bericht_pdf(b), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="hsvinside-kassenbericht-{b["jahr"]}.pdf"', "Cache-Control": "no-store"})


@app.get("/api/ofc/kasse/bericht.csv")
def ofc_kasse_bericht_csv(request: Request, jahr: int = 0):
    _nur_ceo(request)
    from ...core.ofc_kasse import bericht_csv
    b = _ofc_kassenbericht(jahr)
    if not b.get("ok"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, b.get("hinweis") or "Fehler")
    return Response(bericht_csv(_ofc_store().stand(), b), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="hsvinside-kassenbuch-{b["jahr"]}.csv"', "Cache-Control": "no-store"})


@app.get("/api/ofc/kasse/beleg/{bid}")
def ofc_kasse_beleg(request: Request, bid: str):
    _nur_ceo(request)
    from ...core.ofc_kasse import beleg_pfad
    p = beleg_pfad(_ofc_store(), bid)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Beleg nicht gefunden")
    typ = {".pdf": "application/pdf", ".png": "image/png", ".webp": "image/webp", ".heic": "image/heic"}.get(p.suffix.lower(), "image/jpeg")
    return Response(p.read_bytes(), media_type=typ, headers={"Content-Disposition": f'inline; filename="{p.name}"', "Cache-Control": "no-store"})


@app.get("/api/ofc/saison")
def ofc_saison(request: Request, alle: int = 0):
    """O6: Saisonuebersicht (Summen), offene Posten je Person (mit Text zum Kopieren), Statistik je Mitglied."""
    _nur_ceo(request)
    from ...core.ofc import nas_ordner
    from ...core.ofc_saison import offene_posten, saison_summen, statistik
    st = _ofc_store().stand()
    return {"saison": nas_ordner().name, "summen": saison_summen(st), "posten": offene_posten(st, alle=bool(alle)),
            "statistik": statistik(st)}


@app.get("/api/ofc/export.csv")
def ofc_export_csv(request: Request):
    _nur_ceo(request)
    from ...core.ofc_saison import export_csv
    return Response(export_csv(_ofc_store().stand()), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="hsvinside-tickets.csv"', "Cache-Control": "no-store"})


@app.get("/api/ofc/export.pdf")
def ofc_export_pdf(request: Request):
    _nur_ceo(request)
    from ...core.ofc import nas_ordner
    from ...core.ofc_saison import export_pdf
    saison = nas_ordner().name.replace("Tickets", "").strip()
    return Response(export_pdf(_ofc_store().stand(), saison_name=saison), media_type="application/pdf",
                    headers={"Content-Disposition": 'inline; filename="hsvinside-saison.pdf"', "Cache-Control": "no-store"})


@app.get("/api/ofc/spiel/{sid}/abschluss/vorschau")
def ofc_abschluss_vorschau(request: Request, sid: str, zurueck: int = 0):
    """O6 Dry-Run: Ordner nach `Abgeschlossen` verschieben (oder zurueck) -- aendert nichts."""
    _nur_ceo(request)
    from ...core.ofc_saison import abschluss_plan
    return abschluss_plan(_ofc_store(), sid, zurueck=bool(zurueck))


@app.post("/api/ofc/spiel/{sid}/abschluss")
async def ofc_abschluss(request: Request, sid: str):
    """O6/E7: Spiel abschliessen bzw. wieder oeffnen (Ordner verschieben, nie loeschen) -- nur mit Bestaetigung."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Abschließen braucht die Bestätigung."}
    from ...core.ofc_saison import abschliessen
    return abschliessen(_ofc_store(), sid, zurueck=body.get("zurueck") is True, trotzdem=body.get("trotzdem") is True,
                        von=_von(request))


@app.get("/api/ofc/ticket/{nr}/name/vorschau")
def ofc_name_vorschau(request: Request, nr: str, name: str = "", rueckgaengig: int = 0):
    """O2 Dry-Run: aus welchem Namen/welcher Datei wird was -- aendert nichts."""
    _nur_ceo(request)
    from ...core.ofc_store import namen_plan, rueckgaengig_plan
    return rueckgaengig_plan(_ofc_store(), nr) if rueckgaengig else namen_plan(_ofc_store(), nr, name)


@app.post("/api/ofc/ticket/{nr}/name")
async def ofc_name_setzen(request: Request, nr: str):
    """O2: Name speichern und Ticket-Datei umbenennen (nur mit Bestaetigung; nie loeschen, nie ueberschreiben)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Ändern braucht die Bestätigung."}
    from ...core.ofc_store import inhaber_setzen, mitglied_setzen, name_sauber, namen_setzen, person_speichern, rueckgaengig
    if body.get("rueckgaengig"):
        return rueckgaengig(_ofc_store(), nr, von=_von(request))
    st = _ofc_store()
    ib = body.get("inhaber") if isinstance(body.get("inhaber"), dict) else None
    if ib and ib.get("begleit"):                               # OFC_PORTAL MP1a: Begleitkarte braucht Besteller + Namen
        if not str(body.get("mitglied") or "").strip() or isinstance(body.get("extern"), dict):
            return {"ok": False, "hinweis": "Für eine Begleitkarte zuerst den Besteller (Mitglied oder bekannte Person) wählen."}
        if not name_sauber(str(body.get("name") or "")):
            return {"ok": False, "hinweis": "Bitte den Namen der Begleitperson eintragen."}
    if isinstance(body.get("extern"), dict):                   # TV3b: externe Person (Name + E-Mail) statt Mitglied
        e = body["extern"]
        pr = person_speichern(st, str(e.get("vorname") or ""), str(e.get("nachname") or ""), str(e.get("email") or ""),
                              str(e.get("id") or ""), von=_von(request))
        if not pr["ok"]:
            return pr
        body["mitglied"] = pr["id"]
    if "mitglied" in body:                                     # OFC_TICKETVERSAND TV2: Mitgliedsnummer mitmerken
        m = mitglied_setzen(st, nr, str(body.get("mitglied") or ""), von=_von(request))
        if not m["ok"]:
            return m
        i = inhaber_setzen(st, nr, bool(ib and ib.get("begleit")), str((ib or {}).get("ref") or ""), von=_von(request))
        if not i["ok"]:
            return i
        m["geaendert"] = m["geaendert"] or i["geaendert"]
        tk = st.stand()["tickets"].get(nr) or {}
        if name_sauber(str(body.get("name") or "")) == (tk.get("name") or ""):
            return {"ok": True, "hinweis": "Mitglied gespeichert." if m["geaendert"] else "Keine Änderung."}
    return namen_setzen(st, nr, str(body.get("name") or ""), von=_von(request))


@app.get("/api/ofc/ticket/{nr}/uebertragen/vorschau")
def ofc_uebertragen_vorschau(request: Request, nr: str, an: str = ""):
    """OFC_PORTAL MP1: Dry-Run der Uebertragung (neue Person, Bezahlt-Folge, Datei) -- aendert nichts."""
    _nur_ceo(request)
    from ...core.ofc_uebertragen import plan
    m = _ofc_mitglieder_daten() or {}
    return plan(_ofc_store(), nr, an, m.get("mitglieder") if m.get("ok") else None)


@app.post("/api/ofc/ticket/{nr}/uebertragen")
async def ofc_uebertragen(request: Request, nr: str):
    """OFC_PORTAL MP1: Ticket an eine andere Person uebertragen -- nur CEO, mit Bestaetigung und Grund; Teilzahlung nur mit
    `teil_ok`. Kasse und Zahlungen bleiben unberuehrt; keine Mail (Versand per Knopf bzw. Automatik bei bezahlt)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Übertragen braucht die Bestätigung."}
    from ...core.ofc_store import GRUND_MIN, person_speichern
    from ...core.ofc_uebertragen import uebertragen
    if len(str(body.get("grund") or "").strip()) < GRUND_MIN:
        return {"ok": False, "hinweis": "Bitte einen Grund angeben (mindestens 3 Zeichen)."}
    if isinstance(body.get("extern"), dict):                   # neue/bekannte externe Person (Name + E-Mail, TV3b)
        e = body["extern"]
        pr = person_speichern(_ofc_store(), str(e.get("vorname") or ""), str(e.get("nachname") or ""),
                              str(e.get("email") or ""), von=_von(request))
        if not pr["ok"]:
            return pr
        body["an"] = pr["id"]
    m = _ofc_mitglieder_daten() or {}
    return uebertragen(_ofc_store(), nr, str(body.get("an") or ""), str(body.get("grund") or ""),
                       m.get("mitglieder") if m.get("ok") else None, teil_ok=body.get("teil_ok") is True, von=_von(request))


@app.get("/api/ofc/namen")
def ofc_namen(request: Request):
    """O2: Namensvorschlaege -- Mitglieder aus der Liste (OM, falls lesbar), dann bisher vergebene Namen."""
    _nur_ceo(request)
    from ...core.ofc_store import bestellt_ueber, namen_vorschlaege
    m = _ofc_mitglieder_daten() or {}                          # OFC_MITGLIEDER MV3: aus der gewaehlten Quelle
    from ...core.ofc_verzeichnis import gekuendigte_nummern
    _gek = gekuendigte_nummern(_ofc_store().stand())
    return {"namen": namen_vorschlaege(_ofc_store(), m.get("mitglieder") if m.get("ok") else []),
            "personen": [{"name": p["name"], "nummer": p["nummer"], "vorname": p.get("vorname", ""), "nachname": p.get("nachname", ""),
                          "email": p.get("email", "")} for p in (m.get("mitglieder") or []) if m.get("ok") and p["name"]
                         and str(p["nummer"]) not in _gek],                    # OFC_MITGLIEDER E4: Gekuendigte nicht vorschlagen
            "extern": sorted(_ofc_store().stand()["personen"].values(), key=lambda x: (x.get("nachname", ""), x.get("vorname", ""))),
            "bestellt_ueber": _bestellt_ueber_mit_verbindungen(),
            "mitglieder_ok": bool(m.get("ok"))}


@app.get("/api/ofc/mitglied/{nummer}/tickets")
def ofc_mitglied_tickets(request: Request, nummer: str):
    """OFC_TICKETVERSAND TV2: Tickets eines Mitglieds (ueber die am Ticket gemerkte Nummer), offen/bezahlt -- nur CEO."""
    _nur_ceo(request)
    from ...core.ofc_store import tickets_je_mitglied
    return tickets_je_mitglied(_ofc_store(), nummer.strip()[:20])


@app.post("/api/ofc/spiel/{sid}/spieltag")
async def ofc_spieltag(request: Request, sid: str):
    """TV2/E2: Spieltag-Kennung von Hand (1-34, P1-P6, S<Nr>), leer = aus dem Spielplan."""
    _nur_ceo(request)
    body = await _json(request)
    from ...core.ofc_store import spieltag_setzen
    return spieltag_setzen(_ofc_store(), sid, str(body.get("kennung") or ""), von=_von(request))


@app.post("/api/ofc/ticket/{nr}/wallet")
async def ofc_ticket_wallet(request: Request, nr: str):
    """TV1: Wallet-Link von Hand eintragen oder leeren (nur https) -- nur mit Bestaetigung."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    from ...core.ofc_wallet import wallet_von_hand
    return wallet_von_hand(_ofc_store(), nr, str(body.get("url") or ""), von=_von(request))


def _ofc_ticket_auto(st, pf):
    """OFC_TICKETVERSAND TV4: Tickets automatisch senden (nur mit OFC_AUTO_TICKETVERSAND=1, nur eindeutige Faelle)."""
    from ...core import ofc_versand
    m = _ofc_mitglieder_daten()
    return ofc_versand.auto_lauf(st, pf, m["mitglieder"] if m else None)


@app.get("/api/ofc/spiel/{sid}/ticketversand")
def ofc_ticketversand(request: Request, sid: str, nummer: str = ""):
    """TV4: je Person bezahlte Karten mit Status (bereit/gesendet/gesperrt); mit `nummer` die Mail-Vorschau."""
    _nur_ceo(request)
    from ...core import ofc_versand
    m = _ofc_mitglieder_daten()
    st = _ofc_store().stand()
    liste = m["mitglieder"] if m else None
    if nummer:
        return ofc_versand.tickets_vorschau(st, sid, nummer, liste)
    return ofc_versand.tickets_plan(st, sid, liste) | {"auto": ofc_versand.auto_an()}


@app.post("/api/ofc/spiel/{sid}/tickets_senden")
async def ofc_tickets_senden(request: Request, sid: str):
    """TV4: Tickets (PDF-Anhang + Wallet-Links) an eine Person senden -- nur mit Bestaetigung; `test` = an moin@."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Senden braucht die Bestätigung."}
    from ...core import ofc_versand
    p = _ofc_postfach()
    if not p.verfuegbar():
        return {"ok": False, "hinweis": "Postfach moin@ ist nicht eingerichtet."}
    m = _ofc_mitglieder_daten()
    return ofc_versand.tickets_senden(_ofc_store(), p, sid, str(body.get("nummer") or ""), m["mitglieder"] if m else None,
                                      test=bool(body.get("test")), erneut=bool(body.get("erneut")),
                                      kommentar=str(body.get("kommentar") or ""), von=_von(request))


@app.get("/api/ofc/spiel/{sid}/zahlungsbitten")
def ofc_zahlungsbitten(request: Request, sid: str, nummer: str = ""):
    """OFC_TICKETVERSAND TV3: je Mitglied offene Karten, Betrag, Verwendungszweck, Status; mit `nummer` die Mail-Vorschau."""
    _nur_ceo(request)
    from ...core import ofc_versand
    m = _ofc_mitglieder_daten()
    st = _ofc_store().stand()
    liste = m["mitglieder"] if m else None
    return ofc_versand.vorschau(st, sid, nummer, liste) if nummer else ofc_versand.plan(st, sid, liste)


@app.post("/api/ofc/spiel/{sid}/zahlungsbitte")
async def ofc_zahlungsbitte_senden(request: Request, sid: str):
    """TV3: Zahlungsbitte(n) senden -- nur mit Bestaetigung; `nummer` = ein Mitglied, `alle` = alle mit Status „bereit“;
    `test` = an moin@ selbst; `erneut` = trotz frueherer Bitte. Aus moin@ (CISO TV3)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Senden braucht die Bestätigung."}
    from ...core import ofc_versand
    p = _ofc_postfach()
    if not p.verfuegbar():
        return {"ok": False, "hinweis": "Postfach moin@ ist nicht eingerichtet."}
    m = _ofc_mitglieder_daten()
    liste = m["mitglieder"] if m else None
    st = _ofc_store()
    if body.get("alle"):
        nrn = [g["nummer"] for g in ofc_versand.plan(st.stand(), sid, liste).get("gruppen", []) if g["status"] == "bereit"]
        erg = [dict(ofc_versand.senden(st, p, sid, n, liste, von=_von(request)), nummer=n) for n in nrn]
        return {"ok": all(e["ok"] for e in erg), "gesendet": sum(1 for e in erg if e["ok"]),
                "fehler": [{"nummer": e["nummer"], "hinweis": e.get("hinweis", "")} for e in erg if not e["ok"]]}
    return ofc_versand.senden(st, p, sid, str(body.get("nummer") or ""), liste, test=bool(body.get("test")),
                              erneut=bool(body.get("erneut")), von=_von(request))


@app.post("/api/ofc/tickets/bezahlt")
async def ofc_tickets_bezahlt(request: Request):
    """TV3c: Karten von Hand als bezahlt markieren oder zuruecknehmen (Bar, Ueberweisung …) -- nur mit Bestaetigung; Kasse
    (PayPal-Konto) bleibt unberuehrt."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    from ...core.ofc_store import bezahlt_markieren
    nrn = body.get("tickets") or []
    if not isinstance(nrn, list) or not all(isinstance(x, str) for x in nrn):
        return {"ok": False, "hinweis": "Karten als Liste angeben."}
    nicht = body.get("nicht") is True                                    # TV6: von Hand NICHT bezahlt (mit Grund)
    return bezahlt_markieren(_ofc_store(), nrn, body.get("bezahlt") is not False and not nicht, nicht=nicht, art=str(body.get("art") or "bar"),
                             datum=str(body.get("datum") or ""), notiz=str(body.get("notiz") or ""), von=_von(request))


@app.post("/api/ofc/wallet/abholen")
async def ofc_wallet_abholen(request: Request):
    """TV1: Wallet-Links aus den HSV-Mails nachholen (nur lesend, bis 365 Tage); zugeordnet nur ueber die Ticketnummer."""
    _nur_ceo(request)
    body = await _json(request)
    from ...core.ofc_post import HSV_DOMAINS
    from ...core.ofc_wallet import wallet_anwenden
    p = _ofc_postfach()
    if not p.verfuegbar():
        return {"ok": False, "hinweis": "Postfach moin@ ist nicht eingerichtet."}
    try:
        tage = max(1, min(int(body.get("tage") or 365), 365))
        return wallet_anwenden(_ofc_store(), p.posteingang(tage=tage, nur=HSV_DOMAINS), von=_von(request)) | {"tage": tage}
    except Exception as exc:                                  # ohne Fehlertext (koennte Zugangsdaten enthalten)
        return {"ok": False, "hinweis": f"Postfach-Abruf fehlgeschlagen ({exc.__class__.__name__})."}


@app.get("/api/ofc/mitglieder/import/vorschau")
def ofc_mitglieder_import_vorschau(request: Request):
    """OFC_MITGLIEDER MV0: was aus der Google-Tabelle ins LUNA-Verzeichnis uebernommen wuerde, mit Konflikten -- schreibt nichts."""
    _nur_ceo(request)
    from ...core.ofc_verzeichnis import import_vorschau
    return import_vorschau(_ofc_tabelle_daten(), _ofc_store().stand())


@app.post("/api/ofc/mitglieder/import")
async def ofc_mitglieder_import(request: Request):
    """MV1: einmaliger Import ins LUNA-Verzeichnis (nur mit Bestaetigung; `behalten` = {Nummer: Zeile})."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Übernehmen braucht die Bestätigung."}
    from ...core.ofc_mitglieder import lesen
    from ...core.ofc_verzeichnis import import_anwenden
    try:
        daten = lesen(_google().auth, neu=True)
    except Exception as exc:                                  # ohne Fehlertext (koennte Kennungen enthalten)
        return {"ok": False, "hinweis": f"Mitgliederliste nicht lesbar ({exc.__class__.__name__})."}
    b = body.get("behalten") if isinstance(body.get("behalten"), dict) else {}
    return import_anwenden(_ofc_store(), daten, b, von=_von(request))


# -- OFC_PORTAL MP0a: Satzung in LUNA (Fassungen, Entwurf, Freigabe, PDF im HSVInside-Layout) -- nur CEO ----------------
def _ofc_satzung_ordner():
    return ROOT / "fanclub" / "satzung"


@app.get("/api/ofc/satzung")
def ofc_satzung(request: Request):
    _nur_ceo(request)
    from ...core.ofc_satzung import uebersicht
    return uebersicht(_ofc_store().stand()) | {"logo": (_ofc_satzung_ordner() / "logo.png").is_file()}


@app.get("/api/ofc/satzung/logo.png")
def ofc_satzung_logo(request: Request):
    _nur_ceo(request)
    p = _ofc_satzung_ordner() / "logo.png"
    if not p.is_file():
        raise HTTPException(status_code=404)
    return FileResponse(p, media_type="image/png")


@app.get("/api/ofc/satzung/{fid}/pdf")
def ofc_satzung_pdf(request: Request, fid: str):
    _nur_ceo(request)
    from ...core.ofc_satzung import pdf
    f = (_ofc_store().stand().get("satzung") or {}).get(fid)
    if not f:
        raise HTTPException(status_code=404)
    name = f"HSVInside-Satzung-{f.get('ausgabestand') or 'Entwurf'}.pdf"
    return Response(pdf(f, _ofc_satzung_ordner() / "logo.png"), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{name}"'})


@app.post("/api/ofc/satzung/import")
async def ofc_satzung_import(request: Request):
    """Erst-Import aus dem Text der bisherigen Satzungs-PDF (F1 gueltig, F2 Entwurf mit den Korrekturen)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Import braucht die Bestätigung."}
    from ...core.ofc_satzung import aus_text, importieren
    d = aus_text(str(body.get("text") or "")[:300000])
    return importieren(_ofc_store(), d, von=_von(request)) if d.get("ok") else d


@app.post("/api/ofc/satzung/logo")
async def ofc_satzung_logo_setzen(request: Request):
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Logo braucht die Bestätigung."}
    import base64
    try:
        daten = base64.b64decode(str(body.get("bild_base64") or "").split(",")[-1], validate=True)
    except Exception:
        return {"ok": False, "hinweis": "Bild nicht lesbar."}
    if len(daten) > 15_000_000:
        return {"ok": False, "hinweis": "Bild zu groß (höchstens 15 MB)."}
    from ...core.ofc_satzung import logo_speichern
    return logo_speichern(_ofc_satzung_ordner(), daten)


@app.post("/api/ofc/satzung/entwurf")
async def ofc_satzung_entwurf(request: Request):
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    from ...core.ofc_satzung import entwurf_anlegen
    return entwurf_anlegen(_ofc_store(), von=_von(request))


@app.post("/api/ofc/satzung/{fid}/paragraph")
async def ofc_satzung_paragraph(request: Request, fid: str):
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Ändern braucht die Bestätigung."}
    from ...core.ofc_satzung import paragraph_setzen
    try:
        nr = int(body.get("nr"))
    except (TypeError, ValueError):
        return {"ok": False, "hinweis": "Paragraf fehlt."}
    ab = body.get("absaetze") if isinstance(body.get("absaetze"), list) else []
    return paragraph_setzen(_ofc_store(), fid, nr, str(body.get("titel") or ""), [str(a) for a in ab], von=_von(request))


@app.post("/api/ofc/satzung/{fid}/freigeben")
async def ofc_satzung_freigeben(request: Request, fid: str):
    """CEO-Freigabe einer Fassung (Vorstandsbeschluss § 20) -- ab dann gilt sie; Ausgabestand = Datum."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Freigabe braucht die Bestätigung."}
    from ...core.ofc_satzung import freigeben
    return freigeben(_ofc_store(), fid, str(body.get("datum") or ""), von=_von(request))


@app.get("/api/ofc/verzeichnis")
def ofc_verzeichnis_liste(request: Request):
    """OFC_MITGLIEDER MV2: LUNA-Verzeichnis (Mitglieder, Anfragen, Archiv) mit Zahlen je Mitgliedschaft -- nur CEO, keine KI."""
    _nur_ceo(request)
    from ...core import ofc_zustellung
    from ...core.ofc_verzeichnis import uebersicht
    store = _ofc_store()
    u = uebersicht(store.stand())
    ofc_zustellung.markieren(u["personen"], ofc_zustellung.stand(store))   # Zustellfehler (CEO 2026-12-02)
    try:                                                                  # OFC_NACHRICHTEN N3: Zahl/neu je Person
        from ...core import ofc_nachrichten as on
        nach_stand = on._bis("", None)
        nach = on.uebersicht(on.NachrichtenStore(ROOT / "fanclub"))
    except Exception:
        nach, nach_stand = {}, ""
    return u | {"nachrichten_stand": nach_stand,
                "unzustellbar": sum(1 for p in u["personen"] if p.get("zustellung")), "nachrichten": nach}


@app.get("/api/ofc/verzeichnis/export.csv")
def ofc_verzeichnis_export(request: Request, ansicht: str = "mitglied"):
    """MV2: Export (CSV, Semikolon, UTF-8) -- Download im Browser des CEO."""
    _nur_ceo(request)
    from ...core.ofc_verzeichnis import export_csv
    a = ansicht if ansicht in ("mitglied", "anfrage", "archiv", "alle") else "mitglied"
    return Response(export_csv(_ofc_store().stand(), a), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="HSVInside-{a}.csv"', "Cache-Control": "no-store"})


@app.get("/api/ofc/verzeichnis/{pid}")
def ofc_verzeichnis_eintrag(request: Request, pid: str):
    """MV2: ein Eintrag mit Verlauf (wer, wann, welche Felder)."""
    _nur_ceo(request)
    from ...core.ofc_verzeichnis import verlauf
    st = _ofc_store()
    p = (st.stand().get("verzeichnis") or {}).get(pid)
    if not p:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Eintrag nicht gefunden")
    from ...core import ofc_zustellung
    ofc_zustellung.markieren([p], ofc_zustellung.stand(st))
    return {"ok": True, "person": p, "verlauf": verlauf(st, pid)}


@app.post("/api/ofc/verzeichnis/{pid}/zustellung_ok")
async def ofc_verzeichnis_zustellung_ok(request: Request, pid: str):
    """Zustellfehler von Hand zuruecksetzen (z. B. Postfach war nur voll)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    from ...core.ofc_zustellung import wieder_ok
    return wieder_ok(_ofc_store(), pid[:20], von=_von(request))


@app.post("/api/ofc/zustellung/pruefen")
async def ofc_zustellung_pruefen(request: Request):
    """Fehlermeldungen des Mailservers jetzt lesen (bis 60 Tage zurueck)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    from ...core.ofc_zustellung import lauf
    return await asyncio.to_thread(lauf, _ofc_store(), _ofc_postfach())


@app.get("/api/ofc/verzeichnis/{pid}/mitgliedschaft_mail")
def ofc_mitgliedschaft_mail_vorschau(request: Request, pid: str):
    """OFC_BEITRAGSLAUF B6: Vorschau der Benachrichtigung zum letzten Wechsel der Mitgliedschaft -- sendet nichts."""
    _nur_ceo(request)
    from ...core.ofc_mitgliedschaft_mail import vorschau
    return vorschau(_ofc_store(), pid, _ofc_mitglieder_daten())


@app.post("/api/ofc/verzeichnis/{pid}/mitgliedschaft_mail")
async def ofc_mitgliedschaft_mail_senden(request: Request, pid: str):
    """B6: Benachrichtigung senden -- nur CEO, nur mit Bestaetigung, je Aenderung einmal (`erneut` bewusst)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Senden braucht die Bestätigung."}
    pf = _ofc_postfach()
    if not pf.verfuegbar():
        return {"ok": False, "hinweis": "Postfach moin@ ist nicht eingerichtet."}
    from ...core.ofc_mitgliedschaft_mail import senden
    return senden(_ofc_store(), pf, pid, _ofc_mitglieder_daten(), erneut=body.get("erneut") is True, von=_von(request))


@app.post("/api/ofc/verzeichnis")
async def ofc_verzeichnis_speichern(request: Request):
    """MV2: Mitglied anlegen (ohne `id`) oder aendern -- nur mit Bestaetigung; Nummer eindeutig, E-Mail geprueft."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Speichern braucht die Bestätigung."}
    from ...core.ofc_verzeichnis import speichern
    felder = body.get("felder") if isinstance(body.get("felder"), dict) else {}
    return speichern(_ofc_store(), str(body.get("id") or ""), felder, von=_von(request))


@app.get("/api/ofc/verzeichnis/{pid}/willkommen")
def ofc_verzeichnis_willkommen(request: Request, pid: str, nummer: str = ""):
    """OFC_PORTAL MP3: Vorschau der Willkommensmail M3 (mit anteiligem erstem Beitrag) -- sendet nichts."""
    _nur_ceo(request)
    from datetime import date as _d
    from ...core.ofc_antrag import m3
    from ...core.ofc_verzeichnis import eintraege, naechste_nummer
    st = _ofc_store().stand()
    p = (st.get("verzeichnis") or {}).get(pid)
    if not p:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Eintrag nicht gefunden")
    nr = nummer.strip()[:20] or naechste_nummer([x.get("nummer") for x in eintraege(st)])
    from ...core.ofc_bereich import whatsapp
    betreff, text = m3(p, nr, _d.today(), whatsapp(st, p.get("mitgliedschaft") or ""))
    return {"ok": True, "an": p.get("email", ""), "betreff": betreff, "text": text}


@app.post("/api/ofc/verzeichnis/{pid}/{aktion}")
async def ofc_verzeichnis_aktion(request: Request, pid: str, aktion: str):
    """MV2: `aufnehmen` (Anfrage -> Mitglied), `kuendigen` (ins Archiv, keine Nachrichten mehr), `wieder` (aus dem Archiv)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    from ...core import ofc_verzeichnis as vz
    st, von = _ofc_store(), _von(request)
    if aktion == "aufnehmen":
        r = vz.aufnehmen(st, pid, nummer=str(body.get("nummer") or ""), mitgliedschaft=str(body.get("mitgliedschaft") or ""), von=von)
        if r.get("ok") and body.get("mail") is True:            # OFC_PORTAL MP3: Willkommensmail M3 (CEO-Klick)
            from ...core.ofc_antrag import willkommen_senden
            m = willkommen_senden(st, _ofc_postfach(), pid, _ofc_satzung_ordner() / "logo.png")
            r |= {"mail": m.get("ok"), "mail_hinweis": m.get("hinweis", "")}
        return r
    if aktion == "ablehnen":                                    # OFC_PORTAL MP3: ohne Begruendung, Mail M4 optional
        r = vz.ablehnen(st, pid, von=von)
        if r.get("ok") and body.get("mail") is True:
            from ...core.ofc_antrag import ablehnung_senden
            m = ablehnung_senden(st, _ofc_postfach(), pid)
            r |= {"mail": m.get("ok"), "mail_hinweis": m.get("hinweis", "")}
        return r
    if aktion == "kuendigen":
        return vz.kuendigen(st, pid, datum=str(body.get("datum") or ""), notiz=str(body.get("notiz") or ""), von=von)
    if aktion == "wieder":
        return vz.wieder_aufnehmen(st, pid, von=von)
    raise HTTPException(status.HTTP_404_NOT_FOUND, "Unbekannte Aktion")


@app.get("/api/ofc/mitglieder/abgleich")
def ofc_mitglieder_abgleich(request: Request):
    """MV1/MV3: Abgleich Google-Tabelle <-> LUNA-Verzeichnis (Abweichungen je Feld und Zeile)."""
    _nur_ceo(request)
    from ...core.ofc_verzeichnis import abgleich
    return abgleich(_ofc_tabelle_daten(), _ofc_store().stand())


@app.get("/api/ofc/mitglieder")
def ofc_mitglieder(request: Request, neu: int = 0):
    """OM: Mitgliederliste aus der geteilten Google-Forms-Tabelle -- nur lesend, nichts gespeichert, keine KI."""
    _nur_ceo(request)
    from ...core.ofc_mitglieder import lesen
    from ...core.ofc_verzeichnis import quelle
    if quelle(_ofc_store().stand()) == "luna":                 # MV3: Quelle ist LUNA
        return _ofc_mitglieder_daten() or {"ok": False, "hinweis": "LUNA-Verzeichnis nicht lesbar."}
    try:
        return lesen(_google().auth, neu=bool(neu))
    except Exception as exc:                                  # ohne Fehlertext (koennte Kennungen enthalten)
        return {"ok": False, "hinweis": f"Mitgliederliste nicht lesbar ({exc.__class__.__name__})."}


def _ofc_beitrag_jahr(jahr: int, neu: bool = False) -> dict:
    from datetime import date as _date
    from ...core.ofc_beitraege import jahr_stand
    from ...core.ofc_mitglieder import lesen
    if jahr and not 2020 <= jahr <= 2100:
        return {"ok": False, "hinweis": "Jahr ungültig."}
    try:
        from ...core.ofc_verzeichnis import quelle
        from ...core.ofc_beitragslauf import ergaenzen
        daten = _ofc_mitglieder_daten() if quelle(_ofc_store().stand()) == "luna" else lesen(_google().auth, neu=neu)
        st = _ofc_store().stand()
        return ergaenzen(st, jahr_stand(st, daten, jahr or _date.today().year), daten)   # B1: Zweck + Aufforderung
    except Exception as exc:                                  # ohne Fehlertext (koennte Kennungen enthalten)
        return {"ok": False, "hinweis": f"Mitgliederliste nicht lesbar ({exc.__class__.__name__})."}


@app.get("/api/ofc/beitraege")
def ofc_beitraege(request: Request, jahr: int = 0, neu: int = 0):
    """OFC-Kasse KA0/KA2: Soll, bezahlt, offen je Mitglied im Beitragsjahr -- Mitgliederliste nur lesend, keine KI."""
    _nur_ceo(request)
    return _ofc_beitrag_jahr(jahr, bool(neu))


@app.get("/api/ofc/beitraege/hinweis")
def ofc_beitraege_hinweis(request: Request):
    """KA2: ueberfaellige Beitraege des laufenden Jahres fuer den Hinweis im Reiter (E8: keine Nachricht)."""
    _nur_ceo(request)
    from ...core.ofc_beitraege import beitrag_hinweis
    return beitrag_hinweis(_ofc_store().stand(), _ofc_mitglieder_daten())


@app.post("/api/ofc/beitrag")
async def ofc_beitrag_setzen(request: Request):
    """KA2: Beitrag eines Mitglieds per Klick als bezahlt / erlassen markieren oder zuruecksetzen (nur mit Bestaetigung)."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    from ...core.ofc_beitraege import beitrag_setzen
    try:
        jahr = int(body.get("jahr") or 0)
    except (TypeError, ValueError):
        return {"ok": False, "hinweis": "Jahr ungültig."}
    return beitrag_setzen(_ofc_store(), str(body.get("nummer") or ""), jahr, str(body.get("status") or ""),
                          daten=_ofc_mitglieder_daten(), von=_von(request))


def _ofc_jahr(body: dict) -> int:
    try:
        j = int(body.get("jahr") or 0)
    except (TypeError, ValueError):
        return 0
    return j if 2020 <= j <= 2100 else 0


@app.get("/api/ofc/beitraege/aufforderung")
def ofc_aufforderung_vorschau(request: Request, jahr: int = 0, nummer: str = "", art: str = "aufforderung"):
    """OFC_BEITRAGSLAUF B2/B4: Vorschau der Zahlungsaufforderung bzw. (`art=erinnerung`) der Erinnerung -- sendet nichts."""
    _nur_ceo(request)
    from ...core.ofc_beitragslauf import KONF, vorschau
    if not 2020 <= jahr <= 2100 or art not in KONF:
        return {"ok": False, "hinweis": "Jahr oder Art ungültig."}
    return vorschau(_ofc_store(), _ofc_mitglieder_daten(), jahr, str(nummer or ""), art)


@app.post("/api/ofc/beitraege/aufforderung/{aktion}")
async def ofc_aufforderung(request: Request, aktion: str):
    """B2/B4/B5: `test` (an moin@), `start` (alle bereiten, Zahl muss passen; Aufforderung oder Kuendigung), `stopp`,
    `einzeln` (nummer, erneut), `automatik` (Erinnerung) -- je `art`; nur CEO, nur mit Bestaetigung."""
    _nur_ceo(request)
    body = await _json(request)
    if body.get("bestaetigt") is not True:
        return {"ok": False, "hinweis": "Braucht die Bestätigung."}
    from ...core import ofc_beitragslauf as bl
    jahr = _ofc_jahr(body)
    if not jahr:
        return {"ok": False, "hinweis": "Jahr ungültig."}
    art = str(body.get("art") or bl.ART)
    if art not in bl.KONF:
        return {"ok": False, "hinweis": "Art unbekannt."}
    if aktion == "stopp":
        return bl.anhalten(_ofc_store(), jahr, von=_von(request), art=art)
    if aktion == "automatik":                                     # B4: Notbremse fuer die Erinnerung am 08.01.
        return bl.automatik_setzen(_ofc_store(), jahr, body.get("an") is True, von=_von(request))
    if aktion == "start" and art == bl.ERINNERUNG:
        return {"ok": False, "hinweis": "Die Erinnerung startet automatisch am 08.01."}
    if aktion not in ("test", "start", "einzeln"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unbekannt")
    pf = _ofc_postfach()
    if not pf.verfuegbar():
        return {"ok": False, "hinweis": "Postfach moin@ ist nicht eingerichtet."}
    daten = _ofc_mitglieder_daten()
    if daten is None:
        return {"ok": False, "hinweis": "Mitgliederliste nicht lesbar."}
    if aktion == "test":
        return bl.testmail(_ofc_store(), pf, daten, jahr, str(body.get("nummer") or ""), von=_von(request), art=art)
    if aktion == "start":
        try:
            anzahl = int(body.get("anzahl"))
        except (TypeError, ValueError):
            return {"ok": False, "hinweis": "Anzahl fehlt."}
        return bl.starten(_ofc_store(), pf, daten, jahr, anzahl, von=_von(request), art=art)
    if art == bl.ERINNERUNG:
        return {"ok": False, "hinweis": "Erinnerungen gehen nur automatisch raus."}
    return bl.einzeln(_ofc_store(), pf, daten, jahr, str(body.get("nummer") or ""), erneut=body.get("erneut") is True and art == bl.ART,
                      von=_von(request), art=art)


@app.get("/api/ofc/beitraege/export.csv")
def ofc_beitraege_csv(request: Request, jahr: int = 0):
    _nur_ceo(request)
    from ...core.ofc_beitraege import export_csv
    j = _ofc_beitrag_jahr(jahr)
    if not j.get("ok"):
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, j.get("hinweis") or "nicht lesbar")
    return Response(export_csv(j), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="hsvinside-beitraege-{j["jahr"]}.csv"', "Cache-Control": "no-store"})


@app.get("/api/ofc/beitraege/export.pdf")
def ofc_beitraege_pdf(request: Request, jahr: int = 0):
    _nur_ceo(request)
    from ...core.ofc_beitraege import export_pdf
    j = _ofc_beitrag_jahr(jahr)
    if not j.get("ok"):
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, j.get("hinweis") or "nicht lesbar")
    return Response(export_pdf(j), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="hsvinside-beitraege-{j["jahr"]}.pdf"', "Cache-Control": "no-store"})


@app.get("/api/ofc/analyse/ordner")
def ofc_analyse_ordner(request: Request):
    """O0 Dry-Run: Spielordner der Saison auf der NAS -- Zahlen je Spiel, keine Namen, nichts gespeichert."""
    _nur_ceo(request)
    from ...core.ofc import ordner_analyse
    return ordner_analyse()


@app.get("/api/anbieter")
def anbieter_liste(request: Request, bereich: str = ""):
    """VORSCHLAGSPAUSE_ANBIETER P2: alle externen Anbieter/Datenquellen mit Zweck, Stand und Kostenhinweis --
    nur Schluessel-NAMEN, nie Werte. Investment-Kachel (`bereich=Investment`) fuer das Modul invest, sonst Administration."""
    from ...governance.dienste_register import anbieter
    u = getattr(request.state, "user", None) or _ceo_user()
    if not (hat_modul(u, "administration") or (bereich == "Investment" and hat_modul(u, "invest"))):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "nur fuer den CEO")
    liste = [a for a in anbieter(_google_secrets()) if not bereich or a["bereich"] == bereich]
    out = {"anbieter": liste, "eingerichtet": sum(a["stand"] == "eingerichtet" for a in liste),
           "kann_kosten": sum(a["kann_kosten"] and a["stand"] == "eingerichtet" for a in liste)}
    if hat_modul(u, "finanzen"):                                       # P3: Abo und Einzelkosten getrennt (nur Finanzen)
        from datetime import date as _date
        from ...core.anbieter_kosten import kosten
        bh = kunden_store.bh
        k = kosten(bh.eintraege(), {f["nummer"]: f.get("name", "") for f in kunden_store.firmen()}, liste,
                   heute=_date.fromisoformat(jetzt_iso()[:10]))
        out["kosten"] = k
    return out


@app.get("/api/investment/pause")
def investment_pause():
    """VORSCHLAGSPAUSE P1: Stand des Schalters (seit, von wem, wie viele Vorschlaege unterdrueckt)."""
    return inv_store.pause_info()


@app.get("/api/settings")
def settings_get():
    return JSONResponse(inv_store.settings())


@app.post("/api/settings")
async def settings_set(request: Request):
    body = await _json(request)
    roh = body.get("settings") if isinstance(body.get("settings"), dict) else body
    from ...investment.store import SETTINGS_DEFAULTS
    werte, fehler = {}, {}
    for k, v in (roh or {}).items():
        if k not in SETTINGS_DEFAULTS:
            continue
        try:
            werte[k] = _coerce_setting(k, v)
        except (TypeError, ValueError):
            fehler[k] = v
    if werte:
        inv_store.set_settings(werte)
        _changelog("CEO", "Einstellungen geaendert: " + ", ".join(sorted(werte)), "CEO ueber LUNA-OS", "settings")
    return JSONResponse({"ok": not fehler, "gespeichert": sorted(werte), "fehler": fehler,
                         "settings": inv_store.settings()})


@app.get("/api/lagebild")
def lagebild():
    ctx = _ctx_cached()
    ins = ctx.insights if (ctx is not None and getattr(ctx, "insights", None)) else insights_intern
    try:
        return {"daten": ins.daten(), "text": ins.lagebild()}
    except Exception as exc:
        return {"daten": insights_intern.daten(), "text": insights_intern.lagebild(),
                "hinweis": str(exc)[:120]}


@app.get("/api/events")
async def events(request: Request):
    async def gen():
        letzte = None
        while True:
            if await request.is_disconnected():
                break
            jetzt = _mtimes()
            if jetzt != letzte:
                letzte = jetzt
                yield "event: update\ndata: {}\n\n"
            else:
                yield ": ping\n\n"
            await asyncio.sleep(2)
    return StreamingResponse(gen(), media_type="text/event-stream")


async def _json(request: Request):
    try:
        return await request.json()
    except Exception:
        return {}


app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    """Lunas Gesicht als Browser-Icon (auch fuer Aufrufe ohne <link>, z. B. PDF-Ansicht)."""
    return FileResponse(STATIC / "favicon.ico", media_type="image/x-icon")
