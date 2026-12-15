"""OFC_KASSE KA7 (CEO 2026-12-15): weitere PayPal-Bewegungen aus den Mails automatisch buchen, bei Unklarem per Telegram
fragen -- damit der CEO keine PayPal-Exporte mehr hochladen muss. Regelbasiert, keine KI.

Erkannt (nur PayPal-Mails in moin@, nur ab `AB` = Einfuehrung, aeltere stehen schon per Import/Hand im Kassenbuch):
- **Auszahlung aufs Bankkonto** („Wir haben den gewuenschten Betrag auf Ihr Bankkonto ueberwiesen“) -> immer fragen.
- **Zahlung an einen anderen Haendler** („Sie haben X € an Y gezahlt“, nicht Eventim/HSV) -> Kategorie gelernt? dann
  automatisch buchen und nur melden; sonst fragen.
- **Ueberweisung an eine Person** ohne passende Auslage-Kennung („Du hast X € an Y gesendet“) -> fragen.
Antwort-Knoepfe: Kategorie (Tickets, Gebuehren, Merch, Auszahlung, Sonstiges), Ausgleich einer offenen Auslage oder
„Schon gebucht“. Gebucht wird mit Transaktionscode und Herkunft „PayPal-Mail“ (spaeter nie doppelt). Mitglieder-Eingaenge (O5),
Eventim/HSV (O4) und Auslagen mit Kennung (KA6) laufen wie bisher. Geplatzte Einzuege aendern das Guthaben nicht (bleiben).
Gespeichert wird nur das Ergebnis (Betrag, Datum, Gegenueber, Transaktionscode), kein Mailtext.
"""
from __future__ import annotations

import email
import re
from email import policy
from email.utils import parseaddr, parsedate_to_datetime

from . import ofc
from .ofc_store import OfcStore
from .ofc_zahlung import PAYPAL_DOMAINS, TAGE, _BETRAG, _HAENDLER_OK, _cent, _datum

AB = "2026-12-16"                       # Einfuehrung: aeltere Bewegungen sind gebucht (CSV-Import bis 24.11., Rest von Hand 15.12.)
WAHL = {"t": ("tickets", "🎟 Tickets"), "g": ("gebuehren", "🧾 Gebühren/Abo"), "m": ("merch", "👕 Merch/Trikot"),
        "z": ("auszahlung", "🏦 Auszahlung"), "s": ("sonstiges", "📦 Sonstiges")}
ART_TEXT = {"auszahlung": "Auszahlung aufs Bankkonto", "haendler": "Zahlung an", "person": "Überweisung an"}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower().replace("…", "").replace("...", "")).strip()[:40]


def _text(m) -> str:
    return ofc._text(m).replace("\xa0", " ")


def bewegung_lesen(roh: bytes) -> dict | None:
    """PayPal-Mail -> {id, art, betrag_cent (Abgang, positiv), datum, gegenueber, transaktionscode} oder None."""
    m = email.message_from_bytes(roh, policy=policy.default)
    dom = parseaddr(str(m.get("From", "")))[1].lower().rpartition("@")[2]
    if not any(dom == d or dom.endswith("." + d) for d in PAYPAL_DOMAINS):
        return None
    betreff = str(m.get("Subject", ""))
    text = _text(m)
    alles = f"{betreff}\n{text}"
    try:
        gesendet = parsedate_to_datetime(str(m.get("Date", ""))).date().isoformat()
    except Exception:
        gesendet = ""
    tc = re.search(r"Transaktions(?:code|-ID|nummer)\s*:?\s*\n?\s*([A-Z0-9]{10,20})", text)
    if not tc:
        return None                                                      # ohne Code nie automatisch buchen
    zeilen = [z.strip() for z in text.splitlines() if z.strip()]
    td = next((zeilen[i + 1] for i, z in enumerate(zeilen[:-1]) if z.lower().startswith("transaktionsdatum")), "")
    datum = _datum(td) or gesendet
    if re.search(r"auf Ihr Bankkonto überwiesen|auf Ihr Bankkonto ueberwiesen|auf dein Bankkonto überwiesen", betreff, re.I):
        b = re.search(_BETRAG, text)
        art, gegen = "auszahlung", "Bankkonto"
    elif re.search(r"Rückzahlung|Rueckzahlung|Erstattung", betreff, re.I):
        return None                                                      # Rueckzahlung an Mitglied -> O5
    elif (g := re.search(r"(?:Du hast|Sie haben)\s+" + _BETRAG + r"(?:\s*EUR)?\s+an\s+(.+?)\s+(gesendet|gezahlt)", alles, re.I)):
        b = g
        gegen = re.sub(r"\s+", " ", g[2]).strip(" .:…")[:60]
        if _HAENDLER_OK.search(gegen):
            return None                                                  # Eventim/HSV -> O4
        art = "person" if g[3].lower() == "gesendet" else "haendler"
    else:
        return None
    if not b:
        return None
    return {"id": "b-" + tc[1], "art": art, "betrag_cent": abs(_cent(b[1])), "datum": datum, "gegenueber": gegen,
            "transaktionscode": tc[1]}


