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


def naechstes(eintraege: list[dict], firmen: dict, firma: str, *, apps: list[str] | None = None, heute: str = "") -> list[dict]:
    """FIRMENSEITE F2 „Als Naechstes“: was bei dieser Firma ansteht -- ueberfaellige Rechnungen, versendete Angebote zum
    Nachfassen (Versand + `nachfassen_tage`, Standard 7), gelieferte Auftraege ohne Rechnung, offene Eingangsbelege.
    -> [{art, nummer, titel, text, datum, dringend, act}], dringende zuerst, dann nach Datum. To-dos ergaenzt die Oberflaeche."""
    from datetime import date, timedelta
    from .angebote import AngebotStore
    from .beauftragung import AuftragBuch
    from .eingangsbelege import EingangStore
    from .kunden import KundenStore
    from .rechnungen import RechnungStore
    darf = lambda a: apps is None or a in apps
    passt = lambda nr: bool(nr) and KundenStore.haupt(firmen, nr) == firma
    out = []
    rechnungen = RechnungStore._falte(eintraege)[1]
    if darf("rechnungen"):
        for nr, r in rechnungen.items():
            fa = str(r.get("faellig_am") or "")
            if passt(r.get("firma")) and r.get("status") == "offen" and r.get("art") != "storno" and fa and fa < heute:
                rest = int(r.get("summe_cent") or 0) - int(r.get("bezahlt_cent") or 0)
                tage = (date.fromisoformat(heute) - date.fromisoformat(fa)).days
                out.append({"art": "rechnung", "nummer": nr, "titel": f"{nr} überfällig", "betrag_cent": rest,
                            "text": f"seit {tage} Tagen fällig" + (f" · {r.get('titel')}" if r.get("titel") else ""),
                            "datum": fa, "dringend": True, "act": "re-detail"})
    if darf("angebote"):
        for nr, a in AngebotStore._falte(eintraege).items():
            if passt(a.get("firma")) and a.get("status") == "versendet" and a.get("versendet_am") and not a.get("auftrag"):
                try:
                    tag = (date.fromisoformat(str(a["versendet_am"])[:10]) + timedelta(days=int(a.get("nachfassen_tage") or 7))).isoformat()
                except ValueError:
                    continue
                if a.get("nachgefasst_am") and str(a["nachgefasst_am"])[:10] >= tag:
                    continue
                abgelaufen = bool(a.get("gueltig_bis")) and str(a["gueltig_bis"]) < heute
                out.append({"art": "angebot", "nummer": nr, "titel": f"{nr} nachfassen",
                            "text": (a.get("titel") or "") + (" · abgelaufen" if abgelaufen else f" · gültig bis {a['gueltig_bis']}" if a.get("gueltig_bis") else ""),
                            "datum": tag, "dringend": tag <= heute, "act": "an-detail"})
        abgerechnet = {r.get("auftrag") for r in rechnungen.values() if r.get("auftrag") and r.get("status") != "storniert"}
        for nr, a in AuftragBuch._falte(eintraege).items():
            if passt(a.get("firma")) and a.get("status") == "erledigt" and nr not in abgerechnet:
                out.append({"art": "auftrag", "nummer": nr, "titel": f"{nr} abrechnen", "text": "geliefert, noch keine Rechnung"
                            + (f" · {a.get('titel')}" if a.get("titel") else ""), "datum": str(a.get("datum") or a.get("angelegt") or "")[:10],
                            "dringend": False, "act": "ab-detail"})
    if darf("belege"):
        for nr, b in EingangStore._falte(eintraege).items():
            fe = b.get("felder") or {}
            if not passt(fe.get("lieferant_firma")) or b.get("status") == "verworfen" or (fe.get("art") or "ausgabe") != "ausgabe":
                continue
            rest = int(fe.get("betrag_cent") or 0) - int(b.get("bezahlt_cent") or 0)
            if rest > 0:
                fa = str(fe.get("faellig_am") or "")
                out.append({"art": "beleg", "nummer": nr, "titel": f"{nr} bezahlen", "betrag_cent": rest,
                            "text": (f"fällig {fa}" if fa else "noch nicht bezahlt") + (f" · {fe.get('rechnungsnummer')}" if fe.get("rechnungsnummer") else ""),
                            "datum": fa or str(fe.get("rechnungsdatum") or "")[:10], "dringend": bool(fa) and fa < heute, "act": "bl-detail"})
    out.sort(key=lambda x: (not x["dringend"], x["datum"] or "9"))
    return out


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

    weiter = naechstes(eintraege, firmen, firma, apps=apps, heute=heute) if heute else []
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
                "belege_jahr": anzahl if geld else None, "letzter_kontakt": kontakt, "naechstes": weiter}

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
            "letzter_kontakt": kontakt, "naechstes": weiter}
