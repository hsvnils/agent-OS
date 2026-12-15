"""OFC Mail-Ablage (CEO 2026-11-30, „Go wie empfohlen“): vollstaendig verarbeitete Mails im Posteingang von moin@ als
gelesen markieren und nach `LUNA/<Art>/<Jahr>` verschieben -- nie loeschen. Unbekannte und noch offene Mails bleiben
ungelesen im Posteingang (das ist das Signal fuer den CEO).

Erledigt ist eine Mail, wenn
- **HSV-Ticketmail:** jede Rechnung im Anhang einem Spiel gehoert, jedes Ticket-PDF gespeichert ist (Datei) und jeder
  Wallet-Link im Text am Ticket steht; Mails ohne PDF und ohne Wallet-Link sind unbekannt.
- **PayPal-Eingang (Mitglied):** der Eingang zugeordnet ist (automatisch/von Hand) oder als ignoriert/Info eingestuft.
- **PayPal-Zahlung (OFC an Eventim/HSV):** die Zahlung zugeordnet, ignoriert oder Info ist.
Keine KI, kein Mailtext wird gespeichert; protokolliert wird nur Message-ID, Art und Ordner (`ofc_mail_abgelegt`)."""
from __future__ import annotations

import email
import os
from email import policy
from email.utils import parsedate_to_datetime

from . import ofc

TAGE = 120
FERTIG_EINGANG = ("auto", "manuell", "ignoriert", "info")
FERTIG_ZAHLUNG = ("auto", "manuell", "ignoriert", "info")
ART_ORDNER = {"paypal": "PayPal", "hsv": "HSV-Tickets", "dmarc": "DMARC"}


def an(env=None) -> bool:
    """Schalter `OFC_MAIL_ABLAGE` (Standard aus; an nach der Vorab-Zaehlung durch den CEO)."""
    return ((env if env is not None else os.environ).get("OFC_MAIL_ABLAGE") or "0").strip().lower() in ("1", "ja", "an", "true")


def dmarc_an(env=None) -> bool:
    """CEO 2026-12-09: DMARC-Sammelberichte immer wegsortieren (`LUNA/DMARC/<Jahr>`); abschaltbar mit `OFC_DMARC_ABLAGE=0`."""
    return ((env if env is not None else os.environ).get("OFC_DMARC_ABLAGE") or "1").strip().lower() not in ("0", "nein", "aus", "false")


def _jahr(roh: bytes) -> str:
    try:
        m = email.message_from_bytes(roh, policy=policy.default)
        return str(parsedate_to_datetime(str(m.get("Date", ""))).year)
    except Exception:
        return ""


def _hsv_erledigt(st: dict, roh: bytes) -> bool | None:
    """True/False fuer HSV-Mails mit PDF oder Wallet-Link; None = keine Ticketmail (bleibt liegen)."""
    from .ofc_wallet import wallet_links
    _, pdfs = ofc.mail_pdfs(roh)
    tickets = st["tickets"]
    rechnungen = {r.get("rechnungsnr") for s in st["spiele"].values() for r in s.get("rechnungen") or [] if r.get("rechnungsnr")}
    verworfen = {t.get("rechnungsnr") for t in tickets.values() if (st["spiele"].get(t.get("spiel")) or {}).get("verworfen")}
    bekannt = 0
    for _name, daten in pdfs:
        try:
            text = ofc.pdf_bytes_text(daten)
        except Exception:
            return False                                    # PDF nicht lesbar -> lieber liegen lassen
        rg = ofc.rechnung_aus_text(text)
        if rg.get("erkannt") and rg.get("rechnungsnr"):
            if rg["rechnungsnr"] not in rechnungen and rg["rechnungsnr"] not in verworfen:
                return False
            bekannt += 1
            continue
        tk = ofc.ticket_aus_text(text)
        if not tk:
            continue                                        # anderes PDF (z. B. AGB) zaehlt nicht
        t = tickets.get(tk["ticketnr"])
        if not t or not (t.get("datei") or tk.get("rechnungsnr") in verworfen):
            return False
        bekannt += 1
    links = wallet_links(roh, set(tickets))
    for nr in links:
        if not tickets[nr].get("wallet"):
            return False
        bekannt += 1
    return True if bekannt else None


def _paypal_erledigt(st: dict, roh: bytes) -> bool | None:
    from .ofc_eingang import eingang_lesen
    from .ofc_zahlung import _gleicher_kauf, paypal_lesen
    try:
        z = eingang_lesen(roh)
    except Exception:
        z = None
    if z:
        e = (st.get("eingaenge") or {}).get(z["id"])
        return bool(e and not e.get("ersetzt") and e.get("zuordnung") in FERTIG_EINGANG)
    from .ofc_ausgleich import erledigt as _ausgleich
    r = _ausgleich(st, roh)
    if r is not None:                                       # Ausgleich einer Auslage (Verwendungszweck)
        return r
    from .ofc_bewegung import erledigt as _bewegung
    r = _bewegung(st, roh)
    if r is not None:                                       # KA7: Auszahlung / anderer Haendler / Ueberweisung
        return r
    try:
        z = paypal_lesen(roh)
    except Exception:
        z = None
    if z:
        alle = [x for x in (st.get("zahlungen") or {}).values() if not x.get("ersetzt")]
        treffer = [x for x in alle if x["id"] == z["id"] or (x.get("datum") and _gleicher_kauf(z, x))]
        return bool(treffer) and all(x.get("zuordnung") in FERTIG_ZAHLUNG for x in treffer)
    return None                                             # nicht erkannt (andere PayPal-Mail) -> bleibt liegen