def _bekannte_codes(st: dict) -> set:
    codes = {b.get("transaktionscode") for b in (st.get("kasse") or {}).values() if not b.get("storniert")}
    codes |= {z.get("transaktionscode") for z in (st.get("zahlungen") or {}).values()}
    codes |= {e.get("transaktionscode") for e in (st.get("eingaenge") or {}).values()}
    return {c for c in codes if c}


def anwenden(store: OfcStore, mails: list[dict], *, von: str = "auto") -> dict:
    """Neue Bewegungen erfassen: gelernte Haendler sofort buchen (melden), alles andere als Frage offen lassen."""
    neu, auto = [], []
    for x in mails:
        try:
            b = bewegung_lesen(x["roh"])
        except Exception:
            b = None
        if not b or b["datum"] < AB:
            continue
        st = store.stand()
        if b["id"] in (st.get("bewegungen") or {}) or b["transaktionscode"] in _bekannte_codes(st):
            continue
        regel = (st.get("bewegung_regeln") or {}).get(_norm(b["gegenueber"])) if b["art"] == "haendler" else None
        store.erfassen("ofc_bewegung", {**b, "status": "offen"}, von=von)
        if regel:
            r = entscheiden(store, b["id"], regel, von=von, lernen=False)
            if r.get("ok"):
                store.erfassen("ofc_bewegung", {"id": b["id"], "auto": True}, von=von)
                auto.append(b["id"])
                continue
        neu.append(b["id"])
    return {"ok": True, "neu": neu, "auto": auto}


def entscheiden(store: OfcStore, bid: str, wahl: str, *, von: str = "", lernen: bool = True) -> dict:
    """wahl: Kategorie-Kuerzel aus WAHL, ein Kategoriename, `a:<Auslage-ID>` oder `x` (schon gebucht / nicht buchen)."""
    from .ofc_kasse import buchung_anlegen
    st = store.stand()
    b = (st.get("bewegungen") or {}).get(bid)
    if not b:
        return {"ok": False, "hinweis": "Bewegung nicht gefunden."}
    if b.get("status") != "offen":
        return {"ok": False, "hinweis": "Schon entschieden.", "status": b.get("status")}
    if wahl == "x":
        store.erfassen("ofc_bewegung", {"id": bid, "status": "ignoriert"}, von=von)
        return {"ok": True, "status": "ignoriert"}
    zid = ""
    if wahl.startswith("a:"):
        from .ofc_zahlung import ist_auslage
        zid = wahl[2:]
        z = (st.get("zahlungen") or {}).get(zid)
        if not z or not ist_auslage(z) or z.get("storniert") or z.get("erstattet"):
            return {"ok": False, "hinweis": "Auslage nicht (mehr) offen."}
        kat = "auslagen"
    else:
        kat = WAHL.get(wahl, (wahl, ""))[0]
    if b["transaktionscode"] in _bekannte_codes(st):
        store.erfassen("ofc_bewegung", {"id": bid, "status": "ignoriert", "grund": "schon gebucht"}, von=von)
        return {"ok": True, "status": "ignoriert"}
    text = f"{ART_TEXT[b['art']]}{'' if b['art'] == 'auszahlung' else ' ' + b['gegenueber']}"
    r = buchung_anlegen(store, datum=b["datum"], betrag_cent=-int(b["betrag_cent"]), kategorie=kat, text=text, von=von,
                        transaktionscode=b["transaktionscode"], mail=True)
    if not r.get("ok"):
        return r
    if zid:
        from .ofc_zahlung import erstattung_setzen
        erstattung_setzen(store, zid, f"kasse:{r['id']}", grund="Telegram-Rückfrage", von=von)
    store.erfassen("ofc_bewegung", {"id": bid, "status": "gebucht", "kategorie": kat, "buchung": r["id"],
                                    **({"auslage": zid} if zid else {})}, von=von)
    if lernen and b["art"] == "haendler" and not zid:
        store.erfassen("ofc_bewegung_regel", {"name": _norm(b["gegenueber"]), "kategorie": kat}, von=von)
    return {"ok": True, "status": "gebucht", "kategorie": kat, "buchung": r["id"]}


