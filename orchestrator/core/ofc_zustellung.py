"""OFC: Zustellfehler erkennen (CEO 2026-12-02: „Wenn eine Mail nicht zugestellt werden konnte … Filtermoeglichkeit in der
Mitgliederliste“).

- Liest ueber `HsvInsideMail.rueckmeldungen` nur Fehlermeldungen des Mailservers (MAILER-DAEMON/postmaster) aus moin@.
- Wertet regelbasiert aus (keine KI): betroffene Adresse (`Final-Recipient`, sonst Adressen im Text) und Fehlercode
  (`Status: 5.x.x`). Nur dauerhafte Fehler (5.x.x / „failed“) zaehlen; Verzoegerungen (4.x.x) werden ignoriert.
- Gespeichert wird je Fehlermeldung nur: Message-ID, Adresse, Code, Grund, Datum (Ereignis `ofc_zustellung`) --
  kein Mailtext. Zugeordnet wird ueber die E-Mail-Adresse im Verzeichnis; aendert der CEO die Adresse, faellt die
  Markierung weg. „Wieder zustellbar“ von Hand: Ereignis `ofc_zustellung_ok`.
"""
from __future__ import annotations

import email
import re
from email import policy
from email.utils import parsedate_to_datetime

_MAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_CODE = re.compile(r"\b([45]\.\d{1,3}\.\d{1,3})\b")
EIGENE = ("moin@hsvinside.de",)
GRUENDE = (("5.1.1", "Adresse existiert nicht"), ("5.1.0", "Adresse existiert nicht"), ("5.1.2", "Domain existiert nicht"),
           ("5.1.10", "Adresse existiert nicht"), ("5.2.1", "Postfach gesperrt"), ("5.2.2", "Postfach voll"),
           ("5.4.", "Empfänger-Server nicht erreichbar"), ("5.7.", "vom Empfänger-Server abgelehnt (Spamschutz)"))


def grund(code: str) -> str:
    return next((t for k, t in GRUENDE if code.startswith(k)), "nicht zustellbar")


def lesen(roh: bytes) -> list[dict]:
    """Fehlermeldung -> [{empfaenger, code, grund, datum, message_id}] (nur dauerhafte Fehler)."""
    try:
        m = email.message_from_bytes(roh, policy=policy.default)
    except Exception:
        return []
    mid = str(m.get("Message-ID") or "").strip()[:300]
    try:
        datum = parsedate_to_datetime(str(m.get("Date") or "")).date().isoformat()
    except Exception:
        datum = ""
    out = []
    for teil in m.walk():                                            # RFC 3464: message/delivery-status
        if teil.get_content_type() != "message/delivery-status":
            continue
        roh_dsn = teil.get_payload()
        bloecke = [str(b) for b in roh_dsn] if isinstance(roh_dsn, list) else [str(roh_dsn)]
        for b in bloecke:
            fr = re.search(r"(?im)^Final-Recipient:\s*[^;]*;\s*<?([^>\s]+)>?", b)
            ak = re.search(r"(?im)^Action:\s*(\w+)", b)
            st = re.search(r"(?im)^Status:\s*([0-9.]+)", b)
            if fr and (ak and ak.group(1).lower() == "failed" or (st and st.group(1).startswith("5"))):
                code = st.group(1) if st else "5.0.0"
                out.append({"empfaenger": fr.group(1).strip().lower(), "code": code, "grund": grund(code)})
    if not out:                                                      # Fehlermeldung ohne DSN-Teil: Text auswerten
        text = ""
        for teil in m.walk():
            if teil.get_content_type() == "text/plain" and not teil.is_attachment():
                try:
                    text += teil.get_content()
                except Exception:
                    pass
        codes = _CODE.findall(text)
        code = next((c for c in codes if c.startswith("5")), "")
        if code or re.search(r"(?i)\b55\d\b|user unknown|does not exist|mailbox (is )?(full|unavailable)|nicht zustellbar", text):
            code = code or "5.0.0"
            for adr in dict.fromkeys(a.lower() for a in _MAIL.findall(text)):
                if adr not in EIGENE and not adr.startswith(("mailer-daemon@", "postmaster@")):
                    out.append({"empfaenger": adr, "code": code, "grund": grund(code)})
    return [x | {"datum": datum, "message_id": mid} for x in out]


def anwenden(store, mails: list[dict], *, von: str = "auto") -> dict:
    """Nur Adressen, die im Verzeichnis stehen; jede Fehlermeldung nur einmal."""
    st = store.stand()
    bekannt = {(e["daten"].get("message_id"), e["daten"].get("email")) for e in store.eintraege() if e.get("typ") == "ofc_zustellung"}
    adressen = {str(p.get("email") or "").strip().lower() for p in (st.get("verzeichnis") or {}).values() if p.get("email")}
    n = 0
    for m in mails:
        for x in lesen(m.get("roh") or b""):
            if x["empfaenger"] not in adressen or (x["message_id"], x["empfaenger"]) in bekannt:
                continue
            store.erfassen("ofc_zustellung", {"message_id": x["message_id"], "email": x["empfaenger"], "code": x["code"],
                                              "grund": x["grund"], "datum": x["datum"]}, von=von)
            bekannt.add((x["message_id"], x["empfaenger"]))
            n += 1
    return {"ok": True, "neu": n}


def stand(store) -> dict[str, dict]:
    """Adresse -> letzte Fehlermeldung, sofern danach nicht „wieder zustellbar“ gesetzt wurde."""
    out: dict = {}
    for e in store.eintraege():
        d = e.get("daten") or {}
        if e.get("typ") == "ofc_zustellung":
            out[d["email"]] = d | {"ts": e["ts"]}
        elif e.get("typ") == "ofc_zustellung_ok":
            out.pop(d.get("email", ""), None)
    return out


def markieren(personen: list[dict], st_z: dict[str, dict]) -> list[dict]:
    for p in personen:
        z = st_z.get(str(p.get("email") or "").strip().lower())
        p["zustellung"] = {k: z.get(k, "") for k in ("grund", "code", "datum")} if z else None
    return personen


def wieder_ok(store, pid: str, *, von: str = "") -> dict:
    p = (store.stand().get("verzeichnis") or {}).get(pid)
    if not p or not p.get("email"):
        return {"ok": False, "hinweis": "Eintrag nicht gefunden."}
    store.erfassen("ofc_zustellung_ok", {"email": str(p["email"]).strip().lower()}, von=von)
    return {"ok": True}


def lauf(store, postfach, *, tage: int = 60) -> dict:
    try:
        if postfach is None or not postfach.verfuegbar():
            return {"ok": False}
        return anwenden(store, postfach.rueckmeldungen(tage=tage))
    except Exception as exc:
        return {"ok": False, "fehler": exc.__class__.__name__}
