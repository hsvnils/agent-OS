"""Telegram-Bot (Long-Polling): Text- + Sprachnachrichten an den Head of Agents.

Start (nach GATE, Token in orchestrator/.env):
    python -m orchestrator.channels.telegram.bot

Sicherheit: bedient nur die autorisierte Chat-ID (TELEGRAM_ALLOWED_CHAT_ID). Ist keine gesetzt, antwortet
der Bot mit der Chat-ID, damit der CEO sie eintragen kann -- er fuehrt dann NICHTS aus.
"""
from __future__ import annotations

import json
import re
import sys
import time
import threading
import tomllib
import urllib.parse
import urllib.request
import uuid
from datetime import datetime            # modulweit: main() braucht es im Zustellblock (siehe _tz_berlin)
from functools import partial
from pathlib import Path

from ...core.hintergrund import hintergrund_modus   # Etappe 4: Nacht-Jobs ueber das Backoffice
from ...core.telegram_format import fuer_telegram
from ...core.eingangsbelege import BELEG_ABSENDER_STANDARD   # eigene Postfaecher (inkl. rechnung@)

ROOT = Path(__file__).resolve().parents[3]
API = "https://api.telegram.org"


def _load_config() -> dict:
    with open(ROOT / "orchestrator" / "config.toml", "rb") as fh:
        return tomllib.load(fh)


def _load_secrets() -> dict:
    env = ROOT / "orchestrator" / ".env"
    out: dict[str, str] = {}
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def _build_ctx(cfg: dict, secrets: dict):
    """Live-HoA-Werkzeugkontext (Opus-Backend, Gedaechtnis, Antraege, Execution-Engine)."""
    from ...core.antraege import Antraege
    from ...core.entwicklungs_roadmap import EntwicklungsRoadmap
    from ...core.backends import FallbackBackend
    from ...core.claude_api import ClaudeApiBackend
    from ...core.execution import ExecutionEngine
    from ...core import execution_live as live
    from ...core.hoa import HeadOfAgents
    from ...core.hoa_tools import ToolContext
    from ...core.memory import Memory
    from ...core.subagents import load_all_subagents
    from ...governance.ceo_gate_hook import CeoGate
    from ...governance.changelog_tool import append_changelog
    from ...observability.logging import Logger

    from ...governance.leak_guard import is_redactable_secret
    secret_values = [v for v in secrets.values() if is_redactable_secret(v)]
    # Fachagenten-Backend: Claude direkt ueber die API (CLAUDE_AKTIV C3, statt Claude-Kommandozeile -- ~3x guenstiger),
    # Ausweich lokal/Gemini/OpenAI bei Anthropic-Sperre/Limit.
    from ...core.auftraege import AuftragStore
    backend = FallbackBackend(
        ClaudeApiBackend(cfg["models"], cfg["effort"], api_key=(secrets.get("ANTHROPIC_API_KEY") or "").strip()),
        fallbacks=_fallbacks(secrets, cfg, bereich="fachagenten"),
        backoffice=AuftragStore(ROOT / "backoffice" / "log.jsonl", secrets=secret_values))   # Etappe 4, nur Hintergrund
    # Antrag adc5: zentrales Aktivitaetsprotokoll. Der Changelog-Callback ist die zentrale Engstelle
    # (Antrags-Lebenszyklus, Execution, Charta) -- jeder Changelog-Eintrag wird zusaetzlich strukturiert
    # ins Protokoll geschrieben, ohne jeden Agenten einzeln zu instrumentieren.
    from ...core.aktivitaet import Aktivitaet
    aktivitaet = Aktivitaet(ROOT / "aktivitaet" / "log.jsonl", secrets=secret_values)
    _md_changelog = partial(append_changelog, ROOT / cfg["governance"]["changelog_file"])

    def changelog(actor, was, warum="", betroffen=""):
        _md_changelog(actor, was, warum, betroffen)
        try:
            aktivitaet.log(actor, was, kategorie="governance", detail=warum, bezug=betroffen)
        except Exception:
            pass

    mem_cfg = cfg.get("memory", {})
    memory = Memory(ROOT / mem_cfg.get("path", "orchestrator/memory/log.jsonl"),
                    secrets=secret_values, recall_limit=mem_cfg.get("recall_limit", 5)) \
        if mem_cfg.get("enabled", True) else None
    core = HeadOfAgents(backend, load_all_subagents(), gate=CeoGate(), leak_secrets=secret_values,
                        changelog=changelog, logger=Logger(), memory=memory)
    entwicklungs_roadmap = EntwicklungsRoadmap(ROOT / "entwicklung" / "roadmap.jsonl",
                                               secrets=secret_values, changelog=changelog)
    antraege = Antraege(ROOT / "antraege" / "log.jsonl", secrets=secret_values, changelog=changelog,
                        on_freigabe=entwicklungs_roadmap.aufnehmen)
    engine = ExecutionEngine(
        antraege, make_workspace=live.real_make_workspace(
            ROOT, snapshot=secrets.get("EXECUTION_AUTO_SNAPSHOT", "").strip() in ("1", "true", "yes")),
        run_agent=live.real_run_agent(model=cfg.get("voice", {}).get("exec_model", "claude-opus-4-8")),
        run_tests=live.real_run_tests(), diff=live.real_diff(),
        secrets=secret_values, changelog=changelog,
    )
    # Phase 8: Web-Research aus denselben .env-Secrets bauen (nicht os.environ -- die App
    # injiziert .env nicht in die Prozess-Umgebung). Ohne Keys -> Fall-B-Hinweis (CEO-Tor).
    from ...governance.web_research import WebResearch
    from ...core.research_tickets import ResearchTickets
    from ...governance.google_workspace import GoogleAuth, GoogleWorkspace
    web = WebResearch.from_env(env=secrets, secrets=secret_values)
    research = ResearchTickets(ROOT / "research" / "log.jsonl", secrets=secret_values, changelog=changelog)
    # Phase 11: Google Workspace aus denselben .env-Secrets. Ohne OAuth-Credentials -> Fall-B (CEO-Tor).
    # GOOGLE_CALENDAR_DEFAULT_ATTENDEE wird bei jedem Termin automatisch eingeladen (z. B. private iCloud).
    google = GoogleWorkspace(GoogleAuth.from_env(env=secrets),
                             standard_einladung=secrets.get("GOOGLE_CALENDAR_DEFAULT_ATTENDEE", ""),
                             zeitzone=secrets.get("GOOGLE_CALENDAR_TIMEZONE", "Europe/Berlin"),
                             kalender_id=secrets.get("GOOGLE_CALENDAR_ID", ""),
                             lese_kalender=secrets.get("GOOGLE_CALENDAR_LESEN", ""))
    google.konto_adresse = secrets.get("GOOGLE_ACCOUNT_EMAIL", "")
    # Proaktiver Notifier (Outbox) -- LUNA/Watcher melden sich unaufgefordert beim CEO.
    from ...core.notifications import Notifications
    notifications = Notifications(ROOT / "notifications" / "log.jsonl", secrets=secret_values)
    # Phase 23<->21: Web-Recherche meldet Prompt-Injection-Verdacht an CISO/Security (web wurde oben gebaut).
    web.notify = notifications.enqueue
    # Phase 12: 24/7-Watcher (kostenlos). GitHub-Token optional (Rate-Limit); Hintergrund-LLM aus.
    from ...core.scheduler import WatchScheduler, WatchStore
    from ...governance.github_watch import GitHubWatch
    watch = WatchScheduler(WatchStore(ROOT / "watch" / "log.jsonl", secrets=secret_values),
                           github=GitHubWatch(env=secrets), web=web, research=research,
                           notify=notifications.enqueue, google=google, secrets=secret_values)
    # Briefings/Agenda (manuelle Punkte).
    from ...core.briefing import Agenda
    from ...core.kosten import KostenStore
    agenda = Agenda(ROOT / "agenda" / "log.jsonl", secrets=secret_values)
    kosten = KostenStore(ROOT / "finance" / "kosten-log.jsonl", secrets=secret_values)
    # Finance 2.5: Token/Kosten JE AGENT erfassen -- der Backend-Callback bucht Subagenten-Aufrufe
    # (SDK-Pfad + OpenAI-Fallback) mit ihrem agent_key in den KostenStore. Fehler nie durchreichen.
    def _kosten_sink(agent_key, modell, in_tok, out_tok, usd):
        try:
            kosten.record(quelle="agent", agent=agent_key, modell=modell,
                          input_tokens=in_tok, output_tokens=out_tok, kosten_usd=usd)
        except Exception:
            pass
    backend.on_usage = _kosten_sink
    if getattr(backend, "primary", None) is not None:
        backend.primary.on_usage = _kosten_sink
    # Second Brain (Wissensbasis) + proaktive Tages-Insights (Lagebild).
    from ...core.brain import Brain
    from ...core.insights import Insights
    brain = Brain(ROOT / "brain" / "log.jsonl", secrets=secret_values)
    from ...core.trajektorien import TrajektorienStore
    trajektorien = TrajektorienStore(ROOT / "trajektorien" / "log.jsonl", secrets=secret_values)
    from ...core.social_kit import SocialStore
    social = SocialStore(ROOT / "social" / "log.jsonl", secrets=secret_values)
    insights = Insights(antraege=antraege, research=research, agenda=agenda, google=google,
                        secrets=secret_values)
    # Investment-Abteilung (CIO, advisory) -- Marktdaten via Capability, Alerts ueber den Notifier.
    from ...investment.broker import AlpacaPaperBroker
    from ...investment.engine import InvestmentEngine
    from ...investment.providers import MarketData
    from ...investment.store import InvestmentStore
    # GATE C: Paper-Broker (Alpaca). Inert ohne Keys; paper-Modus aktivieren + jede Order = CEO-Tor.
    _paper_broker = AlpacaPaperBroker(secrets.get("ALPACA_API_KEY", ""), secrets.get("ALPACA_API_SECRET", ""))
    investment = InvestmentEngine(
        MarketData(secrets=secrets), InvestmentStore(ROOT / "investment" / "log.jsonl", secrets=secret_values),
        notify=notifications.enqueue, brain=brain.merken, broker=_paper_broker)
    from ...core.crm import CrmStore
    from ...core.crm_projection import SupabaseCrmProjection
    from ...governance.supabase import SupabaseAuth, SupabaseClient
    _sb_auth = SupabaseAuth.from_env(secrets)
    _crm_proj = SupabaseCrmProjection(SupabaseClient(_sb_auth)) if _sb_auth.verfuegbar() else None
    crm = CrmStore(ROOT / "crm" / "log.jsonl", secrets=secret_values, changelog=changelog, projektor=_crm_proj,
                   notify=notifications.enqueue)
    from ...investment.approvals import ApprovalStore
    approvals = ApprovalStore(ROOT / "approvals" / "log.jsonl", secrets=secret_values)
    from ...core.agenten_profil import AgentenNutzung
    from ...core.auftraege import AuftragStore
    backoffice = AuftragStore(ROOT / "backoffice" / "log.jsonl", secrets=secret_values)
    return ToolContext(core=core, antraege=antraege, engine=engine,
                       finance_dir=ROOT / "finance", repo_root=ROOT, leak_secrets=secret_values,
                       web=web, research=research, google=google, watch=watch,
                       notifications=notifications, agenda=agenda, secret_dict=secrets,
                       kosten=kosten, aktivitaet=aktivitaet, visuals=[],
                       brain=brain, insights=insights, investment=investment, crm=crm,
                       trajektorien=trajektorien, social=social, approvals=approvals,
                       backoffice=backoffice, agenten_nutzung=AgentenNutzung(ROOT / "agenten_nutzung" / "log.jsonl")), secret_values


def _api(token: str, method: str, params: dict, timeout: int = 60) -> dict:
    url = f"{API}/bot{token}/{method}"
    data = urllib.parse.urlencode(params).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=timeout) as r:
            return json.loads(r.read())
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _reel_store():
    from ...core.reel_store import ReelStore
    return ReelStore(ROOT / "reel_freigabe" / "log.jsonl")


_REEL_THREAD: dict = {}
_OFC_BEW: dict = {"zuletzt": 0.0}


def _ofc_bewegungen(token: str, chat_id) -> None:
    """OFC_KASSE KA7: neue PayPal-Bewegungen des Fanclubs mit Knoepfen erfragen bzw. automatisch Gebuchtes melden
    (hoechstens einmal je Minute; der Fanclub-Speicher liegt im Repo, die Web-App erfasst die Mails)."""
    if time.time() - _OFC_BEW["zuletzt"] < 60:
        return
    _OFC_BEW["zuletzt"] = time.time()
    try:
        from ...core.ofc_bewegung import frage, meldung, zu_fragen, zu_melden
        from ...core.ofc_store import OfcStore
        store = OfcStore(ROOT / "fanclub")
        st = store.stand()
        for b in zu_fragen(st)[:5]:
            text, kb = frage(st, b)
            r = _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(text),
                                            "reply_markup": json.dumps({"inline_keyboard": kb})})
            if (r or {}).get("ok"):
                store.erfassen("ofc_bewegung", {"id": b["id"], "gefragt": True}, von="telegram")
        for b in zu_melden(st)[:5]:
            r = _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(meldung(b))})
            if (r or {}).get("ok"):
                store.erfassen("ofc_bewegung", {"id": b["id"], "gemeldet": True}, von="telegram")
    except Exception as exc:
        print(f"[ofc-bewegung] {exc}", flush=True)


def _reels_anbieten(token: str, chat_id) -> None:
    """Neu eingereichte Reels als Video mit „✅ Freigeben“/„❌ Ablehnen“ schicken (CEO 2026-12-03). Upload im
    eigenen Thread, damit die Abfrageschleife nicht haengt; je Zeitpunkt hoechstens ein Lauf."""
    t = _REEL_THREAD.get("t")
    if t is not None and t.is_alive():
        return

    def lauf():
        try:
            from ...core.reel_telegram import anbieten, video_felder

            def senden(tok, chat, video, text, kb, dauer):
                return _send_document(tok, chat, video.name, video.read_bytes(), text, methode="sendVideo",
                                      feldname="video", content_type="video/mp4",
                                      extra=video_felder(kb, dauer), timeout=180)
            def bild_senden(tok, chat, bild, text):          # W3: Kontaktbogen nach dem Video
                return _send_document(tok, chat, bild.name, bild.read_bytes(), text, methode="sendPhoto",
                                      feldname="photo", content_type="image/jpeg", timeout=60)

            def melden(text):                                # BF-133: kein stiller Ausfall nach dem letzten Versuch
                _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(text)})
            ids = anbieten(_reel_store(), token, str(chat_id), senden=senden, bild_senden=bild_senden, melden=melden)
            if ids:
                print(f"[reel] per Telegram angeboten: {ids}", flush=True)
        except Exception as exc:
            print(f"[reel] Anbieten: {exc}", flush=True)

    _REEL_THREAD["t"] = threading.Thread(target=lauf, daemon=True, name="reel-telegram")
    _REEL_THREAD["t"].start()


def _reel_posten_im_hintergrund(token: str, chat_id, rid: str, ctx) -> None:
    """Nach „✅ Freigeben“: Facebook-Upload im Thread, Ergebnis als Nachricht."""
    def lauf():
        try:
            from ...core.reel_posten import posten
            res = posten(_reel_store(), rid, ctx.secret_dict or {})
            msg = (f"📤 Reel auf Facebook gepostet (video_id {res.get('video_id')})." if res.get("ok") else
                   f"⚠️ Posten fehlgeschlagen: {res.get('fehler') or 'unbekannt'} – in LUNA-OS (Reels) erneut versuchen.")
        except Exception as exc:
            msg = f"⚠️ Posten fehlgeschlagen: {str(exc)[:150]}"
        _api(token, "sendMessage", {"chat_id": chat_id, "text": msg})

    threading.Thread(target=lauf, daemon=True, name="reel-posten").start()


def _send_approval(token: str, chat_id, apv: dict) -> dict:
    """Schickt eine Freigabe mit Inline-Keyboard (Ja / Nein / Andere Summe). Klick kommt als callback_query."""
    kb = {"inline_keyboard": [[{"text": "✅ Ja", "callback_data": f"apv:{apv['id']}:yes"},
                               {"text": "❌ Nein", "callback_data": f"apv:{apv['id']}:no"}],
                              [{"text": "✏️ Andere Summe", "callback_data": f"apv:{apv['id']}:amt"}]]}
    return _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(apv.get("frage", "Freigabe?")),
                                       "reply_markup": json.dumps(kb)})


def _deliver_approvals(token: str, chat_id, ctx) -> None:
    """Stellt offene, noch nicht gesendete 1-Tap-Freigaben als Buttons zu (sofort, ohne auf den Poll zu warten)."""
    if not chat_id or getattr(ctx, "approvals", None) is None:
        return
    try:
        for a in ctx.approvals.pending_unsent()[:5]:
            if _send_approval(token, chat_id, a).get("ok"):
                ctx.approvals.mark_sent(a["id"])
    except Exception as exc:
        print(f"[approval] Zustell-Fehler: {exc}", flush=True)


def _inv_pausiert(ctx) -> bool:
    """VORSCHLAGSPAUSE P1: Sind Investment-Vorschlaege systemweit pausiert? (Fehler -> nicht pausiert.)"""
    eng = getattr(ctx, "investment", None)
    try:
        return bool(eng is not None and eng.store.vorschlaege_pausiert())
    except Exception:
        return False


def _auto_freigabe(ctx, quelle: str, payload: dict, frage: str):
    """Automatisch erzeugte Investment-Freigabe anlegen -- waehrend der Vorschlagspause nur protokollieren.
    (Vom CEO selbst angestossene Freigaben, z. B. „Andere Summe“, laufen weiter direkt ueber `approvals.add`.)"""
    if _inv_pausiert(ctx):
        try:
            ctx.investment.store.unterdrueckt_add(quelle, frage)
        except Exception:
            pass
        return None
    return ctx.approvals.add("paper_order", payload, frage=frage)


def _parse_betrag(text: str) -> float:
    """Zieht einen USD-Betrag aus einer Nachricht (z. B. '50', '50 USD', '50,5')."""
    import re
    m = re.search(r"(\d+(?:[.,]\d+)?)", text or "")
    return float(m.group(1).replace(",", ".")) if m else 0.0


def _neue_paper_freigabe(ctx, eng, params: dict, betrag_usd: float):
    """Legt eine neue Paper-Order-Freigabe fuer einen USD-Betrag an (Kurs frisch geholt). -> Freigabe-ID | None."""
    symbol = params.get("symbol")
    asset = params.get("asset", "aktie")
    side = params.get("side", "buy")
    preis_vorgabe = None
    if asset == "krypto":
        alp, usd = eng.krypto_usd(symbol)
        if not alp or usd <= 0:
            return None
        symbol, preis_vorgabe = alp, usd
    preis = _autonomie_f(preis_vorgabe if preis_vorgabe is not None else (eng._aktueller_preis(symbol, asset) or 0))
    if preis <= 0:
        return None
    qty = round(betrag_usd / preis, 6)
    if qty <= 0:
        return None
    frage = f"Paper-{'Kauf' if side == 'buy' else 'Verkauf'}: {qty:g} {symbol} (~{round(betrag_usd, 2)} USD). Ausfuehren?"
    payload = {"symbol": symbol, "qty": qty, "side": side, "asset": asset}
    if preis_vorgabe is not None:
        payload["preis"] = preis_vorgabe
    return ctx.approvals.add("paper_order", payload, frage=frage)


def _approval_ausfuehren(ctx, apv: dict) -> str:
    """Fuehrt die bei 'Ja' hinterlegte Aktion aus und liefert eine kurze Ergebnis-Zeile."""
    typ = apv.get("typ")
    p = apv.get("payload") or {}
    if typ == "paper_order":
        eng = getattr(ctx, "investment", None)
        if eng is None:
            return "Investment-Abteilung nicht verfuegbar."
        r = eng.paper_order(p.get("symbol", ""), p.get("qty", 0), p.get("side", "buy"),
                            asset=p.get("asset", "aktie"), bestaetigt=True, preis=p.get("preis"))
        if r.get("ok"):
            return f"Paper-Order platziert: {p.get('side')} {p.get('qty'):g} {p.get('symbol')} (~{r.get('geschaetzter_wert')} USD)."
        return "Order nicht ausgefuehrt: " + str(r.get("grund") or r.get("hinweis") or "unbekannt")
    return "Unbekannter Freigabe-Typ."


