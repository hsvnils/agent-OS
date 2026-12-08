"""POSTINGS P3 (CEO-Go 2026-12-08): Unterpunkt „Postings“ -- jeder Beitrag aller Kanaele mit Herkunft und Zahlen.

Liest nur: neuester Stand je Beitrag/Reel/Video/Story (`MetaZahlen.letzte_ereignisse`), Text (`texte.jsonl`) und
Vorschaubild (`bilder/`). Die Kanaele nennen dieselbe Zahl verschieden -- `kennzahlen` vereinheitlicht sie; „None“ heisst
„liefert dieser Kanal fuer diese Beitragsart nicht“ (z. B. neue Follower bei Instagram-Reels). Alle Rohwerte bleiben im
Verlauf je Beitrag (`beitrag_verlauf`) sichtbar.
"""
from __future__ import annotations

from datetime import date, timedelta

from . import meta_zahlen as mz

ARTEN = {                                   # Filter „Art“ -> (Plattform, Format)
    "reel": {("instagram", "REELS"), ("instagram", "REEL"), ("facebook", "REEL"), ("youtube", "KURZ")},
    "video": {("facebook", "added_video"), ("youtube", "VIDEO"), ("youtube", "LIVE")},
    "bild": {("instagram", "FEED"), ("instagram", "CAROUSEL_ALBUM"), ("facebook", "added_photos")},
    "text": {("facebook", "mobile_status_update"), ("facebook", "shared_story"), ("facebook", "post")},
    "story": {("instagram", "IMAGE"), ("instagram", "VIDEO"), ("instagram", "STORY")},
}
FORMAT_NAME = {"REELS": "Reel", "REEL": "Reel", "FEED": "Beitrag", "CAROUSEL_ALBUM": "Karussell", "added_photos": "Foto",
               "added_video": "Video", "mobile_status_update": "Text", "shared_story": "Link", "post": "Beitrag",
               "KURZ": "Short", "VIDEO": "Video", "LIVE": "Livestream", "IMAGE": "Story", "STORY": "Story"}
SORTIERBAR = ("datum", "aufrufe", "reichweite", "interaktionen", "er", "follower_neu", "shares", "kommentare", "wiedergabe_s")


def _z(w: dict, *namen):
    for n in namen:
        if isinstance(w.get(n), (int, float)) and not isinstance(w.get(n), bool):
            return w[n]
    return None


def kennzahlen(e: dict) -> dict:
    """Einheitliche Zahlen eines Beitrags-Standes (Rohwerte je Kanal -> gleiche Namen)."""
    w, pl = e.get("werte") or {}, e.get("plattform")
    if pl == "youtube":
        f, u = _z(w, "follows"), _z(w, "unfollows")
        return {"aufrufe": _z(w, "views"), "reichweite": None, "interaktionen": mz._interaktionen(e),
                "likes": _z(w, "likes"), "kommentare": _z(w, "comments"), "shares": _z(w, "shares"), "saves": None,
                "follower_neu": f, "follower_netto": (f - u) if f is not None and u is not None else None,
                "wiedergabe_s": _z(w, "dauer_sek_schnitt"), "er": e.get("er_follower")}
    if pl == "facebook":
        av = _z(w, "post_video_avg_time_watched")
        return {"aufrufe": _z(w, "post_media_view", "fb_reels_total_plays"),
                "reichweite": _z(w, "post_total_media_view_unique"), "interaktionen": mz._interaktionen(e),
                "likes": _z(w, "post_activity_by_action_type_like", "post_reactions_by_type_total_like"),
                "kommentare": _z(w, "post_activity_by_action_type_comment"),
                "shares": _z(w, "post_activity_by_action_type_share"), "saves": None,
                "follower_neu": _z(w, "post_video_followers"), "follower_netto": None,
                "wiedergabe_s": round(av / 1000, 1) if av is not None else None, "er": e.get("er_follower")}
    av = _z(w, "ig_reels_avg_watch_time")
    return {"aufrufe": _z(w, "views"), "reichweite": _z(w, "reach"), "interaktionen": mz._interaktionen(e),
            "likes": _z(w, "likes"), "kommentare": _z(w, "comments"), "shares": _z(w, "shares"), "saves": _z(w, "saved"),
            "follower_neu": _z(w, "follows"), "follower_netto": None,
            "wiedergabe_s": round(av / 1000, 1) if av is not None else None, "er": e.get("er_follower")}


def art_von(plattform: str, fmt: str) -> str:
    return next((a for a, menge in ARTEN.items() if (plattform, fmt) in menge), "sonstige")


def liste(meta: "mz.MetaZahlen", *, plattform: str = "", art: str = "", tage: int | None = 30, sort: str = "datum",
          suche: str = "", seite: int = 0, je_seite: int = 50, heute: date | None = None) -> dict:
    """Beitraege gefiltert und sortiert -> {gesamt, eintraege, summen, seite, je_seite}. `tage=None` = alle."""
    heute = heute or date.today()
    ab = (heute - timedelta(days=int(tage))).isoformat() if tage else ""
    texte, suche = meta.texte(), suche.strip().lower()
    alle = []
    for e in meta.letzte_ereignisse().values():
        if e.get("typ") not in ("beitrag", "story") or not e.get("plattform"):
            continue
        pl, mid, fmt = str(e["plattform"]), str(e.get("id")), str(e.get("format") or "")
        if e.get("typ") == "story":
            fmt = "STORY"
        if (plattform and pl != plattform) or (art and art_von(pl, fmt) != art) or str(e.get("datum") or "") < ab:
            continue
        text = (texte.get(f"{pl}|{mid}") or {}).get("text", "")
        if suche and suche not in text.lower():
            continue
        alle.append({"plattform": pl, "id": mid, "format": fmt, "format_name": FORMAT_NAME.get(fmt, fmt or "Beitrag"),
                     "art": art_von(pl, fmt), "datum": str(e.get("datum") or ""), "zeit": str(e.get("zeit") or ""),
                     "stand_am": str(e.get("stand_am") or str(e.get("ts") or "")[:10]), "link": e.get("link", ""),
                     "text": text, "bild": f"/api/reichweite/bild/{pl}/{mid}" if meta.bild_pfad(pl, mid).exists() else "",
                     "anzahl_werte": len(e.get("werte") or {}), **kennzahlen(e)})
    sort = sort if sort in SORTIERBAR else "datum"
    schluessel = (lambda x: (x["zeit"] or x["datum"])) if sort == "datum" else (lambda x: (x[sort] is not None, x[sort] or 0))
    alle.sort(key=schluessel, reverse=True)
    summen = {k: sum(x[k] for x in alle if isinstance(x[k], (int, float))) for k in ("aufrufe", "interaktionen", "follower_neu")}
    seite = max(0, int(seite))
    return {"gesamt": len(alle), "eintraege": alle[seite * je_seite:(seite + 1) * je_seite], "summen": summen,
            "seite": seite, "je_seite": je_seite, "sort": sort}
