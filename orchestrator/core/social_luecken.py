"""SOCIAL_ZAHLEN_NETZ N3 (CEO-Go 2026-12-08): Luecken-Waechter mit automatischem Nachtrag.

Jede Nacht (als letzter Teil des Social-Laufs, `core/social_tageslauf.py`) werden alle Tagesreihen der letzten 30 Tage
geprueft. Fehlt ein Tag:

- **nachholbar** (Meta liefert den Tag noch): Facebook-Tageswerte und -Einnahmen (Rueckblick bis 90 Tage), Instagram-
  Tageswerte (bis 30 Tage), Instagram-7-Tage-Fenster; die Engagement-Rate wird aus den gesicherten Beitrags-Staenden und
  Follower-Staenden nachgerechnet und als `nachgetragen` markiert;
- **nicht nachholbar** (Meta liefert nur den heutigen Stand): Instagram-Profil-Stand und Zielgruppe -- dafuer ein Eintrag
  `fehlt` mit Grund in `meta_zahlen/log.jsonl` und einmal ein Telegram-Hinweis (macht der Aufrufer).

Ein nachholbarer Tag, der auch am letzten moeglichen Tag nicht kommt, wird ebenfalls als `fehlt` vermerkt. Jede Reihe
wird erst ab dem Tag geprueft, seit dem sie taeglich geschrieben wird (`REIHEN`) -- aeltere „Nur bei Aenderung“-Tage sind
keine Luecken. Nur lesend bei Meta, eigenes Konto, kein Modell.
"""
from __future__ import annotations

from datetime import date, timedelta

from . import meta_zahlen as mz

PRUEF_TAGE = 30
FB_MAX_TAGE = 90                       # Facebook-Rueckblick je Nachtrag (Meta liefert mehr, 90 reicht fuer Ausfaelle)

# (typ, plattform) -> (taeglich seit, Art des Nachtrags oder None = nicht nachholbar, Grund fuer „fehlt“)
REIHEN: dict[tuple[str, str], tuple[str, str | None, str]] = {
    ("tag", "facebook"): ("", "facebook", "Meta liefert den Tag nicht mehr"),
    ("einnahmen", "facebook"): ("", "facebook", "Meta liefert den Tag nicht mehr"),
    ("tag", "instagram"): ("", "instagram", "Meta liefert Instagram-Tageswerte nur 30 Tage"),
    ("fenster7", "instagram"): ("2026-12-05", "fenster7", "Meta liefert das 7-Tage-Fenster nur 30 Tage"),
    ("engagement", "alle"): ("2026-12-06", "engagement", "keine Rohdaten fuer die Berechnung"),
    ("stand", "instagram"): ("2026-12-08", None, "Meta liefert den Profil-Stand nur fuer heute"),
    ("demografie", "instagram"): ("2026-12-08", None, "Meta liefert die Zielgruppe nur fuer heute"),
    # N6c: YouTube -- „erster“ = ab dem ersten gesicherten Tag (vorher keine Reihe); Tageswerte immer nachholbar
    ("tag", "youtube"): ("erster", "youtube", "YouTube liefert den Tag nicht"),
    ("einnahmen", "youtube"): ("erster", "youtube", "YouTube liefert die Einnahmen des Tages nicht"),
    ("stand", "youtube"): ("erster", None, "YouTube liefert den Abonnenten-Stand nur fuer heute"),
    # N7: Twitch -- Stand nur fuer heute; Tageswerte holt jeder Lauf 7 Tage rueckwirkend neu (Ausfaelle bis 7 Tage heilen selbst)
    ("stand", "twitch"): ("erster", None, "Twitch liefert Follower/Abos nur fuer heute"),
    ("tag", "twitch"): ("erster", None, "Twitch-Tageswerte aelter als 7 Tage nicht mehr nachholbar"),
    # N6e: TikTok (privates Konto, Weg A) -- nur Staende; der Tag ergibt sich aus zwei Staenden, verpasste Tage fehlen endgueltig
    ("stand", "tiktok"): ("erster", None, "TikTok liefert den Konto-Stand nur fuer heute"),
}
VERZUG = {("tag", "youtube"): 3, ("einnahmen", "youtube"): 3}   # Tage nach gestern, die noch fehlen duerfen (Plattform-Verzug)
IMMER_NACHHOLBAR = {"youtube"}                                   # nie „letzte Chance“: YouTube liefert die ganze Historie


