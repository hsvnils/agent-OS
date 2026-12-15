"""OFC_ROADMAP O4: Eigene PayPal-Zahlungen (an Eventim/HSV) den Spielen zuordnen -- regelbasiert, keine KI.

- Quelle: PayPal-Mails im Fanclub-Postfach (nur `paypal.de`/`paypal.com`, nur lesend). Erkannt werden Belege „Zahlung
  gesendet“, „Später bezahlen“ (Kauf jetzt, Abbuchung nach 30 Tagen), Abbuchung erfolgreich/fehlgeschlagen und Erstattungen.
  Zahlungseingaenge der Mitglieder (O5) und Zahlungen an andere Haendler werden hier ignoriert.
- Zuordnung: Rechnungs-/Auftrags-/Bestellnummer im Mailtext (sicher), Betrag = Rechnungssumme, Zeitfenster zur Rechnung,
  Gegner im Text, Kauf vor dem Spieltag. Eindeutig -> automatisch; sonst Vorschlag -> „Zuordnen“ per Klick.
- Gespeichert wird nur das Ergebnis (Betrag, Datum, Haendler, Bestellnr, Transaktionscode, Spiel) als Ereignis
  `ofc_zahlung` in `fanclub/log.jsonl` -- kein Mailtext. Getrennt von der Buchhaltung.
"""
from __future__ import annotations

import email
import hashlib
import re
import secrets
from datetime import date, timedelta
from email import policy
from email.utils import parseaddr, parsedate_to_datetime

from . import ofc
from .ofc_store import OfcStore

PAYPAL_DOMAINS = ("paypal.de", "paypal.com")
TAGE = 120
FRIST_SPAETER = 30
VERSION = 3                       # Erkennungsstand; automatisch erzeugte Eintraege aelterer Fassung werden neu bewertet
_HAENDLER_OK = re.compile(r"eventim|hamburger\s*s(port|v)|\bhsv\b|fu(ss|ß)ball\s*ag", re.I)
_MONATE = {m: i + 1 for i, m in enumerate(("januar", "februar", "märz", "april", "mai", "juni", "juli", "august",
                                           "september", "oktober", "november", "dezember"))}
_MONATE |= {"maerz": 3, "jan": 1, "feb": 2, "mär": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "sept": 9,
            "okt": 10, "nov": 11, "dez": 12}
_BETRAG = r"(-?[\d.]*\d,\d\d)\s*(?:€|EUR)"


def _cent(s: str) -> int:
    return int(round(float(s.replace(".", "").replace(",", ".")) * 100))