def _send_document(token: str, chat_id, dateiname: str, inhalt: bytes, caption: str = "", *,
                   methode: str = "sendDocument", feldname: str = "document", content_type: str = "image/svg+xml",
                   extra: dict | None = None, timeout: int = 30) -> dict:
    """Sendet eine Datei (z. B. SVG-Visualisierung, Phase 14) per multipart/form-data. Seit 2026-12-03 auch fuer
    Reels (`methode="sendVideo"`, `feldname="video"`, `extra` z. B. width/height/reply_markup) -- gleiche
    Telegram-Schnittstelle, keine neue."""
    boundary = "----luna" + uuid.uuid4().hex
    parts: list[bytes] = []

    def feld(name: str, wert: str):
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n"
                     f"{wert}\r\n".encode())

    feld("chat_id", str(chat_id))
    if caption:
        feld("caption", caption[:1000])
    for k, v in (extra or {}).items():
        feld(k, v if isinstance(v, str) else json.dumps(v))
    parts.append((f"--{boundary}\r\nContent-Disposition: form-data; name=\"{feldname}\"; "
                  f"filename=\"{dateiname}\"\r\nContent-Type: {content_type}\r\n\r\n").encode())
    parts.append(inhalt if isinstance(inhalt, bytes) else str(inhalt).encode())
    parts.append(f"\r\n--{boundary}--\r\n".encode())
    body = b"".join(parts)
    req = urllib.request.Request(f"{API}/bot{token}/{methode}", data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _download_voice(token: str, file_id: str) -> bytes | None:
    info = _api(token, "getFile", {"file_id": file_id}, timeout=30)
    path = (info.get("result") or {}).get("file_path")
    if not path:
        return None
    try:
        with urllib.request.urlopen(f"{API}/file/bot{token}/{path}", timeout=30) as r:
            return r.read()
    except Exception:
        return None


def _transcribe(audio: bytes, deepgram_key: str, language: str = "de") -> str:
    url = f"https://api.deepgram.com/v1/listen?model=nova-2&language={language}&smart_format=true"
    req = urllib.request.Request(url, data=audio, method="POST",
                                 headers={"Authorization": f"Token {deepgram_key}",
                                          "Content-Type": "audio/ogg"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.loads(r.read())
        return d["results"]["channels"][0]["alternatives"][0]["transcript"]
    except Exception as exc:                       # JARVIS J1: Fehler nie als Text an LUNA weitergeben
        print(f"[sprache] Deepgram-Fehler: {str(exc)[:160]}", flush=True)
        return ""


def _send_audio(token: str, chat_id, dateiname: str, inhalt: bytes, *, titel: str = "", caption: str = "") -> dict:
    """JARVIS J2: MP3 als Audio-Nachricht (Telegram sendAudio, multipart/form-data)."""
    boundary = "----luna" + uuid.uuid4().hex
    parts: list[bytes] = []
    for name, wert in (("chat_id", str(chat_id)), ("title", titel), ("performer", "LUNA"), ("caption", caption[:1000])):
        if wert:
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{wert}\r\n".encode())
    parts.append((f"--{boundary}\r\nContent-Disposition: form-data; name=\"audio\"; filename=\"{dateiname}\"\r\n"
                  "Content-Type: audio/mpeg\r\n\r\n").encode())
    parts += [inhalt, f"\r\n--{boundary}--\r\n".encode()]
    req = urllib.request.Request(f"{API}/bot{token}/sendAudio", data=b"".join(parts),
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _start_watch_loop(watch, interval_hours: float, *, maintenance=None, notify=None) -> None:
    """Phase 12: kostenloser 24/7-Hintergrund-Tick (GitHub jeden Lauf; Fachbereiche rundenweise) +
    IT-Self-Maintenance-Check je Lauf.

    Daemon-Thread -- macht NUR freie Datenarbeit (keine Token). Fehler werden geloggt UND proaktiv gemeldet.
    """
    import itertools
    import threading
    import time

    from ...core.watch_config import DEPARTMENT_WATCH
    if watch is None:
        return
    depts = list(DEPARTMENT_WATCH.keys())

    def loop():
        rot = itertools.cycle(depts) if depts else None
        time.sleep(20)  # Start nicht blockieren
        while True:
            try:
                if not watch.store.paused():         # Notbremse respektieren
                    watch.github_tick()              # kostenlos (GitHub-API)
                    if rot is not None:
                        watch.dept_tick(next(rot))    # je Tick EINE Abteilung -> Brave-Gratis-Quota schonen
                if maintenance is not None:           # IT-Healthcheck (kostenlos) -- meldet Probleme selbst
                    maintenance.lauf()
            except Exception as exc:                 # nie den Bot mitreissen -- aber proaktiv melden
                print(f"[watch] Tick-Fehler: {exc}", flush=True)
                if notify is not None:
                    try:
                        notify(f"Fehler im Hintergrund-Loop: {str(exc)[:200]}",
                               abteilung="IT/Self-Maintenance", kategorie="fehler", quelle="watch-loop")
                    except Exception:
                        pass
            time.sleep(max(0.1, interval_hours) * 3600)

    threading.Thread(target=loop, daemon=True, name="watch-loop").start()


def _start_selfdev_loop(ctx, secrets) -> None:
    """Geplanter Selbst-Entwicklungs-Loop: 1x pro Woche 04:00 (DE, Wochentag `SELF_DEV_WOCHENTAG`, Standard Montag)
    EIN Bereich -> Antrag -> Freigabe-Push; Dubletten bestehender Antraege werden nicht eingereicht.

    Nur aktiv mit SELF_DEV_ENABLED=1 (CEO-Freigabe der laufenden Token-Kosten); respektiert die Notbremse.
    """
    import itertools
    import threading
    import time
    from datetime import datetime

    if (secrets.get("SELF_DEV_ENABLED", "").strip().lower() not in ("1", "true", "yes", "on")
            or ctx.watch is None):
        return
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("Europe/Berlin")
    except Exception:
        tz = None
    from ...core.self_development import SelfDevelopment, selfdev_wochentag
    from ...core.watch_config import DEPARTMENT_WATCH
    wochentag = selfdev_wochentag(secrets.get("SELF_DEV_WOCHENTAG"))   # woechentlich statt taeglich (2026-09-29)
    sd = SelfDevelopment(ctx.core, web=ctx.web, watch=ctx.watch, antraege=ctx.antraege,
                         notify=ctx.notifications.enqueue, secrets=ctx.leak_secrets, enabled=True)
    depts = itertools.cycle(list(DEPARTMENT_WATCH.keys()))

    def loop():
        time.sleep(45)
        while True:
            try:
                jetzt = datetime.now(tz) if tz else datetime.now()
                datum = jetzt.strftime("%Y-%m-%d")
                if (jetzt.hour == 4 and jetzt.weekday() == wochentag      # 04:00 (Backoffice-Nachtfenster, 2026-09-27)
                        and not ctx.agenda.briefing_gesendet("selfdev", datum) and not ctx.watch.store.paused()):
                    # Abwechselnd: gerade Kalenderwochen = interne Luecken-/Mandatsanalyse (proaktive Vorschlaege aus
                    # dem System), ungerade = externe Web-Entwicklungen.
                    modus = "intern" if jetzt.isocalendar()[1] % 2 == 0 else "extern"   # im Wochenwechsel
                    with hintergrund_modus():                     # lokal ueber das Backoffice, Meldung ins Briefing
                        sd.vorschlag_fuer(next(depts), modus=modus)   # erzeugt Antrag + Freigabe-Push
                    ctx.agenda.markiere_briefing("selfdev", datum)
            except Exception as exc:
                print(f"[selfdev] Fehler: {exc}", flush=True)
            time.sleep(300)

    threading.Thread(target=loop, daemon=True, name="selfdev-loop").start()


def _start_security_loop(ctx, secrets) -> None:
    """Phase 21: taeglicher Sicherheits-Audit (CISO-Ausbau) -- 1x taeglich 04:00 (DE), L1 (nur melden).

    Kostenlos/regelbasiert (kein LLM). Nur aktiv mit SECURITY_AUDIT_ENABLED=1; respektiert die Notbremse.
    Keine autonome Aenderung -- Befunde gehen als Meldung an den CEO (Antrag nur on-demand ueber das Tool).
    """
    import subprocess
    import threading
    import time
    from datetime import datetime

    if secrets.get("SECURITY_AUDIT_ENABLED", "").strip().lower() not in ("1", "true", "yes", "on") \
            or ctx.agenda is None:
        return
    from ...core.security_agent import SecurityAgent
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("Europe/Berlin")
    except Exception:
        tz = None

    def _run(cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=90, cwd=str(ROOT)).stdout
        except Exception:
            return ""

    def loop():
        time.sleep(90)
        while True:
            try:
                jetzt = datetime.now(tz) if tz else datetime.now()
                datum = jetzt.strftime("%Y-%m-%d")
                if jetzt.hour == 4 and not ctx.agenda.briefing_gesendet("security-audit", datum) \
                        and (ctx.watch is None or not ctx.watch.store.paused()):
                    SecurityAgent(repo_root=ROOT, env=secrets, secrets=ctx.leak_secrets, run=_run,
                                  notify=ctx.notifications.enqueue).lauf(als_antrag=False)
                    ctx.agenda.markiere_briefing("security-audit", datum)
            except Exception as exc:
                print(f"[security] Fehler: {exc}", flush=True)
            time.sleep(300)

    threading.Thread(target=loop, daemon=True, name="security-loop").start()


def _skill_werkstatt():
    from ...core.skill_werkstatt import Werkstatt
    return Werkstatt(ROOT / "skills_werkstatt", ROOT / "skills_eigen", ROOT)


def skill_lauf(token, chat_id, secrets, *, backoffice, jetzt=None, taeglich: bool = False, monatlich: bool = False,
               github=None, nutzung=None, trajektorien=None) -> dict:
    """SKILL_WERKSTATT: Werkstatt-Schritte (immer), Luecken (`taeglich`), Skill-Radar (`monatlich`). Meldet nur, was eine
    Entscheidung braucht. Fremde Skills werden nie geladen -- nur Name/Kurzbeschreibung/Sterne."""
    from datetime import datetime as _dt, timedelta as _td
    from ...core import skill_werkstatt as sw
    jetzt = jetzt or _dt.now()
    ts = jetzt.isoformat(timespec="seconds")
    w = _skill_werkstatt()
    senden = (lambda text: _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(text)})) if chat_id else (lambda t: None)
    out = {"radar": 0, "radar_abgerufen": 0, "ideen": 0, "meldungen": 0, "verbesserungen": 0}
    if monatlich:
        if github is None:
            from ...governance.github_watch import GitHubWatch
            github = GitHubWatch(secrets)
        repos = []
        for thema in sw.GITHUB_THEMEN:
            repos += github.trending(thema, min_stars=20, aktiv_seit_tage=365, max_results=30)
        out["radar_abgerufen"] = len(repos)
        neu = w.radar_merken(repos, ts) if repos else []
        out["radar"] = len(neu)
        if neu:
            senden(sw.radar_bericht(neu))
    if taeglich:
        if nutzung is None:
            from ...core.agenten_profil import AgentenNutzung
            nutzung = AgentenNutzung(ROOT / "agenten_nutzung" / "log.jsonl").zaehlen(jetzt - _td(days=30))
        if trajektorien is None:
            from ...core.trajektorien import TrajektorienStore
            trajektorien = TrajektorienStore(ROOT / "trajektorien" / "log.jsonl").list(500)
        ideen = sw.luecken(w, nutzung=nutzung, trajektorien=trajektorien, jetzt=ts)
        out["ideen"] = len(ideen)
        if ideen:
            senden(f"🛠 {len(ideen)} neue Skill-Idee(n) in der Werkstatt: " + "; ".join(f"{sw.ABTEILUNGEN[i['abteilung']]} – {i['titel']}"
                   for i in ideen[:4]) + ". In LUNA-OS → Skill-Werkstatt mit „Entwurf bauen“ starten.")
    if backoffice is not None:
        for e in sw.verbesserungen_anstossen(w, jetzt=ts):        # S4: Verbesserungen laufen ohne Klick an (kostenlos, lokal)
            sw.entwurf_starten(w, backoffice, e["id"])
            out["verbesserungen"] += 1
        for m in sw.tick(w, backoffice, jetzt=ts):
            senden(m)
            out["meldungen"] += 1
    return out


def _start_skill_loop(ctx, secrets, token, chat_id) -> None:
    """SKILL_WERKSTATT: alle 10 min Werkstatt-Schritte, taeglich ab 08:00 Luecken, monatlich das Skill-Radar.
    Aus mit SKILL_WERKSTATT=0; Notbremse gilt."""
    import threading
    import time
    from datetime import datetime
    if str(secrets.get("SKILL_WERKSTATT", "1")).strip().lower() in ("0", "false", "aus", "off", "nein") or ctx.agenda is None:
        return
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("Europe/Berlin")
    except Exception:
        tz = None

    def loop():
        time.sleep(240)
        while True:
            try:
                jetzt = datetime.now(tz) if tz else datetime.now()
                datum = jetzt.strftime("%Y-%m-%d")
                taeglich = jetzt.hour >= 8 and not ctx.agenda.briefing_gesendet("skill-luecken", datum)
                monat = jetzt.strftime("%Y-%m")
                monatlich = jetzt.hour >= 8 and not ctx.agenda.briefing_gesendet("skill-radar", monat)
                if ctx.watch is None or not ctx.watch.store.paused():
                    o = skill_lauf(token, chat_id, secrets, backoffice=getattr(ctx, "backoffice", None),
                                   jetzt=jetzt.replace(tzinfo=None), taeglich=taeglich, monatlich=monatlich)
                    if taeglich:
                        ctx.agenda.markiere_briefing("skill-luecken", datum)
                    if monatlich and o.get("radar_abgerufen"):   # BF-71: leere GitHub-Antwort -> spaeter erneut versuchen
                        ctx.agenda.markiere_briefing("skill-radar", monat)
            except Exception as exc:
                print(f"[skills] Fehler: {exc.__class__.__name__}: {exc}", flush=True)
            time.sleep(600)

    threading.Thread(target=loop, daemon=True, name="skill-loop").start()


def _modell_radar():
    from ...core.modell_radar import Radar
    return Radar(ROOT / "radar")


def _nutzung_30_tage() -> dict:
    """Token je Modell der letzten 30 Tage aus dem Kostenlog (fuer den Kostenvoranschlag)."""
    from datetime import datetime as _dt, timedelta as _td
    from ...core.kosten import KostenStore
    grenze = (_dt.now() - _td(days=30)).isoformat()
    out: dict = {}
    for e in KostenStore(ROOT / "finance" / "kosten-log.jsonl")._events():
        if str(e.get("ts", "")) >= grenze and e.get("modell"):
            d = out.setdefault(e["modell"], {"in": 0, "out": 0})
            d["in"] += int(e.get("in") or 0)
            d["out"] += int(e.get("out") or 0)
    return out


def radar_lauf(token, chat_id, secrets, *, antraege=None, jetzt=None, taeglich: bool = True, abruf=None, suche=None,
               cfg=None, backoffice=None) -> dict:
    """MODELL_RADAR R1-R3: taeglich Hersteller-News (🔴 sofort) und Artificial Analysis (Vorschlaege als Antrag, nie
    automatisch wechseln); montags ab 09:00 der Wochenbericht. Nur lesen, kein LLM."""
    from datetime import datetime as _dt
    from ...core import modell_radar as mr
    jetzt = jetzt or _dt.now()
    unsere = mr.genutzte_modelle(cfg if cfg is not None else _load_config(), secrets)
    r = _modell_radar()
    out = {"rot": 0, "vorschlaege": 0, "bericht": False}
    senden = (lambda text: _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(text)})) if chat_id else (lambda t: None)
    if taeglich:
        if suche is None:                                         # NETZ_AGENT Q3: Suche nur ueber den Netz-Agenten
            from ...core.netz_auftraege import such_funktion
            suche = such_funktion(anzahl=5, felder=("titel", "url", "auszug"))
        rot = mr.lauf_news(r, unsere, jetzt=jetzt, abruf=abruf or mr.abrufen, suche=suche)
        out["rot"] = len(rot)
        if rot:
            senden(mr.meldung_rot(rot))
        schluessel = (secrets.get("ARTIFICIALANALYSIS_API_KEY") or "").strip()
        if schluessel:
            try:
                neu = mr.lauf_aa(r, unsere, schluessel=schluessel, jetzt=jetzt, abruf=abruf or mr.abrufen)
            except Exception as exc:
                r.fehler_merken("artificialanalysis", f"{exc.__class__.__name__}: {exc}", jetzt.isoformat(timespec="seconds"))
                neu = []
            nutzung = _nutzung_30_tage() if neu else {}
            for v in neu[:3]:                                   # hoechstens 3 neue Antraege je Tag
                titel, text = mr.vorschlag_text(v, nutzung.get(v["modell"]))
                if antraege is not None:
                    antraege.stellen(titel, text, von="Researcher (Modell-Radar)", kategorie="modell", betroffen=v["einsatz"])
            out["vorschlaege"] = len(neu[:3])
            if neu:
                senden(f"🧭 Modell-Radar: {len(neu[:3])} Vorschlag/Vorschläge zum Modellwechsel liegt/liegen als Antrag bereit "
                       f"(LUNA-OS → Freigaben). Nichts wird automatisch umgestellt. {mr.AA_QUELLE}")
        lokal = next((u["modell"] for u in unsere if u["einsatz"].startswith("Lokal")), "")
        if lokal:                                               # R4: bessere lokale Modelle (Ollama-Bibliothek + AA)
            try:
                liste = mr.lies_ollama((abruf or mr.abrufen)(mr.OLLAMA_BIBLIOTHEK))
                r._schreiben("ollama.json", {"ts": jetzt.isoformat(timespec="seconds"), "liste": liste})
                r.erfolg_merken("ollama", len(liste), jetzt.isoformat(timespec="seconds"))
                k = mr.lokale_kandidaten(lokal, liste, (r.aa() or {}).get("modelle") or [],
                                         max_b=float(secrets.get("LOCAL_LLM_MAX_B") or 0) or None)
                for v in k["vorschlaege"]:
                    if r.vorschlag_neu({"einsatz": "Lokal (MACO470)", "modell": lokal, "neu": {"slug": v["modell"], "name": v["modell"]},
                                        "regel": "lokal"}, jetzt.isoformat(timespec="seconds")):
                        titel, text = mr.lokal_vorschlag_text(lokal, v)
                        if antraege is not None:
                            antraege.stellen(titel, text, von="Researcher (Modell-Radar)", kategorie="modell", betroffen="Lokal (MACO470)")
                        senden(f"🧭 {titel} – Antrag liegt bereit, Probelauf in LUNA-OS → Modell-Radar.")
                        out["vorschlaege"] += 1
            except Exception as exc:
                r.fehler_merken("ollama", f"{exc.__class__.__name__}: {exc}", jetzt.isoformat(timespec="seconds"))
        ids = {q["id"] for q in mr.QUELLEN} | {"ollama"} | ({"artificialanalysis"} if schluessel else set())
        aus = r.ausfaelle(jetzt, ids=ids)                          # BF-97: mehrtaegiger Ausfall -> einmal melden
        if aus:
            senden(mr.meldung_ausfall(aus))
        out["ausfaelle"] = len(aus)
    if backoffice is not None:                                  # R4: Probelaeufe altes gegen neues lokales Modell
        for m in mr.LokalTests(r).tick(backoffice):
            senden(m)
    items = r.wochenbericht_faellig(jetzt)
    if items is not None:
        offen = len([a for a in (antraege.list("eingereicht") if antraege is not None else []) if a.get("kategorie") == "modell"])
        senden(mr.wochenbericht_text(items, offen))
        r.wochenbericht_erledigt(jetzt)
        out["bericht"] = True
    return out


def _start_radar_loop(ctx, secrets, token, chat_id) -> None:
    """MODELL_RADAR: taeglich ab 07:00 einmal, Wochenbericht montags ab 09:00. Aus mit MODELL_RADAR=0; Notbremse gilt."""
    import threading
    import time
    from datetime import datetime
    if str(secrets.get("MODELL_RADAR", "1")).strip().lower() in ("0", "false", "aus", "off", "nein") or ctx.agenda is None:
        return
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("Europe/Berlin")
    except Exception:
        tz = None

    def loop():
        time.sleep(180)
        while True:
            try:
                jetzt = datetime.now(tz) if tz else datetime.now()
                datum = jetzt.strftime("%Y-%m-%d")
                taeglich = jetzt.hour >= 7 and not ctx.agenda.briefing_gesendet("modell-radar", datum)
                if (ctx.watch is None or not ctx.watch.store.paused()):
                    radar_lauf(token, chat_id, secrets, antraege=ctx.antraege, jetzt=jetzt.replace(tzinfo=None), taeglich=taeglich,
                               backoffice=getattr(ctx, "backoffice", None))
                    if taeglich:
                        ctx.agenda.markiere_briefing("modell-radar", datum)
            except Exception as exc:
                print(f"[radar] Fehler: {exc.__class__.__name__}: {exc}", flush=True)
            time.sleep(600)

    threading.Thread(target=loop, daemon=True, name="radar-loop").start()


def _netzwerk_wache():
    from ...core.netzwerk import Wache
    return Wache(ROOT / "netzwerk")


def netzwerk_lauf(token, chat_id, secrets, *, taeglich: bool, jetzt=None, fritz=None, dsm=None) -> dict:
    """NETZWERK_WACHE N1-N3: ein Lauf -- Fritz!Box immer, NAS + Aussensicht nur `taeglich`. Nur lesen; Meldungen nur
    bei neuen Befunden (warn/alarm) und neuen Geraeten (mit Knoepfen). Gibt eine kurze Zusammenfassung zurueck."""
    from datetime import datetime as _dt
    from ...core import netzwerk as nw
    e = nw.einstellungen(secrets)
    jetzt = jetzt or _dt.now()
    w = _netzwerk_wache()
    texte, wan_ip, neu, bestand = [], "", [], None
    if e["fritz"] or fritz is not None:
        fritz = fritz or nw.FritzBox(e["fritz_url"], secrets["FRITZBOX_USER"], secrets["FRITZBOX_PASSWORD"])
        try:
            r = nw.lauf_fritz(w, fritz, ports_soll=e["ports_soll"], jetzt=jetzt)
            texte += r["meldungen"]
            wan_ip, neu, bestand = r["wan_ip"], r["neue_geraete"], r["bestand"]
        except nw.NurLesen:
            raise
        except Exception as exc:
            texte += [m for m in nw._melden(w.befunde_merken("fritz", [nw._b("fritz-nicht-erreichbar", "warn", "Fritz!Box",
                      f"Fritz!Box nicht abfragbar ({exc.__class__.__name__}) – Konto/Passwort prüfen.")], jetzt.isoformat(timespec="seconds")))]
    if taeglich:
        if not wan_ip:
            wan_ip = (((w.zustand().get("bereiche") or {}).get("fritz") or {}).get("roh") or {}).get("internet", {}) or {}
            wan_ip = wan_ip.get("ip", "") if isinstance(wan_ip, dict) else ""
        if dsm is None and e["dsm"]:
            dsm = nw.Dsm(e["dsm_url"], secrets["DSM_USER"], secrets["DSM_PASSWORD"])
        texte += nw.lauf_taeglich(w, dsm=dsm, host=e["host"], zert_adresse=e["zert_adresse"], wan_ip=wan_ip, jetzt=jetzt)
    if bestand is not None:
        texte.insert(0, f"🛡 Netzwerk-Wache aktiv: {bestand} Geräte als Bestand übernommen – bitte in LUNA-OS unter "
                        "LUNA & System → 🛡 Netzwerk kurz durchsehen.")
    if chat_id:
        if texte:
            _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram("\n".join(texte))})
        for g in neu:
            k = nw.mac_kurz(g["mac"])
            kb = {"inline_keyboard": [[{"text": "✅ Kenne ich", "callback_data": f"nwg:{k}:ok"},
                                       {"text": "❓ Kenne ich nicht", "callback_data": f"nwg:{k}:no"}]]}
            _api(token, "sendMessage", {"chat_id": chat_id, "reply_markup": json.dumps(kb), "text": fuer_telegram(nw.geraet_text(g))})
    return {"meldungen": texte, "neue_geraete": len(neu)}


def _netzwerk_klick(token, chat_id, data: str, mid) -> str:
    """Callback „nwg:<MAC ohne :>:ok|no“ -- Geraet als bekannt bzw. unbekannt markieren (nichts an der Fritz!Box)."""
    _, mac, op = data.split(":", 2)
    try:
        g = _netzwerk_wache().geraet_setzen(mac, bekannt=(op == "ok"))
    except KeyError:
        return "Gibt es nicht mehr."
    text = (f"✅ {g.get('name') or g['mac']} als bekannt gemerkt. Umbenennen in LUNA-OS → 🛡 Netzwerk." if op == "ok" else
            f"❓ {g.get('name') or g['mac']} bleibt als unbekannt markiert. Wenn es nicht zu dir gehört: in der Fritz!Box unter "
            "Heimnetz → Netzwerk das Gerät sperren und ggf. das WLAN-Passwort ändern.")
    _api(token, "editMessageText", {"chat_id": chat_id, "message_id": mid, "text": fuer_telegram(text),
                                    "reply_markup": json.dumps({"inline_keyboard": []})})
    return "OK"


def _start_netzwerk_loop(ctx, secrets, token, chat_id) -> None:
    """NETZWERK_WACHE: alle 15 min Fritz!Box, taeglich 06:00 NAS + Zertifikat/DDNS. Nur mit NETZWERK_WACHE=1;
    respektiert die Notbremse. Kostenlos, regelbasiert, nur lesen."""
    import threading
    import time
    from datetime import datetime
    from ...core.netzwerk import einstellungen
    if not einstellungen(secrets)["aktiv"] or ctx.agenda is None:
        return
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("Europe/Berlin")
    except Exception:
        tz = None

    def loop():
        time.sleep(120)
        letzter = 0.0
        while True:
            try:
                jetzt = datetime.now(tz) if tz else datetime.now()
                datum = jetzt.strftime("%Y-%m-%d")
                taeglich = jetzt.hour >= 6 and not ctx.agenda.briefing_gesendet("netzwerk-taeglich", datum)
                if (time.time() - letzter >= 900 or taeglich) and (ctx.watch is None or not ctx.watch.store.paused()):
                    letzter = time.time()
                    netzwerk_lauf(token, chat_id, secrets, taeglich=taeglich, jetzt=jetzt.replace(tzinfo=None))
                    if taeglich:
                        ctx.agenda.markiere_briefing("netzwerk-taeglich", datum)
            except Exception as exc:
                print(f"[netzwerk] Fehler: {exc.__class__.__name__}: {exc}", flush=True)
            time.sleep(60)

    threading.Thread(target=loop, daemon=True, name="netzwerk-loop").start()


_BELEG_MAILS_GESEHEN: set = set()      # Mail-IDs ohne verwertbaren Anhang nicht bei jedem Poll neu laden
_AKTE_MAILS_GESEHEN: set = set()   # Etappe 24: in diesem Prozess schon gepruefte Mail-IDs
_ZEIT_KM_WARTET: dict = {}         # Etappe 25: chat_id -> Zeit-ID, deren Kilometer als naechste Nachricht kommen
_AKQ_WARTET: dict = {}             # PARTNERLISTE P2: Kurz-ID -> {idee | vorschlaege} bis zum Knopfdruck
_ZEIT_NACHTRAG: dict = {}          # ZEITERFASSUNG_GRUND Z2: Kurz-ID -> erkannte Zeit (gespeichert erst nach ✅)
_ZEIT_TAET_WARTET: dict = {}       # PROJEKTZEITEN Z1: chat_id -> Zeit-ID, deren Taetigkeit als naechste Nachricht kommt


def _zeiterfassung():
    """Etappe 25: Zeiterfassung (nur intern) mit Aufträgen, OSM-Routen und Firmenadresse als Start."""
    from ...core.angebote import AngebotStore
    from ...core.beauftragung import AuftragBuch
    from ...core.buchhaltung import Buchhaltung
    from ...core.kunden import KundenStore
    from ...core.routen import Routen
    from ...core.zeiterfassung import Zeiterfassung
    bh = Buchhaltung(ROOT / "buchhaltung")
    ks = KundenStore(bh)
    try:
        fd = json.loads((bh.dir / "firmendaten.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        fd = {}
    heim = " ".join(x for x in (fd.get("strasse"), fd.get("plz"), fd.get("ort")) if x)
    return Zeiterfassung(bh, ks, auftraege=AuftragBuch(bh, ks, AngebotStore(bh, ks)), routen=Routen(bh.dir / "geocache.json"),
                         heimadresse=heim)


def _zeit_km_frage(token, chat_id, z, zid: str, adresse: str = "") -> None:
    """Nach dem Stopp: Kilometer-Vorschlag (OSM, Hin + Rueck) mit ✅ / ✏️ / 🚫 -- gebucht wird nur nach Tipp."""
    from ...core.beleg_pdf import eur as _eur
    try:
        v = z.km_vorschlag(zid, adresse)
    except Exception:
        v = {"km": None, "adresse": adresse}
    if v.get("km"):
        kb = {"inline_keyboard": [[{"text": f"✅ {v['km']} km erfassen", "callback_data": f"zkm:{zid}:{v['km']}:y"}],
                                  [{"text": "✏️ Andere km/Adresse", "callback_data": f"zkm:{zid}:0:a"},
                                   {"text": "🚫 Keine Fahrt", "callback_data": f"zkm:{zid}:0:n"}]]}
        _api(token, "sendMessage", {"chat_id": chat_id, "reply_markup": json.dumps(kb), "text": fuer_telegram(
            f"🚗 Fahrt: {v['km']} km Hin + Rück zu {v['adresse']} → kalkulatorisch {_eur(v['betrag_cent'])} (0,30 €/km, "
            "keine Buchung). Erfassen?")})
    else:
        _ZEIT_KM_WARTET[str(chat_id)] = zid
        _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(
            "🚗 Wie viele Kilometer bist du gefahren (Hin + Rück)? Antworte z. B. „42 km“ – oder schick die Adresse des "
            "Drehs, dann rechne ich. „0 km“ = keine Fahrt.")})


def _zeit_nachtrag_weiter(token, chat_id, key: str, z, mid=None) -> None:
    """Z2: fehlt Auftrag oder Grund, per Knopf fragen; sonst Zusammenfassung mit ✅ Eintragen / ❌ Abbrechen."""
    from ...core.zeiterfassung import nachtrag_text
    n = _ZEIT_NACHTRAG.get(key)
    if not n:
        return
    kb: list = []
    if not n.get("auftrag") and not n.get("firma"):
        auftr = [a for a in (z.auftraege.liste() if z.auftraege else []) if a["status"] == "beauftragt"
                 and (not n.get("wahl") or a["firma"] == n["wahl"])][:8]
        if not auftr:
            _ZEIT_NACHTRAG.pop(key, None)
            text = "Es gibt keinen laufenden Auftrag – bitte in LUNA-OS nachtragen."
        else:
            text = f"⏱ {nachtrag_text(n)}\nFür welchen Auftrag?"
            kb = [[{"text": f"{a['nummer']} · {(z.kunden.firma(a['firma']) or {}).get('name', a['firma'])[:24]}",
                    "callback_data": f"ztn:{key}:a:{a['nummer']}"}] for a in auftr]
    elif not n.get("arbeit"):
        text = f"⏱ {nachtrag_text(n, _ztn_ziel(n, z))}\nWofür war die Zeit? (Sonstiges bitte in LUNA-OS)"
        kb = [[{"text": t, "callback_data": f"ztn:{key}:g:{k}"}] for k, t in ZEIT_ARBEIT_KNOEPFE.items()]
    else:
        text = f"⏱ Nachtragen: {nachtrag_text(n, _ztn_ziel(n, z))}\nEintragen?"
        kb = [[{"text": "✅ Eintragen", "callback_data": f"ztn:{key}:ok"}]]
    if kb:
        kb.append([{"text": "❌ Abbrechen", "callback_data": f"ztn:{key}:no"}])
    p = {"chat_id": chat_id, "text": fuer_telegram(text), "reply_markup": json.dumps({"inline_keyboard": kb})}
    _api(token, "editMessageText" if mid else "sendMessage", p | ({"message_id": mid} if mid else {}))


def _ztn_ziel(n: dict, z) -> str:
    name = (z.kunden.firma(n.get("firma") or "") or {}).get("name", n.get("firma") or "")
    return " · ".join(x for x in (n.get("auftrag"), name) if x)


def _zeit_nachtrag_klick(token, chat_id, data: str, mid) -> str:
    """Callback „ztn:<id>:a:<AB>|g:<grund>|ok|no“ -> Antworttext fuer die Callback-Bestaetigung."""
    teile = data.split(":")
    key, op = teile[1], teile[2]
    n = _ZEIT_NACHTRAG.get(key)
    if not n:
        return "Schon erledigt."
    z = _zeiterfassung()
    if op == "no":
        _ZEIT_NACHTRAG.pop(key, None)
        _api(token, "editMessageText", {"chat_id": chat_id, "message_id": mid, "text": "Nicht nachgetragen.",
                                        "reply_markup": json.dumps({"inline_keyboard": []})})
        return "Abgebrochen"
    if op == "a":
        a = z.auftraege.auftrag(teile[3]) if z.auftraege else None
        n |= {"auftrag": a["nummer"], "firma": a["firma"]} if a else {}
    elif op == "g":
        n["arbeit"] = teile[3]
    elif op == "ok":
        _ZEIT_NACHTRAG.pop(key, None)
        try:
            r = z.eintragen(auftrag=n.get("auftrag") or "", firma=n.get("firma") or "", datum=n["datum"],
                            von_uhr=n.get("von_uhr") or "", bis_uhr=n.get("bis_uhr") or "", minuten=n.get("minuten"),
                            arbeit=n.get("arbeit") or "", arbeit_pflicht=True, quelle="Telegram", von="Telegram:CEO")
            from ...core.zeiterfassung import dauer_text, nachtrag_text
            text = f"✅ Nachgetragen: {nachtrag_text(n, _ztn_ziel(n, z))} ({dauer_text(r['minuten'])})"
        except (ValueError, KeyError) as exc:
            text = f"⚠️ Nicht nachgetragen: {str(exc).strip(chr(39))}"
        _api(token, "editMessageText", {"chat_id": chat_id, "message_id": mid, "text": fuer_telegram(text),
                                        "reply_markup": json.dumps({"inline_keyboard": []})})
        return "OK"
    _zeit_nachtrag_weiter(token, chat_id, key, z, mid)
    return "OK"


def _ideen():
    from ...core.akquise import IdeenStore
    return IdeenStore(ROOT / "akquise")