def _seit(meta: "mz.MetaZahlen", reihe: tuple[str, str], seit: str) -> str | None:
    """Startdatum der taeglichen Fuehrung; „erster“ = erster gesicherter Tag (None = Reihe hat noch keine Daten)."""
    if seit != "erster":
        return seit
    tage = meta.tage(reihe[1], reihe[0])
    return min(tage) if tage else None


def _name(reihe: tuple[str, str]) -> str:
    return f"{reihe[1]}/{reihe[0]}"


def vermerkte(meta: "mz.MetaZahlen") -> set[tuple[str, str]]:
    """Schon als `fehlt` vermerkte (Reihe, Tag) -- werden nicht erneut gemeldet."""
    return {(str((e.get("werte") or {}).get("reihe")), str(e.get("datum"))) for e in meta._log() if e.get("typ") == "fehlt"}


def luecken(meta: "mz.MetaZahlen", heute: date, *, tage: int = PRUEF_TAGE) -> dict[tuple[str, str], list[str]]:
    """Fehlende Tage je Reihe im Fenster [heute - tage, gestern], ohne schon vermerkte. -> {reihe: [tage aufsteigend]}."""
    schon = vermerkte(meta)
    out = {}
    for reihe, (seit, _, _) in REIHEN.items():
        seit = _seit(meta, reihe, seit)
        if seit is None:
            continue
        da = set(meta.tage(reihe[1], reihe[0]))
        fehlt = [d for d in ((heute - timedelta(days=i)).isoformat() for i in range(tage, VERZUG.get(reihe, 0), -1))
                 if d >= seit and d not in da and (_name(reihe), d) not in schon]
        if fehlt:
            out[reihe] = fehlt
    return out