def _datum(text: str) -> str:
    m = re.search(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b", text)
    if m:
        try:
            return date(int(m[3]), int(m[2]), int(m[1])).isoformat()
        except ValueError:
            pass
    m = re.search(r"\b(\d{1,2})\.?\s+([A-Za-zÄÖÜäöü]+)\.?\s+(\d{4})\b", text)
    if m and m[2].lower() in _MONATE:
        try:
            return date(int(m[3]), _MONATE[m[2].lower()], int(m[1])).isoformat()
        except ValueError:
            pass
    return ""


def _nach(label: str, text: str) -> str:
    """Erste nicht leere Zeile nach einer Zeile, die mit `label` beginnt."""
    zeilen = [z.strip() for z in text.splitlines()]
    for i, z in enumerate(zeilen):
        if z.lower().startswith(label.lower()):
            rest = z[len(label):].strip(" :")
            if rest:
                return rest
            return next((x for x in zeilen[i + 1:] if x), "")
    return ""


def art_der_mail(betreff: str, text: str) -> str:
    a = f"{betreff}\n{text}"
    if re.search(r"(Zahlung|Geld)\s+(erhalten|empfangen)|hat Ihnen .{0,40}gesendet|You.ve got money", a, re.I) and \
            not re.search(r"Rückzahlung|Rueckzahlung|Erstattung", betreff, re.I):
        return ""                                                    # Eingang (Mitglied) -> O5, nicht hier
    if re.search(r"Sie bezahlen in \d+ Tagen|Später bezahlen|Spaeter bezahlen|nach \d+ Tagen", a, re.I) and \
            re.search(r"Kauf|Einkauf|bezahlen in", a, re.I) and not re.search(r"wird in .{0,20}abgebucht|eingezogen|erfolgreich", betreff, re.I):
        return "spaeter"
    if re.search(r"konnte nicht eingezogen|abgelehnt|fehlgeschlagen", betreff, re.I):
        return "abbuchung_fehler"
    if re.search(r"Zahlung mit PayPal war erfolgreich|wurde abgebucht|erfolgreich eingezogen", betreff, re.I):
        return "abbuchung_ok"
    if re.search(r"wird in .{0,20}abgebucht", betreff, re.I):
        return "abbuchung_hinweis"
    if re.search(r"Rückzahlung|Rueckzahlung|Erstattung|erstattet|Gutschrift", betreff, re.I):
        return "erstattung"
    if re.search(r"(Zahlung|Geld).{0,60}(gesendet|an )|Beleg f\S*r Ihre Zahlung|Sie haben .{0,40} an .{0,80} gezahlt", a, re.I):
        return "gesendet"
    return ""


def paypal_lesen(roh: bytes) -> dict | None:
    """Eine PayPal-Mail -> Zahlung (ohne Mailtext) oder None (kein eigener Ticketkauf)."""
    m = email.message_from_bytes(roh, policy=policy.default)
    dom = parseaddr(str(m.get("From", "")))[1].lower().rpartition("@")[2]
    if not any(dom == d or dom.endswith("." + d) for d in PAYPAL_DOMAINS):
        return None
    betreff = str(m.get("Subject", ""))
    text = ofc._text(m).replace("\xa0", " ")
    art = art_der_mail(betreff, text)
    if not art:
        return None
    alles = f"{betreff}\n{text}"
    h = re.search(r"an\s+(.+?)(?:\.\.\.|…)?\s+gezahlt", alles) or re.search(r"Zahlung an\s+(.+?)(?:\.\.\.|…|\n|$)", alles) \
        or re.search(r"\bbei\s+(.+?)(?:\.\.\.|…)?\s*(?:–|-|\n|\.|$)", alles)
    haendler = (h[1].strip() if h else "") or _nach("Händler", text) or _nach("Haendler", text)
    haendler = re.sub(r"\s+", " ", haendler.rstrip(". …"))[:80]
    b = re.search(r"(?:Sie haben|über|ueber)\s+" + _BETRAG, alles) or re.search(r"Gesamtbetrag\s*\n?\s*" + _BETRAG, text) \
        or re.search(_BETRAG, alles)
    if not b:
        return None
    try:
        gesendet = parsedate_to_datetime(str(m.get("Date", ""))).date().isoformat()
    except Exception:
        gesendet = ""
    tc = re.search(r"Transaktions(?:code|-ID|nummer)\s*:?\s*([A-Z0-9]{10,20})", text)
    bnr = _nach("Bestellnummer", text)
    bnr = bnr if re.fullmatch(r"[\w-]{4,30}", bnr or "") else ""
    lab = re.search(r"Datum de[rs]\s+([A-Za-zÄÖÜäöüß]+)", text)
    datum = _datum(_nach("Datum des", text) or "") or _datum(text) or gesendet
    faellig = ""
    if art == "spaeter" and datum:
        # Zwei Mails je Kauf (Probelauf 2026-11-24): Kaufmail („… nach 30 Tagen“, Datum = Kauf) und Erinnerung vor der
        # Abbuchung („Sie bezahlen in N Tagen“, Datum = Einzug). Erinnerung -> Kaufdatum = Einzug - 30 Tage.
        n = re.search(r"Sie bezahlen in (\d+) Tag", betreff, re.I)
        if n:
            einzug = datum if not (lab and re.search(r"kauf|bestell", lab[1], re.I)) else ""
            if not einzug and gesendet:
                einzug = (date.fromisoformat(gesendet) + timedelta(days=int(n[1]))).isoformat()
            faellig = einzug or datum
            datum = (date.fromisoformat(faellig) - timedelta(days=FRIST_SPAETER)).isoformat()
        else:
            faellig = (date.fromisoformat(datum) + timedelta(days=FRIST_SPAETER)).isoformat()
    z = {"art": art, "betrag_cent": abs(_cent(b[1])), "datum": datum or gesendet, "mail_datum": gesendet,
         "haendler": haendler, "bestellnr": bnr, "transaktionscode": tc[1] if tc else "", "v": VERSION,
         "nummern": sorted(set(re.findall(r"\b\d{6,14}\b", alles)))}
    if faellig:
        z["faellig"] = faellig
    schluessel = f"{art}|{z['betrag_cent']}|{z['datum']}" if art == "spaeter" else \
        f"{art}|{z['betrag_cent']}|{z['datum']}|{haendler.lower()}|{bnr}|{m.get('Message-ID', '')}"
    z["id"] = z["transaktionscode"] or "z-" + hashlib.sha1(schluessel.encode()).hexdigest()[:16]
    z["_text"] = alles.lower()                                       # nur fuer die Zuordnung, wird nie gespeichert
    if art in ("gesendet", "spaeter", "erstattung") and not _HAENDLER_OK.search(haendler):
        return None                                                  # andere Haendler (z. B. Dropbox) -> nicht OFC
    return z


# -- Zuordnung -------------------------------------------------------------------------------------------------------
def kandidaten(z: dict, st: dict, belegt: set | None = None) -> list[tuple[int, str, list[str]]]:
    """Punkte je Spiel: (punkte, spiel_id, gruende), absteigend. `belegt`: (spiel, betrag) schon bezahlt -> kein Betrags-Treffer."""
    belegt = belegt or set()
    out = []
    nummern = set(z.get("nummern") or []) | ({z["bestellnr"]} if z.get("bestellnr") else set())
    text = z.get("_text", "")
    je_rg: dict = {}
    for t in st["tickets"].values():
        je_rg.setdefault((t["spiel"], t.get("rechnungsnr")), 0)
        je_rg[(t["spiel"], t.get("rechnungsnr"))] += t.get("preis_cent") or 0
    for sid, s in st["spiele"].items():
        if s.get("verworfen"):
            continue
        p, g = 0, []
        rg = s.get("rechnungen") or []
        refs = {str(r.get(k)) for r in rg for k in ("rechnungsnr", "auftragsnr") if r.get(k)}    # Kunden-Nr ist bei allen gleich
        refs |= {t.get("rechnungsnr") for t in st["tickets"].values() if t["spiel"] == sid and t.get("rechnungsnr")}
        if nummern & refs:
            p += 100; g.append("Nummer passt")
        summen = {r.get("summe_cent") for r in rg if r.get("summe_cent")} | {v for (sp, _), v in je_rg.items() if sp == sid and v}
        if z["betrag_cent"] in summen and (sid, z["betrag_cent"]) not in belegt:
            p += 50; g.append("Betrag = Rechnung")
        tage = [r.get("datum") for r in rg if r.get("datum")]
        if z.get("datum") and any(-3 <= (date.fromisoformat(z["datum"]) - date.fromisoformat(d)).days <= 14 for d in tage):
            p += 20; g.append("Datum nahe Rechnung")
        gegner = [w for w in re.split(r"[\s-]+", (s.get("gegner") or "").lower()) if len(w) >= 4 and w not in ("hamburger", "fc", "verein")]
        if gegner and any(w in text for w in gegner):
            p += 25; g.append("Gegner im Beleg")
        if z.get("datum") and s.get("spieltag") and z["datum"] <= s["spieltag"]:
            p += 5
        if p > 5:
            out.append((p, sid, g))
    return sorted(out, key=lambda x: (-x[0], x[1]))


def _entscheiden(z: dict, st: dict, belegt: set | None = None) -> dict:
    if z["art"] not in ("gesendet", "spaeter", "erstattung"):
        return {"spiel": "", "zuordnung": "info", "vorschlaege": []}
    k = kandidaten(z, st, belegt)
    vs = [{"spiel": sid, "punkte": p, "gruende": g} for p, sid, g in k[:3]]
    if k and k[0][0] >= 70 and (len(k) == 1 or k[1][0] < k[0][0]):
        return {"spiel": k[0][1], "zuordnung": "auto", "vorschlaege": vs}
    return {"spiel": "", "zuordnung": "offen", "vorschlaege": vs}


def _gleicher_kauf(a: dict, b: dict) -> bool:
    """„Später bezahlen“: Kauf- und Erinnerungsmail desselben Kaufs (gleicher Betrag, Kaufdatum +-3 Tage)."""
    return a["art"] == b["art"] == "spaeter" and a["betrag_cent"] == b["betrag_cent"] and \
        abs((date.fromisoformat(a["datum"]) - date.fromisoformat(b["datum"])).days) <= 3


def zahlungen_aus_mails(mails: list[dict]) -> list[dict]:
    out, ids = [], set()
    for x in mails:
        try:
            z = paypal_lesen(x["roh"])
        except Exception:
            continue
        if z and z["id"] not in ids and not any(_gleicher_kauf(z, o) for o in out):
            ids.add(z["id"])
            out.append(z)
    return sorted(out, key=lambda z: (z["datum"], z["id"]))


def zahl_plan(store: OfcStore, mails: list[dict]) -> dict:
    """Dry-Run: neue Zahlungen und ihre Zuordnung. Per Klick gesetzte (manuell/ignoriert) bleiben, wie sie sind;
    automatisch erzeugte Eintraege aelterer Erkennung (`v` < VERSION) werden neu bewertet bzw. als ersetzt markiert."""
    st = store.stand()
    alle = {i: z for i, z in st.get("zahlungen", {}).items() if not z.get("ersetzt")}
    alt = {i for i, z in alle.items() if z.get("v") != VERSION and z.get("zuordnung") in ("auto", "offen", "info")}
    bekannt = {i: z for i, z in alle.items() if i not in alt}
    belegt = {(z["spiel"], z.get("betrag_cent")) for z in bekannt.values() if z.get("spiel")}
    neu, gesehen = [], set()
    for z in zahlungen_aus_mails(mails):
        gesehen.add(z["id"])
        if z["id"] in bekannt or any(_gleicher_kauf(z, b) for b in bekannt.values() if b.get("datum")):
            continue
        e = {k: v for k, v in z.items() if k != "_text"} | _entscheiden(z, st, belegt)
        if e["spiel"]:
            belegt.add((e["spiel"], e["betrag_cent"]))
        neu.append(e)
    ersetzt = sorted(alt - gesehen)
    return {"ok": True, "neu": neu, "ersetzt": ersetzt, "auto": sum(1 for z in neu if z["zuordnung"] == "auto"),
            "offen": sum(1 for z in neu if z["zuordnung"] == "offen")}


def zahl_anwenden(store: OfcStore, mails: list[dict], *, von: str = "") -> dict:
    plan = zahl_plan(store, mails)
    for zid in plan["ersetzt"]:
        store.erfassen("ofc_zahlung", {"id": zid, "ersetzt": True}, von=von)
    for z in plan["neu"]:
        store.erfassen("ofc_zahlung", {k: v for k, v in z.items() if k not in ("nummern",)}, von=von)
    return plan


def zuordnen(store: OfcStore, zid: str, spiel: str, *, ignorieren: bool = False, von: str = "") -> dict:
    st = store.stand()
    if zid not in st.get("zahlungen", {}):
        return {"ok": False, "hinweis": "Zahlung nicht gefunden."}
    if st["zahlungen"][zid].get("hand"):
        return {"ok": False, "hinweis": "Von Hand vermerkt – bitte im Spiel ändern oder zurücknehmen."}
    if spiel and spiel not in st["spiele"]:
        return {"ok": False, "hinweis": "Spiel nicht gefunden."}
    zu = "ignoriert" if ignorieren else ("manuell" if spiel else "offen")
    store.erfassen("ofc_zahlung", {"id": zid, "spiel": "" if ignorieren else spiel, "zuordnung": zu}, von=von)
    return {"ok": True, "id": zid, "spiel": "" if ignorieren else spiel, "zuordnung": zu}


def zahlungs_status(st: dict, heute: date | None = None) -> list[dict]:
    """Alle eigenen Zahlungen mit Status; „Später bezahlen“ mit Faelligkeit und Abbuchung (gleicher Betrag, 45 Tage)."""
    heute = heute or date.today()
    zs = sorted((z for z in st.get("zahlungen", {}).values() if not z.get("ersetzt") and not z.get("storniert")), key=lambda z: (z.get("datum") or "", z["id"]))
    info = [z for z in zs if z.get("art") in ("abbuchung_ok", "abbuchung_fehler", "abbuchung_hinweis")]
    out = []
    for z in zs:
        if z.get("zuordnung") == "info":
            continue
        z = dict(z)
        if z.get("art") == "spaeter" and z.get("spiel"):
            rg = [r for r in (st["spiele"].get(z["spiel"]) or {}).get("rechnungen") or []
                  if r.get("summe_cent") == z["betrag_cent"] and r.get("datum")]
            if rg:
                z["datum"] = rg[0]["datum"]
                z["faellig"] = (date.fromisoformat(rg[0]["datum"]) + timedelta(days=FRIST_SPAETER)).isoformat()
        if z.get("art") == "spaeter" and z.get("datum"):
            faellig = date.fromisoformat(z.get("faellig") or (date.fromisoformat(z["datum"]) + timedelta(days=FRIST_SPAETER)).isoformat())
            z["faellig"] = faellig.isoformat()
            passt = [i for i in info if i.get("betrag_cent") == z["betrag_cent"] and i.get("datum")
                     and 0 <= (date.fromisoformat(i["datum"]) - date.fromisoformat(z["datum"])).days <= 45]
            if any(i["art"] == "abbuchung_fehler" for i in passt):
                z["abbuchung"] = "fehlgeschlagen"
            elif any(i["art"] == "abbuchung_ok" for i in passt) or faellig < heute - timedelta(days=5):
                z["abbuchung"] = "abgebucht"
            else:
                z["abbuchung"] = "offen"
        out.append(z)
    return out


def oeffentlich(plan: dict) -> dict:
    return {k: v for k, v in plan.items() if not k.startswith("_")}


def lauf(store: OfcStore, postfach, *, von: str = "auto") -> dict:
    try:
        if not postfach.verfuegbar():
            return {"ok": False, "hinweis": "Postfach moin@ ist nicht eingerichtet."}
        return oeffentlich(zahl_anwenden(store, postfach.posteingang(tage=TAGE, nur=PAYPAL_DOMAINS), von=von))
    except Exception as exc:
        return {"ok": False, "hinweis": f"Postfach-Abruf fehlgeschlagen ({exc.__class__.__name__})."}


# -- E1/E2: eigene Zahlung von Hand (z. B. privat bezahlt, keine PayPal-Mail im Fanclub-Postfach) -----------------------
WEGE = {"privat": "Privat ausgelegt (Konto/PayPal)", "bar": "Bar ausgelegt", "fanclub": "Vom Fanclub-Konto"}
AUSLAGE = ("privat", "bar")                       # Geld kam nicht vom Fanclub-Konto -> kein Abgang in der Kasse, Auslage offen


def ist_auslage(z: dict) -> bool:
    return bool(z.get("hand")) and z.get("weg") in AUSLAGE


def _grund(text: str) -> str | None:
    from .ofc_store import GRUND_MIN
    g = re.sub(r"\s+", " ", str(text or "")).strip()[:200]
    return g if len(g) >= GRUND_MIN else None


def _hand_felder(weg: str, datum: str, betrag_cent) -> tuple[dict | None, str]:
    if weg not in WEGE:
        return None, "Bitte wählen, wie bezahlt wurde."
    try:
        date.fromisoformat(str(datum or "")[:10])
    except ValueError:
        return None, "Bitte ein gültiges Datum angeben."
    try:
        betrag = int(betrag_cent)
    except (TypeError, ValueError):
        betrag = 0
    if betrag <= 0 or betrag > 10_000_000:
        return None, "Bitte einen Betrag über 0 € angeben."
    return {"weg": weg, "datum": str(datum)[:10], "betrag_cent": betrag}, ""


def hand_vermerken(store: OfcStore, spiel: str, *, weg: str, datum: str, betrag_cent, notiz: str, von: str = "") -> dict:
    """E1: eigene Zahlung an Eventim/HSV von Hand vermerken -- immer mit Text (mind. 3 Zeichen). Ausgelegt (privat/bar) zaehlt
    nicht in der Kasse, bleibt als offene Auslage stehen; „vom Fanclub-Konto“ ist ein Abgang wie eine PayPal-Zahlung."""
    st = store.stand()
    s = st["spiele"].get(spiel)
    if not s or s.get("verworfen"):
        return {"ok": False, "hinweis": "Spiel nicht gefunden."}
    text = _grund(notiz)
    if not text:
        return {"ok": False, "hinweis": "Bitte einen Text angeben (mindestens 3 Zeichen)."}
    f, fehler = _hand_felder(weg, datum, betrag_cent)
    if not f:
        return {"ok": False, "hinweis": fehler}
    zid = "h-" + secrets.token_hex(5)
    store.erfassen("ofc_zahlung", {"id": zid, "spiel": spiel, "art": "gesendet", "hand": True, "haendler": "Eventim/HSV",
                                   "zuordnung": "manuell", "notiz": text, **f, "hand_aktion": "vermerkt", "grund": text}, von=von)
    return {"ok": True, "id": zid, **f, "auslage": f["weg"] in AUSLAGE}


def hand_aendern(store: OfcStore, zid: str, *, grund: str, weg: str | None = None, datum: str | None = None,
                 betrag_cent=None, notiz: str | None = None, zuruecknehmen: bool = False, von: str = "") -> dict:
    """E1: Hand-Zahlung aendern oder zuruecknehmen -- nur mit Grund; nichts wird geloescht (Verlauf bleibt)."""
    z = store.stand()["zahlungen"].get(zid)
    if not z or not z.get("hand"):
        return {"ok": False, "hinweis": "Nur von Hand vermerkte Zahlungen lassen sich hier ändern."}
    g = _grund(grund)
    if not g:
        return {"ok": False, "hinweis": "Bitte einen Grund angeben (mindestens 3 Zeichen)."}
    if zuruecknehmen:
        if z.get("storniert"):
            return {"ok": False, "hinweis": "Schon zurückgenommen."}
        store.erfassen("ofc_zahlung", {"id": zid, "storniert": True, "hand_aktion": "zurückgenommen", "grund": g}, von=von)
        return {"ok": True, "id": zid, "storniert": True}
    if z.get("storniert"):
        return {"ok": False, "hinweis": "Zurückgenommene Zahlung – bitte neu vermerken."}
    f, fehler = _hand_felder(weg if weg is not None else z["weg"], datum if datum is not None else z["datum"],
                             betrag_cent if betrag_cent is not None else z["betrag_cent"])
    if not f:
        return {"ok": False, "hinweis": fehler}
    if notiz is not None:
        t = _grund(notiz)
        if not t:
            return {"ok": False, "hinweis": "Bitte einen Text angeben (mindestens 3 Zeichen)."}
        f["notiz"] = t
    neu = {k: v for k, v in f.items() if z.get(k) != v}
    if not neu:
        return {"ok": True, "id": zid, "geaendert": 0}
    if z.get("erstattet") and ("weg" in neu or "betrag_cent" in neu):
        return {"ok": False, "hinweis": "Schon erstattet – bitte zuerst die Erstattung lösen."}
    store.erfassen("ofc_zahlung", {"id": zid, **neu, "hand_aktion": "geändert", "grund": g}, von=von)
    return {"ok": True, "id": zid, "geaendert": len(neu)}


# -- E2: Auslagen (privat/bar bezahlt) und ihre Erstattung aus der Fanclub-Kasse -----------------------------------------
def auslagen(st: dict) -> list[dict]:
    """Alle von Hand vermerkten Auslagen (nicht zurueckgenommen) mit Status offen/erstattet."""
    from .ofc_kasse import buchungen
    je_b = {b["id"]: b for b in buchungen(st)}
    out = []
    for z in st.get("zahlungen", {}).values():
        if not ist_auslage(z) or z.get("storniert"):
            continue
        b = je_b.get(z.get("erstattet") or "")
        if b and b["status"] == "storniert":
            b = None
        s = st["spiele"].get(z.get("spiel") or "") or {}
        from .ofc_ausgleich import zweck
        out.append({"id": z["id"], "spiel_id": z.get("spiel", ""), "spiel": s.get("spiel") or z.get("spiel", ""),
                    "zweck": zweck(z["id"], s.get("spiel") or ""),
                    "datum": z.get("datum", ""), "betrag_cent": z["betrag_cent"], "weg": z["weg"], "notiz": z.get("notiz", ""),
                    "erstattet": bool(b), "erstattung": {k: b[k] for k in ("id", "datum", "betrag_cent", "text")} if b else None})
    return sorted(out, key=lambda a: (a["erstattet"], a["datum"]))


def auslagen_offen_cent(st: dict) -> int:
    return sum(a["betrag_cent"] for a in auslagen(st) if not a["erstattet"])


def erstattung_kandidaten(st: dict, zid: str) -> dict:
    """Abgaenge der Kasse, die die Erstattung dieser Auslage sein koennen (gleicher Betrag zuerst, nie doppelt verwendet)."""
    from .ofc_kasse import buchungen
    z = st.get("zahlungen", {}).get(zid)
    if not z or not ist_auslage(z) or z.get("storniert"):
        return {"ok": False, "hinweis": "Auslage nicht gefunden."}
    belegt = {x.get("erstattet") for i, x in st["zahlungen"].items() if i != zid and ist_auslage(x) and not x.get("storniert")}
    ks = [b for b in buchungen(st) if b["betrag_cent"] < 0 and b["status"] == "gebucht" and b["id"] not in belegt
          and b["quelle"] != "zahlung"]                                # Zahlungen an Eventim/HSV sind keine Erstattung
    ks.sort(key=lambda b: (b["betrag_cent"] != -z["betrag_cent"], b["datum"] < (z.get("datum") or ""),
                           abs((date.fromisoformat(b["datum"]) - date.fromisoformat(z["datum"])).days) if b.get("datum") else 9999))
    return {"ok": True, "id": zid, "betrag_cent": z["betrag_cent"], "aktuell": z.get("erstattet") or "",
            "kandidaten": [{k: b[k] for k in ("id", "datum", "betrag_cent", "text", "herkunft")}
                           | {"passt": b["betrag_cent"] == -z["betrag_cent"]} for b in ks]}


def erstattung_setzen(store: OfcStore, zid: str, buchung: str, *, grund: str = "", von: str = "") -> dict:
    """E2: Auslage mit einer Kassenbuchung (Abgang) als erstattet verbinden; loesen (buchung leer) nur mit Grund."""
    st = store.stand()
    z = st["zahlungen"].get(zid)
    if not z or not ist_auslage(z) or z.get("storniert"):
        return {"ok": False, "hinweis": "Auslage nicht gefunden."}
    if not buchung:
        g = _grund(grund)
        if not g:
            return {"ok": False, "hinweis": "Bitte einen Grund angeben (mindestens 3 Zeichen)."}
        if not z.get("erstattet"):
            return {"ok": True, "id": zid, "geaendert": 0}
        store.erfassen("ofc_zahlung", {"id": zid, "erstattet": "", "hand_aktion": "Erstattung gelöst", "grund": g}, von=von)
        return {"ok": True, "id": zid, "erstattet": ""}
    k = erstattung_kandidaten(st, zid)
    if buchung not in {b["id"] for b in k["kandidaten"]}:
        return {"ok": False, "hinweis": "Diese Buchung passt nicht (kein Abgang oder schon verwendet)."}
    store.erfassen("ofc_zahlung", {"id": zid, "erstattet": buchung, "hand_aktion": "erstattet",
                                   "grund": _grund(grund) or ""}, von=von)
    from .ofc_kasse import buchungen
    b = next((x for x in buchungen(store.stand()) if x["id"] == buchung), None)
    if b and b["kategorie"] in ("offen", "sonstiges", "auslagen"):     # Erstattung einer Ticket-Auslage = Ausgabe Tickets
        store.erfassen("ofc_kasse_kat", {"quelle": buchung, "kategorie": "tickets"}, von=von)
    return {"ok": True, "id": zid, "erstattet": buchung}
