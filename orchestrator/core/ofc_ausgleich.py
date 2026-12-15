"""OFC Auslagen-Ausgleich per Verwendungszweck (CEO 2026-12-15) -- regelbasiert, keine KI.

Jede offene Auslage (privat/bar ausgelegt, `ofc_zahlung.ist_auslage`) hat eine feste Kennung als Verwendungszweck, z. B.
„AD3FE“ (CEO 2026-12-15: so kurz wie moeglich; „Auslage AD3FE …“ wird ebenfalls erkannt).
Ueberweist der CEO sich das Geld vom OFC-PayPal mit diesem Text zurueck, schickt PayPal die Mail „Du hast eine Zahlung
gesendet“ an moin@. LUNA liest daraus Betrag, Empfaenger, Datum, Transaktionscode und Mitteilung und
- bucht den Abgang in der Fanclub-Kasse (mit Transaktionscode -> ein spaeterer PayPal-CSV-Import erkennt ihn als bekannt),
- verbindet ihn mit der Auslage, wenn der Betrag genau passt (sonst bleibt die Auslage offen -> Zuordnen von Hand).
Ueberweisungen ohne Code werden nicht angefasst (bleiben ungelesen im Posteingang). Gespeichert wird kein Mailtext.
"""
from __future__ import annotations

import email
import re
from email import policy
from email.utils import parseaddr, parsedate_to_datetime

from . import ofc
from .ofc_store import OfcStore
from .ofc_zahlung import PAYPAL_DOMAINS, TAGE, _BETRAG, _HAENDLER_OK, _cent, _datum, ist_auslage

_CODE = re.compile(r"\b(A[0-9A-F]{4})\b", re.I)          # Kennung; gilt nur, wenn sie zu einer offenen Auslage gehoert
_GESENDET = re.compile(r"(?:Du hast|Sie haben)\s+" + _BETRAG + r"(?:\s*EUR)?\s+an\s+(.+?)\s+gesendet", re.I)


def code(zid: str) -> str:
    """Fester Code einer Auslage aus ihrer ID (`h-d3fe62b87a` -> `AD3FE`)."""
    return "A" + re.sub(r"[^0-9a-f]", "", zid.lower().removeprefix("h-"))[:4].upper()


def gegner(spiel: str) -> str:
    teams = [t.strip() for t in re.split(r"\s+[-–]\s+|\s+vs\.?\s+", spiel or "") if t.strip()]
    rest = [t for t in teams if not re.search(r"hamburger\s*sv|\bhsv\b", t, re.I)]
    t = (rest[0] if rest else spiel or "").strip()
    t = re.sub(r"^(1\.\s*)?(FC|SV|VfB|VfL|TSG|SC|RB|SpVgg|Borussia|Eintracht|Bayer)\s+", "", t, flags=re.I)
    t = re.sub(r"^\d{2,4}\s+", "", t)
    return re.sub(r"\s+\d{2,4}$", "", t).strip()[:24] or "Spiel"


def zweck(zid: str, spiel: str = "") -> str:
    """Verwendungszweck = nur die Kennung (CEO 2026-12-15)."""
    return code(zid)


def ueberweisung_lesen(roh: bytes) -> dict | None:
    """PayPal-Mail „Du hast eine Zahlung gesendet“ (an eine Person, nicht Eventim/HSV) -> Ueberweisung oder None."""
    m = email.message_from_bytes(roh, policy=policy.default)
    dom = parseaddr(str(m.get("From", "")))[1].lower().rpartition("@")[2]
    if not any(dom == d or dom.endswith("." + d) for d in PAYPAL_DOMAINS):
        return None
    betreff = str(m.get("Subject", ""))
    if re.search(r"Rückzahlung|Rueckzahlung|Erstattung", betreff, re.I):
        return None                                                      # Rueckzahlung an Mitglied -> O5
    text = ofc._text(m).replace("\xa0", " ")
    g = _GESENDET.search(f"{betreff}\n{text}")
    if not g:
        return None
    empf = re.sub(r"\s+", " ", g[2]).strip(" .:")[:80]
    if _HAENDLER_OK.search(empf):
        return None                                                      # Zahlung an Eventim/HSV -> O4
    from .ofc_eingang import _mitteilung
    tc = re.search(r"Transaktions(?:code|-ID|nummer)\s*:?\s*\n?\s*([A-Z0-9]{10,20})", text)
    try:
        gesendet = parsedate_to_datetime(str(m.get("Date", ""))).date().isoformat()
    except Exception:
        gesendet = ""
    zeilen = [z.strip() for z in text.splitlines() if z.strip()]
    td = next((zeilen[i + 1] for i, z in enumerate(zeilen[:-1]) if z.lower().startswith("transaktionsdatum")), "")
    mitt = _mitteilung(text)
    codes = list(dict.fromkeys(c.upper() for c in _CODE.findall(f"{mitt}\n{betreff}\n{text}")))
    return {"betrag_cent": abs(_cent(g[1])), "empfaenger": empf, "datum": _datum(td) or gesendet,
            "transaktionscode": tc[1] if tc else "", "mitteilung": mitt[:200], "codes": codes,
            "code": codes[0] if codes else ""}


