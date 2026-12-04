"""Zeitachse je Firma (FIRMENSEITE_ROADMAP F5, CEO 2026-12-04: „A mit Zeitachse von C als Verlauf“).

Alles, was mit einer Firma passiert ist, auf einer Zeitachse -- nur lesend aus der Hash-Kette, neueste zuerst:
Mails und Uploads der Akte (Anhaenge je Mail zusammengefasst), Angebote (angelegt, versendet, angenommen, abgelehnt),
Auftraege (angelegt, geliefert, storniert), Rechnungen (festgeschrieben, versendet, Zahlungen, Storno), Mahnungen,
Eingangsbelege (gebucht, bezahlt) und Stammdaten-Aenderungen. Gruppen fuer die Filter: projekte, dokumente, mails,
zahlungen, stammdaten. Teile je Nutzerrecht (angebote / rechnungen / belege); Zuordnung auch ueber alte Firmennummern.
"""
from __future__ import annotations

GRUPPEN = {"projekte": "Projekte & Belege", "dokumente": "Dokumente", "mails": "Mails", "zahlungen": "Zahlungen",
           "stammdaten": "Stammdaten"}
_STAMMDATEN_TYP = {"firma_angelegt": "Firma angelegt", "firma_geaendert": "Stammdaten geändert",
                   "firma_nummer_ergaenzt": "Nummer ergänzt", "collab_zugeordnet": "Collab verknüpft",
                   "collab_geloest": "Collab gelöst"}
_AN_STATUS = {"versendet": "versendet", "angenommen": "angenommen", "abgelehnt": "abgelehnt"}
_AB_STATUS = {"erledigt": "geliefert", "storniert": "storniert", "beauftragt": "wieder geöffnet"}


def _eur(cent) -> str:
    try:
        c = int(cent)
    except (TypeError, ValueError):
        return ""
    e, r = divmod(abs(c), 100)
    return f"{'-' if c < 0 else ''}{e:,}".replace(",", ".") + f",{r:02d} €"


