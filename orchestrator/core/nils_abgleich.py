"""NILS_MAIL_ABGLEICH (CEO-Go 2026-12-02, Weg A): Geschaeftsmails aus dem Postfach nils@hanserautisch.de automatisch in
die Firmenakte -- „Dann muss ich Mails an Partner nicht manuell an LUNA senden“.

- Liest im 15-Minuten-Takt Posteingang UND Gesendet von nils@ (`NilsMail.geschaeftsmails`). Zuerst nur die Kopfzeilen
  From/To/Cc; den Inhalt laedt LUNA nur, wenn eine Adresse zu einer bekannten Firma bzw. einem Ansprechpartner in LUNA
  gehoert (exakte Adresse oder Firmen-Domain; Freemail-Domains nur bei exakter Adresse). Private Mails werden nie
  heruntergeladen (CISO, Erweiterung von K5).
- Ablage regelbasiert wie eine weitergeleitete Mail (`Firmenakte.mail_aufnehmen`), keine KI. Eine Firma -> Akte,
  sonst „Mail zuordnen“. Jede Mail nur einmal (Schluessel aus der Message-ID, auch gegen K5-Antworten).
- Von LUNA selbst gesendete Mails (Message-ID `<luna-…>`) sind schon protokolliert und werden uebersprungen.
- Abschaltbar mit `NILS_MAIL_ABGLEICH=0`. Nichts wird verschoben, geloescht oder als gelesen markiert.
"""
from __future__ import annotations

import email
from email import policy
from email.utils import getaddresses

from .firmenakte import FREEMAIL, Firmenakte, _domain, bekannte_mail_ids, firma_zu_adresse
from .mail_antworten import ap_zu_adresse, erfasste, schluessel

VON = "nils@-Abgleich"
TAGE_ERSTLAUF, TAGE = 30, 14


def an(env: dict) -> bool:
    return str(env.get("NILS_MAIL_ABGLEICH", "1")).strip().lower() not in ("0", "false", "aus", "off", "no")


def partner_pruefer(firmen: list[dict], eigene: list[str]):
    """-> ist_partner(adresse): gehoert die Adresse zu einer Firma in LUNA (und ist keine eigene)?"""
    eigene = {a.strip().lower() for a in eigene if a and "@" in a}
    eigene_dom = {_domain(a) for a in eigene} - FREEMAIL

    def ist_partner(adresse: str) -> bool:
        a = (adresse or "").strip().lower()
        if "@" not in a or a in eigene or _domain(a) in eigene_dom:
            return False
        return bool(firma_zu_adresse(firmen, a))
    return ist_partner


def _partner_adresse(m, richtung: str, ist_partner) -> str:
    felder = ("From",) if richtung == "ein" else ("To", "Cc")
    return next((a.lower() for _, a in getaddresses([str(m.get(h)) for h in felder if m.get(h)]) if ist_partner(a)), "")


def abgleich(bh, kunden, postfach, *, eigene: list[str], tage: int | None = None, trocken: bool = False,
             von: str = VON) -> dict:
    """Ein Lauf. Rueckgabe {ok, tage, neu: [{richtung, firma, betreff, datum, ablage}]} -- ohne Mailinhalt."""
    if postfach is None or not postfach.verfuegbar():
        return {"ok": False, "hinweis": "Postfach nils@ nicht eingerichtet."}
    eintraege = bh.eintraege()
    if tage is None:
        tage = TAGE if any(e.get("von") == von for e in eintraege) else TAGE_ERSTLAUF
    eigene = [a.strip().lower() for a in eigene + [postfach.adresse] if a and "@" in a]
    akte = Firmenakte(bh, kunden)
    firmen = akte._firmen_mit_ansprechpartnern()
    ist_partner = partner_pruefer(firmen, eigene)
    bekannt = bekannte_mail_ids(eintraege) | erfasste(eintraege)
    neu = []
    for x in postfach.geschaeftsmails(tage=tage, ist_partner=ist_partner):
        roh = x["roh"]
        m = email.message_from_bytes(roh, policy=policy.default)
        mid = str(m.get("Message-ID", "")).strip()
        if mid.lower().startswith("<luna-"):
            continue                                                 # von LUNA gesendet -> schon protokolliert
        key = schluessel(mid, roh)
        if key in bekannt:
            continue
        bekannt.add(key)
        adresse = _partner_adresse(m, x["richtung"], ist_partner)
        firma = firma_zu_adresse(firmen, adresse) if adresse else ""
        info = {"richtung": x["richtung"], "firma": firma, "betreff": str(m.get("Subject", ""))[:200],
                "datum": str(m.get("Date", ""))[:80]}
        if trocken:
            neu.append(info | {"ablage": "trocken", "adresse": adresse})
            continue
        ap = ap_zu_adresse(kunden, firma, adresse) if firma else None
        r = akte.mail_aufnehmen(roh, key, eigene=eigene, weitergeleitet=False, von=von,
                                ansprechpartner=(ap or {}).get("nummer", ""))
        neu.append(info | {"ablage": "akte" if r["firma"] else "zuordnen", "akte_id": r["id"], "firma": r["firma"] or firma})
    return {"ok": True, "tage": tage, "neu": neu}


def lauf(bh, kunden, postfach, *, eigene: list[str], env: dict) -> dict:
    """Fuer den 15-Minuten-Takt: schaltbar, Fehler nur als Klassenname."""
    if not an(env):
        return {"ok": False, "hinweis": "abgeschaltet"}
    try:
        return abgleich(bh, kunden, postfach, eigene=eigene)
    except Exception as exc:
        return {"ok": False, "fehler": exc.__class__.__name__}