def nachtragen(meta: "mz.MetaZahlen", rw, heute: date, *, seite: tuple = ("", ""), instagram: tuple = ("", ""),
               http=None, von: str = "LUNA", tage: int = PRUEF_TAGE, youtube=None) -> dict:
    """Luecken suchen, Nachholbares holen bzw. nachrechnen, den Rest als `fehlt` vermerken.
    -> {luecken: {reihe: n}, nachgetragen: {reihe: n}, fehlt_neu: [{reihe, datum, grund}], offen: {reihe: [tage]},
        fehler: {...}}."""
    vorher = luecken(meta, heute, tage=tage)
    fehler: dict = {}
    arten = {REIHEN[r][1] for r in vorher}
    if "facebook" in arten and seite[0] and seite[1]:
        fruehester = min(d for r, ds in vorher.items() if REIHEN[r][1] == "facebook" for d in ds)
        n = min((heute - date.fromisoformat(fruehester)).days + 1, FB_MAX_TAGE)
        res = mz.facebook_lauf(meta, rw, seite[0], seite[1], heute, tage=n, beitraege=False, einnahmen=True,
                               einnahmen_tage=n, http=http, von=von)
        fehler.update({f"facebook_{k}": v for k, v in (res.get("fehler") or {}).items()})
    if "youtube" in arten and youtube is not None:                   # N6c: `youtube(n)` holt die letzten n Tage neu
        fruehester = min(d for r, ds in vorher.items() if REIHEN[r][1] == "youtube" for d in ds)
        res = youtube((heute - date.fromisoformat(fruehester)).days + 1)
        fehler.update({f"youtube_{k}": v for k, v in (res.get("fehler") or {}).items()})
    ig, tok = instagram
    if ig and tok and ("tag", "instagram") in vorher:
        raeume = [(date.fromisoformat(d), date.fromisoformat(d) + timedelta(days=1)) for d in vorher[("tag", "instagram")]]
        werte, f, _ = mz._zeitraeume(ig, tok, raeume, http or mz._http, 1)
        fehler.update({f"instagram_{k}": v for k, v in f.items()})
        neu = {von_.isoformat(): w for von_, w in werte.items() if w and any(v != 0 for v in w.values())}
        meta.schreiben(meta.neu_oder_geaendert(neu, "instagram"), "instagram", von=von)
    if ig and tok and ("fenster7", "instagram") in vorher:
        neu = {}
        for d in vorher[("fenster7", "instagram")]:
            t = date.fromisoformat(d)
            w, f, grenze = mz.ig_zeitraum(ig, tok, t - timedelta(days=6), t + timedelta(days=1), http=http)
            fehler.update({f"fenster7_{k}": v for k, v in f.items()})
            if w:
                neu[d] = w
            if grenze:
                break
        meta.schreiben(meta.neu_oder_geaendert(neu, "instagram", "fenster7"), "instagram", von=von, typ="fenster7")
    if ("engagement", "alle") in vorher:
        ereignisse = []
        for d in vorher[("engagement", "alle")]:
            w = mz.engagement_am(meta, date.fromisoformat(d))
            if w:
                ereignisse.append({"typ": "engagement", "plattform": "alle", "datum": d, "werte": w, "nachgetragen": True})
        meta.eintragen(ereignisse, von=von)

    nachher = luecken(meta, heute, tage=tage)
    fehlt_neu, offen = [], {}
    letzter_tag = (heute - timedelta(days=tage)).isoformat()        # faellt morgen aus dem Fenster -> letzte Chance
    for reihe, ds in nachher.items():
        art, grund = REIHEN[reihe][1], REIHEN[reihe][2]
        for d in ds:
            if art is None or art == "engagement" or (d <= letzter_tag and art not in IMMER_NACHHOLBAR):
                fehlt_neu.append({"reihe": _name(reihe), "datum": d, "grund": grund})
            else:
                offen.setdefault(_name(reihe), []).append(d)
    meta.eintragen([{"typ": "fehlt", "plattform": f["reihe"].split("/")[0], "datum": f["datum"],
                     "werte": {"reihe": f["reihe"], "grund": f["grund"]}} for f in fehlt_neu]
                   # N5: jeden nachgeholten Tag vermerken -> Abdeckung zeigt ihn als „nachgetragen“
                   + [{"typ": "nachtrag", "plattform": r[1], "datum": d, "werte": {"reihe": _name(r)}}
                      for r, ds in vorher.items() for d in ds if d not in nachher.get(r, [])], von=von)
    return {"luecken": {_name(r): len(ds) for r, ds in vorher.items()},
            "nachgetragen": {_name(r): len(ds) - len(nachher.get(r, [])) for r, ds in vorher.items()
                             if len(ds) > len(nachher.get(r, []))},
            "fehlt_neu": fehlt_neu, "offen": offen, "fehler": fehler}


def meldung(res: dict, max_zeilen: int = 6) -> str:
    """Telegram-Text fuer neu vermerkte, nicht mehr holbare Tage ('' = nichts zu melden)."""
    f = res.get("fehlt_neu") or []
    if not f:
        return ""
    je: dict[str, list[str]] = {}
    for x in f:
        je.setdefault(f"{x['reihe']} ({x['grund']})", []).append(x["datum"])
    zeilen = [f"• {k}: {', '.join(d[8:10] + '.' + d[5:7] + '.' for d in ds)}" for k, ds in list(je.items())[:max_zeilen]]
    return "📉 Social-Zahlen: Diese Tage fehlen und sind nicht mehr zu holen:\n" + "\n".join(zeilen)


NAMEN = {("tag", "facebook"): "Facebook · Tageswerte", ("einnahmen", "facebook"): "Facebook · Einnahmen",
         ("tag", "instagram"): "Instagram · Tageswerte", ("fenster7", "instagram"): "Instagram · 7-Tage-Wert",
         ("stand", "instagram"): "Instagram · Follower-Stand", ("demografie", "instagram"): "Instagram · Zielgruppe",
         ("engagement", "alle"): "Engagement-Rate", ("tag", "youtube"): "YouTube · Tageswerte",
         ("einnahmen", "youtube"): "YouTube · Einnahmen", ("stand", "youtube"): "YouTube · Abonnenten-Stand",
         ("stand", "twitch"): "Twitch · Follower/Abos", ("tag", "twitch"): "Twitch · Tageswerte",
         ("stand", "tiktok"): "TikTok · Stand"}


