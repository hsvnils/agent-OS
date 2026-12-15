"""SOCIAL_ZAHLEN_NETZ N6e (CEO-Go 2026-12-14, Weg A: privates Konto bleibt): TikTok-Zahlen ohne Handarbeit sichern.

Nur lesend, eigenes Konto, kein Modell, keine Kosten. Zugang: App bei TikTok for Developers (Plattform Desktop, Login Kit +
Display API; `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`) und einmalige Zustimmung des Kontoinhabers
(`deploy/tiktok_oauth.py`, PKCE) mit genau drei Lese-Rechten (`SCOPES`). TikTok tauscht den Refresh-Token bei jeder
Erneuerung aus und macht den alten sofort ungueltig -- der aktuelle liegt in `tiktok/zugang.json` (NAS, nicht im Git,
Rechte 600); die `.env` (`TIKTOK_REFRESH_TOKEN`) ist nur der Startwert.

TikTok liefert fuer private Konten **keine** Tageswerte -- LUNA sichert jeden Tag einen Stand, die Differenz ergibt den Tag
(verpasste Tage sind nicht nachholbar). Gesichert wird in `meta_zahlen/log.jsonl` (Plattform `tiktok`):
- `stand` je Tag: Follower, folgt, Likes gesamt, Videoanzahl, Summe der Aufrufe/Likes/Kommentare/Shares aller oeffentlichen Videos;
- `tag` je Tag (aus zwei aufeinanderfolgenden Staenden): neue Follower (netto), neue Likes, Aufrufe, Kommentare, Shares;
- `beitrag` je Video: Aufrufe, Likes, Kommentare, Shares, Dauer (Tagesstand bis 30 Tage wie bei den anderen Kanaelen).
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import meta_zahlen as mz
from .twitch_zahlen import _http

SCOPES = ["user.info.basic", "user.info.stats", "video.list"]
FESTE_SCHNITTSTELLEN = ("https://open.tiktokapis.com/v2",)          # Eintrag in docs/datenfluesse.md
USER_FELDER = "open_id,display_name,follower_count,following_count,likes_count,video_count"
VIDEO_FELDER = "id,title,video_description,create_time,cover_image_url,share_url,duration,view_count,like_count,comment_count,share_count"
MAX_SEITEN = 50                                                     # je 20 Videos -> bis 1.000 Videos
TZ = ZoneInfo("Europe/Berlin")
_LOCK = threading.Lock()
SUMMEN = {"aufrufe_gesamt": "view_count", "video_likes_gesamt": "like_count", "kommentare_gesamt": "comment_count",
          "shares_gesamt": "share_count"}


def verfuegbar(env: dict) -> bool:
    return all(str(env.get(k) or "").strip() for k in ("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN"))


class TikTokAbruf:
    """Display-API-Abruf mit automatischer Token-Erneuerung (rotierender Refresh-Token). Fehler -> {"error": {message, code}}."""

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
            refresh = z.get("refresh") or str(self.env.get("TIKTOK_REFRESH_TOKEN") or "").strip()
            daten = urllib.parse.urlencode({"client_key": str(self.env.get("TIKTOK_CLIENT_KEY") or "").strip(),
                                            "client_secret": str(self.env.get("TIKTOK_CLIENT_SECRET") or "").strip(),
                                            "grant_type": "refresh_token", "refresh_token": refresh}).encode()
            code, d = self.http("POST", "https://open.tiktokapis.com/v2/oauth/token/",
                                {"Content-Type": "application/x-www-form-urlencoded"}, daten)
            if code != 200 or not d.get("access_token"):
                return ""
            self._speichern({"access": d["access_token"], "refresh": d.get("refresh_token") or refresh,
                             "ablauf": time.time() + int(d.get("expires_in") or 7200) - 300,
                             "refresh_ablauf": time.time() + int(d.get("refresh_expires_in") or 0)})
            return d["access_token"]

    def _token(self) -> str:
        z = self._lesen()
        if z.get("access") and float(z.get("ablauf") or 0) > time.time():
            return z["access"]
        return self._erneuern()

    def _anfrage(self, methode: str, pfad: str, params: dict, body: dict | None = None) -> dict:
        tok = self._token()
        if not tok:
            return {"error": {"message": "Zugang ungueltig (Token-Erneuerung abgelehnt)", "code": 401}}
        for versuch in (1, 2):
            url = "https://open.tiktokapis.com/v2/" + pfad + "?" + urllib.parse.urlencode(params)
            kopf = {"Authorization": f"Bearer {tok}", **({"Content-Type": "application/json"} if body is not None else {})}
            code, d = self.http(methode, url, kopf, json.dumps(body).encode() if body is not None else None)
            if code == 401 and versuch == 1:
                tok = self._erneuern()
                if tok:
                    continue
            fe = d.get("error") if isinstance(d.get("error"), dict) else {}
            if code != 200 or (fe.get("code") not in (None, "", "ok")):
                return {"error": {"message": str(fe.get("message") or fe.get("code") or f"HTTP {code}")[:160], "code": code}}
            return {k: v for k, v in d.items() if k != "error"}       # TikTok schickt auch bei Erfolg error.code = "ok"
        return {"error": {"message": "Zugang ungueltig", "code": 401}}

    def nutzer(self) -> dict:
        return self._anfrage("GET", "user/info/", {"fields": USER_FELDER})

    def videos(self, cursor: int | None = None) -> dict:
        return self._anfrage("POST", "video/list/", {"fields": VIDEO_FELDER}, {"max_count": 20, **({"cursor": cursor} if cursor else {})})


def _fehler(d) -> str:
    if not isinstance(d, dict):
        return "keine Antwort"
    e = d.get("error")
    return "" if not e else str(e.get("message") if isinstance(e, dict) else e)[:160] or "Fehler"


def alle_videos(abruf) -> tuple[list, str]:
    """Alle oeffentlichen Videos im Beitragsformat der anderen Kanaele -> (liste, fehler)."""
    out, cursor = [], None
    for _ in range(MAX_SEITEN):
        d = abruf.videos(cursor)
        if _fehler(d):
            return out, _fehler(d)
        data = d.get("data") or {}
        for v in data.get("videos") or []:
            ts = int(v.get("create_time") or 0)
            zeit = datetime.fromtimestamp(ts, timezone.utc).isoformat().replace("+00:00", "Z") if ts else ""
            werte = {k: int(v[q]) for q, k in (("view_count", "views"), ("like_count", "likes"), ("comment_count", "comments"),
                                                ("share_count", "shares")) if isinstance(v.get(q), int)}
            if "likes" in werte or "comments" in werte:
                werte["total_interactions"] = werte.get("likes", 0) + werte.get("comments", 0) + werte.get("shares", 0)
            if isinstance(v.get("duration"), int):
                werte["dauer_sek"] = v["duration"]
            bild = str(v.get("cover_image_url") or "")
            text = "\n".join(x for x in (str(v.get("title") or ""), str(v.get("video_description") or "")) if x)
            out.append({"id": str(v.get("id")), "format": "VIDEO",
                        "datum": datetime.fromtimestamp(ts, timezone.utc).astimezone(TZ).date().isoformat() if ts else "",
                        "zeit": zeit, "werte": werte, "link": str(v.get("share_url") or ""), "text": text[:500],
                        **({"bild_url": bild} if bild.startswith("https://") else {})})
        if not data.get("has_more") or not data.get("cursor"):
            break
        cursor = int(data["cursor"])
    return out, ""


def tag_aus_staenden(staende: dict[str, dict], heute: date, tage: int = 7) -> dict[str, dict]:
    """Tageswerte aus zwei aufeinanderfolgenden Staenden (Stand von heute minus Stand von gestern = Tag gestern ... ).
    Der Stand wird morgens gesichert und gilt fuer den Vortag-Abschluss -> Wert des Tages d = Stand(d+1) - Stand(d)."""
    out = {}
    for i in range(tage, 0, -1):
        d = heute - timedelta(days=i)
        a, b = staende.get(d.isoformat()), staende.get((d + timedelta(days=1)).isoformat())
        if not a or not b:
            continue
        w = {}
        for neu, alt in (("follower_neu", "follower"), ("likes_neu", "likes"), ("aufrufe", "aufrufe_gesamt"),
                         ("kommentare", "kommentare_gesamt"), ("shares", "shares_gesamt")):
            if isinstance(a.get(alt), int) and isinstance(b.get(alt), int):
                w[neu] = b[alt] - a[alt]
        if w:
            out[d.isoformat()] = w
    return out


def tiktok_lauf(meta: "mz.MetaZahlen", abruf, heute: date | None = None, *, von: str = "LUNA", probe: bool = False) -> dict:
    """Ein Tageslauf: Profil-Stand + Summen ueber alle Videos, Videos je Stand, Tageswerte aus den Staenden.
    -> {stand, tage_neu, videos, videos_neu, fehler}."""
    heute = heute or date.today()
    u = abruf.nutzer()
    if _fehler(u):
        return {"stand": {}, "tage_neu": 0, "videos": 0, "videos_neu": 0, "fehler": {"konto": _fehler(u)}}
    user, fehler = ((u.get("data") or {}).get("user") or {}), {}
    stand = {k: int(user[q]) for q, k in (("follower_count", "follower"), ("following_count", "folgt"),
                                          ("likes_count", "likes"), ("video_count", "videos")) if isinstance(user.get(q), int)}
    vids, f = alle_videos(abruf)
    if f:
        fehler["videos"] = f
    else:                                                    # Summen nur, wenn die Liste vollstaendig ist
        for k, q in SUMMEN.items():
            stand[k] = sum(int(v["werte"].get({"view_count": "views", "like_count": "likes", "comment_count": "comments",
                                                "share_count": "shares"}[q]) or 0) for v in vids)
    neu = []
    if stand and (meta.letzte("stand", "tiktok").get("") != stand or heute.isoformat() not in meta.tage("tiktok", "stand")):
        neu.append({"typ": "stand", "plattform": "tiktok", "datum": heute.isoformat(), "werte": stand})
    b_neu, _ = mz._beitrag_ereignisse(meta, "tiktok", vids, heute, stand.get("follower"))
    staende = {**meta.tage("tiktok", "stand"), **({heute.isoformat(): stand} if stand else {})}
    tage_neu = meta.neu_oder_geaendert(tag_aus_staenden(staende, heute), "tiktok")
    if not probe:
        meta.eintragen(neu + b_neu, von=von)
        meta.schreiben(tage_neu, "tiktok", von=von)
        mz.inhalte_sichern(meta, "tiktok", vids)
    return {"stand": stand, "tage_neu": len(tage_neu), "videos": len(vids), "videos_neu": len(b_neu), "fehler": fehler}


def lauf_ok(res: dict) -> tuple[bool, str]:
    """Erledigt, wenn das Konto erreichbar war und Follower sowie die Video-Summen des Tages gesichert sind."""
    if "konto" in res.get("fehler", {}):
        return False, f"Konto nicht abrufbar ({res['fehler']['konto'][:60]})"
    if "follower" not in res.get("stand", {}):
        return False, "Follower nicht geliefert"
    if "videos" in res.get("fehler", {}):
        return False, f"Videoliste unvollstaendig ({res['fehler']['videos'][:60]})"
    return True, ""