def mail_art(roh: bytes) -> str:
    dom = ofc.mail_pdfs(roh)[0]["domain"]
    if any(dom == d or dom.endswith("." + d) for d in ("hsv.de",)):
        return "hsv"
    if any(dom == d or dom.endswith("." + d) for d in ("paypal.de", "paypal.com")):
        return "paypal"
    return ""


def bewerten(st: dict, roh: bytes) -> str:
    """-> 'erledigt' | 'offen' | 'unbekannt'."""
    art = mail_art(roh)
    r = _hsv_erledigt(st, roh) if art == "hsv" else _paypal_erledigt(st, roh) if art == "paypal" else None
    return "unbekannt" if r is None else ("erledigt" if r else "offen")


def plan(store, mails: list[dict]) -> dict:
    """Nur Mails im Posteingang. -> {ablegen: [{message_id, ziel, art}], zaehler: {art: {erledigt, offen, unbekannt}}}"""
    st = store.stand()
    ablegen, zaehler = [], {}
    for x in mails:
        if (x.get("ordner") or "INBOX") != "INBOX":
            continue
        roh = x["roh"]
        art = mail_art(roh) or "andere"
        status = bewerten(st, roh)
        z = zaehler.setdefault(art, {"erledigt": 0, "offen": 0, "unbekannt": 0})
        z[status] += 1
        if status != "erledigt":
            continue
        mid = ofc.mail_pdfs(roh)[0]["message_id"]
        jahr = _jahr(roh)
        if mid and jahr:
            ablegen.append({"message_id": mid, "ziel": ["LUNA", ART_ORDNER[art], jahr], "art": art})
    return {"ablegen": ablegen, "zaehler": zaehler}


def vorschau(store, postfach) -> dict:
    """Nur Zaehlungen (keine Namen, keine Betreffs): was wuerde abgelegt, was bleibt liegen."""
    if not postfach.verfuegbar():
        return {"ok": False, "hinweis": "Postfach moin@ ist nicht eingerichtet."}
    mails = postfach.posteingang(tage=TAGE, nur_ordner=("INBOX",))
    p = plan(store, mails)
    return {"ok": True, "an": an(), "posteingang": len(mails), "ablegen": len(p["ablegen"]), "zaehler": p["zaehler"]}


def lauf(store, postfach, *, env=None, von: str = "auto") -> dict:
    """Im 15-Minuten-Lauf (nach Import und Zuordnung): erledigte Mails ablegen (nur mit `OFC_MAIL_ABLAGE=1`) und DMARC-
    Sammelberichte wegsortieren (CEO 2026-12-09, Standard an, `OFC_DMARC_ABLAGE=0` schaltet ab)."""
    haupt, dmarc = an(env), dmarc_an(env)
    if not haupt and not dmarc:
        return {"ok": True, "aus": True, "abgelegt": 0}
    if not postfach.verfuegbar():
        return {"ok": False, "hinweis": "Postfach moin@ ist nicht eingerichtet."}
    ablegen = plan(store, postfach.posteingang(tage=TAGE, nur_ordner=("INBOX",)))["ablegen"] if haupt else []
    if dmarc and hasattr(postfach, "dmarc_berichte"):
        schon = {x["message_id"] for x in ablegen}
        ablegen += [{"message_id": b["message_id"], "ziel": ["LUNA", ART_ORDNER["dmarc"], b["jahr"]], "art": "dmarc"}
                    for b in postfach.dmarc_berichte() if b["message_id"] not in schon]
    aus = {} if haupt else {"aus": True}
    if not ablegen:
        return {"ok": True, "abgelegt": 0, "fehler": 0} | aus
    art = {x["message_id"]: x["art"] for x in ablegen}
    r = postfach.ablegen([{"message_id": x["message_id"], "ziel": x["ziel"]} for x in ablegen], ofc_freigabe=True)
    frueher = store.stand().get("abgelegt") or {}
    for a in r.get("abgelegt") or []:
        alt = frueher.get(a["message_id"][:200]) or {}
        if alt and bool(alt.get("verschoben")) == bool(a.get("verschoben")):
            continue                                        # nur gelesen wie beim letzten Lauf -> nicht erneut protokollieren
        store.erfassen("ofc_mail_abgelegt", {"message_id": a["message_id"][:200], "art": art.get(a["message_id"], ""),
                                              "ordner": a.get("ordner", ""), "verschoben": bool(a.get("verschoben"))}, von=von)
    return {"ok": bool(r.get("ok")), "abgelegt": len(r.get("abgelegt") or []), "fehler": r.get("fehler", 0)} | aus
