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
}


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
        da = set(meta.tage(reihe[1], reihe[0]))
        fehlt = [d for d in ((heute - timedelta(days=i)).isoformat() for i in range(tage, 0, -1))
                 if d >= seit and d not in da and (_name(reihe), d) not in schon]
        if fehlt:
            out[reihe] = fehlt
    return out


def nachtragen(meta: "mz.MetaZahlen", rw, heute: date, *, seite: tuple = ("", ""), instagram: tuple = ("", ""),
               http=None, von: str = "LUNA", tage: int = PRUEF_TAGE) -> dict:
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
            if art is None or art == "engagement" or d <= letzter_tag:
                fehlt_neu.append({"reihe": _name(reihe), "datum": d, "grund": grund})
            else:
                offen.setdefault(_name(reihe), []).append(d)
    meta.eintragen([{"typ": "fehlt", "plattform": f["reihe"].split("/")[0], "datum": f["datum"],
                     "werte": {"reihe": f["reihe"], "grund": f["grund"]}} for f in fehlt_neu], von=von)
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
