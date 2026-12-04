"""Projekte je Firma (UNTERLAGEN_ROADMAP U6, CEO 2026-12-04).

„Wenn man das Unternehmen anklickt, sollen da die dazugehoerigen Projekte usw. drin sein.“ Ein Projekt ist ein Vorgang:
Angebot -> Auftrag -> Rechnung(en) -> Mahnung(en). Auftraege ohne Angebot und Rechnungen ohne Auftrag sind eigene
Vorgaenge. Nur lesend aus der Hash-Kette; Zuordnung ueber die Firmennummer des Belegs (auch alte K-/L-/P-Nummern).
`apps`: Angebote/Auftraege nur mit Recht „angebote“, Rechnungen/Mahnungen nur mit Recht „rechnungen“ (None = alle).
"""
from __future__ import annotations


def projekte(eintraege: list[dict], firmen: dict, firma: str, *, apps: list[str] | None = None) -> list[dict]:
    """-> [{titel, datum, teile: [{art, nummer, status, summe_cent, datum, act}]}], neuester Vorgang zuerst."""
    from .angebote import AngebotStore
    from .beauftragung import AuftragBuch
    from .kunden import KundenStore
    from .mahnungen import MahnStore
    from .rechnungen import RechnungStore
    from .suche import STATUS
    darf = lambda a: apps is None or a in apps
    passt = lambda nr: bool(nr) and KundenStore.haupt(firmen, nr) == firma
    tag = lambda *w: str(next((x for x in w if x), ""))[:10]

    angebote = {}
    if darf("angebote"):
        for nr, a in AngebotStore._falte(eintraege).items():
            if passt(a.get("firma")):
                try:
                    a = AngebotStore._anreichern(a)
                except Exception:
                    pass
                angebote[nr] = a
    auftraege = ({nr: a for nr, a in AuftragBuch._falte(eintraege).items() if passt(a.get("firma"))}
                 if darf("angebote") else {})
    rechnungen = ({nr: r for nr, r in RechnungStore._falte(eintraege)[1].items() if passt(r.get("firma"))}
                  if darf("rechnungen") else {})
    mahnungen = ({nr: m for nr, m in MahnStore._falte(eintraege).items() if passt(m.get("firma"))}
                 if darf("rechnungen") else {})

    def teil(art, nr, x, datum, act, status=None):
        st = status or x.get("anzeige_status") or x.get("status") or ""
        st = "" if st == "-" else st                             # Mahnung: kein eigener Status, nur Datum
        return {"art": art, "nummer": nr, "status": STATUS.get(st, "Abgelaufen" if st == "abgelaufen" else st),
                "summe_cent": x.get("summe_cent"), "datum": datum, "act": act}

    def rechnung_teile(nrs):
        out = []
        for nr in nrs:
            r = rechnungen[nr]
            out.append(teil("rechnung", nr, r, tag(r.get("rechnungsdatum"), r.get("datum"), r.get("festgeschrieben_am")), "re-detail"))
            for mnr, m in sorted(mahnungen.items(), key=lambda x: x[1].get("datum") or ""):
                if m.get("rechnung") == nr:
                    wort = "erinnerung" if m.get("erinnerung") or m.get("stufe") == 0 else "mahnung"
                    out.append(teil(wort, mnr, m, tag(m.get("datum"), m.get("erstellt")), "ma-detail", status="-"))
        return out

    vergeben: set[str] = set()
    out = []
    for nr, a in angebote.items():
        ab = a.get("auftrag") or next((k for k, x in auftraege.items() if x.get("angebot") == nr), "")
        re_nrs = [k for k, r in rechnungen.items() if (ab and r.get("auftrag") == ab) or r.get("angebot") == nr]
        teile = [teil("angebot", nr, a, tag(a.get("datum"), a.get("angelegt")), "an-detail")]
        if ab in auftraege:
            teile.append(teil("auftrag", ab, auftraege[ab], tag(auftraege[ab].get("datum"), auftraege[ab].get("angelegt")), "ab-detail"))
            vergeben.add(ab)
        teile += rechnung_teile(re_nrs)
        vergeben.update(re_nrs)
        out.append({"titel": a.get("titel") or nr, "teile": teile})
    for nr, a in auftraege.items():
        if nr in vergeben:
            continue
        re_nrs = [k for k, r in rechnungen.items() if r.get("auftrag") == nr and k not in vergeben]
        vergeben.update(re_nrs)
        out.append({"titel": a.get("titel") or nr,
                    "teile": [teil("auftrag", nr, a, tag(a.get("datum"), a.get("angelegt")), "ab-detail")] + rechnung_teile(re_nrs)})
    for nr, r in rechnungen.items():
        if nr not in vergeben and not (r.get("art") == "storno" and r.get("bezug") in rechnungen):
            out.append({"titel": r.get("titel") or nr, "teile": rechnung_teile([nr])})
    for p in out:
        p["datum"] = max((t["datum"] for t in p["teile"]), default="")
    out.sort(key=lambda p: p["datum"], reverse=True)
    return out
