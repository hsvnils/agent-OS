"""SOCIAL_ZAHLEN_NETZ N6c (CEO-Freigabe N6b 2026-12-08): YouTube-Zahlen des eigenen Kanals jeden Tag sichern.

Nur lesend, eigener Kanal, kein Modell. Zugang: eigener Refresh-Token `YOUTUBE_OAUTH_REFRESH_TOKEN` (Zustimmung mit dem
Kanal-Inhaberkonto, `deploy/youtube_oauth.py`) mit genau drei Lese-Rechten (`SCOPES`), Client aus dem Google-Projekt
„LUNA“ (`GOOGLE_OAUTH_CLIENT_ID/SECRET`) -- getrennt von LUNAs Gmail-/Kalender-Zugang.

Gesichert wird in denselben Speicher wie die Meta-Zahlen (`meta_zahlen/log.jsonl`, Plattform `youtube`):
- `tag` je Tag: Aufrufe, Wiedergabezeit, Wiedergabedauer, Abonnenten gewonnen/verloren, Likes, Dislikes, Kommentare, Shares,
  Playlist-Zu-/Abgaenge (YouTube Analytics, `dimensions=day`) -- rueckwirkend fuer die ganze Kanal-Historie abrufbar,
  deshalb nachholbar; Werte stehen mit 2-3 Tagen Verzug fest (je Lauf werden die letzten Tage erneut geholt);
- `einnahmen` je Tag in EUR (YouTubes Schaetzung, nur wenn der Kanal monetarisiert ist);
- `stand` je Tag: Abonnenten (von YouTube gerundet), Aufrufe gesamt, Videoanzahl;
- `demografie` je Tag: Alter/Geschlecht (Anteil der Wiedergaben) und Laender der letzten 28 Tage;
- `beitrag` je Video: Lebenszeit-Werte (Aufrufe, Likes, Kommentare) wie bei Facebook/Instagram (Tagesstand bis 30 Tage);
- volle Wochen zusaetzlich in den Reichweiten-Speicher (Plattform `youtube`).
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from . import meta_zahlen as mz

SCOPES = ["https://www.googleapis.com/auth/yt-analytics.readonly",
          "https://www.googleapis.com/auth/yt-analytics-monetary.readonly",
          "https://www.googleapis.com/auth/youtube.readonly"]
TOKEN_SCHLUESSEL = "YOUTUBE_OAUTH_REFRESH_TOKEN"
FESTE_SCHNITTSTELLEN = ("https://youtubeanalytics.googleapis.com", "https://youtube.googleapis.com")   # N6b; Abruf ueber
#                       google-api-python-client (statische Beschreibung), Eintrag in docs/datenfluesse.md
TAG_METRIKEN = {"views": "aufrufe", "estimatedMinutesWatched": "minuten", "averageViewDuration": "dauer_sek",
                "averageViewPercentage": "angesehen_prozent", "subscribersGained": "follows", "subscribersLost": "unfollows",
                "likes": "likes", "dislikes": "dislikes", "comments": "kommentare", "shares": "shares",
                "videosAddedToPlaylists": "playlist_plus", "videosRemovedFromPlaylists": "playlist_minus"}
GELD_METRIKEN = {"estimatedRevenue": "summe", "estimatedAdRevenue": "werbung", "estimatedRedPartnerRevenue": "premium",
                 "grossRevenue": "brutto", "monetizedPlaybacks": "monetarisierte_wiedergaben", "adImpressions": "anzeigen",
                 "cpm": "cpm", "playbackBasedCpm": "wiedergabe_cpm"}
VIDEO_METRIKEN = {"estimatedMinutesWatched": "minuten", "averageViewDuration": "dauer_sek_schnitt",
                  "averageViewPercentage": "angesehen_prozent", "subscribersGained": "follows",
                  "subscribersLost": "unfollows", "shares": "shares"}   # POSTINGS P1: je Video (Lebenszeit, Analytics)
WAEHRUNG = "EUR"
NACHLAUF_TAGE = 7                     # je Lauf erneut geholt: YouTube schreibt die letzten Tage noch fort
VERZUG_TAGE = 3                       # so viele Tage vor gestern kann ein Tageswert noch fehlen (kein Fehler)
SPANNE_TAGE = 365                     # Tage je Abfrage beim Rueckblick


def verfuegbar(env: dict) -> bool:
    return all(str(env.get(k) or "").strip() for k in ("GOOGLE_OAUTH_CLIENT_ID", "GOOGLE_OAUTH_CLIENT_SECRET", TOKEN_SCHLUESSEL))


class GoogleAbruf:
    """Echter Abruf ueber google-api-python-client (statische Discovery, kein freier Netzzugriff). Fehler kommen wie bei
    Meta als {"error": {"message", "code"}} zurueck, damit Waechter und Lauf gleich damit umgehen."""

    def __init__(self, env: dict):
        self.env, self._svc = env, {}

    def _dienst(self, api: str, version: str):
        if api not in self._svc:
            from google.auth.transport.requests import Request
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build
            c = Credentials(token=None, refresh_token=str(self.env.get(TOKEN_SCHLUESSEL) or "").strip(),
                            token_uri="https://oauth2.googleapis.com/token",
                            client_id=str(self.env.get("GOOGLE_OAUTH_CLIENT_ID") or "").strip(),
                            client_secret=str(self.env.get("GOOGLE_OAUTH_CLIENT_SECRET") or "").strip(), scopes=SCOPES)
            c.refresh(Request())
            self._svc[api] = build(api, version, credentials=c, cache_discovery=False)
        return self._svc[api]

    def _ausfuehren(self, anfrage) -> dict:
        try:
            return anfrage.execute(num_retries=2)
        except Exception as exc:                                     # HttpError, Netz, Token -- nie den Lauf abbrechen
            code = getattr(getattr(exc, "resp", None), "status", 0)
            return {"error": {"message": str(getattr(exc, "reason", "") or exc.__class__.__name__)[:160], "code": code}}

    def bericht(self, params: dict) -> dict:
        try:
            return self._ausfuehren(self._dienst("youtubeAnalytics", "v2").reports().query(**params))
        except Exception as exc:                                     # Token ungueltig/abgelaufen
            return {"error": {"message": exc.__class__.__name__, "code": 0}}

    def daten(self, resource: str, params: dict) -> dict:
        try:
            return self._ausfuehren(getattr(self._dienst("youtube", "v3"), resource)().list(**params))
        except Exception as exc:
            return {"error": {"message": exc.__class__.__name__, "code": 0}}


def _fehler(d) -> str:
    if not isinstance(d, dict):
        return "keine Antwort"
    e = d.get("error")
    return "" if not e else str(e.get("message") if isinstance(e, dict) else e)[:160] or "Fehler"


def _zahl(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return int(v) if float(v).is_integer() else round(float(v), 4)


def _tabelle(d: dict, namen: dict) -> dict[str, dict]:
    """Analytics-Antwort (columnHeaders + rows, erste Spalte `day`) -> {datum: {schluessel: wert}}."""
    spalten = [c.get("name") for c in d.get("columnHeaders") or []]
    out = {}
    for zeile in d.get("rows") or []:
        z = dict(zip(spalten, zeile))
        tag = str(z.get("day") or "")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", tag):
            w = {namen[k]: _zahl(v) for k, v in z.items() if k in namen and _zahl(v) is not None}
            if w:
                out[tag] = w
    return out


def tageswerte(abruf, von: date, bis: date, metriken: dict, **extra) -> tuple[dict, str]:
    """[von, bis] in Stuecken zu `SPANNE_TAGE` -> ({datum: werte}, fehlertext)."""
    out, ab = {}, von
    while ab <= bis:
        ende = min(ab + timedelta(days=SPANNE_TAGE - 1), bis)
        d = abruf.bericht({"ids": "channel==MINE", "startDate": ab.isoformat(), "endDate": ende.isoformat(),
                           "metrics": ",".join(metriken), "dimensions": "day", "sort": "day", **extra})
        msg = _fehler(d)
        if msg:
            return out, msg
        out.update(_tabelle(d, metriken))
        ab = ende + timedelta(days=1)
    return out, ""


def _dauer_sek(iso: str):
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", str(iso or ""))
    if not m:
        return None
    t, h, mi, s = (int(x or 0) for x in m.groups())
    return t * 86400 + h * 3600 + mi * 60 + s


def videos(abruf, uploads: str, *, max_seiten: int = 40) -> tuple[list, str]:
    """Alle Videos des Kanals mit Lebenszeit-Werten -> ([{id, format, datum, zeit, werte, link}], fehler)."""
    ids, token = [], None
    for _ in range(max_seiten):
        d = abruf.daten("playlistItems", {"part": "contentDetails", "playlistId": uploads, "maxResults": 50,
                                          **({"pageToken": token} if token else {})})
        msg = _fehler(d)
        if msg:
            return [], msg
        ids += [str((x.get("contentDetails") or {}).get("videoId")) for x in d.get("items") or []
                if (x.get("contentDetails") or {}).get("videoId")]
        token = d.get("nextPageToken")
        if not token:
            break
    out = []
    for i in range(0, len(ids), 50):
        d = abruf.daten("videos", {"part": "statistics,snippet,contentDetails", "id": ",".join(ids[i:i + 50])})   # je 50 IDs
        msg = _fehler(d)
        if msg:
            return out, msg
        for v in d.get("items") or []:
            st, sn = v.get("statistics") or {}, v.get("snippet") or {}
            werte = {k: int(st[q]) for q, k in (("viewCount", "views"), ("likeCount", "likes"),
                                                ("commentCount", "comments"), ("favoriteCount", "favorites"))
                     if str(st.get(q, "")).isdigit()}
            if "likes" in werte or "comments" in werte:      # fuer Engagement wie bei Instagram
                werte["total_interactions"] = werte.get("likes", 0) + werte.get("comments", 0)
            dauer = _dauer_sek((v.get("contentDetails") or {}).get("duration"))
            if dauer is not None:
                werte["dauer_sek"] = dauer
            zeit = str(sn.get("publishedAt") or "")
            th = sn.get("thumbnails") or {}
            bild = ((th.get("medium") or th.get("high") or th.get("default") or {}).get("url"))
            text = "\n".join(x for x in (str(sn.get("title") or ""), str(sn.get("description") or "")) if x)
            out.append({"text": text[:500], **({"bild_url": bild} if bild else {}), "id": str(v.get("id")), "format": "LIVE" if sn.get("liveBroadcastContent") not in (None, "none") else
                        ("KURZ" if dauer is not None and dauer <= 180 else "VIDEO"), "datum": zeit[:10], "zeit": zeit,
                        "werte": werte, "link": f"https://www.youtube.com/watch?v={v.get('id')}"})
    return out, ""


def _wochen(tage: dict, staende: dict, heute: date) -> dict[str, dict]:
    """Volle Wochen (Mo-So, alle 7 Tage vorhanden) -> Reichweiten-Metriken."""
    out = {}
    montage = {(date.fromisoformat(d) - timedelta(days=date.fromisoformat(d).weekday())).isoformat() for d in tage}
    for m in sorted(montage):
        tg = [(date.fromisoformat(m) + timedelta(days=i)).isoformat() for i in range(7)]
        if tg[-1] >= heute.isoformat() or not all(t in tage for t in tg):
            continue
        w = [tage[t] for t in tg]
        s = lambda k: sum(int(x.get(k) or 0) for x in w)   # noqa: E731
        x = {"aufrufe": s("aufrufe"), "follower_neu": s("follows") - s("unfollows"),
             "interaktionen": s("likes") + s("kommentare") + s("shares"), "shares": s("shares")}
        f = (staende.get((date.fromisoformat(tg[-1]) + timedelta(days=1)).isoformat()) or {}).get("follower")
        if f:
            x["follower"] = int(f)
        out[m] = x
    return out


def youtube_lauf(meta: "mz.MetaZahlen", rw, abruf, heute: date | None = None, *, tage: int = NACHLAUF_TAGE,
                 rueckblick: bool = False, von: str = "LUNA", probe: bool = False) -> dict:
    """Ein Lauf: Kanal-Stand, Tageswerte (+ Einnahmen) der letzten `tage` Tage -- beim ersten Lauf oder `rueckblick`
    die ganze Kanal-Historie --, Zielgruppe, alle Videos; volle Wochen in die Reichweiten. Schreibt nur Neues/Geaendertes
    (Stand und Zielgruppe einmal je Tag auch unveraendert). -> {tage_neu, letzter_tag, einnahmen_neu, videos, wochen, fehler}."""
    heute = heute or date.today()
    fehler: dict = {}
    k = abruf.daten("channels", {"part": "snippet,statistics,contentDetails", "mine": True})
    msg = _fehler(k)
    item = (k.get("items") or [None])[0] if not msg else None
    if not item:
        return {"probe": probe, "tage_neu": 0, "letzter_tag": "", "einnahmen_neu": 0, "videos": 0, "wochen": 0,
                "fehler": {"kanal": msg or "kein Kanal fuer dieses Konto"}}
    st, sn = item.get("statistics") or {}, item.get("snippet") or {}
    gestern = heute - timedelta(days=1)
    bisher = meta.tage("youtube")
    start = (date.fromisoformat(str(sn.get("publishedAt"))[:10]) if (rueckblick or not bisher) and sn.get("publishedAt")
             else heute - timedelta(days=max(1, int(tage))))
    tw, f = tageswerte(abruf, start, gestern, TAG_METRIKEN)
    if f:
        fehler["tage"] = f
    geld, f = tageswerte(abruf, start, gestern, GELD_METRIKEN, currency=WAEHRUNG)
    if f:
        fehler["einnahmen"] = f                                  # Kanal nicht monetarisiert o. ae. -- kein Abbruch
    geld = {d: {**w, "waehrung": WAEHRUNG} for d, w in geld.items()}
    stand = {k2: int(st[q]) for q, k2 in (("subscriberCount", "follower"), ("viewCount", "aufrufe_gesamt"),
                                          ("videoCount", "videos")) if str(st.get(q, "")).isdigit()}
    neu: list[dict] = []
    if stand and (meta.letzte("stand", "youtube").get("") != stand or heute.isoformat() not in meta.tage("youtube", "stand")):
        neu.append({"typ": "stand", "plattform": "youtube", "datum": heute.isoformat(), "werte": stand})
    if heute.isoformat() not in meta.tage("youtube", "demografie"):
        demo, ab28 = {}, (heute - timedelta(days=28)).isoformat()
        for dim, met, schl in (("ageGroup,gender", "viewerPercentage", "alter_geschlecht"), ("country", "views", "laender")):
            d = abruf.bericht({"ids": "channel==MINE", "startDate": ab28, "endDate": gestern.isoformat(), "metrics": met,
                               "dimensions": dim, "sort": f"-{met}", "maxResults": 50 if dim == "country" else 200})
            if _fehler(d):
                fehler[f"demografie_{schl}"] = _fehler(d)
                continue
            demo[schl] = {"|".join(str(x) for x in z[:-1]): _zahl(z[-1]) for z in d.get("rows") or []}
        if demo:
            neu.append({"typ": "demografie", "plattform": "youtube", "datum": heute.isoformat(), "werte": demo})
    uploads = ((item.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
    vids, f = videos(abruf, uploads) if uploads else ([], "keine Upload-Liste")
    if f:
        fehler["videos"] = f
    if vids:                                                    # POSTINGS P1: Analytics je Video (Lebenszeit)
        d = abruf.bericht({"ids": "channel==MINE", "startDate": str(sn.get("publishedAt") or "2005-04-23")[:10],
                           "endDate": gestern.isoformat(), "metrics": ",".join(VIDEO_METRIKEN), "dimensions": "video",
                           "sort": "-estimatedMinutesWatched", "maxResults": 200})
        if _fehler(d):
            fehler["videos_analytics"] = _fehler(d)
        else:
            spalten = [c.get("name") for c in d.get("columnHeaders") or []]
            je = {str(z[0]): {VIDEO_METRIKEN[k]: _zahl(v) for k, v in zip(spalten[1:], z[1:])
                              if k in VIDEO_METRIKEN and _zahl(v) is not None} for z in d.get("rows") or []}
            for v in vids:
                v["werte"].update(je.get(v["id"]) or {})
    b_neu, _ = mz._beitrag_ereignisse(meta, "youtube", vids, heute, stand.get("follower"))
    neu += b_neu
    tage_neu = meta.neu_oder_geaendert(tw, "youtube")
    geld_neu = meta.neu_oder_geaendert(geld, "youtube", "einnahmen")
    staende = {**meta.tage("youtube", "stand"), **({heute.isoformat(): stand} if stand else {})}
    alle = {**meta.tage("youtube"), **tw}
    bestand = rw.wochen().get("youtube", {})
    wochen = [(m, w) for m, w in _wochen(alle, staende, heute).items()
              if any(((bestand.get(m) or {}).get("werte") or {}).get(k2) != v or ((bestand.get(m) or {}).get("quellen") or {}).get(k2) != "api"
                     for k2, v in w.items())]
    if not probe:
        meta.schreiben(tage_neu, "youtube", von=von)
        meta.schreiben(geld_neu, "youtube", von=von, typ="einnahmen")
        meta.eintragen(neu, von=von)
        mz.inhalte_sichern(meta, "youtube", vids)                # POSTINGS P1/P2: Titel/Beschreibung, Vorschaubild
        for m, w in wochen:
            rw.erfassen("youtube", m, w, quelle="api", notiz="automatisch (YouTube Analytics, eigener Kanal)", von=von)
    return {"probe": probe, "tage_neu": len(tage_neu), "letzter_tag": max(tw) if tw else (max(bisher) if bisher else ""),
            "einnahmen_neu": len(geld_neu), "videos": len(vids), "videos_neu": len(b_neu), "wochen": len(wochen),
            "kanal": str(item.get("id") or ""), "fehler": fehler}


def lauf_ok(res: dict, heute: date) -> tuple[bool, str]:
    """Fuer den Social-Lauf (N1): erledigt, wenn der Kanal erreichbar ist und die Tageswerte bis hoechstens
    `VERZUG_TAGE` vor gestern reichen."""
    if "kanal" in res.get("fehler", {}):
        return False, f"Kanal nicht abrufbar ({res['fehler']['kanal'][:60]})"
    grenze = (heute - timedelta(days=1 + VERZUG_TAGE)).isoformat()
    if res.get("letzter_tag", "") >= grenze:
        return True, ""
    return False, f"Tageswerte nur bis {res.get('letzter_tag') or '-'}"