def _akquise_idee(token, chat_id, erkannt: dict, trotz: bool = False) -> None:
    """P2: Idee anlegen und mit ↩️ Rückgängig / 🔎 Daten suchen bestaetigen; bei Dublette erst nachfragen."""
    from ...core.akquise import ARTEN
    from ...core.kunden import DubletteFehler, KundenStore
    from ...core.buchhaltung import Buchhaltung
    try:
        kunden = KundenStore(Buchhaltung(ROOT / "buchhaltung")) if (ROOT / "buchhaltung" / "log.jsonl").exists() else None
        x = _ideen().anlegen(erkannt, quelle="Telegram", von="Telegram:CEO", kunden=kunden, trotz_dublette=trotz)
    except DubletteFehler as exc:
        key = uuid.uuid4().hex[:6]
        _AKQ_WARTET[key] = {"idee": erkannt}
        kb = {"inline_keyboard": [[{"text": "Trotzdem merken", "callback_data": f"akq:{key}:trotz"},
                                   {"text": "❌ Nein", "callback_data": f"akq:{key}:no"}]]}
        _api(token, "sendMessage", {"chat_id": chat_id, "reply_markup": json.dumps(kb), "text": fuer_telegram(f"💡 {exc}")})
        return
    except ValueError as exc:
        _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(f"⚠️ {exc}")})
        return
    kb = {"inline_keyboard": [[{"text": "🔎 Daten suchen", "callback_data": f"akq:{x['id']}:such"},
                               {"text": "↩️ Rückgängig", "callback_data": f"akq:{x['id']}:del"}]]}
    _api(token, "sendMessage", {"chat_id": chat_id, "reply_markup": json.dumps(kb), "text": fuer_telegram(
        f"💡 Gemerkt: {x['name']} ({ARTEN[x['art']]})" + (f" – {x['notiz']}" if x["notiz"] else "")
        + "\nIn LUNA-OS unter Kunden → 💡 Ideen.")})


def _akquise_klick(token, chat_id, data: str, mid) -> str:
    """Callback „akq:<id|key>:del|such|ueb|trotz|no“."""
    _, ref, op = data.split(":", 2)
    fertig = lambda text: _api(token, "editMessageText", {"chat_id": chat_id, "message_id": mid, "text": fuer_telegram(text),
                                                           "reply_markup": json.dumps({"inline_keyboard": []})})
    st = _ideen()
    if op in ("trotz", "no"):
        w = _AKQ_WARTET.pop(ref, None)
        if not w:
            return "Schon erledigt."
        if op == "trotz":
            fertig("OK – lege sie trotzdem an.")
            _akquise_idee(token, chat_id, w["idee"], trotz=True)
        else:
            fertig("Nicht gemerkt.")
        return "OK"
    x = st.get(ref)
    if not x:
        return "Gibt es nicht mehr."
    if op == "del":
        st.loeschen(ref)
        fertig(f"↩️ {x['name']} wieder entfernt.")
        return "Entfernt"
    if op == "such":
        from ...core.firmendaten import FirmenRecherche
        from ...core.netz_auftraege import such_funktion             # NETZ_AGENT Q3
        suche = such_funktion(anzahl=8)
        r = FirmenRecherche(None, suche=suche).fuer_idee(x["name"], x.get("web") or "")
        v = r["vorschlaege"]
        if not v:
            fertig(f"🔎 {x['name']}: {r['hinweis'] or 'nichts gefunden'}.")
            return "Nichts gefunden"
        _AKQ_WARTET[ref] = {"vorschlaege": v}
        zeilen = "\n".join(f"• {k}: {w}" for k, w in v.items())
        kb = {"inline_keyboard": [[{"text": "✅ Übernehmen", "callback_data": f"akq:{ref}:ueb"},
                                   {"text": "Verwerfen", "callback_data": f"akq:{ref}:weg"}]]}
        _api(token, "editMessageText", {"chat_id": chat_id, "message_id": mid, "reply_markup": json.dumps(kb),
                                        "text": fuer_telegram(f"🔎 {x['name']} – gefunden:\n{zeilen}")})
        return "Gefunden"
    if op in ("ueb", "weg"):
        w = _AKQ_WARTET.pop(ref, None) or {}
        if op == "ueb" and w.get("vorschlaege"):
            v = w["vorschlaege"]
            st.aendern(ref, {k: v[k] for k in ("web", "ort", "mail") if v.get(k) and not x.get(k)}
                       | ({"notiz": (x["notiz"] + "\n" if x["notiz"] else "") + f"Tel. {v['telefon']}"} if v.get("telefon") else {}))
            fertig(f"✅ Daten zu {x['name']} übernommen.")
        else:
            fertig("Verworfen.")
        return "OK"
    return "?"


ZEIT_ARBEIT_KNOEPFE = {"dreh": "🎬 Dreharbeiten", "post": "✂️ Postproduktion & Schnitt", "konzept": "💬 Konzept & Abstimmung"}


def _zeit_taet_frage(token, chat_id, z, zid: str) -> None:
    """Nach dem Stopp den Grund fragen (ZEITERFASSUNG_GRUND Z1: feste Gruende; „Sonstiges“ -> kurzer Text)."""
    kb = {"inline_keyboard": [[{"text": t, "callback_data": f"ztt:{zid}:{k}"}] for k, t in ZEIT_ARBEIT_KNOEPFE.items()]
          + [[{"text": "✏️ Sonstiges …", "callback_data": f"ztt:{zid}:s"}, {"text": "Überspringen", "callback_data": f"ztt:{zid}:n"}]]}
    _api(token, "sendMessage", {"chat_id": chat_id, "reply_markup": json.dumps(kb),
                                "text": "🛠 Wofür war die Zeit? (kommt in den Stundenzettel)"})


_PO_FOTO_WARTET: dict = {}         # PROJEKTBERICHT P2: chat_id -> Posting-ID, zu dem die naechsten Fotos gehoeren
_PO_FOTO_OFFEN: dict = {}          # chat_id -> [(bytes, name)] Fotos ohne Zuordnung (warten auf die Posting-Wahl)
_PO_AUSLESEN: dict = {}            # chat_id -> Posting-IDs mit neuen Fotos (gesammelt ausgelesen, Alben = 1 Antwort)
_PO_VORSCHLAG: dict = {}           # Posting-ID -> von Gemini erkannte Werte (gespeichert erst nach ✅)


def _postings():
    from ...core.angebote import AngebotStore
    from ...core.beauftragung import AuftragBuch
    from ...core.buchhaltung import Buchhaltung
    from ...core.kunden import KundenStore
    from ...core.postings import Postings
    bh = Buchhaltung(ROOT / "buchhaltung")
    ks = KundenStore(bh)
    return Postings(bh, AuftragBuch(bh, ks, AngebotStore(bh, ks)), ROOT / "lieferungen")


_VK_WARTET: dict = {}              # KONTAKTE K1: Schluessel -> {v, bild, name, caption} (wartet auf den Knopf)


def _vk_foto(token, chat_id, foto: dict, name: str, caption: str, secrets: dict) -> bool:
    """K1: Foto als Visitenkarte lesen -> Vorschau mit Knoepfen. False = keine Visitenkarte (weiter wie bisher)."""
    import uuid
    from ...core import visitenkarte as vk
    from ...core.buchhaltung import Buchhaltung
    from ...core.claude_api import cloud_client, kosten_protokoll, modell as _modell
    from ...core.kosten import KostenStore
    from ...core.kunden import KundenStore
    daten = _download_voice(token, foto["file_id"])
    if not daten:
        return False
    cl, anb = cloud_client(secrets, protokoll=kosten_protokoll(KostenStore(ROOT / "finance" / "kosten-log.jsonl"),
                                                               "visitenkarte"))
    karte = vk.lesen(daten, name, client=cl, modell=_modell(anb, "schnell") if cl else "", ocr=vk.ocr_lokal)
    if karte.get("art") != "visitenkarte":
        return False
    v = vk.vorschlag(karte, KundenStore(Buchhaltung(ROOT / "buchhaltung")), caption)
    schluessel = uuid.uuid4().hex[:10]
    while len(_VK_WARTET) >= 20:                        # nie unbegrenzt Bilder im Speicher
        _VK_WARTET.pop(next(iter(_VK_WARTET)))
    _VK_WARTET[schluessel] = {"v": v, "bild": daten, "name": name, "caption": caption}
    _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(vk.text(v)),
                                "reply_markup": json.dumps({"inline_keyboard": vk.knoepfe(v, schluessel)})})
    return True


def _vk_knopf(data: str) -> str:
    """Knopf vkn:<schluessel>:<kunde|lieferant|partner|ap|foto|nein>."""
    from ...core import visitenkarte as vk
    from ...core.buchhaltung import Buchhaltung
    from ...core.firmenakte import Firmenakte
    from ...core.kunden import KundenStore
    _, schluessel, wahl = (data.split(":", 2) + ["", ""])[:3]
    w = _VK_WARTET.pop(schluessel, None)
    if not w:
        return "⚠️ Diese Visitenkarte ist nicht mehr offen – bitte das Foto noch einmal schicken."
    if wahl == "nein":
        return "❌ Visitenkarte verworfen – nichts angelegt."
    ks = KundenStore(Buchhaltung(ROOT / "buchhaltung"))
    try:
        from ...core.aufgaben import AufgabenStore
        r = vk.anlegen(w["v"], wahl, ks, Firmenakte(ks.bh, ks), w["bild"], w["name"],
                       todos=AufgabenStore(ROOT / "todos" / "log.jsonl"))
    except (ValueError, KeyError) as exc:
        return f"⚠️ Nicht angelegt: {exc}"
    teile = [f"🏢 {r['name']} ({r['firma']})" + (" – neu angelegt" if r["neu_firma"] else "")]
    if r["ansprechpartner"]:
        teile.append(f"👤 Kontakt {r['ansprechpartner']}" + (" – neu angelegt" if r["neu_ap"] else " – war schon da"))
    teile.append("📎 Foto liegt in der Akte.")
    if r.get("todo"):
        f = r["todo"]["faellig"]
        teile.append(f"📝 To-do „{r['todo']['titel']}“" + (f" für {f[8:10]}.{f[5:7]}.{f[:4]}" if f else "") +
                     " – mit Firma und Kontakt verknüpft.")
    return "✅ Visitenkarte übernommen:\n" + "\n".join(teile)


def _po_name(p: dict) -> str:
    return f"{p['titel']} · {p.get('auftrag_titel') or p['auftrag']} ({p['auftrag']})"


def _po_meta(p: dict, messpunkt: int = 7) -> dict | None:
    """META_ZAHLEN MZ6: Vorschlag aus den gesicherten Meta-Zahlen (eigene Seite/eigenes Konto, ueber den Link)."""
    try:
        from ...core.meta_zahlen import MetaZahlen, posting_vorschlag
        return posting_vorschlag(MetaZahlen(ROOT / "meta_zahlen" / "log.jsonl"), p.get("link") or "", p["format"],
                                 p.get("datum") or "", messpunkt)
    except Exception as exc:
        print(f"[postings] Meta-Vorschlag: {exc.__class__.__name__}", flush=True)
        return None


def _kennzahlen_erinnern(token, chat_id, heute=None) -> int:
    """P2: 7 Tage nach der Veroeffentlichung je Posting EINE Erinnerung mit Knopf (Handlungsbedarf zeigt es weiter an).
    Als erinnert gilt ein Posting erst, wenn Telegram die Nachricht angenommen hat (`ok`)."""
    ps = _postings()
    n = 0
    for p in ps.faellige(heute):
        if p.get("erinnert"):
            continue
        kb = {"inline_keyboard": [[{"text": "📷 Screenshot schicken", "callback_data": f"pkz:{p['id']}"}]]}
        text = (f"📊 Kennzahlen fällig: {_po_name(p)} – veröffentlicht am {p['datum'][8:10]}.{p['datum'][5:7]}.\n"
                "Tipp auf den Knopf und schick mir den Screenshot der Statistik (gern 2–3 Seiten). Ich lese die Zahlen "
                "aus, du bestätigst. Oder trag sie im Auftrag in LUNA-OS ein.")
        v = _po_meta(p)                                   # MZ6: eigene Seite/eigenes Konto -> Zahlen schon da
        if v:
            from ...core.postings import FELDER
            lbl = dict(FELDER[p["format"]])
            zeilen = "\n".join(f"• {lbl.get(k, k)}: {n:,}".replace(",", ".") for k, n in v["werte"].items())
            kb = {"inline_keyboard": [[{"text": "✅ Meta-Zahlen übernehmen", "callback_data": f"pkm:{p['id']}"}],
                                      [{"text": "📷 Lieber Screenshot", "callback_data": f"pkz:{p['id']}"}]]}
            text = (f"📊 Kennzahlen fällig: {_po_name(p)} – veröffentlicht am {p['datum'][8:10]}.{p['datum'][5:7]}.\n"
                    f"Von Meta (Stand {v['stand_am'][8:10]}.{v['stand_am'][5:7]}.):\n{zeilen}\nÜbernehmen?")
        if _api(token, "sendMessage", {"chat_id": chat_id, "reply_markup": json.dumps(kb), "text": fuer_telegram(text)}).get("ok"):
            ps.erinnert(p["id"])
            n += 1
    return n


def _po_foto(token, chat_id, foto: dict, name: str) -> None:
    """P2: Foto empfangen -- am wartenden Posting ablegen oder fragen, zu welchem Posting es gehoert."""
    daten = _download_voice(token, foto["file_id"])
    if not daten:
        _api(token, "sendMessage", {"chat_id": chat_id, "text": "⚠️ Das Bild konnte ich nicht laden – schick es bitte nochmal."})
        return
    cid = str(chat_id)
    pid = _PO_FOTO_WARTET.get(cid)
    if pid:
        try:
            _postings().bild_ablegen(pid, daten, name, von="Telegram:CEO")
            _PO_AUSLESEN.setdefault(cid, set()).add(pid)
        except (ValueError, KeyError) as exc:
            _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(f"⚠️ {exc}")})
        return
    offen = [p for p in _postings_offen()]
    if not offen:
        _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(
            "📷 Danke – aber gerade wartet kein Posting auf Kennzahlen (erst eintragen, wann es veröffentlicht wurde).")})
        return
    _PO_FOTO_OFFEN.setdefault(cid, []).append((daten, name))
    if len(_PO_FOTO_OFFEN[cid]) > 1:                     # Album: nur einmal fragen
        return
    kb = {"inline_keyboard": [[{"text": _po_name(p)[:60], "callback_data": f"pkz:{p['id']}"}] for p in offen[:8]]}
    _api(token, "sendMessage", {"chat_id": chat_id, "reply_markup": json.dumps(kb),
                                "text": "📷 Zu welchem Posting gehört der Screenshot?"})


def _po_knopf(cbchat: str, data: str) -> str:
    """Knoepfe pkz (Screenshot zu diesem Posting), pkj (✅ Stimmt -> speichern), pkk (✏️ Korrigieren -> LUNA-OS),
    pkm (✅ Meta-Zahlen uebernehmen, META_ZAHLEN MZ6)."""
    art, pid = data[:3], data[4:]
    try:
        ps = _postings()
        p = ps.get(pid)
        if not p:
            raise KeyError(pid)
        if art == "pkz":
            _PO_FOTO_WARTET[cbchat] = pid
            gesammelt = _PO_FOTO_OFFEN.pop(cbchat, [])
            for daten, name in gesammelt:                  # Fotos, die vor der Wahl kamen
                ps.bild_ablegen(pid, daten, name, von="Telegram:CEO")
            if gesammelt:
                _PO_AUSLESEN.setdefault(cbchat, set()).add(pid)
                return f"📷 {len(gesammelt)} Screenshot(s) an {_po_name(p)} – ich lese die Zahlen aus …"
            return f"📷 Schick mir jetzt den Screenshot der Statistik zu {_po_name(p)}."
        _PO_FOTO_WARTET.pop(cbchat, None)
        if art == "pkm":                                  # MZ6: Zahlen aus den gesicherten Meta-Zahlen
            v = _po_meta(p)
            if not v:
                raise ValueError("Zu diesem Posting gibt es keine Meta-Zahlen mehr – bitte Screenshot schicken.")
            ps.kennzahlen_setzen(pid, v["werte"], quelle="meta", von="Telegram:CEO")
            return f"✅ Kennzahlen für {_po_name(p)} aus den Meta-Zahlen gespeichert (Stand {v['stand_am']})."
        if art == "pkj":
            werte = _PO_VORSCHLAG.pop(pid, None)
            if not werte:
                raise ValueError("Der Vorschlag ist nicht mehr da – bitte den Screenshot nochmal schicken.")
            ps.kennzahlen_setzen(pid, werte, quelle="screenshot", von="Telegram:CEO")
            return f"✅ Kennzahlen für {_po_name(p)} gespeichert."
        _PO_VORSCHLAG.pop(pid, None)
        return (f"✏️ Nicht gespeichert. Trag die Zahlen für {_po_name(p)} in LUNA-OS ein: Auftrag {p['auftrag']} → "
                "„📣 Postings & Kennzahlen“ → „📊 Kennzahlen eintragen“.")
    except (ValueError, KeyError) as exc:
        return f"⚠️ {exc}"


def _postings_offen() -> list[dict]:
    """Veroeffentlichte Postings ohne Kennzahlen (faellige zuerst) -- Auswahl fuer ein Foto ohne Zuordnung."""
    from datetime import date as _d
    return sorted(_postings().faellige(_d(2999, 1, 1)), key=lambda p: p["datum"])


def _po_auslesen(token, secrets) -> None:
    """Gesammelte neue Fotos je Posting an Gemini; Vorschlag mit ✅ Stimmt / ✏️ Korrigieren / 📷 Noch ein Bild."""
    from ...core.postings import FELDER
    for cid, pids in list(_PO_AUSLESEN.items()):
        _PO_AUSLESEN.pop(cid, None)
        for pid in pids:
            ps = _postings()
            p = ps.get(pid)
            if not p:
                continue
            try:
                from ...core.claude_api import cloud_client, kosten_protokoll, modell as _modell
                from ...core.kosten import KostenStore
                _cl, _anb = cloud_client(secrets, protokoll=kosten_protokoll(KostenStore(ROOT / "finance" / "kosten-log.jsonl"),
                                                                            "kennzahlen"))
                werte = ps.auslesen(pid, client=_cl, modell=_modell(_anb, "schnell")) if _cl else {}
            except Exception as exc:
                print(f"[postings] Auslesen fehlgeschlagen: {exc.__class__.__name__}", flush=True)
                werte = {}
            n = len(p["bilder"])
            if not werte.get(p["kontakt_feld"]):
                _api(token, "sendMessage", {"chat_id": cid, "text": fuer_telegram(
                    f"📷 {n} Screenshot(s) an {_po_name(p)} abgelegt – die Zahlen konnte ich nicht sicher lesen. Schick einen "
                    "anderen Ausschnitt oder trag sie im Auftrag in LUNA-OS ein.")})
                continue
            _PO_VORSCHLAG[pid] = werte
            lbl = dict(FELDER[p["format"]])
            zeilen = "\n".join(f"• {lbl[k]}: {v:,}".replace(",", ".") for k, v in werte.items())
            kb = {"inline_keyboard": [[{"text": "✅ Stimmt", "callback_data": f"pkj:{pid}"},
                                       {"text": "✏️ Korrigieren", "callback_data": f"pkk:{pid}"}],
                                      [{"text": "📷 Noch ein Screenshot", "callback_data": f"pkz:{pid}"}]]}
            _api(token, "sendMessage", {"chat_id": cid, "reply_markup": json.dumps(kb), "text": fuer_telegram(
                f"📊 {_po_name(p)} – erkannt aus {n} Screenshot(s):\n{zeilen}\nStimmt das?")})


def _start_todo_loop(ctx, token, chat_id) -> None:
    """TODOS_ROADMAP T2: faellige To-do-Erinnerungen jede Minute per Telegram (Knoepfe Erledigt/+1 Std./morgen).
    Abschaltbar mit AUFGABEN_ERINNERUNG=0."""
    import threading
    import time
    from ...core.aufgaben import AufgabenStore, erinnerungen_senden
    if not chat_id or str((ctx.secret_dict or {}).get("AUFGABEN_ERINNERUNG", "1")).strip().lower() in ("0", "false", "nein", "off"):
        return
    st = AufgabenStore(ROOT / "todos" / "log.jsonl")

    def senden(text, knoepfe):
        return bool(_api(token, "sendMessage", {"chat_id": chat_id, "text": text,
                                                "reply_markup": json.dumps({"inline_keyboard": knoepfe})}).get("ok"))

    def loop():
        time.sleep(30)
        while True:
            try:
                erinnerungen_senden(st, senden)
            except Exception as exc:
                print(f"[todos] Erinnerung: {exc}", flush=True)
            time.sleep(60)

    threading.Thread(target=loop, daemon=True, name="todo-erinnerung").start()


def _start_gedaechtnis_loop(ctx, secrets) -> None:
    """JARVIS J8: Suchverzeichnis der Bedeutungssuche stuendlich nachziehen (Suchmodell im Ollama auf dem MACO470).
    Ist der MACO470 aus, passiert nichts -- die Suche faellt dann auf die Wortsuche zurueck. Aus mit GEDAECHTNIS=aus."""
    import threading
    import time
    from ...core.gedaechtnis import einbetter_aus, hintergrund_aktualisieren
    if einbetter_aus(secrets) is None:
        return

    def loop():
        time.sleep(120)
        while True:
            n = hintergrund_aktualisieren(ROOT, secrets, brain=getattr(ctx, "brain", None),
                                          research=getattr(ctx, "research", None), antraege=getattr(ctx, "antraege", None))
            if n:
                print(f"[gedaechtnis] {n} Eintraege neu im Suchverzeichnis", flush=True)
            time.sleep(3600)
    threading.Thread(target=loop, daemon=True, name="gedaechtnis-loop").start()