def _offene(st: dict) -> dict:
    return {code(z["id"]): z for z in (st.get("zahlungen") or {}).values() if ist_auslage(z) and not z.get("storniert")}


def anwenden(store: OfcStore, mails: list[dict], *, von: str = "auto") -> dict:
    """Ueberweisungen mit Auslage-Code buchen und (bei passendem Betrag) als Erstattung verbinden -- idempotent je
    Transaktionscode."""
    from .ofc_kasse import buchung_anlegen
    from .ofc_zahlung import erstattung_setzen
    gebucht, verbunden, abweichend = [], [], []
    for x in mails:
        try:
            u = ueberweisung_lesen(x["roh"])
        except Exception:
            u = None
        if not u or not u["code"] or not u["transaktionscode"]:
            continue
        st = store.stand()
        if any(b.get("transaktionscode") == u["transaktionscode"] for b in (st.get("kasse") or {}).values()):
            continue                                                     # schon gebucht
        offen = _offene(st)
        treffer = [c for c in u["codes"] if c in offen]
        if len(treffer) != 1:
            continue                                                     # keine oder mehrdeutige Kennung -> nicht anfassen
        u["code"], z = treffer[0], offen[treffer[0]]
        s = (st.get("spiele") or {}).get(z.get("spiel") or "") or {}
        r = buchung_anlegen(store, datum=u["datum"], betrag_cent=-u["betrag_cent"], kategorie="auslagen",
                            text=f"Ausgleich Auslage {u['code']} an {u['empfaenger']} – {gegner(s.get('spiel') or '')}",
                            von=von, transaktionscode=u["transaktionscode"], mail=True)
        if not r.get("ok"):
            continue
        gebucht.append(r["id"])
        if z.get("erstattet"):
            abweichend.append({"auslage": z["id"], "grund": "schon erstattet"})
        elif u["betrag_cent"] != int(z.get("betrag_cent") or 0):
            abweichend.append({"auslage": z["id"], "grund": "Betrag weicht ab"})
        else:
            e = erstattung_setzen(store, z["id"], f"kasse:{r['id']}", grund=f"Verwendungszweck {u['code']}", von=von)
            if e.get("ok"):
                verbunden.append(z["id"])
    return {"ok": True, "gebucht": gebucht, "verbunden": verbunden, "abweichend": abweichend}


def erledigt(st: dict, roh: bytes) -> bool | None:
    """Fuer die Mail-Ablage: Ueberweisung mit Code und gebucht -> True; mit Code, noch nicht gebucht -> False; sonst None."""
    try:
        u = ueberweisung_lesen(roh)
    except Exception:
        u = None
    if not u or not u["code"]:
        return None
    offen = {code(z["id"]) for z in (st.get("zahlungen") or {}).values() if ist_auslage(z)}
    if not any(c in offen for c in u["codes"]):
        return None                                                      # Kennung gehoert zu keiner Auslage
    return any(b.get("transaktionscode") == u["transaktionscode"] for b in (st.get("kasse") or {}).values())


def lauf(store: OfcStore, postfach, *, von: str = "auto") -> dict:
    try:
        if not postfach.verfuegbar():
            return {"ok": False, "hinweis": "Postfach moin@ ist nicht eingerichtet."}
        return anwenden(store, postfach.posteingang(tage=TAGE, nur=PAYPAL_DOMAINS), von=von)
    except Exception as exc:
        return {"ok": False, "hinweis": f"Postfach-Abruf fehlgeschlagen ({exc.__class__.__name__})."}
