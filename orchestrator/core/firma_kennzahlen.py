"""Kennzahlen im Kopf der Firmenseite (FIRMENSEITE_ROADMAP F1, CEO 2026-12-04).

Vier Zahlen je Firma, nur lesend aus der Hash-Kette:
- Kunde/Partner: Umsatz im laufenden Jahr (Journal, Einnahmen), Offen (offene Rechnungen wie in Finanzen: Status „offen“,
  keine Stornorechnung, Betrag minus Bezahltes, aeltestes Faelligkeitsdatum; auch Teilrechnungen mit Folgerechnung), laufende Projekte (aus `projekte`), letzter
  Kontakt (neuestes Dokument der Akte).
- Lieferant: Ausgaben im laufenden Jahr (Journal), zu zahlen (nicht verworfene, unbezahlte Eingangsbelege), Belege im Jahr,
  letzter Kontakt.
Geldwerte nur mit Recht „rechnungen“ (Kunde) bzw. „belege“ (Lieferant), sonst `None`. Zuordnung ueber die Firmennummer
(auch alte K-/L-/P-Nummern).
"""
from __future__ import annotations


def _laufend(p: dict) -> str:
    """'' = abgeschlossen, sonst der Stand: zahlung (Rechnung offen) | rechnung (geliefert, ohne Rechnung) |
    arbeit (beauftragt) | auftrag (Angebot offen)."""
    teile = p.get("teile") or []
    rech = [t for t in teile if t["art"] == "rechnung"]
    if rech:
        return "zahlung" if any(t["status"] == "Offen" for t in rech) else ""
    ab = [t for t in teile if t["art"] == "auftrag"]
    if ab:
        return {"Storniert": "", "Geliefert": "rechnung"}.get(ab[-1]["status"], "arbeit")
    an = [t for t in teile if t["art"] == "angebot"]
    return "auftrag" if an and an[0]["status"] in ("Entwurf", "Versendet") else ""


def kennzahlen(eintraege: list[dict], firmen: dict, firma: str, *, je_jahr: dict | None = None,
               apps: list[str] | None = None, heute: str = "", eigene: list[str] | None = None) -> dict:
    from .eingangsbelege import EingangStore
    from .firmenakte import _falte as akte_falte
    from .kunden import KundenStore
    from .projekte import projekte
    from .rechnungen import RechnungStore
    from .unterlagen import richtung
    darf = lambda a: apps is None or a in apps
    passt = lambda nr: bool(nr) and KundenStore.haupt(firmen, nr) == firma
    f = firmen.get(firma) or {}
    jahr = (heute or "")[:4]
    lieferant = f.get("typ") == "lieferant"
    jj = (je_jahr or {}).get(jahr) or {}

    docs, _ = akte_falte(eintraege)
    akte = sorted((d for d in docs.values() if passt(d.get("firma"))), key=lambda d: (d.get("datum") or "", d.get("ts") or ""))
    kontakt = None
    if akte:
        d = akte[-1]
        if d.get("quelle") == "mail":
            wer = str(d.get("mail_von") or "")
            text = ("Mail gesendet" if richtung(d, eigene or []) == "gesendet"
                    else "Mail von " + (wer.split("<")[0].strip().strip('"') or wer))
        else:
            text = d.get("titel") or "Dokument"
        kontakt = {"datum": str(d.get("datum") or "")[:10], "text": text[:80]}

    if lieferant:
        geld = darf("belege")
        offen, anzahl, zahl = 0, 0, 0
        for b in EingangStore._falte(eintraege).values():
            fe = b.get("felder") or {}
            if not passt(fe.get("lieferant_firma")) or b.get("status") == "verworfen":
                continue
            if str(fe.get("rechnungsdatum") or "")[:4] == jahr:
                anzahl += 1
            if (fe.get("art") or "ausgabe") == "ausgabe":                 # bezahlt = Rest 0
                rest = int(fe.get("betrag_cent") or 0) - int(b.get("bezahlt_cent") or 0)
                if rest > 0:
                    offen += rest
                    zahl += 1
        return {"typ": "lieferant", "jahr": jahr,
                "ausgaben_cent": jj.get("ausgaben_cent", 0) if geld else None,
                "zu_zahlen_cent": offen if geld else None, "zu_zahlen_anzahl": zahl if geld else None,
                "belege_jahr": anzahl if geld else None, "letzter_kontakt": kontakt}

    geld = darf("rechnungen")
    offen, faellig, anzahl = 0, "", 0
    if geld:
        for r in RechnungStore._falte(eintraege)[1].values():
            if passt(r.get("firma")) and r.get("status") == "offen" and r.get("art") != "storno":
                rest = int(r.get("summe_cent") or 0) - int(r.get("bezahlt_cent") or 0)
                if rest > 0:
                    offen += rest
                    anzahl += 1
                    fa = str(r.get("faellig_am") or "")
                    if fa and (not faellig or fa < faellig):
                        faellig = fa
    laeufe = [x for x in (_laufend(p) for p in projekte(eintraege, firmen, firma, apps=apps)) if x]
    return {"typ": f.get("typ") or "kunde", "jahr": jahr,
            "umsatz_cent": jj.get("einnahmen_cent", 0) if geld else None,
            "offen_cent": offen if geld else None, "offen_anzahl": anzahl if geld else None,
            "aeltest_faellig": faellig if geld else None,
            "projekte_laufend": len(laeufe),
            "warten": {k: laeufe.count(k) for k in ("zahlung", "rechnung", "arbeit", "auftrag") if laeufe.count(k)},
            "letzter_kontakt": kontakt}
