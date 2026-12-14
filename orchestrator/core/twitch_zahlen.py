"""SOCIAL_ZAHLEN_NETZ N7 (CEO-Go 2026-12-14, Kanal „hanserautisch“): Twitch-Zahlen ohne Handarbeit sichern.

Nur lesend, eigener Kanal, kein Modell, keine Kosten. Zugang: Entwickler-App in der Twitch-Konsole (`TWITCH_CLIENT_ID`,
`TWITCH_CLIENT_SECRET`) und einmalige Zustimmung des Kanalinhabers (`deploy/twitch_oauth.py`, Refresh-Token
`TWITCH_REFRESH_TOKEN`) mit genau drei Lese-Rechten (`SCOPES`). Twitch gibt bei jeder Erneuerung einen neuen Refresh-Token
aus -- der aktuelle liegt in `twitch/zugang.json` (NAS, nicht im Git, Rechte 600); die `.env` ist nur der Startwert.

Gesichert wird in denselben Speicher wie Meta/YouTube (`meta_zahlen/log.jsonl`, Plattform `twitch`):
- `stand` je Tag: Follower, Abonnenten, Abo-Punkte, Anzahl VODs/Clips (Twitch fuehrt keinen Verlauf -> taeglich selbst);
- `stream` je Stream (Live-Schleife alle 5 Minuten, `live_lauf`): Spitze, Durchschnitt, Dauer, Stunden geschaut (aus den
  eigenen Messungen gerechnet), Titel, Kategorie; Rohmessungen in `twitch/live.jsonl`;
- `tag` je Tag (letzte 7 Tage je Lauf neu, deshalb Ausfaelle bis 7 Tage selbstheilend): Bits (Bestenliste des Tages,
  Twitch-Tag), Streams, Stream-Minuten, Stunden geschaut, Zuschauer-Spitze;
- `beitrag` je VOD/Clip: Aufrufe (Tagesstand bis 30 Tage wie bei den anderen Kanaelen).

Nicht ueber die Schnittstelle (nur Creator-Dashboard): echte Einnahmen/Auszahlungen, Herkunft der Zuschauer, eindeutige
Zuschauer. Raids werden nicht erfasst (bräuchte die Ereignis-Schnittstelle).
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import meta_zahlen as mz

KANAL = "hanserautisch"
SCOPES = ["moderator:read:followers", "channel:read:subscriptions", "bits:read"]
FESTE_SCHNITTSTELLEN = ("https://api.twitch.tv/helix", "https://id.twitch.tv/oauth2")   # Eintrag in docs/datenfluesse.md
NACHLAUF_TAGE = 7
LIVE_TAKT_SEK = 300
TZ = ZoneInfo("Europe/Berlin")
_LOCK = threading.Lock()


def verfuegbar(env: dict) -> bool:
    return all(str(env.get(k) or "").strip() for k in ("TWITCH_CLIENT_ID", "TWITCH_CLIENT_SECRET", "TWITCH_REFRESH_TOKEN"))


def _http(methode: str, url: str, kopf: dict, daten: bytes | None = None, timeout: int = 30) -> tuple[int, dict]:
    req = urllib.request.Request(url, data=daten, headers=kopf, method=methode)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}
    except (urllib.error.URLError, OSError, ValueError) as e:
        return 0, {"message": e.__class__.__name__}


class TwitchAbruf:
    """Helix-Abruf mit automatischer Token-Erneuerung. Fehler kommen wie bei Meta/YouTube als {"error": {message, code}}."""

    def __init__(self, env: dict, zugang: Path | str, http=None):
        self.env, self.zugang, self.http = env, Path(zugang), http or _http

    def _lesen(self) -> dict:
        try:
            return json.loads(self.zugang.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _speichern(self, z: dict) -> None:
        self.zugang.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.zugang.with_suffix(".tmp")
        tmp.write_text(json.dumps(z), encoding="utf-8")
        os.chmod(tmp, 0o600)
        tmp.replace(self.zugang)

    def _erneuern(self) -> str:
        with _LOCK:
            z = self._lesen()
            refresh = z.get("refresh") or str(self.env.get("TWITCH_REFRESH_TOKEN") or "").strip()
            daten = urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": refresh,
                                            "client_id": str(self.env.get("TWITCH_CLIENT_ID") or "").strip(),
                                            "client_secret": str(self.env.get("TWITCH_CLIENT_SECRET") or "").strip()}).encode()
            code, d = self.http("POST", "https://id.twitch.tv/oauth2/token",
                                {"Content-Type": "application/x-www-form-urlencoded"}, daten)
            if code != 200 or not d.get("access_token"):
                return ""
            self._speichern({"access": d["access_token"], "refresh": d.get("refresh_token") or refresh,
                             "ablauf": time.time() + int(d.get("expires_in") or 3600) - 300})
            return d["access_token"]

    def _token(self) -> str:
        z = self._lesen()
        if z.get("access") and float(z.get("ablauf") or 0) > time.time():
            return z["access"]
        return self._erneuern()

    def get(self, pfad: str, params: dict) -> dict:
        tok = self._token()
        if not tok:
            return {"error": {"message": "Zugang ungueltig (Token-Erneuerung abgelehnt)", "code": 401}}
        for versuch in (1, 2):
            url = "https://api.twitch.tv/helix/" + pfad + "?" + urllib.parse.urlencode(params)
            code, d = self.http("GET", url, {"Client-Id": str(self.env.get("TWITCH_CLIENT_ID") or "").strip(),
                                             "Authorization": f"Bearer {tok}"})
            if code == 401 and versuch == 1:
                tok = self._erneuern()
                if tok:
                    continue
            if code != 200:
                return {"error": {"message": str(d.get("message") or d.get("error") or f"HTTP {code}")[:160], "code": code}}
            return d
        return {"error": {"message": "Zugang ungueltig", "code": 401}}


def _fehler(d) -> str:
    if not isinstance(d, dict):
        return "keine Antwort"
    e = d.get("error")
    return "" if not e else str(e.get("message") if isinstance(e, dict) else e)[:160] or "Fehler"


def _dauer_sek(s) -> int | None:
    if isinstance(s, (int, float)) and not isinstance(s, bool):
        return int(s)
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", str(s or ""))
    if not m or not any(m.groups()):
        return None
    h, mi, se = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + se


def _berlin_datum(iso: str) -> str:
    try:
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).astimezone(TZ).date().isoformat()
    except ValueError:
        return str(iso)[:10]


def benutzer(abruf, login: str = KANAL) -> tuple[dict, str]:
    d = abruf.get("users", {"login": login})
    msg = _fehler(d)
    item = (d.get("data") or [None])[0] if not msg else None
    return (item or {}), (msg or ("" if item else f"Kanal „{login}“ nicht gefunden"))


def inhalte(abruf, uid: str) -> tuple[list, dict]:
    """VODs und Clips mit Aufrufen im Beitragsformat der anderen Kanaele -> (liste, fehler)."""
    out, fehler = [], {}
    d = abruf.get("videos", {"user_id": uid, "first": 100})
    if _fehler(d):
        fehler["videos"] = _fehler(d)
    for v in d.get("data") or []:
        zeit = str(v.get("created_at") or "")
        werte = {"views": int(v.get("view_count") or 0)}
        if _dauer_sek(v.get("duration")) is not None:
            werte["dauer_sek"] = _dauer_sek(v.get("duration"))
        bild = str(v.get("thumbnail_url") or "").replace("%{width}", "320").replace("%{height}", "180")
        out.append({"id": f"v{v.get('id')}", "format": {"archive": "VOD", "highlight": "HIGHLIGHT"}.get(v.get("type"), "VIDEO"),
                    "datum": _berlin_datum(zeit), "zeit": zeit, "werte": werte, "link": str(v.get("url") or ""),
                    "text": str(v.get("title") or "")[:500], **({"bild_url": bild} if bild.startswith("https://") else {})})
    d = abruf.get("clips", {"broadcaster_id": uid, "first": 100})
    if _fehler(d):
        fehler["clips"] = _fehler(d)
    for c in d.get("data") or []:
        zeit = str(c.get("created_at") or "")
        werte = {"views": int(c.get("view_count") or 0)}
        if _dauer_sek(c.get("duration")) is not None:
            werte["dauer_sek"] = _dauer_sek(c.get("duration"))
        bild = str(c.get("thumbnail_url") or "")
        out.append({"id": f"c{c.get('id')}", "format": "CLIP", "datum": _berlin_datum(zeit), "zeit": zeit, "werte": werte,
                    "link": str(c.get("url") or ""), "text": str(c.get("title") or "")[:500],
                    **({"bild_url": bild} if bild.startswith("https://") else {})})
    return out, fehler


# --- Live-Schleife (N7c) ------------------------------------------------------------------------------------------------

def _messungen(pfad: Path) -> list[dict]:
    if not pfad.exists():
        return []
    return [json.loads(z) for z in pfad.read_text(encoding="utf-8").split("\n") if z.strip()]


def zusammenfassen(messungen: list[dict]) -> dict:
    """Messungen eines Streams -> Spitze, Durchschnitt, Dauer (Start bis letzte Messung), Stunden geschaut (Schnitt x Dauer)."""
    z = [int(m.get("zuschauer") or 0) for m in messungen]
    start = str(messungen[0].get("start") or messungen[0]["ts"])
    try:
        dauer = (datetime.fromisoformat(messungen[-1]["ts"]) - datetime.fromisoformat(start.replace("Z", "+00:00"))).total_seconds()
    except ValueError:
        dauer = 0
    dauer_min = max(0, round(dauer / 60))
    schnitt = round(sum(z) / len(z), 1) if z else 0
    return {"spitze": max(z) if z else 0, "schnitt": schnitt, "dauer_min": dauer_min,
            "stunden_geschaut": round(schnitt * dauer_min / 60, 1), "messungen": len(z),
            "titel": str(messungen[-1].get("titel") or "")[:200], "kategorie": str(messungen[-1].get("kategorie") or "")[:80]}


def streams_abschliessen(meta: "mz.MetaZahlen", live: Path, aktiv: set[str], *, von: str = "LUNA") -> int:
    """Beendete Streams (nicht mehr live, noch ohne `stream`-Eintrag) zusammenfassen -> Anzahl neu geschrieben."""
    schon = set(meta.letzte("stream", "twitch"))
    je: dict[str, list] = {}
    for m in _messungen(live):
        je.setdefault(str(m.get("stream")), []).append(m)
    neu = [{"typ": "stream", "plattform": "twitch", "id": sid, "datum": _berlin_datum(ms[0].get("start") or ms[0]["ts"]),
            "werte": zusammenfassen(ms)} for sid, ms in je.items() if sid not in schon and sid not in aktiv and ms]
    meta.eintragen(neu, von=von)
    return len(neu)


def live_lauf(meta: "mz.MetaZahlen", abruf, live: Path, *, jetzt: datetime | None = None, uid: str = "") -> dict:
    """Ein Takt: laeuft gerade ein Stream? -> Messung anhaengen; beendete Streams zusammenfassen. -> {live, zuschauer, neu, fehler}."""
    jetzt = jetzt or datetime.now(timezone.utc)
    if not uid:
        u, msg = benutzer(abruf)
        if msg:
            return {"live": False, "zuschauer": 0, "neu": 0, "fehler": {"kanal": msg}}
        uid = str(u.get("id"))
    d = abruf.get("streams", {"user_id": uid})
    if _fehler(d):
        return {"live": False, "zuschauer": 0, "neu": 0, "fehler": {"streams": _fehler(d)}}
    s = (d.get("data") or [None])[0]
    aktiv = set()
    if s and s.get("type", "live") == "live":
        aktiv.add(str(s.get("id")))
        live.parent.mkdir(parents=True, exist_ok=True)
        with _LOCK, live.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": jetzt.isoformat(timespec="seconds"), "stream": str(s.get("id")),
                                "zuschauer": int(s.get("viewer_count") or 0), "start": s.get("started_at"),
                                "titel": str(s.get("title") or "")[:200], "kategorie": str(s.get("game_name") or "")[:80]},
                               ensure_ascii=False) + "\n")
    neu = streams_abschliessen(meta, live, aktiv)
    return {"live": bool(aktiv), "zuschauer": int(s.get("viewer_count") or 0) if aktiv else 0, "neu": neu, "fehler": {}}


# --- Tageslauf (N7b) ----------------------------------------------------------------------------------------------------

def tageswerte(meta: "mz.MetaZahlen", abruf, uid: str, heute: date, tage: int = NACHLAUF_TAGE) -> tuple[dict, dict]:
    """Letzte `tage` Tage: Bits (Bestenliste je Tag) + Stream-Summen aus den `stream`-Eintraegen -> ({datum: werte}, fehler)."""
    streams, datum_je = {}, {}
    for e in meta._log():
        if e.get("typ") == "stream" and e.get("plattform") == "twitch":
            streams[str(e.get("id"))], datum_je[str(e.get("id"))] = e.get("werte") or {}, e.get("datum")
    out, fehler = {}, {}
    for i in range(tage, 0, -1):
        d = heute - timedelta(days=i)
        w = {"streams": 0, "stream_minuten": 0, "stunden_geschaut": 0.0, "zuschauer_spitze": 0}
        for sid, x in streams.items():
            if datum_je.get(sid) == d.isoformat():
                w["streams"] += 1
                w["stream_minuten"] += int(x.get("dauer_min") or 0)
                w["stunden_geschaut"] = round(w["stunden_geschaut"] + float(x.get("stunden_geschaut") or 0), 1)
                w["zuschauer_spitze"] = max(w["zuschauer_spitze"], int(x.get("spitze") or 0))
        if "bits" not in fehler:
            b = abruf.get("bits/leaderboard", {"count": 100, "period": "day", "started_at": f"{d.isoformat()}T12:00:00Z"})
            if _fehler(b):
                fehler["bits"] = _fehler(b)                     # z. B. Kanal ohne Affiliate -- kein Abbruch
            else:
                w["bits"] = sum(int(x.get("score") or 0) for x in b.get("data") or [])
        out[d.isoformat()] = w
    return out, fehler


def twitch_lauf(meta: "mz.MetaZahlen", abruf, heute: date | None = None, *, live: Path | None = None, von: str = "LUNA",
                probe: bool = False) -> dict:
    """Ein Tageslauf: Stand (Follower, Abos), Tageswerte der letzten 7 Tage, VODs/Clips. Schreibt nur Neues/Geaendertes
    (Stand einmal je Tag auch unveraendert). -> {stand, tage_neu, inhalte, inhalte_neu, kanal, fehler}."""
    heute = heute or date.today()
    u, msg = benutzer(abruf)
    if msg:
        return {"stand": {}, "tage_neu": 0, "inhalte": 0, "inhalte_neu": 0, "kanal": "", "fehler": {"kanal": msg}}
    uid, fehler = str(u.get("id")), {}
    if live is not None and not probe:                          # Stream ohne Abschluss (Bot war aus) nachtragen
        aktiv = {str(x.get("id")) for x in (abruf.get("streams", {"user_id": uid}).get("data") or [])}
        streams_abschliessen(meta, live, aktiv, von=von)
    stand = {}
    f = abruf.get("channels/followers", {"broadcaster_id": uid, "first": 1})
    if _fehler(f):
        fehler["follower"] = _fehler(f)
    elif isinstance(f.get("total"), int):
        stand["follower"] = f["total"]
    s = abruf.get("subscriptions", {"broadcaster_id": uid, "first": 1})
    if _fehler(s):
        fehler["abos"] = _fehler(s)
    else:
        stand.update({"abonnenten": int(s.get("total") or 0), "abo_punkte": int(s.get("points") or 0)})
    liste, f2 = inhalte(abruf, uid)
    fehler.update(f2)
    if "videos" not in f2 and "clips" not in f2:
        stand.update({"vods": sum(1 for x in liste if x["format"] != "CLIP"), "clips": sum(1 for x in liste if x["format"] == "CLIP")})
    neu = []
    if stand and (meta.letzte("stand", "twitch").get("") != stand or heute.isoformat() not in meta.tage("twitch", "stand")):
        neu.append({"typ": "stand", "plattform": "twitch", "datum": heute.isoformat(), "werte": stand})
    tw, f3 = tageswerte(meta, abruf, uid, heute)
    fehler.update(f3)
    b_neu, _ = mz._beitrag_ereignisse(meta, "twitch", liste, heute, stand.get("follower"))
    tage_neu = meta.neu_oder_geaendert(tw, "twitch")
    if not probe:
        meta.eintragen(neu + b_neu, von=von)
        meta.schreiben(tage_neu, "twitch", von=von)
        mz.inhalte_sichern(meta, "twitch", liste)
    return {"stand": stand, "tage_neu": len(tage_neu), "inhalte": len(liste), "inhalte_neu": len(b_neu), "kanal": uid,
            "fehler": fehler}


def lauf_ok(res: dict) -> tuple[bool, str]:
    """Erledigt, wenn der Kanal erreichbar war und die Follower-Zahl des Tages gesichert ist."""
    if "kanal" in res.get("fehler", {}):
        return False, f"Kanal nicht abrufbar ({res['fehler']['kanal'][:60]})"
    if "follower" not in res.get("stand", {}):
        return False, f"Follower nicht abrufbar ({res.get('fehler', {}).get('follower', '-')[:60]})"
    return True, ""