def _start_alltag_loop(ctx, token, chat_id) -> None:
    """JARVIS_ALLTAG Paket A (CEO-Go 2026-10-28), jede Minute:
    J2 -- Morgen-Briefing zusaetzlich als Sprachnachricht (Einstellung „briefing_audio“, Standard aus), seit J2b mit der
          lokalen LUNA-Stimme (Sprach-Arbeiter auf dem MACO470, `core/sprachauftraege.py`);
    J3 -- Abfahrts-Erinnerung bei Terminen mit Ort (Einstellung „abfahrt_erinnerung“), je Termin genau einmal;
    J9 -- montags Wochenplanung (Zeitbloecke, Eintrag erst nach ✅), freitags 16 Uhr Wochenrueckblick."""
    import threading
    import time
    from datetime import datetime
    from ...core import alltag
    from ...core.routen import Routen
    from ...core.sprachauftraege import SprachStore, briefing_schritt
    if not chat_id or ctx.agenda is None:
        return
    tz = _tz_berlin()
    bh_dir = ROOT / "buchhaltung"
    routen = Routen(bh_dir / "geocache.json")
    sprache = SprachStore(ROOT / "sprache" / "log.jsonl", secrets=ctx.leak_secrets)

    def heim() -> str:
        try:
            fd = json.loads((bh_dir / "firmendaten.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            fd = {}
        return " ".join(x for x in (fd.get("strasse"), fd.get("plz"), fd.get("ort")) if x)

    def einstellung(k, standard):
        try:
            return ctx.investment.store.settings().get(k, standard)
        except Exception:
            return standard

    def ergaenzung(jetzt):
        """J2c: Daten fuer die vier Bloecke -- Kalender, dringende Punkte (eigene To-dos, dann „Zu erledigen“), Zahlen."""
        termine, kalender_ok = [], ctx.google is not None
        try:
            ag = ctx.google.kalender_agenda(tage=1, max_results=30) if kalender_ok else None
            kalender_ok = bool(ag) and ag.get("ok", True)
            termine = (ag.get("termine") or []) if kalender_ok else []
        except Exception as exc:
            kalender_ok = False
            print(f"[alltag] Sprach-Ergaenzung Kalender: {exc}", flush=True)
        wichtig = []
        try:
            from ...core.aufgaben import AufgabenStore
            g = AufgabenStore(ROOT / "todos" / "log.jsonl").liste(heute=jetzt.date().isoformat(), mit_erledigt=False)
            wichtig += [alltag.sprechpunkt(x["titel"]) for x in g["ueberfaellig"] + g["heute"]]
        except Exception as exc:
            print(f"[alltag] Sprach-Ergaenzung To-dos: {exc}", flush=True)
        if (bh_dir / "log.jsonl").exists():
            try:
                from ...core.buchhaltung import Buchhaltung
                from ...core.kunden import KundenStore
                from ...core.todos import geschaefts_todos
                bh = Buchhaltung(bh_dir)
                wichtig += [alltag.sprechpunkt(t["titel"], t["detail"])
                            for t in sorted((t for t in geschaefts_todos(bh, KundenStore(bh), heute=jetzt.date())
                                             if t["dringend"]), key=lambda t: t["faellig"])]
            except Exception as exc:
                print(f"[alltag] Sprach-Ergaenzung Zu erledigen: {exc}", flush=True)
        antraege = [a for a in (ctx.antraege.list() if ctx.antraege is not None else [])
                    if a.get("status") in ("eingereicht", "freigegeben")]
        tickets = sum(len(ctx.research.list(s)) for s in ("offen", "in_arbeit")) if ctx.research is not None else 0
        zahlen = [(len(antraege), "ein Antrag wartet auf dich", "Anträge warten auf dich"),
                  (tickets, "ein offenes Research-Ticket", "offene Research-Tickets"),
                  (len(ctx.agenda.offene()), "eine offene Aufgabe in der Agenda", "offene Aufgaben in der Agenda")]
        start = heim()
        return alltag.sprach_ergaenzung(jetzt, termine=termine, wichtig=list(dict.fromkeys(wichtig)), zahlen=zahlen,
                                        fahrzeit=(lambda ort: routen.fahrzeit_min(start, ort)) if start else None,
                                        kalender_ok=kalender_ok)

    def briefing_audio(jetzt, datum):
        # J2b: lokale LUNA-Stimme (Sprach-Arbeiter auf dem MACO470) statt ElevenLabs -- kostenlos, bleibt im Haus.
        if not einstellung("briefing_audio", False):
            return
        mb = getattr(ctx, "morgen_briefing", None)
        text = None
        if mb and mb[0] == datum and sprache.zum_zweck(f"briefing:{datum}") is None:     # Daten nur einmal sammeln
            try:
                text = ergaenzung(jetzt)                     # J2c: kurze Sprach-Ergaenzung statt alles vorlesen
            except Exception as exc:
                print(f"[alltag] Sprach-Ergaenzung: {exc.__class__.__name__}: {str(exc)[:120]}", flush=True)
                text = alltag.sprechfassung(mb[1])
        aktion, a = briefing_schritt(sprache, datum, jetzt, text)
        if aktion == "senden":
            r = _send_audio(token, chat_id, f"Briefing_{datum}.mp3", sprache.mp3_pfad(a["id"]).read_bytes(),
                            titel=f"Morgen-Briefing {jetzt:%d.%m.}")
            if r.get("ok"):
                sprache.gesendet(a["id"])
            else:
                sprache.fehlschlag(a["id"], grund=f"Telegram: {str(r.get('error') or r.get('description'))[:120]}")
            print(f"[alltag] Briefing-Audio {datum}: {a.get('sprache_s')} s Sprache, gesendet={bool(r.get('ok'))}",
                  flush=True)
        elif aktion == "hinweis" and not ctx.agenda.briefing_gesendet("briefing-audio-hinweis", datum):
            ctx.agenda.markiere_briefing("briefing-audio-hinweis", datum)
            _api(token, "sendMessage", {"chat_id": chat_id, "text": "🎙️ Die Sprachfassung des Briefings gibt es heute "
                                        f"nicht ({a.get('grund') or 'unbekannt'}). Der Text oben gilt."})

    def abfahrten(jetzt, datum):
        if ctx.google is None or not einstellung("abfahrt_erinnerung", True):
            return
        start = heim()
        if not start:
            return
        ag = ctx.google.kalender_agenda(tage=1, max_results=30)
        if not ag.get("ok", True) or not ag.get("termine"):
            return
        for x in alltag.faellige_abfahrten(ag["termine"], jetzt, lambda ort: routen.fahrzeit_min(start, ort),
                                           lambda s: ctx.agenda.briefing_gesendet(s, datum)):
            if _api(token, "sendMessage", {"chat_id": chat_id, "text": alltag.abfahrt_text(x, jetzt),
                                           "disable_web_page_preview": True}).get("ok"):
                ctx.agenda.markiere_briefing(x["schluessel"], datum)

    def wochenplanung(jetzt, datum):
        """J9: montags nach dem Morgen-Briefing Zeitbloecke vorschlagen (Eintrag erst nach ✅), freitags Rueckblick."""
        from ...core import wochenplan
        stunde = int(einstellung("briefing_morgen_stunde", 8) or 8)
        if (jetzt.weekday() == 0 and stunde * 60 + 15 <= jetzt.hour * 60 + jetzt.minute < 12 * 60
                and einstellung("wochenplanung", True) and not ctx.agenda.briefing_gesendet("wochenplan", datum)):
            ctx.agenda.markiere_briefing("wochenplan", datum)
            v = wochenplan.vorschlag_erstellen(ROOT, ctx.google, jetzt)
            n = {"chat_id": chat_id, "text": fuer_telegram(v["text"])}
            if v.get("id"):
                n["reply_markup"] = json.dumps({"inline_keyboard": [wochenplan.knoepfe(v["id"])]})
            _api(token, "sendMessage", n)
        if (jetzt.weekday() == 4 and wochenplan.RUECKBLICK_STUNDE <= jetzt.hour < 20
                and einstellung("wochenrueckblick", True) and not ctx.agenda.briefing_gesendet("wochenrueckblick", datum)):
            ctx.agenda.markiere_briefing("wochenrueckblick", datum)
            _api(token, "sendMessage", {"chat_id": chat_id,
                                        "text": fuer_telegram(wochenplan.rueckblick_erstellen(ROOT, ctx.google, jetzt))})

    def loop():
        time.sleep(45)
        while True:
            jetzt = (datetime.now(tz) if tz else datetime.now()).replace(tzinfo=None)
            datum = jetzt.strftime("%Y-%m-%d")
            for teil in (briefing_audio, abfahrten, wochenplanung):
                try:
                    teil(jetzt, datum)
                except Exception as exc:
                    print(f"[alltag] {teil.__name__}: {exc.__class__.__name__}: {str(exc)[:120]}", flush=True)
            time.sleep(60)

    threading.Thread(target=loop, daemon=True, name="alltag").start()


def _start_app_kennzahlen_loop(ctx, secrets) -> None:
    """APP_KENNZAHLEN AK3: jede Minute pruefen, ob der Abruf der App-Kennzahlen faellig ist (ab 06:30 Berlin, bei leerem
    Archiv sofort; Wiederholung nach 5/15/45 Minuten) und danach Meldungen. Regelbasiert, kein Modell; die Zahlen gehen an
    kein KI-Modell. Aus mit APP_KENNZAHLEN_AN=0; ohne Token passiert nichts."""
    import threading
    import time

    from ...core import app_kennzahlen as ak
    if (secrets.get("APP_KENNZAHLEN_AN") or "1").strip().lower() in ("0", "false", "no", "off", "aus"):
        print("App-Kennzahlen-Loop aus (APP_KENNZAHLEN_AN=0).", flush=True)
        return
    if not ak.token_vorhanden():
        print("App-Kennzahlen-Loop aus (Token fehlt in der Umgebung).", flush=True)
        return
    archiv = ak.Archiv(ROOT / "app_kennzahlen")

    def loop():
        time.sleep(90)
        while True:
            try:
                ak.lauf(archiv, notify=ctx.notifications.enqueue if ctx.notifications else None)
            except Exception as exc:                  # nur der Typ -- nie Inhalt (koennte Antwortteile enthalten)
                print(f"[app_kennzahlen] {exc.__class__.__name__}", flush=True)
            try:                                      # AK5: Live-Zahlen im eigenen Takt (Standard 15 Min., nie unter 5)
                ak.live_lauf(archiv, notify=ctx.notifications.enqueue if ctx.notifications else None)
            except Exception as exc:
                print(f"[app_kennzahlen live] {exc.__class__.__name__}", flush=True)
            time.sleep(60)

    threading.Thread(target=loop, daemon=True, name="app_kennzahlen").start()
    print("App-Kennzahlen-Loop aktiv (taeglich ab 06:30 Berlin + Live im Takt, nur lesend).", flush=True)


def _start_meta_stories_loop(ctx, secrets) -> None:
    """META_ZAHLEN MZ3: Instagram-Stories leben 24 Stunden -- stuendlich ihre Zahlen sichern (nur Neues/Geaendertes,
    append-only). MZ11: im selben Takt die faelligen Beitraege/Reels/Videos nachfuehren (erste 24 h stuendlich ...),
    ausser um 5 Uhr (Nachtlauf). Nur lesend, eigenes Konto, kein Modell. Aus mit META_ZAHLEN=0."""
    import threading
    import time

    from ...core import meta_zahlen as mz
    if not mz.aktiv(secrets):
        print("Story-Sicherung aus (META_ZAHLEN=0).", flush=True)
        return

    def loop():
        time.sleep(120)
        while True:
            r = None
            try:
                ig, tok = mz.instagram_aus_env(ctx.secret_dict or secrets)
                if tok:
                    r = mz.stories_lauf(mz.MetaZahlen(ROOT / "meta_zahlen" / "log.jsonl"), ig, tok)
                    mz.Waechter(ROOT / "meta_zahlen" / "waechter.json").pruefen(
                        "stories", r["fehler"], notify=ctx.notifications.enqueue if ctx.notifications else None)
                # SOCIAL_ZAHLEN_NETZ N4: stuendliches Lebenszeichen „geprueft, n Stories sichtbar“ (Waechter: 3 h ohne -> Meldung)
                mz.stories_vermerk(ROOT / "meta_zahlen" / "stories_lauf.json", r, grund="" if tok else "kein Instagram-Zugang")
                from zoneinfo import ZoneInfo
                env = ctx.secret_dict or secrets
                if datetime.now(ZoneInfo("Europe/Berlin")).hour != 5:     # MZ11: um 5 Uhr laeuft der grosse Nachtlauf
                    nf = mz.nachfuehren(mz.MetaZahlen(ROOT / "meta_zahlen" / "log.jsonl"),
                                        mz.Pruefplan(ROOT / "meta_zahlen" / "pruefplan.json"),
                                        seite=mz.seite_aus_env(env), instagram=mz.instagram_aus_env(env))
                    fehler = {f"{p}_{k}": v for p, x in nf.items() for k, v in x["fehler"].items()}
                    mz.Waechter(ROOT / "meta_zahlen" / "waechter.json").pruefen(
                        "beitraege", fehler, notify=ctx.notifications.enqueue if ctx.notifications else None)
                    if any(x["neu"] or x["fehler"] or x["begrenzt"] for x in nf.values()):
                        print("[meta_zahlen] Nachfuehrung: " + ", ".join(
                            f"{p} {x['geprueft']} geprueft, {x['neu']} neu" + (", begrenzt" if x["begrenzt"] else "")
                            for p, x in nf.items()), flush=True)
                    if r and (r["neu"] or r["fehler"]):
                        print(f"[meta_zahlen] Stories: {r['stories']} aktiv, {r['neu']} gesichert"
                              + (f", {len(r['fehler'])} Fehler" if r["fehler"] else ""), flush=True)
            except Exception as exc:
                print(f"[meta_zahlen stories] {exc.__class__.__name__}", flush=True)
            time.sleep(3600)

    threading.Thread(target=loop, daemon=True, name="meta_stories").start()
    print("Story-Sicherung aktiv (stuendlich, nur lesend).", flush=True)


def _start_twitch_live_loop(ctx, secrets) -> None:
    """SOCIAL_ZAHLEN_NETZ N7c: alle 5 Minuten pruefen, ob auf Twitch gestreamt wird; waehrend des Streams die Zuschauerzahl
    mitschreiben, danach je Stream Spitze/Durchschnitt/Dauer/Stunden geschaut sichern. Nur lesend, eigener Kanal, kein
    Modell; ohne Twitch-Zugang tut der Takt nichts (Zugang wird je Takt neu gelesen). Aus mit META_ZAHLEN=0."""
    import threading
    import time

    from ...core import meta_zahlen as mz
    from ...core import twitch_zahlen as tz
    if not mz.aktiv(secrets):
        return

    def loop():
        time.sleep(150)
        uid = ""
        while True:
            try:
                env = ctx.secret_dict or secrets
                if tz.verfuegbar(env):
                    abruf = tz.TwitchAbruf(env, ROOT / "twitch" / "zugang.json")
                    if not uid:
                        u, msg = tz.benutzer(abruf)
                        uid = "" if msg else str(u.get("id") or "")
                    if uid:
                        r = tz.live_lauf(mz.MetaZahlen(ROOT / "meta_zahlen" / "log.jsonl"), abruf, ROOT / "twitch" / "live.jsonl", uid=uid)
                        if r["neu"]:
                            print(f"[twitch] {r['neu']} Stream(s) abgeschlossen und gesichert", flush=True)
            except Exception as exc:
                print(f"[twitch live] {exc.__class__.__name__}", flush=True)
            time.sleep(tz.LIVE_TAKT_SEK)

    threading.Thread(target=loop, daemon=True, name="twitch-live").start()
    print("Twitch-Live-Takt aktiv (alle 5 Minuten, nur lesend).", flush=True)


def _start_buchhaltung_loop(ctx) -> None:
    """KUNDEN_FINANZEN Etappe 1: taeglich 05:00 (DE) Hash-Kette + Belege der Buchhaltung pruefen, Alarm bei Befund.

    Regelbasiert, kein LLM. Laeuft nur, wenn es schon Aufzeichnungen gibt; aendert nie etwas (nur melden).
    """
    import threading
    import time
    from datetime import datetime

    from ...core.buchhaltung import Buchhaltung, tagespruefung
    log = ROOT / "buchhaltung" / "log.jsonl"
    tz = _tz_berlin()

    def loop():
        time.sleep(120)
        while True:
            try:
                jetzt = datetime.now(tz) if tz else datetime.now()
                datum = jetzt.strftime("%Y-%m-%d")
                if jetzt.hour == 5 and log.exists() and not ctx.agenda.briefing_gesendet("buchhaltung-pruefung", datum):
                    alarm = tagespruefung(Buchhaltung(log.parent))
                    if alarm:
                        ctx.notifications.enqueue(alarm, abteilung="CFO", kategorie="fehler", quelle="buchhaltung",
                                                  nach_briefing=False)
                    # CFO-Finanzcheck (CEO 2026-09-28): ist alles erfasst und laeuft? Faellige Luecken gebuendelt
                    # melden (u. a. ueberfaellige Rechnungen, Belege, Euro-Betrag, Monatsabgleich, fehlende
                    # wiederkehrende Posten, KU-Grenze). Nur lesen, nie buchen; dieselben Punkte stehen auf der Hauptseite.
                    from ...core.kunden import KundenStore
                    from ...core.todos import cfo_meldung, geschaefts_todos
                    _bh = Buchhaltung(log.parent)
                    try:                                    # Etappe 15: Abos -- Belege vermerken, angehakte buchen
                        from ...core.abos import lauf as _abo_lauf
                        _abo_lauf(_bh, KundenStore(_bh), notify=ctx.notifications.enqueue)
                    except Exception as _exc:
                        print(f"[abos] Fehler: {_exc}", flush=True)
                    try:                                    # CEO 2026-11-06: Lastschrift-Belege am Abbuchungstag selbst buchen
                        from ...core.eingangsbelege import EingangStore as _ES, lastschriften_buchen
                        _ls = lastschriften_buchen(_ES(_bh), KundenStore(_bh), jetzt.date())
                        if _ls["gebucht"] or _ls["fehler"]:
                            ctx.notifications.enqueue(
                                "🏦 Lastschrift" + (" automatisch gebucht: " + "; ".join(_ls["gebucht"]) if _ls["gebucht"] else "")
                                + (" – nicht automatisch buchbar: " + "; ".join(_ls["fehler"]) if _ls["fehler"] else ""),
                                abteilung="CFO", kategorie="finanzen", quelle="lastschrift", detail="LUNA-OS -> Belege")
                    except Exception as _exc:
                        print(f"[lastschrift] Fehler: {_exc}", flush=True)
                    # SOCIAL_ZAHLEN_NETZ N1: Reichweiten und Meta-Zahlen laufen seit 2026-12-07 in _start_social_loop
                    # (eigener Takt mit Nachholen und Nachversuch, unabhaengig von der Buchhaltung).
                    try:                                    # MONETARISIERUNG M6: Teilzeit-Antrag rechtzeitig (To-do einmal je Gate)
                        from ...core.aufgaben import AufgabenStore as _AS
                        from ...core.daten_rhythmus import teilzeit_erinnern
                        from ...core.plan import Plan as _Plan
                        _tz = teilzeit_erinnern(_AS(ROOT / "todos" / "log.jsonl"), _Plan(_bh, KundenStore(_bh)).auswertung(),
                                                jetzt.date())
                        if _tz:
                            ctx.notifications.enqueue("📅 " + "; ".join(a["titel"] for a in _tz) + " -- To-do angelegt.",
                                                      abteilung="Head of Agents", kategorie="finanzen", quelle="plan",
                                                      detail="LUNA-OS -> To-dos")
                    except Exception as _exc:
                        print(f"[plan-teilzeit] Fehler: {_exc}", flush=True)
                    try:                                    # REELS_ROADMAP: Verfall nach 30 Tagen, Videos loeschen
                        from ...core.reel_store import VERFALL_TAGE, ReelStore as _RS
                        _rr = _RS(ROOT / "reel_freigabe" / "log.jsonl").aufraeumen(jetzt.date())
                        if _rr["verfallen"]:
                            ctx.notifications.enqueue(
                                f"🎬 {len(_rr['verfallen'])} Reel(s) verfallen -- {VERFALL_TAGE} Tage ohne Freigabe, werden "
                                "nicht gepostet.", abteilung="Content", kategorie="content", quelle="reels",
                                detail="LUNA-OS -> Reels")
                        if _rr["geloescht"]:
                            print(f"[reels] {len(_rr['geloescht'])} Video(s) abgelehnter/verfallener Reels geloescht", flush=True)
                    except Exception as _exc:
                        print(f"[reels] Fehler: {_exc}", flush=True)
                    _text = cfo_meldung(geschaefts_todos(_bh, KundenStore(_bh), crm=False))
                    if _text:
                        ctx.notifications.enqueue(_text, abteilung="CFO", kategorie="finanzen", quelle="finanzcheck",
                                                  detail="LUNA-OS -> Hauptseite -> Zu erledigen", dedup_stunden=20)
                    ctx.agenda.markiere_briefing("buchhaltung-pruefung", datum)
            except Exception as exc:
                print(f"[buchhaltung] Fehler: {exc}", flush=True)
            time.sleep(300)

    if ctx.agenda is not None and ctx.notifications is not None:
        threading.Thread(target=loop, daemon=True, name="buchhaltung-loop").start()


def _social_aufgaben(ctx, jetzt) -> dict:
    """SOCIAL_ZAHLEN_NETZ N1: die Teile des taeglichen Social-Laufs. Jede Aufgabe -> (ok, fehlertext); ok heisst: die Zahlen
    von gestern (bzw. der Stand von heute) sind wirklich gesichert."""
    from datetime import timedelta
    from ...core import meta_zahlen as _mz
    from ...core.reichweite import Reichweite as _RW
    env = ctx.secret_dict or {}
    gestern = (jetzt.date() - timedelta(days=1)).isoformat()
    _mzw = _mz.Waechter(ROOT / "meta_zahlen" / "waechter.json")        # MZ5: Fehler 2x -> 1 Meldung
    _mzn = ctx.notifications.enqueue if ctx.notifications else None
    meta = lambda: _mz.MetaZahlen(ROOT / "meta_zahlen" / "log.jsonl")   # noqa: E731
    plan = lambda: _mz.Pruefplan(ROOT / "meta_zahlen" / "pruefplan.json")   # noqa: E731

    def reichweite():                                   # MONETARISIERUNG M3 (montags Follower) + M4 (taeglich Beitraege)
        from ...core.posting_rhythmus import instagram_abrufen
        from ...core.reichweite import instagram_uebernehmen
        from ...core.social_kit import MetaInsights as _MI
        from ...governance.instagram_token import ig_reader_aus_env as _igr
        r = _igr(env)
        if not r.verfuegbar:
            return False, "kein Instagram-Lesezugang"
        rws, mi = _RW(ROOT / "reichweite" / "log.jsonl"), _MI(r.token, r.own_id)
        if jetzt.weekday() == 0 and not instagram_uebernehmen(rws, mi.hole()):
            return False, "Instagram lieferte keine Wochenwerte"
        if instagram_abrufen(rws, mi, jetzt.date()) is None:
            return False, "Instagram-Medienliste nicht abrufbar"
        return True, ""

    def facebook():
        if not _mz.aktiv(env):
            return True, ""                             # META_ZAHLEN=0: bewusst aus
        pid, tok = _mz.seite_aus_env(env)
        if not tok:
            _mzw.pruefen("facebook", {"zugang": "kein Seiten-Zugang (Token/Rechte)"}, notify=_mzn)
            return False, "kein Seiten-Zugang"
        fb = _mz.facebook_lauf(meta(), _RW(ROOT / "reichweite" / "log.jsonl"), pid, tok, jetzt.date(), plan=plan())
        print(f"[meta_zahlen] Facebook: {fb['tage_neu']} Tage, {fb['beitraege_neu']} Beitraege, {len(fb['wochen'])} Wochen"
              + (f", Fehler bei {', '.join(sorted(fb['fehler']))}" if fb["fehler"] else ""), flush=True)
        _mzw.pruefen("facebook", fb["fehler"], notify=_mzn)
        return (True, "") if fb["letzter_tag"] >= gestern else (False, f"Tageswerte nur bis {fb['letzter_tag'] or '-'}")

    def instagram():
        if not _mz.aktiv(env):
            return True, ""
        ig, tok = _mz.instagram_aus_env(env)
        if not tok:
            _mzw.pruefen("instagram", {"zugang": "kein Instagram-Zugang (Token/IG-ID)"}, notify=_mzn)
            return False, "kein Instagram-Zugang"
        ir = _mz.instagram_lauf(meta(), _RW(ROOT / "reichweite" / "log.jsonl"), ig, tok, jetzt.date(), plan=plan())
        print(f"[meta_zahlen] Instagram: {ir['tage_neu']} Tage, {ir['neu']['beitrag']} Beitraege, "
              f"{len(ir['wochen'])} Wochen" + (f", {len(ir['fehler'])} Fehler" if ir["fehler"] else "")
              + (", Abfragegrenze erreicht" if ir["abgebrochen"] else ""), flush=True)
        _mzw.pruefen("instagram", ir["fehler"], notify=_mzn)
        if "profil" in ir["fehler"]:
            return False, "Profil-Stand nicht abrufbar"
        return (True, "") if ir["letzter_tag"] >= gestern else (False, f"Tageswerte nur bis {ir['letzter_tag'] or '-'}")

    def youtube_abruf(tage=None, rueckblick=False):     # SOCIAL_ZAHLEN_NETZ N6c: eigener Kanal, nur lesend
        from ...core import youtube_zahlen as _yz
        return _yz.youtube_lauf(meta(), _RW(ROOT / "reichweite" / "log.jsonl"), _yz.GoogleAbruf(env), jetzt.date(),
                                **({"tage": tage} if tage else {}), rueckblick=rueckblick)

    def youtube():
        from ...core import youtube_zahlen as _yz
        if not _mz.aktiv(env) or not _yz.verfuegbar(env):
            return True, "nicht eingerichtet"           # (noch) kein YouTube-Zugang: heute nichts zu tun, Hinweis merken
        yr = youtube_abruf()
        print(f"[youtube] {yr['tage_neu']} Tage, {yr['einnahmen_neu']} Einnahmen-Tage, {yr['videos']} Videos "
              f"({yr.get('videos_neu', 0)} neue Staende), {yr['wochen']} Wochen"
              + (f", Fehler bei {', '.join(sorted(yr['fehler']))}" if yr["fehler"] else ""), flush=True)
        _mzw.pruefen("youtube", {k: v for k, v in yr["fehler"].items() if k != "einnahmen"}, notify=_mzn)
        return _yz.lauf_ok(yr, jetzt.date())

    def twitch():                                       # SOCIAL_ZAHLEN_NETZ N7: eigener Kanal, nur lesend
        from ...core import twitch_zahlen as _tz
        if not _mz.aktiv(env) or not _tz.verfuegbar(env):
            return True, "nicht eingerichtet"
        tr = _tz.twitch_lauf(meta(), _tz.TwitchAbruf(env, ROOT / "twitch" / "zugang.json"), jetzt.date(),
                             live=ROOT / "twitch" / "live.jsonl")
        print(f"[twitch] Stand {tr['stand']}, {tr['tage_neu']} Tage, {tr['inhalte']} VODs/Clips ({tr['inhalte_neu']} neue Staende)"
              + (f", Fehler bei {', '.join(sorted(tr['fehler']))}" if tr["fehler"] else ""), flush=True)
        _mzw.pruefen("twitch", {k: v for k, v in tr["fehler"].items() if k not in ("abos", "bits")}, notify=_mzn)
        return _tz.lauf_ok(tr)

    def tiktok():                                       # SOCIAL_ZAHLEN_NETZ N6e: eigenes Konto (privat), nur lesend
        from ...core import tiktok_zahlen as _tk
        if not _mz.aktiv(env) or not _tk.verfuegbar(env):
            return True, "nicht eingerichtet"
        kr = _tk.tiktok_lauf(meta(), _tk.TikTokAbruf(env, ROOT / "tiktok" / "zugang.json"), jetzt.date())
        print(f"[tiktok] Stand {kr['stand'].get('follower')} Follower, {kr['tage_neu']} Tage, {kr['videos']} Videos "
              f"({kr['videos_neu']} neue Staende)" + (f", Fehler bei {', '.join(sorted(kr['fehler']))}" if kr["fehler"] else ""), flush=True)
        _mzw.pruefen("tiktok", kr["fehler"], notify=_mzn)
        return _tk.lauf_ok(kr)

    def engagement():
        if not _mz.aktiv(env):
            return True, ""
        er = _mz.engagement_sichern(meta(), jetzt.date())   # MZ8
        if er:
            print(f"[meta_zahlen] Engagement-Rate {er.get('gesamt')} % gesichert", flush=True)
        return (True, "") if er else (False, "keine Beitraege/Follower fuer die Berechnung")

    def luecken():                                      # SOCIAL_ZAHLEN_NETZ N3: 30 Tage pruefen, nachholen, Rest vermerken
        if not _mz.aktiv(env):
            return True, ""
        from ...core import social_luecken as _sl
        from ...core import youtube_zahlen as _yz
        res = _sl.nachtragen(meta(), _RW(ROOT / "reichweite" / "log.jsonl"), jetzt.date(),
                             seite=_mz.seite_aus_env(env), instagram=_mz.instagram_aus_env(env),
                             youtube=(lambda n: youtube_abruf(tage=n)) if _yz.verfuegbar(env) else None)
        print(f"[social] Luecken {res['luecken'] or 'keine'}, nachgetragen {res['nachgetragen'] or '-'}, "
              f"fehlt {len(res['fehlt_neu'])}, offen {sum(len(v) for v in res['offen'].values())}", flush=True)
        text = _sl.meldung(res)
        if text and _mzn:
            _mzn(text, abteilung="CDO", kategorie="fehler", quelle="meta_zahlen", nach_briefing=False)
        an = _mz.anreichern(meta(), seite=_mz.seite_aus_env(env), instagram=_mz.instagram_aus_env(env))   # POSTINGS P1
        if an:
            print("[social] Postings nachgeholt: " + ", ".join(f"{p} {x['geholt']} (offen {x['offen']})" for p, x in an.items()),
                  flush=True)
        return True, ""

    return {"reichweite": reichweite, "facebook": facebook, "instagram": instagram, "youtube": youtube,
            "twitch": twitch, "tiktok": tiktok, "engagement": engagement, "luecken": luecken}


def _start_social_loop(ctx) -> None:
    """SOCIAL_ZAHLEN_NETZ N1 (CEO 2026-12-07): taeglicher Social-Lauf (Reichweiten, Facebook, Instagram, Engagement-Rate)
    mit eigenem Tagesstatus -- ab 5 Uhr, Nachholen wenn der Bot aus war, stuendlicher Nachversuch je Teil bis 23 Uhr.
    Aufgegebene Teile meldet LUNA einmal je Tag per Telegram. Nur lesend bei Meta, eigenes Konto, kein Modell."""
    import threading
    import time
    from zoneinfo import ZoneInfo

    from ...core import social_tageslauf as st

    def loop():
        time.sleep(90)
        while True:
            try:
                jetzt = datetime.now(ZoneInfo("Europe/Berlin"))
                status = st.Tagesstatus(ROOT / "meta_zahlen" / "tageslauf.json")
                from ...core.youtube_zahlen import verfuegbar as _yt_da
                if _yt_da(ctx.secret_dict or {}):           # N6c: Zugang neu da -> YouTube heute gleich nachholen
                    st.neu_einrichten(status, jetzt.date().isoformat(), "youtube")
                from ...core.twitch_zahlen import verfuegbar as _tw_da
                if _tw_da(ctx.secret_dict or {}):           # N7: dito fuer Twitch
                    st.neu_einrichten(status, jetzt.date().isoformat(), "twitch")
                from ...core.tiktok_zahlen import verfuegbar as _tk_da
                if _tk_da(ctx.secret_dict or {}):           # N6e: dito fuer TikTok
                    st.neu_einrichten(status, jetzt.date().isoformat(), "tiktok")
                if st.faellige_teile(status, jetzt):
                    erg = st.tageslauf(status, jetzt, _social_aufgaben(ctx, jetzt))
                    print("[social] " + ", ".join(f"{t} {'ok' if ok else 'offen: ' + f}" for t, (ok, f) in erg.items()), flush=True)
                    weg = st.aufgegeben(status, jetzt.date().isoformat())
                    if weg and ctx.notifications is not None:
                        ctx.notifications.enqueue(
                            "📉 Social-Zahlen heute nicht vollstaendig gesichert: " + ", ".join(
                                f"{t} ({status.teil(jetzt.date().isoformat(), t).get('fehler')})" for t in weg)
                            + f" -- {st.MAX_VERSUCHE} Versuche. Fehlende Tageswerte holt der naechste Lauf nach, soweit Meta sie liefert.",
                            abteilung="CDO", kategorie="fehler", quelle="meta_zahlen", nach_briefing=False)
                    status.speichern(jetzt.date().isoformat())
            except Exception as exc:
                print(f"[social] Fehler: {exc.__class__.__name__}", flush=True)
            time.sleep(300)

    threading.Thread(target=loop, daemon=True, name="social-loop").start()


def _start_rechtsquellen_loop(ctx) -> None:
    """CLO_AUSBAU C3 (CEO 2026-10-05): jede Nacht 04:30 (DE) die Rechtsquellen der CLO-Skills mit den amtlichen Seiten
    vergleichen; Aenderungen/Pruefdaten nur melden (Briefing), Skills nie selbst aendern. Kein LLM, ~20 Abrufe."""
    import threading
    import time
    from datetime import datetime

    from ...core.rechtsquellen import lauf
    tz = _tz_berlin()

    def loop():
        time.sleep(180)
        while True:
            try:
                jetzt = datetime.now(tz) if tz else datetime.now()
                datum = jetzt.strftime("%Y-%m-%d")
                if jetzt.hour == 4 and jetzt.minute >= 30 and not ctx.agenda.briefing_gesendet("rechtsquellen", datum):
                    erg = lauf(ROOT / "skills", ROOT / "orchestrator" / "state" / "rechtsquellen.json",
                               notify=lambda text, **kw: ctx.notifications.enqueue(text, nach_briefing=True, **kw))
                    print(f"[rechtsquellen] {erg['geprueft']} geprueft, {len(erg['geaendert'])} geaendert, "
                          f"{len(erg['fehler'])} Fehler", flush=True)
                    ctx.agenda.markiere_briefing("rechtsquellen", datum)
            except Exception as exc:
                print(f"[rechtsquellen] Fehler: {exc.__class__.__name__}", flush=True)
            time.sleep(300)

    if ctx.agenda is not None and ctx.notifications is not None:
        threading.Thread(target=loop, daemon=True, name="rechtsquellen-loop").start()


def _start_content_feed_loop(ctx, secrets) -> None:
    """K3: geplanter Content-Feed-Loop -- 1x taeglich 07:00 (DE) volle Pipeline Trends->Ideen->Drafts.

    Trends kostenlos (Brave); Ideen/Drafts ueber den Content-Fachagenten (LLM, guenstiges Modell). Alles
    landet als Kandidat mit Review-Status in Supabase -> LUNA-OS (Trends/Ideen/Drafts) fuers Team. Autonomie
    L1/L2 (nur Kandidaten + melden; kein Auto-Publish, Oeffentlichkeit = CEO-Tor). Nur aktiv mit
    CONTENT_FEED_ENABLED=1; respektiert die Notbremse.
    """
    import threading
    import time
    from datetime import datetime

    if (secrets.get("CONTENT_FEED_ENABLED", "").strip().lower() not in ("1", "true", "yes", "on")):
        return
    from ...governance.supabase import SupabaseAuth, SupabaseClient
    from ...core.hoa_tools import _content_feed
    sb = SupabaseClient(SupabaseAuth.from_env(secrets))
    if not sb.verfuegbar() or ctx.agenda is None:
        return
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("Europe/Berlin")
    except Exception:
        tz = None
    feed = _content_feed(ctx, sb, ctx.leak_secrets)

    def loop():
        time.sleep(60)
        while True:
            try:
                jetzt = datetime.now(tz) if tz else datetime.now()
                datum = jetzt.strftime("%Y-%m-%d")
                if jetzt.hour == 2 and not ctx.agenda.briefing_gesendet("content-feed", datum):
                    # 02:00 statt 07:00 (Backoffice-Nachtfenster, CEO 2026-09-27); Meldungen ins Morgen-Briefing.
                    with hintergrund_modus():
                        feed.pipeline_lauf(max_pro_stufe=5)   # pausen-bewusst; meldet neue Kandidaten je Stufe
                    ctx.agenda.markiere_briefing("content-feed", datum)
            except Exception as exc:
                print(f"[content-feed] Fehler: {exc}", flush=True)
            time.sleep(300)

    threading.Thread(target=loop, daemon=True, name="content-feed-loop").start()


def _leistungsbericht(ctx) -> str:
    """Woechentlicher Leistungsbericht (CDO, regelbasiert). Reels/Cutter-Daten kommen aus den geteilten
    Dateien (Reel-Log bzw. lokaler Cutter-Job-Cache, den die Web-App pflegt) -- kein Supabase-Zugriff."""
    from ...core.content_store import CUTTER_FELDER, ContentStore
    from ...core.nutzung import NutzungStore
    from ...core.agenten_profil import AgentenNutzung
    from ...core.performance_agent import PerformanceAgent
    from ...core.reel_store import ReelStore
    agent = PerformanceAgent(
        reels=ReelStore(ROOT / "reel_freigabe" / "log.jsonl"),
        antraege=ctx.antraege,
        cutter=ContentStore(None, "luna_cutter_jobs", CUTTER_FELDER, ROOT / "cutter_ops" / "jobs_cache.jsonl"),
        aktivitaet=ctx.aktivitaet, kosten=ctx.kosten,
        nutzung=NutzungStore(ROOT / "nutzung" / "log.jsonl"),
        fachagenten=AgentenNutzung(ROOT / "agenten_nutzung" / "log.jsonl"),
        injection=_injection_protokoll())
    return agent.als_text()


def _injection_protokoll():
    from ...core.injection_protokoll import InjectionProtokoll
    return InjectionProtokoll(ROOT / "sicherheit" / "injection.jsonl")


def injection_hinweis(notify) -> int:
    """PROMPT_INJECTION_SCHUTZ I4: neue Verdachtsfaelle aus Mails/Belegen -> ein Telegram-Hinweis (ohne Inhalt)."""
    from ...core.injection_protokoll import hinweis_text
    neu = _injection_protokoll().hinweise(ROOT / "sicherheit" / "hinweis_stand.json")
    if neu and notify:
        notify(hinweis_text(neu), abteilung="CISO/Security", kategorie="security", quelle="input-guard")
    return len(neu)


def _start_briefing_loop(ctx, notify) -> None:
    """Morgen-Briefing 08:00 + Abend-Briefing 20:00 (Europe/Berlin). Token-frugal (regelbasiert)."""
    import threading
    import time
    from datetime import datetime

    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("Europe/Berlin")
    except Exception:
        tz = None  # ohne tzdata: Serverzeit (im Container besser tzdata installieren)
    if ctx.agenda is None or notify is None:
        return
    from ...core.briefing import Briefing

    def _plan():                                    # Briefing-Zeiten aus den Einstellungen (fallback 8/20)
        try:
            cfg = ctx.investment.store.settings()
            return {int(cfg["briefing_morgen_stunde"]): "morgen", int(cfg["briefing_abend_stunde"]): "abend"}
        except Exception:
            return {8: "morgen", 20: "abend"}

    def loop():
        time.sleep(30)
        while True:
            try:
                jetzt = datetime.now(tz) if tz else datetime.now()
                datum = jetzt.strftime("%Y-%m-%d")
                art = _plan().get(jetzt.hour)
                if art and not ctx.agenda.briefing_gesendet(art, datum):
                    text = Briefing(antraege=ctx.antraege, research=ctx.research, watch=ctx.watch,
                                    agenda=ctx.agenda, secrets=ctx.leak_secrets).erstellen(
                                        art, jetzt=jetzt.replace(tzinfo=None) if tz else jetzt)
                    # Proaktive Tages-Insights ans Morgen-Briefing anhaengen (Lagebild: Termine/Mails/Entsch.).
                    if art == "morgen" and ctx.insights is not None:
                        try:
                            text += "\n\n" + ctx.insights.lagebild(
                                jetzt=jetzt.replace(tzinfo=None) if tz else jetzt)
                        except Exception as exc:
                            print(f"[briefing] Lagebild-Fehler: {exc}", flush=True)
                    # Echtes Depot (falls befuellt): kurze Advisory-Zeile ans Briefing anhaengen (rein beratend).
                    try:
                        dz = _depot_briefing_zeile(getattr(ctx, "investment", None))
                        if dz:
                            text += "\n\n" + dz
                    except Exception as exc:
                        print(f"[briefing] Depot-Zeile-Fehler: {exc}", flush=True)
                    # Nachts von den Agenten-Jobs erzeugte Meldungen (Etappe 4) gebuendelt statt Nachtnachrichten.
                    if art == "morgen" and ctx.notifications is not None:
                        try:
                            nacht = ctx.notifications.fuer_briefing()
                            if nacht:
                                zeilen = [f"  - {(n.get('abteilung') or n.get('quelle') or 'LUNA')}: {n['text']}  "
                                          f"(#{n['id'].split('-')[-1]})" for n in nacht]
                                text += "\n\nNachts von den Agenten (Details: „zeig #xxxx\"):\n" + "\n".join(zeilen)
                                for n in nacht:
                                    ctx.notifications.mark_sent(n["id"])
                        except Exception as exc:
                            print(f"[briefing] Nacht-Meldungen-Fehler: {exc}", flush=True)
                    # Backoffice: nachts erledigte Auftraege gebuendelt (CEO-Entscheidung 2026-09-26).
                    if art == "morgen" and getattr(ctx, "backoffice", None) is not None:
                        try:
                            from datetime import timedelta
                            from ...core.auftraege import briefing_zeilen
                            _j = jetzt.replace(tzinfo=None) if tz else jetzt
                            bz = briefing_zeilen(ctx.backoffice, _j - timedelta(hours=12))
                            if bz:
                                text += "\n\nNachts im Backoffice erledigt:\n" + "\n".join(f"  - {z}" for z in bz)
                        except Exception as exc:
                            print(f"[briefing] Backoffice-Fehler: {exc}", flush=True)
                    # Belege seit dem letzten Briefing: von wem, wie hoch, gebucht oder von Hand (CEO 2026-11-06)
                    try:
                        from ...core.beleg_briefing import text as beleg_text, vorheriges_briefing
                        from ...core.buchhaltung import Buchhaltung
                        if (ROOT / "buchhaltung" / "log.jsonl").exists():
                            _j = jetzt.replace(tzinfo=None) if tz else jetzt
                            bt = beleg_text(Buchhaltung(ROOT / "buchhaltung").eintraege(),
                                            vorheriges_briefing(_j, list(_plan())))
                            if bt:
                                text += "\n\n" + bt
                    except Exception as exc:
                        print(f"[briefing] Beleg-Fehler: {exc}", flush=True)
                    if art == "morgen":                     # MONETARISIERUNG M4: wo beim Posten nachzulegen ist
                        try:
                            from ...core.posting_rhythmus import auswertung as _pr_ausw, briefing_zeilen as _pr_zeilen
                            from ...core.reel_store import ReelStore as _RS
                            from ...core.reichweite import Reichweite as _RW
                            _pz = _pr_zeilen(_pr_ausw(_RW(ROOT / "reichweite" / "log.jsonl"),
                                                      _RS(ROOT / "reel_freigabe" / "log.jsonl"), jetzt.date()))
                            if _pz:
                                text += "\n\nPosting-Rhythmus:\n" + "\n".join(f"  - {z}" for z in _pz)
                        except Exception as exc:
                            print(f"[briefing] Posting-Rhythmus-Fehler: {exc.__class__.__name__}", flush=True)
                    notify(text, abteilung="LUNA-Briefing", kategorie="briefing", quelle="briefing",
                           dedup_stunden=0)
                    ctx.agenda.markiere_briefing(art, datum)
                    if art == "morgen":
                        ctx.morgen_briefing = (datum, text)     # JARVIS J2: Vorlage fuer die Sprachnachricht
                # Woechentlicher Leistungsbericht (CDO): Montag ~09:00, regelbasiert/kostenlos.
                # Abschaltbar mit PERFORMANCE_REPORT_ENABLED=0 (Default: an).
                if (jetzt.weekday() == 0 and jetzt.hour == 9
                        and (ctx.secret_dict or {}).get("PERFORMANCE_REPORT_ENABLED", "1").strip().lower()
                        not in ("0", "false", "no", "off")
                        and not ctx.agenda.briefing_gesendet("performance", datum)):
                    try:
                        text = _leistungsbericht(ctx)
                        if text:
                            notify(text, abteilung="CDO", kategorie="performance", quelle="performance",
                                   dedup_stunden=0)
                    except Exception as exc:
                        print(f"[briefing] Leistungsbericht-Fehler: {exc}", flush=True)
                    ctx.agenda.markiere_briefing("performance", datum)
            except Exception as exc:
                print(f"[briefing] Fehler: {exc}", flush=True)
            time.sleep(300)  # alle 5 min pruefen

    threading.Thread(target=loop, daemon=True, name="briefing-loop").start()


def _autonomie_f(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _cash_txt(cash) -> str:
    """' Konto: <cash> USD Cash.' fuer Kauf-Vorschlaege (verfuegbare Balance auf dem Paper-Konto)."""
    return f" Konto: {round(_autonomie_f(cash), 2)} USD Cash." if cash not in (None, "") else ""


def _gv_hinweis(pl_usd, plpc=None) -> str:
    """Deutliches Gewinn/Verlust-Label fuer Verkaufs-Vorschlaege, z. B. '✅ GEWINN +4.20 USD (+15.3%)'."""
    pl = _autonomie_f(pl_usd)
    kopf = "✅ GEWINN" if pl >= 0 else "🔻 VERLUST"
    proz = f" ({plpc:+.1f}%)" if plpc is not None else ""
    return f"{kopf} {pl:+.2f} USD{proz}"


def _autonomie_kontext(eng, forecaster, watch, datum: str) -> dict:
    """Baut den Live-Kontext fuer die Autonomie-Leitplanken (Paper): Equity, Tagesverlust, Kill-Switch,
    genutztes Nacht-Budget + heutige Trades, Track-Record-Freischaltung."""
    konto = (eng.paper_konto() or {}).get("konto") or {}
    equity = _autonomie_f(konto.get("equity"))
    last = _autonomie_f(konto.get("last_equity")) or equity
    tagesverlust = round((1 - equity / last) * 100, 2) if last > 0 else 0.0   # positiv = Verlust
    heute = [p for p in eng.store.list("positions")
             if p.get("modus") == "paper" and p.get("status") == "platziert" and p.get("ts", "")[:10] == datum]
    k = forecaster.live_gesamt()   # NUR Live-Auswertungen (Backtest schaltet keine Autonomie frei)
    freigeschaltet = k.get("n", 0) >= 20 and _autonomie_f(k.get("richtungsquote")) >= 0.55
    return {"equity": equity, "cash": _autonomie_f(konto.get("cash")), "tagesverlust_pct": tagesverlust,
            "kill_switch": bool(watch and watch.store.paused()) or bool(eng.store.vorschlaege_pausiert()),   # + Vorschlagspause
            "nacht_budget_genutzt": round(sum(_autonomie_f(p.get("order_wert")) for p in heute), 2),
            "trades_im_fenster": len(heute), "autonomie_freigeschaltet": freigeschaltet}


def _auto_trade_tick(ctx, eng, forecaster, auto_trader, datum: str) -> None:
    """Ein Auto-Trade-Durchlauf (nur Paper): Top-Chance dimensionieren -> Leitplanken -> autonom / Freigabe."""
    lp = auto_trader.policy.lp
    kontext = _autonomie_kontext(eng, forecaster, ctx.watch, datum)
    chancen = [c for c in forecaster.chancen([], min_konfidenz=lp.min_konfidenz)
               if c.get("asset") in ("aktie", "etf")][:1]   # USD-Werte; Krypto (EUR-Quelle) hier bewusst aussen vor
    for c in chancen:
        preis = eng._aktueller_preis(c["symbol"], c["asset"])
        if not preis or preis <= 0:
            continue
        betrag = round(min(lp.max_position_eur, kontext["equity"] * lp.max_position_pct / 100.0), 2)
        qty = round(betrag / preis, 4)
        if qty <= 0:
            continue
        trade = {"symbol": c["symbol"], "asset": c["asset"], "side": "buy", "betrag_eur": betrag,
                 "konfidenz": c["konfidenz"], "signale": c.get("signale_zahl", 0), "risiko_label": "konservativ"}
        d = auto_trader.entscheide(trade, kontext)
        if d["aktion"] == "auto":
            r = eng.paper_order(c["symbol"], qty, "buy", asset=c["asset"], bestaetigt=True)
            if ctx.notifications:
                ok = r.get("ok")
                ctx.notifications.enqueue(
                    f"Autonome Paper-Order: buy {qty:g} {c['symbol']} (~{betrag} USD) — "
                    f"{'platziert' if ok else 'abgelehnt: ' + str(r.get('grund') or r.get('hinweis'))}.",
                    abteilung="CIO", kategorie="investment", quelle="auto-trade", dedup_stunden=0)
        elif d["aktion"] == "freigabe" and ctx.approvals is not None:
            gruende = "; ".join(d["urteil"]["gruende"][:2]) or "Freigabe noetig"
            frage = (f"Paper-Kauf: {qty:g} {c['symbol']} (~{betrag} USD, Konf. {round(c['konfidenz'] * 100)}%, "
                     f"{c.get('signale_zahl', 0)} Signale).{_cash_txt(kontext.get('cash'))} {gruende}. Ausfuehren?")
            _auto_freigabe(ctx, "auto-trade", {"symbol": c["symbol"], "qty": qty, "side": "buy",
                                               "asset": c["asset"]}, frage)
        # aktion == "skip" -> globaler Schutzschalter -> nichts tun


def _auto_trade_krypto_tick(ctx, eng, forecaster, datum: str) -> None:
    """Nacht-Durchlauf KRYPTO (24/7, Paper): handelt NUR die seltene Top-Chance (strenger Nacht-Filter) in
    winziger Summe. Enge Nacht-Leitplanke -> autonom NACH Track-Record, davor 1-Tap-Freigabe. Die meisten
    Naechte passiert nichts. Downside aktuell nur durch den Mini-Einsatz begrenzt (Stop-Loss noch nicht als
    Order platziert)."""
    from ...investment.autonomy_policy import AutonomyPolicy, Leitplanken
    from ...investment.auto_trader import AutoTrader, ist_nacht_chance
    from ...investment.broker import alpaca_krypto_symbol
    lp = Leitplanken.nacht_krypto()
    trader = AutoTrader(AutonomyPolicy(lp=lp, whitelist=set()))
    kontext = _autonomie_kontext(eng, forecaster, ctx.watch, datum)
    # Top-Krypto-Chance -> nur wenn sie den strengen Filter besteht (hohe Konfidenz, alle Signale einig, hohes Ziel)
    chancen = [c for c in forecaster.chancen([], min_konfidenz=lp.min_konfidenz)
               if c.get("asset") == "krypto"
               and ist_nacht_chance(c, min_konfidenz=lp.min_konfidenz, min_signale=lp.min_signale)]
    if not chancen:
        return                                               # keine wuerdige Chance -> nichts tun (Normalfall)
    c = chancen[0]
    alp = alpaca_krypto_symbol(c["symbol"])
    if not alp:                                              # bei Alpaca nicht handelbar
        return
    usd = eng.market.crypto_preis([c["symbol"]], vs="usd")
    preis = _autonomie_f((usd.get("preise", {}).get(c["symbol"]) or {}).get("usd")) if usd.get("ok") else 0.0
    if preis <= 0:
        return
    betrag = round(min(lp.max_position_eur, kontext["equity"] * lp.max_position_pct / 100.0), 2)
    qty = round(betrag / preis, 6)
    if qty <= 0:
        return
    trade = {"symbol": alp, "asset": "krypto", "side": "buy", "betrag_eur": betrag,
             "konfidenz": c["konfidenz"], "signale": c.get("signale_zahl", 0), "risiko_label": "spekulativ"}
    d = trader.entscheide(trade, kontext)
    if d["aktion"] == "auto":
        r = eng.paper_order(alp, qty, "buy", asset="krypto", bestaetigt=True, preis=preis)
        if ctx.notifications:
            ctx.notifications.enqueue(
                f"Autonome Nacht-Krypto-Order: buy {qty:g} {alp} (~{betrag} USD, Konf. "
                f"{round(c['konfidenz'] * 100)}%, Ziel {c.get('ziel_return_pct'):+.1f}%) — "
                f"{'platziert' if r.get('ok') else 'abgelehnt'}.",
                abteilung="CIO", kategorie="investment", quelle="auto-trade", dedup_stunden=0)
    elif d["aktion"] == "freigabe" and ctx.approvals is not None:
        frage = (f"Nacht-Top-Chance (Krypto, Paper): {qty:g} {alp} (~{betrag} USD, Konf. "
                 f"{round(c['konfidenz'] * 100)}%, {c.get('signale_zahl', 0)} Signale, Ziel "
                 f"{c.get('ziel_return_pct'):+.1f}%).{_cash_txt(kontext.get('cash'))} "
                 f"Autonom erst nach Track-Record. Ausfuehren?")
        _auto_freigabe(ctx, "auto-trade-krypto", {"symbol": alp, "qty": qty, "side": "buy", "asset": "krypto",
                                          "preis": preis}, frage)


def _positionen_index(eng) -> dict:
    """Offene Paper-Positionen -> {normalisiertes Symbol: {order_symbol, qty, asset}}.
    Schluessel: Ticker (Aktie) bzw. Basis (Krypto, z. B. 'BTC') -- damit Live-Kandidaten zugeordnet werden koennen."""
    from ...investment.monitor import krypto_order_symbol
    idx: dict = {}
    broker = getattr(eng, "broker", None)
    if broker is None or not broker.verfuegbar:
        return idx
    for p in broker.positionen():
        asset = "krypto" if p.get("asset_class") == "crypto" else "aktie"
        sym = p.get("symbol") or ""
        if asset == "krypto":
            order_sym = krypto_order_symbol(sym)      # BTCUSD -> BTC/USD
            key = order_sym.split("/")[0]             # BTC
        else:
            order_sym = sym.upper()
            key = order_sym
        idx[key] = {"order_symbol": order_sym, "qty": _autonomie_f(p.get("qty")), "asset": asset,
                    "pl": _autonomie_f(p.get("unrealized_pl")), "plpc": _autonomie_f(p.get("unrealized_plpc")) * 100}
    return idx


def _market_monitor_tick(ctx, eng, monitor, betrag_usd: float = 30.0) -> None:
    """Positions-BEWUSSTER Monitor (nur Paper): Live-Kurse Watchlist+Universum -> auffaellige Bewegungen.
    Nicht im Depot + Dip -> Kauf-Vorschlag. Im Depot + scharfer Abfall -> SCHUTZ-Verkauf-Vorschlag (kein
    Nachkauf!). Anstieg -> Info-Alert (das +15%-Take-Profit macht der Exit-Monitor). Alles per 1-Tap-Freigabe."""
    from ...investment.broker import alpaca_krypto_symbol
    from ...investment.universe import panel
    if ctx.approvals is None:
        return
    quotes: dict = {}
    krypto_ids: list = []
    for w in panel(eng.store.watchlist()):
        sym, asset = w.get("symbol"), w.get("asset", "aktie")
        if asset == "krypto":
            krypto_ids.append(sym)
            continue
        q = eng.market.aktie_quote(sym)
        if q.get("ok") and _autonomie_f(q.get("preis")) > 0:
            quotes[sym] = {"preis": _autonomie_f(q.get("preis")), "asset": asset}
    if krypto_ids:
        r = eng.market.crypto_preis(krypto_ids, vs="usd")
        for cid, v in (r.get("preise") or {}).items() if r.get("ok") else []:
            p = _autonomie_f(v.get("usd"))
            if p > 0:
                quotes[cid] = {"preis": p, "asset": "krypto"}
    idx = _positionen_index(eng)
    cash_txt = _cash_txt(((eng.paper_konto() or {}).get("konto") or {}).get("cash"))
    offene = ctx.approvals.offen()
    offene_sells = {(a.get("payload") or {}).get("symbol") for a in offene if (a.get("payload") or {}).get("side") == "sell"}
    offene_buys = {(a.get("payload") or {}).get("symbol") for a in offene if (a.get("payload") or {}).get("side") == "buy"}
    for c in monitor.beobachte(quotes)[:3]:
        asset, preis = c["asset"], c["preis"]
        if asset == "krypto":
            order_sym = alpaca_krypto_symbol(c["symbol"])
            if not order_sym:
                continue
            key = order_sym.split("/")[0]
        else:
            order_sym = (c["symbol"] or "").upper()
            key = order_sym
        held = idx.get(key)
        if c["richtung"] == "faellt":
            if held:                                          # halten wir -> Schutz-Verkauf statt Nachkauf
                if order_sym in offene_sells or held["qty"] <= 0:
                    continue
                frage = (f"Live-Abfall: {c['symbol']} faellt {c['move_pct']:+.1f}% (kurzfristig) — du haeltst es. "
                         f"Verkauf jetzt = {_gv_hinweis(held['pl'], held['plpc'])}. Position schuetzen? "
                         f"Verkauf {held['qty']:g} {order_sym} (Paper)?")
                _auto_freigabe(ctx, "monitor", {"symbol": order_sym, "qty": held["qty"], "side": "sell",
                                                "asset": asset, "preis": preis}, frage)
            else:                                             # nicht im Depot -> Kauf-Chance
                if order_sym in offene_buys:
                    continue
                qty = round(betrag_usd / preis, 6)
                if qty <= 0:
                    continue
                frage = (f"Live-Dip: {c['symbol']} faellt {c['move_pct']:+.1f}% (kurzfristig). Kauf-Chance im "
                         f"Paper? {qty:g} {order_sym} (~{betrag_usd:g} USD).{cash_txt} Ausfuehren?")
                _auto_freigabe(ctx, "monitor", {"symbol": order_sym, "qty": qty, "side": "buy",
                                                "asset": asset, "preis": preis}, frage)
        elif ctx.notifications is not None:                   # steigt -> Info (Take-Profit macht der Exit-Monitor)
            zusatz = " — im Depot" if held else ""
            ctx.notifications.enqueue(
                f"Live-Bewegung: {c['symbol']} {c['move_pct']:+.1f}% in kurzer Zeit{zusatz}.",
                abteilung="CIO", kategorie="investment", quelle="monitor", dedup_stunden=1)


def _exit_monitor_tick(ctx, eng, *, stop_pct: float = 8.0, target_pct: float = 15.0) -> None:
    """Ueberwacht offene Paper-Positionen: -stop_pct -> AUTOMATISCHER Verkauf (Stop-Loss, Kapitalschutz);
    +target_pct -> 'Gewinn mitnehmen?'-Vorschlag per 1-Tap-Freigabe. Der automatische Stop laeuft auch bei
    aktiver Notbremse (Risiko schliessen ist immer erlaubt)."""
    broker = getattr(eng, "broker", None)
    if broker is None or not broker.verfuegbar:
        return
    from ...investment.monitor import exit_signal, krypto_order_symbol
    offene_sells = {(a.get("payload") or {}).get("symbol") for a in ctx.approvals.offen()
                    if ctx.approvals is not None and (a.get("payload") or {}).get("side") == "sell"}
    for p in broker.positionen():
        sig = exit_signal(p.get("unrealized_plpc"), stop_pct=stop_pct, target_pct=target_pct)
        if not sig:
            continue
        qty = _autonomie_f(p.get("qty"))
        if qty <= 0:
            continue
        asset = "krypto" if p.get("asset_class") == "crypto" else "aktie"
        sym = krypto_order_symbol(p.get("symbol")) if asset == "krypto" else (p.get("symbol") or "")
        preis = _autonomie_f(p.get("current_price")) or None
        plpc = round(_autonomie_f(p.get("unrealized_plpc")) * 100, 1)
        pl_usd = _autonomie_f(p.get("unrealized_pl"))
        if sig == "stop":                                    # Stop-Loss -> automatisch verkaufen
            r = eng.paper_order(sym, qty, "sell", asset=asset, bestaetigt=True, preis=preis)
            if ctx.notifications:
                ctx.notifications.enqueue(
                    f"Auto-Stop-Loss: {qty:g} {sym} verkauft -> {_gv_hinweis(pl_usd, plpc)} — "
                    f"{'ok' if r.get('ok') else 'Fehler: ' + str(r.get('grund') or r.get('hinweis'))}.",
                    abteilung="CIO", kategorie="investment", quelle="exit", dedup_stunden=0)
        elif sig == "target" and ctx.approvals is not None and sym not in offene_sells:   # Take-Profit -> vorschlagen
            frage = (f"Gewinn mitnehmen? {p.get('symbol')}: Verkauf {qty:g} {sym} = "
                     f"{_gv_hinweis(pl_usd, plpc)} (Paper). Ausfuehren?")
            _auto_freigabe(ctx, "take-profit", {"symbol": sym, "qty": qty, "side": "sell", "asset": asset,
                                                "preis": preis}, frage)


def _real_depot_monitor_tick(ctx, eng) -> None:
    """ECHTES Depot -- rein BERATEND: bewertet die manuell gepflegten Positionen live und meldet Stop-Loss-/
    Take-Profit-Schwellen ueber den Notifier. Schwellen + Alert-Schalter kommen aus den Einstellungen.
    KEINE Order, KEINE Approval, KEINE echte Ausfuehrung -- LUNA beraet nur, der CEO handelt selbst."""
    if ctx.notifications is None:
        return
    cfg = eng.store.settings()
    if not cfg.get("depot_alerts", True) or cfg.get("vorschlaege_pausiert"):     # + Vorschlagspause (P1)
        return
    from ...investment.portfolio import real_portfolio, depot_hinweise
    agg = eng.store.real_positionen()
    if not agg["positionen"]:
        return
    dp = real_portfolio(agg["positionen"], eng.market)
    for h in depot_hinweise(dp["positionen"], stop_pct=cfg["depot_stop_pct"], target_pct=cfg["depot_target_pct"]):
        ctx.notifications.enqueue(
            f"Echtes Depot — {h['text']}", abteilung="CIO", kategorie="investment",
            quelle="depot-advisory", dedup_stunden=12)


def _depot_briefing_zeile(eng) -> str | None:
    """Kurze Advisory-Zeile fuers ECHTE Depot im Briefing (Gesamtwert, offene/realisierte G/V, Hinweise).
    None, wenn das Depot leer ist. Rein beratend."""
    if eng is None:
        return None
    from ...investment.portfolio import real_portfolio, depot_hinweise
    agg = eng.store.real_positionen()
    if not agg["positionen"]:
        return None
    dp = real_portfolio(agg["positionen"], eng.market, realisiert=agg["realisiert"])
    s = dp["summe"]
    cur = s.get("waehrung", "USD")
    cfg = eng.store.settings()
    zeilen = [f"Echtes Depot: Gesamtwert {s['gesamtwert']:.2f} {cur} "
              f"(offen {s['gv_abs']:+.2f} {cur} / {s['gv_pct']:+.1f}%; realisiert {s['realisiert']:+.2f} {cur})."]
    if cfg.get("vorschlaege_pausiert"):                    # Vorschlagspause: nur der Stand, keine Hinweise
        return zeilen[0]
    for h in depot_hinweise(dp["positionen"], stop_pct=cfg["depot_stop_pct"], target_pct=cfg["depot_target_pct"]):
        zeilen.append(f"  - {h['text']}")
    return "\n".join(zeilen)


_ALERT_KEYS = {"investment": "alert_investment", "crm": "alert_crm",
               "security": "alert_security", "content": "alert_content"}


def _alert_erlaubt(cfg: dict, kategorie: str) -> bool:
    """Ist diese Push-Kategorie in den Einstellungen aktiviert? (Unbekannte Kategorien immer erlaubt.)"""
    key = _ALERT_KEYS.get((kategorie or "").lower())
    return bool(cfg.get(key, True)) if key else True


def _tz_berlin():
    """Europe/Berlin oder None (dann rechnet der Aufrufer in Systemzeit). Bewusst modulweit:

    In `main()` fehlte die Zuweisung, waehrend der Zustellblock `tz` benutzte -> **NameError bei jedem
    Poll**, gefangen vom umgebenden `except`. Folge: Zwischen dem 09.07. und dem 17.08.2026 wurde
    **keine einzige** proaktive Meldung zugestellt (1106 Stueck blieben in der Outbox liegen), waehrend
    nach aussen alles normal aussah."""
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo("Europe/Berlin")
    except Exception:
        return None


def _in_ruhezeit(cfg: dict, stunde: int) -> bool:
    """„Nicht stoeren"-Fenster aktiv? Unterstuetzt Fenster ueber Mitternacht (z. B. 22->7)."""
    von, bis = cfg.get("ruhezeit_von"), cfg.get("ruhezeit_bis")
    if von is None or bis is None:
        return False
    von, bis = int(von), int(bis)
    if von == bis:
        return False
    return (von <= stunde < bis) if von < bis else (stunde >= von or stunde < bis)


def _start_investment_loop(ctx, secrets) -> None:
    """Automatischer Investment-Screen (advisory, token-frugal/kostenlos): werktags 16:00 DE ein Markt-Screen
    -> Vorschlaege (jeder vom Risk-Agent geprueft) -> Alerts ueber den Notifier; montags 09:00 Wochenprognose.

    Zusaetzlich (Walk-Forward-Lern-Loop, Schritt 1): taeglich ~07:00 ein **Merkmals-/Preis-Snapshot** der
    Watchlist + Benchmarks (SPY/BTC) in den `LoopStore` (lokal + Supabase). Baut unsere eigene Kurs-Historie
    auf -- Grundlage fuer 7-Tage-Prognose, Abgleich und das getrennte Abweichungs-Register.

    Standardmaessig AUS. Aktivierung: INVESTMENT_AUTO_SCREEN=1 (Screen/Prognose) bzw. INV_FEATURE_LOOP=1
    (Merkmals-Sammler). Autonomie-Stufe L1: nur Lesen/Melden, keine Trades, kein Geld.
    """
    import threading
    import time
    from datetime import datetime

    eng = getattr(ctx, "investment", None)
    if eng is None:
        return
    auto_screen = secrets.get("INVESTMENT_AUTO_SCREEN", "").strip().lower() in ("1", "true", "yes", "on")
    feature_loop = secrets.get("INV_FEATURE_LOOP", "").strip().lower() in ("1", "true", "yes", "on")
    monitor_an = secrets.get("INV_MONITOR", "").strip().lower() in ("1", "true", "yes", "on")
    if not (auto_screen or feature_loop or monitor_an):
        return
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("Europe/Berlin")
    except Exception:
        tz = None

    def _letztes_datum(tabelle):
        items = eng.store.list(tabelle)
        return (items[-1].get("ts", "")[:10]) if items else ""

    collector = None
    forecaster = None
    insider_model = None
    auto_trader = None
    if feature_loop:
        from ...governance.supabase import SupabaseAuth, SupabaseClient
        from ...investment.auto_trader import AutoTrader
        from ...investment.features import FeatureCollector
        from ...investment.forecaster import Forecaster
        from ...investment.insider import InsiderModel
        from ...investment.loop_store import LoopStore
        from ...governance.leak_guard import is_redactable_secret
        _auth = SupabaseAuth.from_env(secrets)
        _sb = SupabaseClient(_auth) if _auth.verfuegbar() else None
        _leak = [v for v in secrets.values() if isinstance(v, str) and is_redactable_secret(v)]
        _loop_store = LoopStore(ROOT / "investment" / "features.jsonl", supabase=_sb, secrets=_leak)
        collector = FeatureCollector(eng.market, _loop_store)
        forecaster = Forecaster(_loop_store)
        insider_model = InsiderModel(eng.market, _loop_store)   # v4 = Insider-Discovery (30-Tage, out-of-sample)
        auto_trader = AutoTrader()
    # Autonomer Paper-Trader: standardmaessig AUS; nur Paper; autonom erst nach Track-Record-Freischaltung.
    auto_trade_an = secrets.get("INV_AUTO_TRADE", "").strip().lower() in ("1", "true", "yes", "on")
    # Intraday-Markt-Monitor: standardmaessig AUS; alle ~10 Min Live-Kurse -> Dip-Vorschlaege per Freigabe.
    monitor = None
    if monitor_an:
        from ...investment.monitor import MarketMonitor
        monitor = MarketMonitor()

    def loop():
        time.sleep(45)
        _autotrade_datum = ""
        _autotrade_krypto_datum = ""
        _feature_datum = ""                 # 1x/Tag auch dann, wenn der Store kein heutiges Datum liefert (BF-42)
        _last_monitor = 0.0
        _last_depot = 0.0
        while True:
            try:
                jetzt = datetime.now(tz) if tz else datetime.now()
                datum = jetzt.strftime("%Y-%m-%d")
                # Alle ~10 Min (nur Paper): Positions-Schutz (Stop-Loss/Take-Profit) IMMER; Live-Dip-Monitor optional
                if eng.store.mode() == "paper" and time.time() - _last_monitor > 600:
                    _last_monitor = time.time()
                    cfg = eng.store.settings()              # Schwellen/Betrag aus den Einstellungen
                    _exit_monitor_tick(ctx, eng, stop_pct=cfg["paper_stop_pct"], target_pct=cfg["paper_target_pct"])
                    if monitor is not None:
                        monitor.schwelle = cfg["paper_dip_schwelle_pct"]
                        _market_monitor_tick(ctx, eng, monitor, betrag_usd=cfg["paper_order_betrag_usd"])
                # Alle ~10 Min (unabhaengig vom Modus): ECHTES Depot beraten (nur Hinweise, keine Ausfuehrung)
                if time.time() - _last_depot > 600:
                    _last_depot = time.time()
                    _real_depot_monitor_tick(ctx, eng)
                # Taeglicher Merkmals-/Preis-Snapshot (~07:00) + Abgleich faelliger Prognosen, 1x/Tag
                if (collector is not None and jetzt.hour == 7 and _feature_datum != datum
                        and collector.store.last_datum("inv_features") != datum):
                    _feature_datum = datum
                    # Reine Statusmeldungen (erfasst/ausgewertet/erstellt) nur ins Log, nicht per Telegram (CEO 2026-09-30)
                    r = collector.collect(eng.store.watchlist(), datum=datum)
                    print(f"[investment] Merkmals-Snapshot: {len(r['gesammelt'])} Werte erfasst ({datum}), "
                          f"{len(r['uebersprungen'])} bereits vorhanden.", flush=True)
                    a = forecaster.auswerten(heute=datum)   # 7-Tage-Prognosen gegen die Realitaet abgleichen
                    if insider_model is not None:
                        try:
                            ia = insider_model.auswerten(heute=datum)   # v4: faellige 30-Tage-Insider-Prognosen
                            if ia.get("neu_bewertet"):
                                print(f"[investment] Insider-Prognose-Abgleich (v4): {ia['neu_bewertet']} ausgewertet.",
                                      flush=True)
                        except Exception as exc:
                            print(f"[investment] Insider-Auswerten-Fehler: {exc}", flush=True)
                    if a["neu_bewertet"]:
                        k = a["kennzahlen"].get("gesamt", {})
                        print(f"[investment] Prognose-Abgleich: {a['neu_bewertet']} ausgewertet. "
                              f"MAE {k.get('mae_pct')}% vs. Baseline {k.get('baseline_mae_pct')}%, "
                              f"Richtungsquote {round((k.get('richtungsquote') or 0) * 100)}%.", flush=True)
                # Woechentliche 7-Tage-Prognose (Mo ~09:00), 1x/Tag -- Watchlist + Discovery-Universum
                if forecaster is not None and jetzt.weekday() == 0 and jetzt.hour == 9:
                    _fc = forecaster.store.list("inv_forecasts")
                    if (_fc[-1].get("erstellt_am") if _fc else "") != datum:
                        from ...investment.universe import panel
                        wl = eng.store.watchlist()
                        p = forecaster.prognostizieren(panel(wl), datum=datum)
                        print(f"[investment] 7-Tage-Prognose erstellt: {len(p['erstellt'])} Werte "
                              f"(Modell {forecaster.MODELL_VERSION}, faellig {p['faellig_am']}).", flush=True)
                        # Chancen AUSSERHALB der Watchlist -> je durch den Risk-Agent (engine.vorschlag) -> Alert
                        for ch in forecaster.chancen([w.get("symbol") for w in wl], max_n=3):
                            try:
                                eng.vorschlag(
                                    ch["symbol"], aktion="beobachten",
                                    grund=f"7-Tage-Prognose steigt {ch['ziel_return_pct']:+.1f}% (nicht auf Watchlist)",
                                    asset=ch["asset"], veraenderung_pct=ch["ziel_return_pct"],
                                    konfidenz=ch["konfidenz"], quellen=["7-Tage-Prognose " + forecaster.MODELL_VERSION])
                            except Exception as exc:
                                print(f"[investment] Chancen-Vorschlag-Fehler: {exc}", flush=True)
                        # v4: Insider-Discovery -- Werte mit aktuell frischem Form-4-Cluster-Kauf (30-Tage-Prognose)
                        if insider_model is not None:
                            try:
                                il = insider_model.live_prognosen(datum=datum)
                                if il.get("erstellt"):
                                    print(f"[investment] Insider-Prognosen (v4) erstellt: {', '.join(il['erstellt'])} "
                                          f"(faellig {il['faellig_am']}).", flush=True)
                            except Exception as exc:
                                print(f"[investment] Insider-Live-Prognose-Fehler: {exc}", flush=True)
                # Taeglicher Markt-Screen (werktags ~16:00), 1x/Tag
                if auto_screen and jetzt.weekday() < 5 and jetzt.hour == 16 and _letztes_datum("screening") != datum:
                    r = eng.screen_und_vorschlagen(max_vorschlaege=3)
                    n = len(r.get("erstellt", []))
                    print(f"[investment] Markt-Screen: {n} neue Vorschlaege, "
                          f"{len(r.get('vom_risk_abgelehnt', []))} vom Risk-Agent abgelehnt.", flush=True)
                    try:
                        eng.scorecard_aktualisieren()  # faellige Wochenprognosen auswerten (Track-Record)
                    except Exception as exc:
                        print(f"[investment] Scorecard-Fehler: {exc}", flush=True)
                # Wochenprognose montags ~09:00, 1x/Tag
                if auto_screen and jetzt.weekday() == 0 and jetzt.hour == 9 and _letztes_datum("forecasts") != datum:
                    eng.wochenprognose()
                # Autonomer Paper-Trade Aktien/ETF (werktags ~15:00), 1x/Tag -- nur Paper, AUS by default
                if auto_trade_an and auto_trader is not None and forecaster is not None \
                        and jetzt.weekday() < 5 and jetzt.hour == 15 and _autotrade_datum != datum \
                        and eng.store.mode() == "paper":
                    _autotrade_datum = datum
                    _auto_trade_tick(ctx, eng, forecaster, auto_trader, datum)
                # Nacht-Krypto (24/7, ~02:00), 1x/Nacht -- nur Paper; Krypto=spekulativ -> Freigabe-Buttons
                if auto_trade_an and auto_trader is not None and forecaster is not None \
                        and jetzt.hour == 2 and _autotrade_krypto_datum != datum \
                        and eng.store.mode() == "paper":
                    _autotrade_krypto_datum = datum
                    _auto_trade_krypto_tick(ctx, eng, forecaster, datum)
            except Exception as exc:
                print(f"[investment] Fehler: {exc}", flush=True)
            time.sleep(300)

    threading.Thread(target=loop, daemon=True, name="investment-loop").start()
    aktive = []
    if auto_screen:
        aktive.append("werktags 16:00 Markt-Screen + Mo 09:00 Wochenprognose")
    if feature_loop:
        aktive.append("taeglich 07:00 Merkmals-Snapshot + Prognose-Abgleich, Mo 09:00 7-Tage-Prognose")
    if auto_trade_an:
        aktive.append("werktags 15:00 Auto-Paper-Trade Aktien/ETF + 02:00 Nacht-Krypto (Leitplanken; autonom "
                      "erst nach Track-Record, sonst Freigabe)")
    if monitor_an:
        aktive.append("Intraday-Monitor alle ~10 Min (Live-Dips -> Freigabe-Vorschlaege)")
    print("Investment-Loop aktiv (" + "; ".join(aktive) + ").", flush=True)


def _start_betriebswacht_loop(ctx, notify, secrets) -> None:
    """Betriebs-Wacht: prueft alle 15 Minuten, ob die 24/7-Maschinen wirklich arbeiten.

    Regelbasiert und kostenlos (kein LLM). Meldet Queue-Stau, haengende Jobs, einen stummen Cutter-Worker
    und ausgebliebene naechtliche Reels -- genau die vier stillen Ausfaelle, die im August 2026 tagelang
    unbemerkt blieben. Abschaltbar mit `BETRIEBSWACHT_ENABLED=0`; respektiert die Notbremse.
    """
    import threading
    import time

    from ...core.betriebswacht import pruefe
    from ...core.content_store import CUTTER_FELDER, ContentStore
    from ...core.reel_store import ReelStore

    if notify is None or str(secrets.get("BETRIEBSWACHT_ENABLED", "1")).strip().lower() in ("0", "false",
                                                                                            "no", "off"):
        return

    def _herzschlag():
        """Zeitstempel des letzten Queue-Abrufs (schreibt die Web-App). Fehlt er -> None = keine Pruefung."""
        try:
            p = ROOT / "cutter_ops" / "worker_herzschlag.json"
            return json.loads(p.read_text("utf-8")).get("ts") if p.exists() else None
        except (OSError, ValueError):
            return None

    def _letztes_reel():
        try:
            return ReelStore(ROOT / "reel_freigabe" / "log.jsonl").zuletzt_aktiv()   # Bremse = kein Ausfall
        except Exception:
            return None

    def loop():
        time.sleep(120)                      # dem Bot Zeit zum Hochfahren lassen
        cutter = ContentStore(None, "luna_cutter_jobs", CUTTER_FELDER,
                              ROOT / "cutter_ops" / "jobs_cache.jsonl")   # nur lokaler Cache, kein Supabase
        while True:
            try:
                if ctx.watch is None or not ctx.watch.store.paused():
                    for b in pruefe(jobs=cutter.list(limit=100), herzschlag=_herzschlag(),
                                    letztes_reel=_letztes_reel()):
                        notify(b["text"], abteilung="Betriebs-Wacht", kategorie="fehler",
                               quelle="betriebswacht", detail=b["detail"][:1800])
            except Exception as exc:
                print(f"[wacht] Fehler: {exc}", flush=True)
            time.sleep(900)

    threading.Thread(target=loop, daemon=True, name="betriebswacht-loop").start()


def _start_cfo_loop(ctx, notify) -> None:
    """CFO-Kostenpruefung 1x taeglich nachts (03:00 DE): Freeware-/Abo-/Token-Sparpotenziale -> Push.

    Ein LLM-Lauf/Tag (token-frugal). Manuell jederzeit ueber 'kosten_optimierung'. Respektiert die Notbremse.
    """
    import threading
    import time
    from datetime import datetime

    from ...core.hoa_tools import run_tool
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("Europe/Berlin")
    except Exception:
        tz = None
    if ctx.agenda is None or notify is None:
        return

    def loop():
        time.sleep(60)
        while True:
            try:
                jetzt = datetime.now(tz) if tz else datetime.now()
                datum = jetzt.strftime("%Y-%m-%d")
                paused = ctx.watch is not None and ctx.watch.store.paused()
                if jetzt.hour == 3 and not ctx.agenda.briefing_gesendet("cfo-kosten", datum) and not paused:
                    with hintergrund_modus():                 # lokal ueber das Backoffice (Etappe 4)
                        res = run_tool("kosten_optimierung", {}, ctx)
                    stat = ctx.kosten.monat() if ctx.kosten is not None else {}
                    kopf = (f"Laufende Modellkosten {stat.get('monat', '')}: ca. {stat.get('gesamt_eur', 0)} EUR "
                            f"(je Provider: {stat.get('je_provider', {})}).\n\n" if stat else "")
                    if res.get("ok"):
                        notify("Tägliche Kostenprüfung — Vorschläge liegen vor.",
                               abteilung="CFO/Finance", kategorie="kosten", quelle="cfo-loop",
                               detail=(kopf + str(res.get("vorschlaege", "")))[:1800], dedup_stunden=0,
                               nach_briefing=True)
                    ctx.agenda.markiere_briefing("cfo-kosten", datum)
            except Exception as exc:
                print(f"[cfo] Fehler: {exc}", flush=True)
            time.sleep(300)

    threading.Thread(target=loop, daemon=True, name="cfo-loop").start()


def _fallbacks(secrets: dict, cfg: dict, bereich: str = "chat") -> list[dict]:
    """Ausweich-Reihenfolge nach Claude (CLAUDE_AKTIV C1, CEO 2026-10-23): lokales LLM (`core/lokal_llm.py`, wenn fuer
    den Bereich per .env aktiv; `zuerst` = sogar vor Claude), dann Gemini, dann OpenAI -- jeweils nur mit gesetztem Key."""
    from ...core.claude_api import gemini_aus, gemini_key
    from ...core.lokal_llm import eintrag
    from ...core.model_router import GEMINI_BASE_URL
    v = cfg.get("voice", {})
    lokal = eintrag(secrets, bereich)
    if not lokal and gemini_aus(secrets) and bereich != "chat":
        # C4: ohne Gemini ist das lokale Modell der Notfall-Ersatz -- auch fuer Bereiche ohne eigene Einstellung
        lokal = eintrag(secrets, "chat")
        if lokal:
            lokal = lokal | {"zuerst": False}
    return ([lokal] if lokal else []) + [
        {"name": "gemini", "key": gemini_key(secrets), "base_url": GEMINI_BASE_URL,
         "model": v.get("gemini_model", "gemini-2.5-flash")},
        {"name": "openai", "key": secrets.get("OPENAI_API_KEY", ""), "base_url": None,
         "model": v.get("openai_model", "gpt-4o-mini")},
    ]


def main() -> None:
    cfg = _load_config()
    secrets = _load_secrets()
    token = secrets.get("TELEGRAM_BOT_TOKEN")
    if not token:
        print("TELEGRAM_BOT_TOKEN fehlt in orchestrator/.env. Bot via @BotFather erstellen und Token "
              "eintragen.", file=sys.stderr)
        raise SystemExit(2)
    allowed = secrets.get("TELEGRAM_ALLOWED_CHAT_ID", "").strip()
    deepgram = secrets.get("DEEPGRAM_API_KEY", "")
    language = cfg.get("voice", {}).get("language", "de")

    from ...core.hoa_conversation import HoaConversation
    from ...core import input_guard as _ig
    _ig.protokoll_setzen(_injection_protokoll())          # PROMPT_INJECTION_SCHUTZ I4 (nur im Betrieb)
    from ...core import netz_auftraege as _na
    _na.statistik_setzen(ROOT / "sicherheit" / "netz_agent.jsonl")   # NETZ_AGENT Q5: Statistik fuer den CISO-Bericht
    ctx, _ = _build_ctx(cfg, secrets)
    model = cfg.get("voice", {}).get("llm_model", "claude-sonnet-5-5")
    sessions: dict[int, HoaConversation] = {}
    awaiting_betrag: dict[int, dict] = {}   # chat_id -> Order-Parameter, wenn auf 'Andere Summe' gewartet wird

    print("Telegram-Bot bereit." + ("" if allowed else " WARNUNG: keine TELEGRAM_ALLOWED_CHAT_ID gesetzt."))
    try:
        watch_h = float(secrets.get("WATCH_INTERVAL_HOURS", "") or 6)
    except ValueError:
        watch_h = 6.0
    from ...core.self_maintenance import SelfMaintenance
    maintenance = SelfMaintenance(secrets=ctx.secret_dict or {}, watch=ctx.watch, google=ctx.google,
                                  repo_root=ROOT, notify=ctx.notifications.enqueue)
    _start_watch_loop(ctx.watch, watch_h, maintenance=maintenance, notify=ctx.notifications.enqueue)
    print(f"Watch-Loop aktiv (alle {watch_h:g} h, kostenlos: GitHub + 1 Fachbereich/Tick + IT-Healthcheck).",
          flush=True)
    _start_briefing_loop(ctx, ctx.notifications.enqueue)
    print("Briefing-Loop aktiv (Morgen 08:00 + Abend 20:00, Europe/Berlin).", flush=True)
    _start_cfo_loop(ctx, ctx.notifications.enqueue)
    print("CFO-Kostenloop aktiv (taeglich 03:00, Freeware/Abos/Token-Sparpotenziale).", flush=True)
    _start_betriebswacht_loop(ctx, ctx.notifications.enqueue, secrets)
    if str(secrets.get("BETRIEBSWACHT_ENABLED", "1")).strip().lower() not in ("0", "false", "no", "off"):
        print("Betriebs-Wacht aktiv (alle 15 min: Queue-Stau, haengende Jobs, stummer Worker, kein Reel).",
              flush=True)
    _start_selfdev_loop(ctx, secrets)
    if secrets.get("SELF_DEV_ENABLED", "").strip().lower() in ("1", "true", "yes", "on"):
        print("Self-Dev-Loop aktiv (woechentlich 04:00, 1 Bereich -> Antrag mit Freigabe-Push, Dubletten-Filter).",
              flush=True)
    _start_investment_loop(ctx, secrets)  # nur aktiv mit INVESTMENT_AUTO_SCREEN=1
    _start_content_feed_loop(ctx, secrets)  # K3: nur aktiv mit CONTENT_FEED_ENABLED=1
    if secrets.get("CONTENT_FEED_ENABLED", "").strip().lower() in ("1", "true", "yes", "on"):
        print("Content-Feed-Loop aktiv (taeglich 07:00, Pipeline Trends->Ideen->Drafts -> Kandidaten in "
              "LUNA-OS).", flush=True)
    _start_security_loop(ctx, secrets)  # Phase 21: nur aktiv mit SECURITY_AUDIT_ENABLED=1
    _start_netzwerk_loop(ctx, secrets, token, allowed)   # NETZWERK_WACHE: nur aktiv mit NETZWERK_WACHE=1
    _start_radar_loop(ctx, secrets, token, allowed)      # MODELL_RADAR: an (aus mit MODELL_RADAR=0)
    _start_skill_loop(ctx, secrets, token, allowed)      # SKILL_WERKSTATT: an (aus mit SKILL_WERKSTATT=0)
    if secrets.get("SECURITY_AUDIT_ENABLED", "").strip().lower() in ("1", "true", "yes", "on"):
        print("Security-Audit-Loop aktiv (taeglich 04:00, regelbasiert, L1-Meldung).", flush=True)
    _start_buchhaltung_loop(ctx)
    _start_social_loop(ctx)                   # SOCIAL_ZAHLEN_NETZ N1: Social-Zahlen taeglich mit Nachholen/Nachversuch
    _start_app_kennzahlen_loop(ctx, secrets)   # APP_KENNZAHLEN AK3: Tageskennzahlen der App (aus mit APP_KENNZAHLEN_AN=0)
    _start_meta_stories_loop(ctx, secrets)     # META_ZAHLEN MZ3: Instagram-Stories stuendlich sichern (aus mit META_ZAHLEN=0)
    _start_twitch_live_loop(ctx, secrets)      # SOCIAL_ZAHLEN_NETZ N7c: Twitch-Streams alle 5 Min. (ohne Zugang untaetig)
    _start_todo_loop(ctx, token, allowed)   # TODOS_ROADMAP T2: To-do-Erinnerungen (aus mit AUFGABEN_ERINNERUNG=0)
    _start_alltag_loop(ctx, token, allowed)  # JARVIS_ALLTAG J2/J3: Briefing als Sprachnachricht, Abfahrts-Erinnerung
    _start_gedaechtnis_loop(ctx, secrets)    # JARVIS J8: Suchverzeichnis der Bedeutungssuche (stuendlich)
    _start_rechtsquellen_loop(ctx)  # CLO_AUSBAU C3: Rechtsquellen aller Agenten-Skills (CLO, CFO) naechtlich 04:30 auf Aenderungen pruefen  # KUNDEN_FINANZEN Etappe 1: Integritaetspruefung 05:00, nur melden
    offset = 0
    _last_poll = 0.0
    _last_mailauftrag = 0.0
    tz = _tz_berlin()          # wurde hier vergessen -> NameError im Zustellblock (siehe _tz_berlin)
    try:                                           # Nachzustellungs-Lawine verhindern (siehe verwerfe_alte)
        # 3 Stunden: Nach einer Zustellstoerung ist nur noch das Aktuelle handlungsrelevant -- alles
        # Aeltere steht weiterhin in notifications/log.jsonl und ist ueber LUNA abrufbar. Beim ersten Start
        # nach der Reparatur haetten 24 h sonst 58 Meldungen am Stueck ausgeloest.
        # Alles hier ist Komfort: **nichts davon darf den Bot am Starten hindern** -> breiter Fang.
        if ctx.notifications is not None:
            _liegengeblieben = ctx.notifications.verwerfe_alte(stunden=3)
            if _liegengeblieben:
                print(f"[notify] {_liegengeblieben} Meldungen aelter als 3 h verworfen.", flush=True)
                ctx.notifications.enqueue(
                    f"{_liegengeblieben} ältere Meldungen habe ich verworfen — sie lagen in der Outbox, "
                    f"weil die Zustellung gestört war. Ab jetzt kommen Meldungen wieder normal an.",
                    abteilung="LUNA", kategorie="info", quelle="notify-reparatur", dedup_stunden=0)
    except Exception as exc:
        print(f"[notify] Outbox-Aufraeumen uebersprungen: {exc}", flush=True)
    crm_sync = None
    if getattr(ctx, "crm", None) is not None and getattr(ctx.crm, "projektor", None) is not None:
        from ...core.crm_sync import CrmSync
        crm_sync = CrmSync(ctx.crm, ctx.crm.projektor.client, cursor_path=ROOT / "crm" / "sync_cursor.txt")
    while True:
        if _PO_AUSLESEN:                                  # P2: Fotos des letzten Stapels (Album) gesammelt auslesen
            try:
                _po_auslesen(token, secrets)
            except Exception as exc:
                print(f"[postings] Auslesen: {exc.__class__.__name__}", flush=True)
        upd = _api(token, "getUpdates", {"offset": offset, "timeout": 30}, timeout=35)
        # Alle ~15 min kostenlos: neue Mails/Termin-Kollisionen pruefen + steckengebliebene Tickets schliessen.
        import time as _t
        if allowed and ctx.google is not None and _t.time() - _last_mailauftrag > 120:
            _last_mailauftrag = _t.time()            # Auftrag per weitergeleiteter Mail (nur der Text des CEO zaehlt)
            try:
                from ...core.mail_auftraege import MailAuftragStore, nachricht as _ma_nachricht, neue_auftraege
                _abs = [x for x in str(secrets.get("BELEG_ABSENDER", BELEG_ABSENDER_STANDARD)).split(",") if x.strip()]
                for _ma in neue_auftraege(ctx.google, MailAuftragStore(ROOT / "mail_auftraege" / "log.jsonl"), ceo=_abs):
                    _cid = int(allowed)
                    _conv = sessions.setdefault(_cid, HoaConversation(
                        ctx, model=model, api_key=secrets["ANTHROPIC_API_KEY"], fallbacks=_fallbacks(secrets, cfg),
                        effort=cfg.get("voice", {}).get("chat_effort", "low")))
                    try:
                        _antwort = _conv.respond(_ma_nachricht(_ma))
                    except Exception as exc:
                        sessions.pop(_cid, None)
                        print(f"[mail-auftrag] Fehler: {exc.__class__.__name__}", flush=True)
                        _antwort = "Den Auftrag konnte ich gerade nicht bearbeiten – schreib ihn mir bitte hier noch einmal."
                    _n = {"chat_id": allowed, "text": fuer_telegram(f"📧 Zu deiner weitergeleiteten Mail „{_ma['betreff']}“:\n\n"
                                                                    f"{_antwort}")[:4000]}
                    if ctx.knoepfe:
                        _n["reply_markup"] = json.dumps({"inline_keyboard": [ctx.knoepfe[i:i + 2] for i in range(0, len(ctx.knoepfe), 2)]})
                        ctx.knoepfe.clear()
                    _api(token, "sendMessage", _n)
                    _deliver_approvals(token, allowed, ctx)
            except Exception as exc:
                print(f"[mail-auftrag] {exc.__class__.__name__}: {str(exc)[:120]}", flush=True)
        if _t.time() - _last_poll > 900:
            _last_poll = _t.time()
            try:                                   # Herzschlag fuer den Waechter auf dem MACO470 (BETRIEB Etappe 3)
                from ...core.betriebswaechter import herzschlag_schreiben
                herzschlag_schreiben(ROOT / "orchestrator" / "state" / "bot_herzschlag.json")
            except Exception as exc:
                print(f"[herzschlag] {exc}", flush=True)
            try:                                   # PROJEKTBERICHT P2: Kennzahlen 7 Tage nach Veroeffentlichung (09-21 Uhr)
                if allowed and 9 <= (datetime.now(tz) if tz else datetime.now()).hour < 21 \
                        and (ROOT / "buchhaltung" / "log.jsonl").exists():
                    _kennzahlen_erinnern(token, allowed)
            except Exception as exc:
                print(f"[postings] Erinnerung: {exc.__class__.__name__}: {exc}", flush=True)
            try:
                if ctx.watch is not None and not ctx.watch.store.paused():
                    ctx.watch.mail_tick()
                    ctx.watch.kalender_tick()
                if ctx.research is not None:
                    ctx.research.aufraeumen(stunden=1)
                if crm_sync is not None:          # Rueckschreiben: HCC-CRM-Aenderungen lokal uebernehmen
                    crm_sync.pull()
                # Phase 19: CRM-Akten mit passenden Gmail-Mails anreichern (Kanal 'mail'; dedupliziert).
                if ctx.crm is not None and ctx.google is not None \
                        and (ctx.watch is None or not ctx.watch.store.paused()):
                    from ...core.crm_mail import CrmMailTracker
                    CrmMailTracker(crm=ctx.crm, google=ctx.google,
                                   eigene_adresse=secrets.get("GOOGLE_ACCOUNT_EMAIL", "luna.hanserautisch@gmail.com"),
                                   secrets=ctx.leak_secrets,
                                   ceo_adressen=str(secrets.get("BELEG_ABSENDER", BELEG_ABSENDER_STANDARD)).split(","),
                                   notify=(ctx.notifications.enqueue if ctx.notifications else None)).lauf()
                # LUNA_GOOGLE_KONTO Etappe 4: Kundenantworten auf gesendete Angebote erkennen und melden.
                if ctx.google is not None and (ROOT / "buchhaltung" / "log.jsonl").exists() \
                        and (ctx.watch is None or not ctx.watch.store.paused()):
                    try:
                        from ...core.angebote import AngebotStore, antworten_pruefen
                        from ...core.buchhaltung import Buchhaltung
                        from ...core.kunden import KundenStore
                        _bh = Buchhaltung(ROOT / "buchhaltung")
                        antworten_pruefen(AngebotStore(_bh, KundenStore(_bh)), ctx.google,
                                          eigene_adresse=secrets.get("GOOGLE_ACCOUNT_EMAIL", "luna.hanserautisch@gmail.com"),
                                          notify=(ctx.notifications.enqueue if ctx.notifications else None))
                    except Exception as exc:
                        print(f"[angebote] Antwort-Pruefung: {exc}", flush=True)
                # MAILVERSAND_ALLINKL M2: Kundenantworten im Postfach luna@ (nur wenn der Kundenversand auf All-Inkl steht)
                if (ROOT / "buchhaltung" / "log.jsonl").exists() and (ctx.watch is None or not ctx.watch.store.paused()):
                    try:
                        from ...governance.allinkl_mail import AllInklMail, kundenversand
                        _sec = _load_secrets()
                        _pf = AllInklMail(_sec)
                        if kundenversand(_sec) == "allinkl" and _pf.verfuegbar():
                            from ...core.buchhaltung import Buchhaltung
                            from ...core.kunden import KundenStore
                            from ...core.mail_antworten import antworten_pruefen as _imap_antworten
                            _bh = Buchhaltung(ROOT / "buchhaltung")
                            _imap_antworten(_bh, KundenStore(_bh), _pf,
                                            eigene=[_pf.adresse, _sec.get("GOOGLE_ACCOUNT_EMAIL", "")]
                                            + str(_sec.get("BELEG_ABSENDER", BELEG_ABSENDER_STANDARD)).split(","),   # CEO nie Kunde
                                            notify=(ctx.notifications.enqueue if ctx.notifications else None))
                    except Exception as exc:
                        print(f"[mail_antworten] {exc.__class__.__name__}", flush=True)
                    try:                                   # KONTAKTE K5: Postfach nils@ -- nur Antworten auf LUNAs Kontakt-Mails
                        from ...governance.allinkl_mail import NilsMail
                        _sec = _load_secrets()
                        _np = NilsMail(_sec)
                        if _np.verfuegbar():
                            from ...core.buchhaltung import Buchhaltung
                            from ...core.kunden import KundenStore
                            from ...core.mail_antworten import antworten_pruefen as _imap_antworten
                            _bh = Buchhaltung(ROOT / "buchhaltung")
                            _imap_antworten(_bh, KundenStore(_bh), _np, nur_kontakt=True,
                                            eigene=[_np.adresse, _sec.get("ALLINKL_ABSENDER", ""), _sec.get("GOOGLE_ACCOUNT_EMAIL", "")]
                                            + str(_sec.get("BELEG_ABSENDER", BELEG_ABSENDER_STANDARD)).split(","),
                                            notify=(ctx.notifications.enqueue if ctx.notifications else None))
                    except Exception as exc:
                        print(f"[mail_antworten nils] {exc.__class__.__name__}", flush=True)
                    try:                                   # NILS_MAIL_ABGLEICH: Geschaeftsmails von nils@ (Ein+Aus) in die Akte
                        from ...governance.allinkl_mail import NilsMail
                        _sec = _load_secrets()
                        _np = NilsMail(_sec)
                        if _np.verfuegbar():
                            from ...core.buchhaltung import Buchhaltung
                            from ...core.kunden import KundenStore
                            from ...core.nils_abgleich import lauf as _nils_abgleich
                            _bh = Buchhaltung(ROOT / "buchhaltung")
                            _r = _nils_abgleich(_bh, KundenStore(_bh), _np, env=_sec,
                                                eigene=[_sec.get("ALLINKL_ABSENDER", ""), _sec.get("GOOGLE_ACCOUNT_EMAIL", "")]
                                                + str(_sec.get("BELEG_ABSENDER", BELEG_ABSENDER_STANDARD)).split(","))
                            if _r.get("fehler"):
                                print(f"[nils_abgleich] {_r['fehler']}", flush=True)
                    except Exception as exc:
                        print(f"[nils_abgleich] {exc.__class__.__name__}", flush=True)
                # LUNA_GOOGLE_KONTO Etappe 6: Belege ausser Haus in LUNAs Drive (+ taeglicher Stand ab 03:00).
                if ctx.google is not None and (ROOT / "buchhaltung" / "log.jsonl").exists() \
                        and (ctx.watch is None or not ctx.watch.store.paused()):
                    try:
                        from ...core.beleg_sicherung import belege_sichern, stand_sichern
                        from ...core.buchhaltung import Buchhaltung, jetzt as _bh_jetzt
                        _bh = Buchhaltung(ROOT / "buchhaltung")
                        belege_sichern(_bh, ctx.google, notify=(ctx.notifications.enqueue if ctx.notifications else None))
                        try:                                     # PROMPT_INJECTION_SCHUTZ I4: Hinweis bei Verdacht in Mails/Belegen
                            injection_hinweis(ctx.notifications.enqueue if ctx.notifications else None)
                        except Exception as exc:
                            print(f"[injection_hinweis] {exc.__class__.__name__}", flush=True)
                        # CEO 2026-09-28: Nachfass-/Faelligkeits-Termine erledigter Angebote/Rechnungen nachholend loeschen
                        from ...core.erinnerungen import erledigte_entfernen
                        erledigte_entfernen(_bh, ctx.google)
                        _j = _bh_jetzt()
                        if _j.hour >= 3 and ctx.agenda is not None \
                                and not ctx.agenda.briefing_gesendet("drive-stand", _j.date().isoformat()):
                            if stand_sichern(_bh, ctx.google).get("ok"):
                                ctx.agenda.markiere_briefing("drive-stand", _j.date().isoformat())
                        # Etappe 22: einmal pro Woche (Sonntag ab 06:00) Firmendaten mit Luecken recherchieren -- nur
                        # Vorschlaege, uebernommen wird nie automatisch; Hinweis kommt ins Morgen-Briefing
                        _woche = f"{_j.isocalendar()[0]}-W{_j.isocalendar()[1]:02d}"
                        if (_j.weekday() == 6 and _j.hour >= 6 and ctx.agenda is not None
                                and not ctx.agenda.briefing_gesendet("firmendaten", _woche)):
                            ctx.agenda.markiere_briefing("firmendaten", _woche)
                            try:
                                from ...core.firmendaten import FirmenRecherche, wochenlauf
                                from ...core.kunden import KundenStore as _KS
                                from ...core.netz_auftraege import such_funktion   # NETZ_AGENT Q3
                                _suche = such_funktion(anzahl=8)
                                _ks = _KS(_bh)
                                _neu = wochenlauf(_ks, FirmenRecherche(_ks, suche=_suche))
                                if _neu and ctx.notifications:
                                    ctx.notifications.enqueue(
                                        f"🔎 Firmendaten: Vorschläge für {len(_neu)} Firma/Firmen gefunden ({', '.join(_neu)}) "
                                        "-- in LUNA-OS unter Kunden/Stammdaten prüfen und übernehmen.",
                                        abteilung="CDO", kategorie="finanzen", quelle="firmendaten", nach_briefing=True)
                            except Exception as exc:
                                print(f"[firmendaten] Wochenlauf: {exc}", flush=True)
                        # KUNDEN_FINANZEN Etappe 6: vom CEO an LUNA weitergeleitete Belege uebernehmen
                        from ...core.eingangsbelege import EingangStore, mail_eingang_pruefen
                        from ...core.auftraege import AuftragStore
                        from ...core.firmenakte import akte_ablage          # BF-113
                        _abs = [x for x in str(secrets.get("BELEG_ABSENDER", BELEG_ABSENDER_STANDARD)).split(",") if x.strip()]
                        mail_eingang_pruefen(EingangStore(_bh), ctx.google, absender=_abs,
                                             backoffice=AuftragStore(ROOT / "backoffice" / "log.jsonl", secrets=ctx.leak_secrets),
                                             notify=(ctx.notifications.enqueue if ctx.notifications else None),
                                             gesehen=_BELEG_MAILS_GESEHEN, akte=akte_ablage(_bh, ceo=_abs, luna=secrets.get("GOOGLE_ACCOUNT_EMAIL",
                                                                                          "luna.hanserautisch@gmail.com")))
                        try:                                          # Etappe 25: Zeit laeuft seit >= 10 h -> einmal nachfragen
                            from ...core.zeiterfassung import erinnerung_faellig
                            _lz = _zeiterfassung().laufend()
                            if (erinnerung_faellig(_lz) and ctx.agenda is not None and ctx.notifications
                                    and not ctx.agenda.briefing_gesendet("zeit-erinnerung", _lz["id"])):
                                ctx.agenda.markiere_briefing("zeit-erinnerung", _lz["id"])
                                ctx.notifications.enqueue(
                                    f"⏱ Die Zeit läuft seit {_lz['start'][8:10]}.{_lz['start'][5:7]}. {_lz['start'][11:16]} Uhr – "
                                    "vergessen zu stoppen? „Bin wieder zuhause“ stoppt sie; falsche Zeiten korrigierst du in "
                                    "LUNA-OS am Auftrag.", abteilung="CFO", kategorie="finanzen", quelle="zeiterfassung")
                        except Exception as exc:
                            print(f"[zeit] Erinnerung: {exc}", flush=True)
                        try:                                          # Etappe 24: Firmenakte (CC/BCC, weitergeleitet)
                            from ...core.firmenakte import Firmenakte, mails_pruefen
                            from ...core.kunden import KundenStore as _KS2
                            mails_pruefen(Firmenakte(_bh, _KS2(_bh)), ctx.google, ceo=_abs,
                                          luna=secrets.get("GOOGLE_ACCOUNT_EMAIL", "luna.hanserautisch@gmail.com"),
                                          gesehen=_AKTE_MAILS_GESEHEN)
                            from ...core.firmenakte import akte_mails_wegsortieren   # CEO 2026-11-19: gelesen + LUNA/Akte
                            akte_mails_wegsortieren(Firmenakte(_bh, _KS2(_bh)), ctx.google)
                        except Exception as exc:
                            print(f"[akte] Mails: {exc}", flush=True)
                        # Fremdwaehrung (z. B. Meta in USD): KI-Vorschlaege holen, dann Kalender „Euro-Betrag eintragen“
                        from ...core.eingangsbelege import fremdwaehrung_erinnern, llm_ergebnisse_uebernehmen
                        llm_ergebnisse_uebernehmen(EingangStore(_bh), AuftragStore(ROOT / "backoffice" / "log.jsonl",
                                                                                   secrets=ctx.leak_secrets))
                        try:                                          # Etappe 20: Euro-Betrag zum EZB-Kurs vorschlagen
                            from ...core.wechselkurse import EzbKurse, kurse_ergaenzen
                            kurse_ergaenzen(EingangStore(_bh), EzbKurse(_bh.dir / "wechselkurse.json"))
                        except Exception as exc:
                            print(f"[belege] EZB-Kurse: {exc}", flush=True)
                        fremdwaehrung_erinnern(EingangStore(_bh), ctx.google)
                        # Etappe 10: Frist einer Mahnung abgelaufen -> naechste Stufe per Telegram anfragen (1x taeglich,
                        # 08-20 Uhr); gesendet wird nur nach ✅ des CEO (Geld/Recht nie autonom)
                        if 8 <= _j.hour < 20 and ctx.agenda is not None and allowed:
                            from ...core.kunden import KundenStore as _KS
                            from ...core.mahnungen import MahnStore, folgemahnung_frage
                            _ks = _KS(_bh)
                            _ze = str(secrets.get("ZAHLUNGSERINNERUNG_VORSCHLAG", "1")).strip().lower() not in ("0", "false", "nein", "off")
                            for _f in MahnStore(_bh, _ks).faellige_folgemahnungen(erinnerung=_ze):
                                _schl = f"mahnfrage:{_f['rechnung']}:{_f['stufe']}"
                                _tag = "einmal" if _f["stufe"] == 0 else _j.date().isoformat()   # Z2: Erinnerung nur 1x fragen
                                if ctx.agenda.briefing_gesendet(_schl, _tag):
                                    continue
                                try:
                                    _v = MahnStore(_bh, _ks).berechnen(_f["rechnung"], erinnerung=_f["stufe"] == 0)
                                except (ValueError, KeyError) as _exc:
                                    print(f"[mahnung] {_f['rechnung']}: {_exc}", flush=True)
                                    continue
                                _cb = f"mah:{_f['rechnung']}:{_f['stufe']}"
                                _kb = {"inline_keyboard": [[{"text": "✅ Senden", "callback_data": _cb + ":y"},
                                                            {"text": "❌ Nicht senden", "callback_data": _cb + ":n"}]]}
                                _name = (_ks.firma(_v["firma"]) or {}).get("name", _v["firma"])
                                if _api(token, "sendMessage", {"chat_id": allowed, "text": fuer_telegram(folgemahnung_frage(_v, _name)),
                                                               "reply_markup": json.dumps(_kb)}).get("ok"):
                                    ctx.agenda.markiere_briefing(_schl, _tag)
                    except Exception as exc:
                        print(f"[beleg-sicherung] {exc}", flush=True)
                # Instagram-DM-Poll: opt-in INSTAGRAM_DM_POLL=1. Token selbst-erneuernd (INSTAGRAM_USER_TOKEN
                # + INSTAGRAM_APP_SECRET -> permanenter Seiten-Token) oder statisch (INSTAGRAM_ACCESS_TOKEN).
                # Manuell jederzeit via Tool `crm_dm_abrufen`.
                _ig_id = secrets.get("INSTAGRAM_IG_USER_ID")
                _ig_poll_an = str(secrets.get("INSTAGRAM_DM_POLL", "")).strip().lower() in ("1", "true", "yes", "on")
                if _ig_poll_an and ctx.crm is not None and _ig_id \
                        and (ctx.watch is None or not ctx.watch.store.paused()):
                    from ...core.crm_instagram import CrmInstagramTracker
                    from ...governance.instagram_token import ig_reader_aus_env
                    _ig_reader = ig_reader_aus_env(secrets)
                    if _ig_reader.verfuegbar:
                        CrmInstagramTracker(crm=ctx.crm, reader=_ig_reader, secrets=ctx.leak_secrets,
                                            notify=(ctx.notifications.enqueue if ctx.notifications else None)).lauf()
                # Collab-Radar: EINMAL PRO TAG das Voll-Postfach spiegeln + neue Gespraeche analysieren
                # (opt-in IG_RADAR_AUTO=1; Modell via IG_ANALYSE_MODELL). Tages-Drossel ueber WatchStore.last_run
                # -> laeuft nicht in jedem 15-Min-Tick (Meta-/Kosten-schonend). Manuell: ig_postfach_sync/ig_analyse.
                _radar_an = str(secrets.get("IG_RADAR_AUTO", "")).strip().lower() in ("1", "true", "yes", "on")
                if _radar_an and _ig_id and ctx.watch is not None and not ctx.watch.store.paused():
                    _heute = __import__("datetime").datetime.now().date().isoformat()
                    _lr = ctx.watch.store.last_run("ig_radar")
                    if not _lr or str(_lr)[:10] != _heute:
                        ctx.watch.store.mark_run("ig_radar")
                        from ...core.ig_inbox import IgInboxStore, IgInboxSync
                        from ...core.ig_analyse import IgAnalyzer, analyse_llm_aus_env
                        from ...governance.instagram_token import ig_reader_aus_env
                        _rreader = ig_reader_aus_env(secrets)
                        if _rreader.verfuegbar:
                            _rstore = IgInboxStore(ROOT / "ig_inbox" / "log.jsonl", secrets=ctx.leak_secrets)
                            IgInboxSync(store=_rstore, reader=_rreader).voll_sync(wochen=8, zeit_budget_s=120)
                            _az = IgAnalyzer(llm=analyse_llm_aus_env(secrets),
                                             modell=secrets.get("IG_ANALYSE_MODELL", "claude-haiku-5-5"))
                            if _az.verfuegbar():
                                _az.analysiere_store(_rstore)
            except Exception as exc:
                print(f"[poll] Fehler: {exc}", flush=True)
        # Proaktive Outbox zustellen -- LUNA/Watcher melden sich unaufgefordert beim CEO.
        # Einstellungen: "Nicht stoeren"-Fenster haelt Pushes zurueck (bleiben pending); abgeschaltete
        # Alert-Arten werden verworfen. Freigaben/Approvals laufen getrennt und sind nicht betroffen.
        if allowed and ctx.notifications is not None:
            try:
                _cfg = ctx.investment.store.settings() if getattr(ctx, "investment", None) else {}
                _stunde = (datetime.now(tz) if tz else datetime.now()).hour
                # "Nicht stoeren" aktiv -> leere Liste, Pushes bleiben pending und kommen nach dem Fenster.
                _pending = [] if _in_ruhezeit(_cfg, _stunde) else ctx.notifications.zustellbar()[:10]
                for n in _pending:
                    if not _alert_erlaubt(_cfg, n.get("kategorie")) or (
                            _cfg.get("vorschlaege_pausiert") and (n.get("kategorie") or "").lower() == "investment"):
                        ctx.notifications.mark_sent(n["id"])   # Kategorie abgeschaltet -> still verwerfen
                        continue
                    ab = n.get("abteilung") or n.get("quelle") or ""
                    kurz = n["id"].split("-")[-1]
                    kopf = f"🔔 {ab}: " if ab else "🔔 "
                    msg = f"{kopf}{n['text']}  (#{kurz})"
                    if n.get("detail"):
                        msg += f"\nDetails: schreib mir \"zeig #{kurz}\""
                    if _api(token, "sendMessage",
                            {"chat_id": allowed, "text": fuer_telegram(msg)}).get("ok"):
                        ctx.notifications.mark_sent(n["id"])
                        # Kontext in die CEO-Session geben, damit LUNA bei Rueckfragen ("ist freigegeben")
                        # weiss, worauf der CEO sich bezieht (Pushes kommen sonst ausserhalb des Chats an).
                        # Ausnahme APP_KENNZAHLEN: App-Zahlen gehen an kein KI-Modell -> nicht in den Chat-Verlauf.
                        if n.get("quelle") == "app_kennzahlen":
                            continue
                        try:
                            cid = int(allowed)
                            conv = sessions.get(cid)
                            if conv is None:
                                conv = HoaConversation(ctx, model=model,
                                                       api_key=secrets["ANTHROPIC_API_KEY"],
                                                       fallbacks=_fallbacks(secrets, cfg),
                                                       effort=cfg.get("voice", {}).get("chat_effort", "low"))
                                sessions[cid] = conv
                            kontext = f"(Proaktive Meldung, die ich dem CEO gesendet habe:) {ab}: {n['text']}"
                            if n.get("detail"):
                                kontext += f" | Detail: {str(n['detail'])[:300]}"
                            conv.messages.append({"role": "user", "content": kontext})
                            conv.messages.append({"role": "assistant",
                                                  "content": [{"type": "text", "text": msg}]})
                        except Exception:
                            pass
            except Exception as exc:
                print(f"[notify] Zustell-Fehler: {exc}", flush=True)
        # Offene 1-Tap-Freigaben als Ja/Nein-Buttons zustellen (Schritt 5).
        if allowed:
            _deliver_approvals(token, allowed, ctx)
            _reels_anbieten(token, allowed)              # CEO 2026-12-03: neue Reels als Video mit Knoepfen
            _ofc_bewegungen(token, allowed)              # KA7: Fanclub-PayPal-Bewegungen erfragen (CEO 2026-12-15)
        for u in upd.get("result", []):
            offset = u["update_id"] + 1
            # Button-Klick (callback_query) auf eine Freigabe-Anfrage
            cb = u.get("callback_query")
            if cb:
                try:
                    data = cb.get("data") or ""
                    cbchat = str((((cb.get("message") or {}).get("chat")) or {}).get("id", ""))
                    if allowed and cbchat != allowed:
                        _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": "Nicht autorisiert."})
                    elif data.startswith("auf:"):                  # TODOS T2/T3: Erledigt / +1 Std. / morgen / Rueckgaengig
                        mid = (cb.get("message") or {}).get("message_id")
                        try:
                            from ...core.aufgaben import AufgabenStore as _AS, knopf as _aknopf
                            _, _aid, _akt = data.split(":", 2)
                            res = _aknopf(_AS(ROOT / "todos" / "log.jsonl"), ctx.google, _aid, _akt)
                        except Exception as exc:
                            res = "⚠️ Fehler"
                            print(f"[todos] Knopf: {exc}", flush=True)
                        _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": res[:180]})
                        if mid:
                            _api(token, "editMessageReplyMarkup", {"chat_id": cbchat, "message_id": mid,
                                                                   "reply_markup": json.dumps({"inline_keyboard": []})})
                            _api(token, "sendMessage", {"chat_id": cbchat, "text": fuer_telegram(res)})
                    elif data.startswith("wpl:"):                  # JARVIS J9: Zeitbloecke eintragen / nicht
                        mid = (cb.get("message") or {}).get("message_id")
                        try:
                            from ...core.wochenplan import WochenplanStore as _WS
                            _, _pid, _pakt = data.split(":", 2)
                            _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": "Moment …"})
                            res = _WS(ROOT / "wochenplan" / "log.jsonl").entscheiden(_pid, _pakt == "ja", ctx.google)
                        except Exception as exc:
                            res = "⚠️ Fehler"
                            print(f"[wochenplan] Knopf: {exc}", flush=True)
                        if mid:
                            _api(token, "editMessageReplyMarkup", {"chat_id": cbchat, "message_id": mid,
                                                                   "reply_markup": json.dumps({"inline_keyboard": []})})
                        _api(token, "sendMessage", {"chat_id": cbchat, "text": fuer_telegram(res)})
                    elif data.startswith("obw:"):                  # KA7: Fanclub-PayPal-Bewegung buchen (CEO 2026-12-15)
                        mid = (cb.get("message") or {}).get("message_id")
                        try:
                            from ...core.ofc_bewegung import knopf as _obwknopf
                            from ...core.ofc_store import OfcStore as _OS
                            res = _obwknopf(_OS(ROOT / "fanclub"), data)
                        except Exception as exc:
                            res = "⚠️ Fehler"
                            print(f"[ofc-bewegung] Knopf: {exc}", flush=True)
                        _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": res[:180]})
                        if mid:
                            _api(token, "editMessageReplyMarkup", {"chat_id": cbchat, "message_id": mid,
                                                                   "reply_markup": json.dumps({"inline_keyboard": []})})
                        _api(token, "sendMessage", {"chat_id": cbchat, "text": fuer_telegram(res)})
                    elif data.startswith("rel:"):                  # Reel freigeben/ablehnen (CEO 2026-12-03)
                        mid = (cb.get("message") or {}).get("message_id")
                        try:
                            from ...core.reel_telegram import knopf as _relknopf
                            _, _relid, _relakt = data.split(":", 2)
                            res, _relposten = _relknopf(_reel_store(), _relid, _relakt)
                        except Exception as exc:
                            res, _relposten = "⚠️ Fehler", False
                            print(f"[reel] Knopf: {exc}", flush=True)
                        _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": res[:180]})
                        if mid:
                            _api(token, "editMessageReplyMarkup", {"chat_id": cbchat, "message_id": mid,
                                                                   "reply_markup": json.dumps({"inline_keyboard": []})})
                        _api(token, "sendMessage", {"chat_id": cbchat, "text": res})
                        if _relposten:
                            _reel_posten_im_hintergrund(token, cbchat, _relid, ctx)
                    elif data.startswith("rgl:"):                  # JARVIS J7: feste Regel bestaetigen / ablehnen
                        mid = (cb.get("message") or {}).get("message_id")
                        try:
                            from ...core.regeln import RegelStore as _RS, knopf as _rknopf
                            _, _rid, _rakt = data.split(":", 2)
                            res = _rknopf(_RS(ROOT / "regeln" / "log.jsonl"), _rid, _rakt)
                        except Exception as exc:
                            res = "⚠️ Fehler"
                            print(f"[regeln] Knopf: {exc}", flush=True)
                        _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": res[:180]})
                        if mid:
                            _api(token, "editMessageReplyMarkup", {"chat_id": cbchat, "message_id": mid,
                                                                   "reply_markup": json.dumps({"inline_keyboard": []})})
                            _api(token, "sendMessage", {"chat_id": cbchat, "text": fuer_telegram(res)})
                    elif data.startswith("mah:"):                  # Folgemahnung (Etappe 10) -- nur nach ✅ des CEO
                        _, re_nr, stufe, ent = data.split(":", 3)
                        mid = (cb.get("message") or {}).get("message_id")
                        from ...core.buchhaltung import Buchhaltung as _BH
                        from ...core.kunden import KundenStore as _KS
                        from ...core.mahnungen import MahnStore, STUFEN, folgemahnung_senden
                        _bh = _BH(ROOT / "buchhaltung")
                        if ent == "y":
                            try:
                                _fd = json.loads((ROOT / "buchhaltung" / "firmendaten.json").read_text(encoding="utf-8"))
                                from ...governance.allinkl_mail import versandweg as _vw   # M1: Schalter KUNDENVERSAND
                                r = folgemahnung_senden(_bh, _KS(_bh), _vw(_load_secrets(), ctx.google), re_nr, int(stufe), _fd,
                                                        von="Telegram:CEO")
                                from ...core.beleg_pdf import eur as _eur
                                res = (f"✅ {STUFEN[int(stufe)]} {r['nummer']} an {r['an']} gesendet · {_eur(r['summe_cent'])}"
                                       f" · Frist {r['frist'][8:10]}.{r['frist'][5:7]}.{r['frist'][:4]}")
                            except (ValueError, KeyError, OSError) as exc:
                                res = f"⚠️ Nicht gesendet: {exc}"
                        else:
                            MahnStore(_bh, _KS(_bh)).aussetzen(re_nr, int(stufe), "per Telegram abgelehnt", von="Telegram:CEO")
                            res = f"❌ {STUFEN[int(stufe)]} zu {re_nr} nicht gesendet -- LUNA fragt dafuer nicht mehr (in LUNA-OS weiter moeglich)."
                        _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": "OK"})
                        if mid:
                            _api(token, "editMessageText", {"chat_id": cbchat, "message_id": mid,
                                                            "reply_markup": json.dumps({"inline_keyboard": []}),
                                                            "text": fuer_telegram(res)})
                    elif data.startswith("vkn:"):                  # KONTAKTE K1: Visitenkarte anlegen/verwerfen
                        mid = (cb.get("message") or {}).get("message_id")
                        try:
                            res = _vk_knopf(data)
                        except Exception as exc:
                            res = "⚠️ Das hat nicht geklappt – bitte in LUNA-OS anlegen."
                            print(f"[visitenkarte] Knopf: {exc.__class__.__name__}", flush=True)
                        _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": "OK"})
                        if mid:
                            _api(token, "editMessageText", {"chat_id": cbchat, "message_id": mid,
                                                            "reply_markup": json.dumps({"inline_keyboard": []}),
                                                            "text": fuer_telegram(res)})
                    elif data.startswith(("pkz:", "pkj:", "pkk:", "pkm:")):  # PROJEKTBERICHT P2 / META_ZAHLEN MZ6
                        mid = (cb.get("message") or {}).get("message_id")
                        res = _po_knopf(cbchat, data)
                        _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": "OK"})
                        if mid:
                            _api(token, "editMessageText", {"chat_id": cbchat, "message_id": mid,
                                                            "reply_markup": json.dumps({"inline_keyboard": []}),
                                                            "text": fuer_telegram(res)})
                    elif data.startswith("nwg:"):                  # NETZWERK_WACHE N1: Geraet bekannt/unbekannt
                        try:
                            res = _netzwerk_klick(token, cbchat, data, (cb.get("message") or {}).get("message_id"))
                        except Exception as exc:
                            res = "Fehler"
                            print(f"[netzwerk] Klick: {exc}", flush=True)
                        _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": res})
                    elif data.startswith("akq:"):                  # PARTNERLISTE P2: Idee rueckgaengig/suchen
                        try:
                            res = _akquise_klick(token, cbchat, data, (cb.get("message") or {}).get("message_id"))
                        except Exception as exc:
                            res = "Fehler"
                            print(f"[akquise] {exc}", flush=True)
                        _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": res})
                    elif data.startswith("ztn:"):                  # ZEITERFASSUNG_GRUND Z2: Zeit nachtragen
                        try:
                            res = _zeit_nachtrag_klick(token, cbchat, data, (cb.get("message") or {}).get("message_id"))
                        except Exception as exc:
                            res = "Fehler"
                            print(f"[zeit] Nachtrag: {exc}", flush=True)
                        _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": res})
                    elif data.startswith("ztt:"):                  # PROJEKTZEITEN Z1: Taetigkeit nach dem Stopp
                        mid = (cb.get("message") or {}).get("message_id")
                        _, zid, wahl = data.split(":", 2)
                        try:
                            if wahl == "n":
                                res = "OK – ohne Grund (später im Stundenzettel ergänzbar)."
                            elif wahl in ("s", "a"):
                                _ZEIT_TAET_WARTET[cbchat] = zid
                                res = "✏️ Sonstiges – schreib mir kurz, was du gemacht hast (z. B. „Messe“)."
                            else:
                                _zeiterfassung().details_setzen(zid, arbeit=wahl, von="Telegram:CEO")
                                res = f"✅ Grund: {ZEIT_ARBEIT_KNOEPFE.get(wahl, wahl)}"
                        except (ValueError, KeyError, IndexError) as exc:
                            res = f"⚠️ {exc}"
                        _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": "OK"})
                        if mid:
                            _api(token, "editMessageText", {"chat_id": cbchat, "message_id": mid,
                                                            "reply_markup": json.dumps({"inline_keyboard": []}),
                                                            "text": fuer_telegram(res)})
                    elif data.startswith(("zst:", "zkm:")):        # Etappe 25: Auftrag waehlen / Kilometer buchen
                        from ...core.beleg_pdf import eur as _eur
                        mid = (cb.get("message") or {}).get("message_id")
                        _z = _zeiterfassung()
                        try:
                            if data.startswith("zst:"):
                                r = _z.starten(auftrag=data[4:], quelle="Telegram", von="Telegram:CEO")
                                res = f"⏱ Zeit läuft seit {r['start'][11:16]} – {r['auftrag']}. „Bin wieder zuhause“ stoppt sie."
                            else:
                                _, zid, km, ent = data.split(":", 3)
                                if ent == "y":
                                    f = _z.fahrt_erfassen(zid, km=km, von="Telegram:CEO")
                                    res = f"✅ Fahrt erfasst: {f['km']} km → kalkulatorisch {_eur(f['betrag_cent'])}."
                                elif ent == "a":
                                    _ZEIT_KM_WARTET[cbchat] = zid
                                    res = "✏️ Schick mir die Kilometer (z. B. „42 km“) oder die Adresse des Drehs."
                                else:
                                    res = "🚫 Keine Fahrt erfasst."
                        except (ValueError, KeyError) as exc:
                            res = f"⚠️ {exc}"
                        _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": "OK"})
                        if mid:
                            _api(token, "editMessageText", {"chat_id": cbchat, "message_id": mid,
                                                            "reply_markup": json.dumps({"inline_keyboard": []}),
                                                            "text": fuer_telegram(res)})
                    elif data.startswith("eur:"):                  # Euro-Betrag buchen (Vorschau oben) -- nur nach ✅
                        _, nr, c, datum, ent = data.split(":", 4)
                        mid = (cb.get("message") or {}).get("message_id")
                        if ent == "y":
                            from ...core.buchhaltung import Buchhaltung as _BH
                            from ...core.eingangsbelege import EingangStore as _ES, euro_buchen
                            from ...core.erinnerungen import erledigte_entfernen
                            _bh = _BH(ROOT / "buchhaltung")
                            try:
                                r = euro_buchen(_ES(_bh), nr, int(c), datum)
                                weg = erledigte_entfernen(_bh, ctx.google, von="Telegram:CEO")
                                from ...core.beleg_pdf import eur as _eur
                                res = (f"✅ Gebucht: {nr} · {_eur(r['betrag_cent'])} · "
                                       f"{'Geldeingang' if r['art'] == 'einnahme' else 'Zahlung'} am {datum[8:10]}.{datum[5:7]}.{datum[:4]}"
                                       + (" · Kalender-Erinnerung gelöscht" if weg else ""))
                            except (ValueError, KeyError) as exc:
                                res = f"⚠️ Nicht gebucht: {exc}"
                        else:
                            res = "❌ Abgebrochen -- nichts gebucht."
                        _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": "OK"})
                        if mid:
                            _api(token, "editMessageText", {"chat_id": cbchat, "message_id": mid,
                                                            "reply_markup": json.dumps({"inline_keyboard": []}),
                                                            "text": fuer_telegram(res)})
                    elif data.startswith("apv:") and getattr(ctx, "approvals", None) is not None:
                        _, aid, ent = data.split(":", 2)
                        apv = ctx.approvals.get(aid)
                        mid = (cb.get("message") or {}).get("message_id")
                        if not apv or apv.get("status") != "offen":
                            _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": "Bereits entschieden."})
                        elif ent == "amt":                       # Andere Summe -> auf neuen USD-Betrag warten
                            p = apv.get("payload") or {}
                            awaiting_betrag[int(cbchat)] = {"symbol": p.get("symbol"), "asset": p.get("asset", "aktie"),
                                                            "side": p.get("side", "buy")}
                            ctx.approvals.entscheiden(aid, False, ergebnis="andere Summe angefragt")
                            _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": "USD-Betrag eingeben"})
                            if mid:
                                _api(token, "editMessageText",
                                     {"chat_id": cbchat, "message_id": mid, "reply_markup": json.dumps({"inline_keyboard": []}),
                                      "text": fuer_telegram(apv.get("frage", "") + "\n\n✏️ Schick mir den gewuenschten USD-Betrag als Zahl.")})
                        else:
                            ja = ent == "yes"
                            res = _approval_ausfuehren(ctx, apv) if ja else "Abgelehnt."
                            ctx.approvals.entscheiden(aid, ja, ergebnis=(res if ja else "abgelehnt"))
                            _api(token, "answerCallbackQuery", {"callback_query_id": cb["id"], "text": ("Ja" if ja else "Nein")})
                            if mid:
                                _api(token, "editMessageText",
                                     {"chat_id": cbchat, "message_id": mid, "reply_markup": json.dumps({"inline_keyboard": []}),
                                      "text": fuer_telegram(apv.get("frage", "") + f"\n\n{'✅ Ja' if ja else '❌ Nein'} — {res}")})
                except Exception as exc:
                    print(f"[callback] Fehler: {exc}", flush=True)
                continue
            msg = u.get("message") or u.get("edited_message")
            if not msg:
                continue
            chat_id = msg["chat"]["id"]
            if allowed and str(chat_id) != allowed:
                _api(token, "sendMessage", {"chat_id": chat_id,
                     "text": f"Nicht autorisiert. Deine Chat-ID: {chat_id}"})
                continue
            if not allowed:
                _api(token, "sendMessage", {"chat_id": chat_id,
                     "text": f"Setze TELEGRAM_ALLOWED_CHAT_ID={chat_id} in orchestrator/.env und starte neu."})
                continue
            _doc = msg.get("document") or {}
            _foto = (msg.get("photo") or [None])[-1] or (_doc if str(_doc.get("mime_type", "")).startswith("image/") else None)
            if _foto and (ROOT / "buchhaltung" / "log.jsonl").exists():   # PROJEKTBERICHT P2: Insights-Screenshot
                try:                                   # KONTAKTE K1: Visitenkarte, wenn kein Posting auf ein Bild wartet
                    from ...core.visitenkarte import an as _vk_an
                    if not _PO_FOTO_WARTET.get(str(chat_id)) and _vk_an(secrets) and _vk_foto(
                            token, chat_id, _foto, _doc.get("file_name") or "visitenkarte.jpg", msg.get("caption") or "",
                            secrets):
                        continue
                except Exception as exc:
                    print(f"[visitenkarte] {exc.__class__.__name__}: {str(exc)[:120]}", flush=True)
                try:
                    _po_foto(token, chat_id, _foto, _doc.get("file_name") or f"telegram-{_foto.get('file_unique_id', 'bild')}.jpg")
                except Exception as exc:
                    print(f"[postings] Foto-Fehler: {exc.__class__.__name__}", flush=True)
                continue
            text = msg.get("text")
            _sprache = msg.get("voice") or msg.get("audio")
            if not text and _sprache:                  # JARVIS J1: Sprachnachricht -> Text -> wie getippt
                if not deepgram:
                    _api(token, "sendMessage", {"chat_id": chat_id, "text": "🎙️ Sprachnachrichten sind noch nicht eingerichtet."})
                    continue
                audio = _download_voice(token, _sprache["file_id"])
                text = _transcribe(audio, deepgram, language) if audio else ""
                if not text.strip():
                    _api(token, "sendMessage", {"chat_id": chat_id,
                         "text": "🎙️ Die Sprachnachricht konnte ich nicht verstehen – bitte noch einmal oder tippen."})
                    continue
                # CEO 2026-10-29: kein Echo des erkannten Texts -- LUNA antwortet direkt auf den Inhalt
            if not text:
                continue
            # Antwort auf 'Andere Summe': Betrag lesen -> frische Freigabe (Ja/Nein/Andere Summe) senden
            if chat_id in awaiting_betrag and getattr(ctx, "approvals", None) is not None:
                params = awaiting_betrag.pop(chat_id)
                betrag = _parse_betrag(text)
                if betrag > 0:
                    aid = _neue_paper_freigabe(ctx, ctx.investment, params, betrag)
                    apv = ctx.approvals.get(aid) if aid else None
                    if apv and _send_approval(token, chat_id, apv).get("ok"):
                        ctx.approvals.mark_sent(aid)
                    else:
                        _api(token, "sendMessage", {"chat_id": chat_id,
                             "text": "Konnte keinen Kurs holen — Freigabe abgebrochen."})
                else:
                    _api(token, "sendMessage", {"chat_id": chat_id,
                         "text": "Das war keine Zahl — Freigabe abgebrochen. Frag gern neu."})
                continue
            # Etappe 25: Zeiterfassung per Telegram (nur intern) -- Start/Stopp/Kilometer
            try:
                if (ROOT / "buchhaltung" / "log.jsonl").exists():
                    from ...core.zeiterfassung import befehl as _zbefehl, dauer_text, firma_finden, offene_auftraege
                    from ...core.zeiterfassung import nachtrag as _znachtrag
                    from ...core.beleg_pdf import eur as _eur
                    _zb = _zbefehl(text)
                    if _zb is None and str(chat_id) in _ZEIT_TAET_WARTET and 0 < len(text.strip()) <= 60 and "?" not in text:
                        zid = _ZEIT_TAET_WARTET.pop(str(chat_id))      # Z1: freie Taetigkeit nach „✏️ Andere“
                        _zeiterfassung().details_setzen(zid, arbeit="sonstiges", taetigkeit=text.strip(), von="Telegram:CEO")
                        _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(f"✅ Grund: Sonstiges – {text.strip()}")})
                        continue
                    _zn = _znachtrag(text) if _zb is None else None   # Z2: „Gestern 3 Stunden Schnitt fuer …“
                    if _zn:
                        _z = _zeiterfassung()
                        a = _z.auftraege.auftrag(_zn["auftrag"]) if _zn["auftrag"] and _z.auftraege else None
                        firma = a["firma"] if a else (firma_finden(_z.kunden, _zn["ziel"]) if _zn["ziel"] else "")
                        _zn |= {"auftrag": a["nummer"] if a else "", "firma": firma}
                        if firma and not a:
                            auftr = offene_auftraege(_z.auftraege, firma)
                            if len(auftr) == 1:
                                _zn["auftrag"] = auftr[0]["nummer"]
                            elif len(auftr) > 1:
                                _zn |= {"firma": "", "wahl": firma}     # mehrere -> per Knopf waehlen
                        _key = uuid.uuid4().hex[:6]
                        _ZEIT_NACHTRAG[_key] = _zn
                        _zeit_nachtrag_weiter(token, chat_id, _key, _z)
                        continue
                    if _zb is None and str(chat_id) in _ZEIT_KM_WARTET and len(text.strip()) >= 8 and re.search(r"\d{5}", text):
                        _zb = {"art": "adresse"}                    # Dreh-Adresse statt Kilometer geschickt
                    _z = _zeiterfassung() if _zb else None
                    firma = firma_finden(_z.kunden, _zb["ziel"]) if _zb and _zb["art"] == "start" else ""
                    if _zb and _zb["art"] == "start" and not firma:
                        _zb = None                                  # keine bekannte Firma -> normaler Chat
                    if _zb:
                        if _zb["art"] == "start":
                            if True:
                                auftr = offene_auftraege(_z.auftraege, firma)
                                if len(auftr) > 1:
                                    kb = {"inline_keyboard": [[{"text": f"{a['nummer']} · {(a.get('titel') or '')[:30]}",
                                                                "callback_data": f"zst:{a['nummer']}"}] for a in auftr[:6]]}
                                    _api(token, "sendMessage", {"chat_id": chat_id, "reply_markup": json.dumps(kb),
                                                                "text": "Für welchen Auftrag läuft die Zeit?"})
                                else:
                                    r = _z.starten(auftrag=auftr[0]["nummer"] if auftr else "", firma=firma, quelle="Telegram",
                                                   von="Telegram:CEO")
                                    name = (_z.kunden.firma(firma) or {}).get("name", firma)
                                    _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(
                                        f"⏱ Zeit läuft seit {r['start'][11:16]} – {name}"
                                        + (f" · {r['auftrag']}" if r["auftrag"] else " · noch ohne Auftrag (bitte später in "
                                           "LUNA-OS zuordnen)") + ". „Bin wieder zuhause“ stoppt sie.")})
                        elif _zb["art"] == "stopp":
                            r = _z.stoppen(von="Telegram:CEO")
                            name = (_z.kunden.firma(r["firma"]) or {}).get("name", r["firma"])
                            _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(
                                f"⏹ Gestoppt: {dauer_text(r['minuten'])} für {name}"
                                + (f" ({r['auftrag']})" if r["auftrag"] else "")
                                + (f" · intern {_eur(r['kosten_cent'])} ({_eur(r['satz_cent'])}/h)" if r["satz_cent"] else
                                   " · Stundensatz fehlt noch (LUNA-OS)"))})
                            _zeit_km_frage(token, chat_id, _z, r["id"])
                            _zeit_taet_frage(token, chat_id, _z, r["id"])
                        elif _zb["art"] in ("km", "adresse") and str(chat_id) in _ZEIT_KM_WARTET:
                            zid = _ZEIT_KM_WARTET.pop(str(chat_id))
                            if _zb["art"] == "adresse":
                                _zeit_km_frage(token, chat_id, _z, zid, text.strip())
                            elif float(_zb["km"]) <= 0:
                                _api(token, "sendMessage", {"chat_id": chat_id, "text": "OK – keine Fahrt erfasst."})
                            else:
                                f = _z.fahrt_erfassen(zid, km=_zb["km"], von="Telegram:CEO")
                                _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(
                                    f"✅ Fahrt erfasst: {f['km']} km → kalkulatorisch {_eur(f['betrag_cent'])}.")})
                        else:
                            _api(token, "sendMessage", {"chat_id": chat_id, "text": "Dazu ist gerade keine Fahrt offen."})
                        continue
            except ValueError as exc:
                _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(f"⚠️ {exc}")})
                continue
            except Exception as exc:
                print(f"[zeit] Telegram: {exc}", flush=True)
            # PARTNERLISTE P2: „Partner-Idee: …“, „Kunden-Idee: …“, „Merk dir … als moeglichen Partner“ (freie Saetze: LUNA-Werkzeug)
            try:
                from ...core.akquise import telegram_idee as _tidee
                _ti = _tidee(text)
                if _ti:
                    _akquise_idee(token, chat_id, _ti)
                    continue
            except Exception as exc:
                print(f"[akquise] Telegram: {exc}", flush=True)
            # Euro-Betrag zu einem Beleg in Fremdwaehrung (z. B. „Facebook 241,80“) -> Vorschau mit ✅/❌ (CEO 2026-09-28)
            try:
                if (ROOT / "buchhaltung" / "log.jsonl").exists():
                    from ...core.buchhaltung import Buchhaltung as _BH
                    from ...core.eingangsbelege import EingangStore as _ES, euro_vorschau, euro_zuordnen, offene_fremdwaehrung
                    _st = _ES(_BH(ROOT / "buchhaltung"))
                    _z = euro_zuordnen(text, offene_fremdwaehrung(_st))
                    if _z:
                        _cb = f"eur:{_z['nummer']}:{_z['betrag_cent']}:{_z['datum']}"
                        kb = {"inline_keyboard": [[{"text": "✅ Buchen", "callback_data": _cb + ":y"},
                                                   {"text": "❌ Abbrechen", "callback_data": _cb + ":n"}]]}
                        _api(token, "sendMessage", {"chat_id": chat_id, "text": fuer_telegram(euro_vorschau(_z)),
                                                    "reply_markup": json.dumps(kb)})
                        continue
            except Exception as exc:
                print(f"[euro] Zuordnung: {exc}", flush=True)
            if text.strip().lower() in ("/reset", "/neu", "/start"):
                sessions.pop(chat_id, None)
                _api(token, "sendMessage", {"chat_id": chat_id,
                     "text": "Verlauf zurückgesetzt. Wie kann ich helfen?"})
                continue
            conv = sessions.setdefault(chat_id, HoaConversation(
                ctx, model=model, api_key=secrets["ANTHROPIC_API_KEY"], fallbacks=_fallbacks(secrets, cfg),
                effort=cfg.get("voice", {}).get("chat_effort", "low")))
            from ...core.lokal_llm import eintrag as _lokal_eintrag
            if (_lokal_eintrag(secrets, "chat") or {}).get("zuerst"):
                # Lokales LLM zuerst: Antwort dauert 1-2 Minuten -> kurz Bescheid geben statt Funkstille.
                _api(token, "sendMessage", {"chat_id": chat_id,
                     "text": "⏳ Ich denke lokal nach — das dauert ein bis zwei Minuten."})
            try:
                antwort = conv.respond(text)
            except Exception as exc:
                # Defensive: Session verwerfen, damit der Chat nie dauerhaft blockiert.
                sessions.pop(chat_id, None)
                print(f"[chat] Fehler, Session zurueckgesetzt: {exc}", flush=True)
                antwort = ("Es gab gerade einen technischen Fehler — ich habe den Verlauf zurückgesetzt. "
                           "Bitte stell die Frage noch einmal.")
            _nachricht = {"chat_id": chat_id, "text": fuer_telegram(antwort)[:4000]}
            if ctx.knoepfe:                           # TODOS T3: z. B. „↶ Rueckgaengig“ unter der Bestaetigung
                _nachricht["reply_markup"] = json.dumps({"inline_keyboard": [ctx.knoepfe[i:i + 2] for i in range(0, len(ctx.knoepfe), 2)]})
                ctx.knoepfe.clear()
            _api(token, "sendMessage", _nachricht)
            _deliver_approvals(token, chat_id, ctx)   # falls die Antwort eine Freigabe erzeugt hat: sofort senden
            # Phase 14: erzeugte Visualisierungen als Bild-Datei (SVG) nachsenden.
            if ctx.visuals:
                for vis in ctx.visuals:
                    _send_document(token, chat_id, vis.get("dateiname", "visualisierung.svg"),
                                   vis.get("svg", "").encode("utf-8"), caption=vis.get("titel", ""))
                ctx.visuals.clear()
        time.sleep(0.5)


if __name__ == "__main__":
    main()