def abdeckung(meta: "mz.MetaZahlen", heute: date, *, tage: int = 30) -> dict:
    """SOCIAL_ZAHLEN_NETZ N5: Abdeckung je Reihe fuer die letzten `tage` Tage bis heute -- je Tag ein Zustand:
    `ok` gesichert, `nach` vom Luecken-Waechter nachgetragen (Ereignis `nachtrag` bzw. `nachgetragen`), `fehlt` vermerkt
    nicht mehr holbar, `offen` noch nicht da (wird noch nachgeholt), `morgen` kommt noch (Tageswert von heute bzw. innerhalb
    des Plattform-Verzugs, z. B. YouTube 3 Tage), `vor` vor Beginn der taeglichen Fuehrung und ohne Eintrag. Reihen ohne
    Startdatum („erster“ und noch keine Daten) fehlen in der Anzeige. Liest log.jsonl einmal."""
    tage_liste = [(heute - timedelta(days=i)).isoformat() for i in range(tage - 1, -1, -1)]
    da, nach, fehlt = set(), set(), set()
    for e in meta._log():
        typ, pl, d = e.get("typ"), e.get("plattform"), str(e.get("datum") or "")
        if not d or d < tage_liste[0]:
            continue
        if typ in ("fehlt", "nachtrag"):
            (fehlt if typ == "fehlt" else nach).add((str((e.get("werte") or {}).get("reihe")), d))
            continue
        r = (typ, pl)
        if r not in REIHEN:
            continue
        da.add((r, d))
        if e.get("nachgetragen"):
            nach.add((_name(r), d))
    reihen = []
    erste_tage: dict = {}
    for e in meta._log():
        r = (e.get("typ"), e.get("plattform"))
        if r in REIHEN and REIHEN[r][0] == "erster" and e.get("datum"):
            erste_tage[r] = min(erste_tage.get(r, "9999"), str(e["datum"]))
    for r, (seit, art, _) in REIHEN.items():
        if seit == "erster":
            if r not in erste_tage:
                continue
            seit = erste_tage[r]
        tag_reihe = r[0] in ("tag", "einnahmen", "fenster7")        # Wert gehoert zum Vortag des Laufs
        kommt_noch = {(heute - timedelta(days=i)).isoformat() for i in range(0, VERZUG.get(r, 0) + (1 if tag_reihe else 0))}
        zellen = []
        for d in tage_liste:
            if (r, d) in da:
                z = "nach" if (_name(r), d) in nach else "ok"
            elif d in kommt_noch:
                z = "morgen"
            elif (_name(r), d) in fehlt:
                z = "fehlt"
            elif d < seit:
                z = "vor"
            else:
                z = "offen"
            zellen.append(z)
        reihen.append({"id": _name(r), "name": NAMEN[r], "nachholbar": art is not None, "zellen": zellen,
                       "gesichert": sum(z in ("ok", "nach") for z in zellen),
                       "erwartet": sum(z not in ("vor", "morgen") for z in zellen)})
    return {"tage": tage_liste, "reihen": reihen}


def stories_status(pfad, *, jetzt: float | None = None) -> dict | None:
    """N5: letztes Lebenszeichen des Story-Laufs (N4) fuer die Anzeige -- Zeit, sichtbare Stories, ok, Vermerke der
    letzten 24 h (Soll 24). None = noch kein Vermerk."""
    import json
    import time
    from pathlib import Path
    try:
        x = json.loads(Path(pfad).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    jetzt = jetzt if jetzt is not None else time.time()
    alter_h = round((jetzt - float(x.get("ts") or 0)) / 3600, 1)
    vl = x.get("verlauf") or []
    grenze = vl[-1]["zeit"] if vl else ""
    try:
        from datetime import datetime as _dt
        g = (_dt.fromisoformat(grenze) - timedelta(hours=24)).isoformat(timespec="minutes") if grenze else ""
    except ValueError:
        g = ""
    return {"zeit": x.get("zeit", ""), "stories": x.get("stories", 0), "ok": bool(x.get("ok")), "alter_h": alter_h,
            "vermerke_24h": sum(1 for v in vl if str(v.get("zeit", "")) > g), "grund": x.get("grund", "")}