def zeitachse(eintraege: list[dict], firmen: dict, firma: str, *, apps: list[str] | None = None,
              eigene: list[str] | None = None) -> list[dict]:
    """-> [{datum, ts, gruppe, art, titel, text, act, id, url}], neueste zuerst."""
    from .angebote import AngebotStore
    from .beauftragung import AuftragBuch
    from .eingangsbelege import EingangStore
    from .firmenakte import _falte as akte_falte
    from .kunden import KundenStore
    from .mahnungen import MahnStore
    from .rechnungen import RechnungStore
    from .unterlagen import einzeldateien, richtung
    darf = lambda a: apps is None or a in apps
    passt = lambda nr: bool(nr) and KundenStore.haupt(firmen, nr) == firma
    out: list[dict] = []

    def neu(datum, ts, gruppe, art, titel, text="", act="", id="", url=""):
        out.append({"datum": str(datum or ts or "")[:10], "ts": str(ts or ""), "gruppe": gruppe, "art": art,
                    "titel": titel, "text": text, "act": act, "id": id, "url": url})

    # Akte: Mails (Anhaenge zusammengefasst) und Uploads
    docs, _ = akte_falte(eintraege)
    for d in docs.values():
        if not passt(d.get("firma")):
            continue
        dateien = einzeldateien(d)
        if d.get("quelle") == "mail":
            gesendet = richtung(d, eigene or []) == "gesendet"
            wer = str(d.get("mail_von") or "")
            text = "gesendet" if gesendet else "von " + (wer.split("<")[0].strip().strip('"') or wer)
            if dateien:
                text += f" · {len(dateien)} {'Anhang' if len(dateien) == 1 else 'Anhänge'}"
            neu(d.get("datum"), d.get("ts"), "mails", "mail_raus" if gesendet else "mail_rein", d.get("titel") or "(ohne Betreff)",
                text, url=f"/api/crm/akte/{d['id']}/datei")
        else:
            neu(d.get("datum"), d.get("ts"), "dokumente", "dokument", d.get("titel") or "Dokument",
                "hochgeladen" + (f" · zu {d['bezug']}" if d.get("bezug") else ""), url=f"/api/crm/akte/{d['id']}/datei")

    rechnungen = RechnungStore._falte(eintraege)[1]
    if darf("angebote"):
        for nr, a in AngebotStore._falte(eintraege).items():
            if not passt(a.get("firma")):
                continue
            titel = a.get("titel") or ""
            for v in a.get("verlauf") or []:
                if v["typ"] == "angebot_angelegt":
                    neu(v["ts"], v["ts"], "projekte", "angebot", f"Angebot {nr} angelegt", titel, "an-detail", nr)
                elif v["typ"] == "angebot_status" and v.get("status") in _AN_STATUS:
                    an = f" an {v['mail_an']}" if v.get("mail_an") else ""
                    neu(v["ts"], v["ts"], "projekte", "angebot", f"Angebot {nr} {_AN_STATUS[v['status']]}", (titel + an).strip(),
                        "an-detail", nr)
        for nr, a in AuftragBuch._falte(eintraege).items():
            if not passt(a.get("firma")):
                continue
            for v in a.get("verlauf") or []:
                if v["typ"] == "auftrag_angelegt":
                    neu(a.get("datum") or v["ts"], v["ts"], "projekte", "auftrag", f"Auftrag {nr} angelegt",
                        (a.get("titel") or "") + (f" · aus {a['angebot']}" if a.get("angebot") else ""), "ab-detail", nr)
                elif v["typ"] == "auftrag_status" and v.get("status") in _AB_STATUS:
                    neu(v.get("datum") or v["ts"], v["ts"], "projekte", "auftrag", f"Auftrag {nr} {_AB_STATUS[v['status']]}",
                        a.get("titel") or "", "ab-detail", nr)
    if darf("rechnungen"):
        for nr, r in rechnungen.items():
            if not passt(r.get("firma")):
                continue
            storno = r.get("art") == "storno"
            neu(r.get("rechnungsdatum") or r.get("festgeschrieben_am"), r.get("festgeschrieben_am"), "projekte", "rechnung",
                (f"Stornorechnung {nr}" if storno else f"Rechnung {nr}") + f" · {_eur(r.get('summe_cent'))}",
                (f"zu {r['bezug']}" if storno and r.get("bezug") else r.get("titel") or ""), "re-detail", nr)
            for v in r.get("verlauf") or []:
                if v["typ"] == "rechnung_versendet":
                    neu(v["ts"], v["ts"], "projekte", "rechnung", f"Rechnung {nr} versendet",
                        f"an {v['mail_an']}" if v.get("mail_an") else "", "re-detail", nr)
            for z in r.get("zahlungen") or []:
                neu(z.get("datum"), z.get("datum"), "zahlungen", "zahlung_rein", f"Zahlung erhalten · {_eur(z.get('betrag_cent'))}",
                    f"für {nr}" + (f" · {z['notiz']}" if z.get("notiz") else ""), "re-detail", nr)
        for nr, m in MahnStore._falte(eintraege).items():
            if not passt(m.get("firma")):
                continue
            wort = "Zahlungserinnerung" if m.get("erinnerung") or m.get("stufe") == 0 else f"{m.get('stufe') or ''}. Mahnung".strip()
            neu(m.get("datum") or m.get("erstellt"), m.get("erstellt"), "projekte", "mahnung", f"{wort} {nr}",
                f"zu {m.get('rechnung')}" if m.get("rechnung") else "", "ma-detail", nr)
            if m.get("versendet_am"):
                neu(m["versendet_am"], m["versendet_am"], "projekte", "mahnung", f"{wort} {nr} versendet",
                    f"an {(m.get('mail') or {}).get('an')}" if (m.get("mail") or {}).get("an") else "", "ma-detail", nr)
    if darf("belege"):
        for nr, b in EingangStore._falte(eintraege).items():
            fe = b.get("felder") or {}
            if not passt(fe.get("lieferant_firma")) or b.get("status") == "verworfen":
                continue
            neu(fe.get("rechnungsdatum") or b.get("gebucht_am"), b.get("gebucht_am") or b.get("eingegangen"), "projekte", "beleg",
                f"Beleg {nr} · {_eur(fe.get('betrag_cent'))}", fe.get("leistung") or fe.get("rechnungsnummer") or "", "bl-detail", nr)
            for z in b.get("zahlungen") or []:
                if not z.get("storniert"):
                    neu(z.get("datum"), z.get("datum"), "zahlungen", "zahlung_raus",
                        f"Bezahlt · {_eur(z.get('betrag_cent') if z.get('betrag_cent') is not None else fe.get('betrag_cent'))}",
                        f"für {nr}", "bl-detail", nr)

    f = firmen.get(firma) or {}
    for v in f.get("verlauf") or []:
        felder = {k: w for k, w in (v.get("felder") or {}).items() if w not in ("", None, [], {})}
        text = ", ".join(sorted(felder))[:120] if v["typ"] == "firma_geaendert" else ""
        neu(v["ts"], v["ts"], "stammdaten", "stammdaten", _STAMMDATEN_TYP.get(v["typ"], v["typ"]), text)

    out.sort(key=lambda x: (x["datum"], x["ts"]), reverse=True)
    return out