def _eur(c: int) -> str:
    return f"{c / 100:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def frage(st: dict, b: dict) -> tuple[str, list]:
    """Telegram-Text + Knoepfe (callback `obw:<id>:<wahl>`) fuer eine offene Bewegung."""
    from .ofc_zahlung import auslagen
    from .ofc_ausgleich import code
    tag = ".".join(reversed(b["datum"].split("-")))[:6] if b.get("datum") else ""
    was = ART_TEXT[b["art"]] + ("" if b["art"] == "auszahlung" else f" „{b['gegenueber']}“")
    text = f"💶 Fanclub-PayPal: {was} über {_eur(b['betrag_cent'])} am {tag}\nWofür war das? Ich buche es dann ins Kassenbuch."
    offen = [a for a in auslagen(st) if not a["erstattet"]]
    offen.sort(key=lambda a: a["betrag_cent"] != b["betrag_cent"])
    kb = []
    if b["art"] in ("auszahlung", "person"):
        kb += [[{"text": f"↩️ Auslage {code(a['id'])} {a['spiel'].split(' - ')[-1][:18]} ({_eur(a['betrag_cent'])})"
                         + (" ✓" if a["betrag_cent"] == b["betrag_cent"] else ""),
                 "callback_data": f"obw:{b['id']}:a:{a['id']}"}] for a in offen[:3]]
    reihe = [k for k in ("t", "g", "m", "z", "s") if not (b["art"] == "haendler" and k == "z")]
    kb += [[{"text": WAHL[k][1], "callback_data": f"obw:{b['id']}:{k}"} for k in reihe[i:i + 3]] for i in range(0, len(reihe), 3)]
    kb.append([{"text": "✔️ Schon gebucht / nicht buchen", "callback_data": f"obw:{b['id']}:x"}])
    return text, kb


def zu_fragen(st: dict) -> list[dict]:
    return sorted((b for b in (st.get("bewegungen") or {}).values() if b.get("status") == "offen" and not b.get("gefragt")),
                  key=lambda b: b.get("datum") or "")


def zu_melden(st: dict) -> list[dict]:
    return [b for b in (st.get("bewegungen") or {}).values() if b.get("auto") and not b.get("gemeldet")]


def meldung(b: dict) -> str:
    from .ofc_kasse import KATEGORIEN
    return (f"💶 Fanclub-PayPal: {ART_TEXT[b['art']]} „{b['gegenueber']}“ über {_eur(b['betrag_cent'])} automatisch gebucht "
            f"({KATEGORIEN.get(b.get('kategorie'), b.get('kategorie'))}, wie beim letzten Mal). Ändern im Kassenbuch.")


def knopf(store: OfcStore, data: str, *, von: str = "Telegram:CEO") -> str:
    """Callback `obw:<id>:<wahl>` -> Antworttext."""
    from .ofc_kasse import KATEGORIEN
    teile = data.split(":", 2)
    if len(teile) < 3:
        return "⚠️ Unbekannter Knopf."
    r = entscheiden(store, teile[1], teile[2], von=von)
    if not r.get("ok"):
        return "ℹ️ " + r.get("hinweis", "Nicht gebucht.")
    if r["status"] == "ignoriert":
        return "✔️ Nicht gebucht (schon im Kassenbuch)."
    b = (store.stand().get("bewegungen") or {}).get(teile[1]) or {}
    extra = f" · Auslage {b['auslage']} als erstattet abgehakt" if b.get("auslage") else ""
    return f"✅ Gebucht: −{_eur(b.get('betrag_cent') or 0)} als {KATEGORIEN.get(r['kategorie'], r['kategorie'])}{extra}."


def erledigt(st: dict, roh: bytes) -> bool | None:
    """Mail-Ablage: Bewegung entschieden -> True, offen -> False, keine Bewegung (oder vor AB) -> None."""
    try:
        b = bewegung_lesen(roh)
    except Exception:
        b = None
    if not b or b["datum"] < AB:
        return None
    x = (st.get("bewegungen") or {}).get(b["id"])
    if x:
        return x.get("status") in ("gebucht", "ignoriert")
    return True if b["transaktionscode"] in _bekannte_codes(st) else False


def lauf(store: OfcStore, postfach, *, von: str = "auto") -> dict:
    try:
        if not postfach.verfuegbar():
            return {"ok": False, "hinweis": "Postfach moin@ ist nicht eingerichtet."}
        return anwenden(store, postfach.posteingang(tage=TAGE, nur=PAYPAL_DOMAINS), von=von)
    except Exception as exc:
        return {"ok": False, "hinweis": f"Postfach-Abruf fehlgeschlagen ({exc.__class__.__name__})."}
