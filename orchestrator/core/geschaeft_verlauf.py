"""Chat-Verlauf fuer Konversationen im Geschaeftsbereich (CEO 2026-12-09: „nutze das Layout auch fuer Konversationen im
Geschaeftsbereich“) -- gleiches Layout wie OFC_NACHRICHTEN N3.

Quelle sind die Mails der Firmenakte (Reiter „Mails“, Verlauf am Ansprechpartner). Jede Mail liegt dort mit der Original-Mail
(`.eml`, letzte Datei), davor PDF-Ansicht und Anhaenge. Hier wird nur gelesen: lesbarer Text (`eingangsbelege.mail_text`, bei
weitergeleiteten Mails ab dem Original), Richtung (eigene Adresse/Domain = „raus“), Zeit, Absender/Empfaenger. Keine KI.
"""
from __future__ import annotations

import email
from email import policy
from email.utils import getaddresses, parsedate_to_datetime


def _eigen(adresse: str, eigene: list[str]) -> bool:
    a = (adresse or "").strip().lower()
    if not a:
        return False
    domains = {e.split("@", 1)[1].lower() for e in eigene if "@" in e and not e.lower().endswith(("@gmail.com", "@googlemail.com"))}
    return a in {e.lower() for e in eigene} or a.split("@")[-1] in domains


def eintrag(bh, x: dict, eigene: list[str]) -> dict:
    """Akten-Mail -> Chat-Eintrag (Form wie OFC N3: id, richtung, datum, von, an, betreff, text, anhaenge)."""
    from .eingangsbelege import mail_text, weiterleitung
    dateien = list(x.get("dateien") or [])
    i_eml = next((i for i in range(len(dateien) - 1, -1, -1) if str(dateien[i].get("name") or dateien[i].get("pfad")).lower().endswith(".eml")), None)
    text, von, an, datum = "", [x.get("mail_von") or ""], [], x.get("datum") or ""
    if i_eml is not None:
        try:
            roh = (bh.dir / dateien[i_eml]["pfad"]).read_bytes()
            m = email.message_from_bytes(roh, policy=policy.default)
            voll = mail_text(roh)
            orig, rest, markiert = weiterleitung(roh, voll)
            text = rest if markiert and rest.strip() else voll
            if markiert:
                von = [orig.get("von") or x.get("mail_von") or ""]
                an = list(orig.get("an") or [])
            else:
                von = [a for _, a in getaddresses([str(m.get("From") or "")]) if a] or von
                an = [a for _, a in getaddresses([str(m.get("To") or ""), str(m.get("Cc") or "")]) if a]
            try:
                datum = parsedate_to_datetime(str((orig.get("datum") if markiert else "") or m.get("Date"))).isoformat(timespec="minutes")
            except Exception:
                pass
        except OSError:
            text = ""
    anh = [{"name": d.get("name") or "", "url": f"/api/crm/akte/{x['id']}/datei?i={i}"}
           for i, d in enumerate(dateien) if 0 < i and i != i_eml]                       # Datei 0 = PDF-Ansicht der Mail
    return {"id": x["id"], "postfach": "", "richtung": "raus" if _eigen(von[0] if von else "", eigene) else "rein",
            "datum": datum if len(datum) > 10 else (datum + "T00:00" if datum else ""), "von": von, "an": an,
            "betreff": x.get("titel") or "", "text": text, "neu": False, "anhaenge": anh,
            "ansicht": f"/api/crm/akte/{x['id']}/datei", "ansprechpartner": x.get("ansprechpartner", "")}


def verlauf(bh, akte_docs: list[dict], eigene: list[str], *, ap: str = "") -> dict:
    """Alle Mails einer Firma (optional nur eines Ansprechpartners), aelteste zuerst."""
    ap = str(ap or "").strip().upper()
    mails = [x for x in akte_docs if x.get("art") == "mail" and (not ap or x.get("ansprechpartner") == ap)]
    liste = sorted((eintrag(bh, x, eigene) for x in mails), key=lambda n: n["datum"])
    return {"ok": True, "nachrichten": liste, "zahl": len(liste), "rein": sum(1 for n in liste if n["richtung"] == "rein"),
            "raus": sum(1 for n in liste if n["richtung"] == "raus"), "neu": 0, "letzte": liste[-1]["datum"] if liste else ""}
