"""Firmenakte: Dokumente und Mailverlauf je Firma (KUNDEN_FINANZEN Etappe 24, CEO 2026-09-30).

- **Dokumente hochladen** (z. B. Anwaltsschreiben, Vertrag) an einer Stammdaten-Firma (`K-`/`L-`/`P-`), optional mit Bezug
  (Rechnung/Auftrag/Angebot) -- unveraendert abgelegt mit Hash, Aufbewahrung als Geschaeftsbrief.
- **Mails**: vom CEO an LUNA weitergeleitete Mails, die kein Beleg sind, und Mails, in denen LUNA in CC/BCC steht, landen
  als `.eml` (Original) + lesbare PDF-Ansicht in der Akte der passenden Firma. Zuordnung ueber Adressen/Domains aus den
  Stammdaten (Rechnungs-Mail, Rechnungs-Absender, Ansprechpartner, Website). Ohne eindeutige Firma: „Mail zuordnen“.
  Der Text des CEO ueber einer Weiterleitung wird Notiz. LUNA liest und legt nur ab -- sie antwortet nie.
- **Anhaenge** einer Mail (PDF, Bilder, Office-Dateien) liegen als eigene Dateien am Dokument (CEO 2026-12-03:
  „Mail und Dokumente beim Unternehmen ablegen“) -- vorher steckten sie unsichtbar in der `.eml`.

Ereignisse: `akte_dokument` (abgelegt), `akte_mail_offen` (wartet auf Zuordnung), `akte_mail_zugeordnet`,
`akte_anhaenge` (Anhaenge an ein vorhandenes Dokument nachgetragen).
"""
from __future__ import annotations

import email
import hashlib
import re
import uuid
from email import policy
from email.utils import getaddresses, parseaddr
from pathlib import PurePath

from .buchhaltung import jetzt

ARTEN = {"schreiben": "Schreiben/Brief", "anwalt": "Anwaltsschreiben", "vertrag": "Vertrag", "mail": "Mail",
         "notiz": "Notiz/Protokoll", "bericht": "Projektbericht", "konzept": "Konzept",
         "leitfaden": "Gesprächsleitfaden",                                                      # KUNDEN_CHECKLISTE C2
         "sonstiges": "Sonstiges"}
MAX_BYTES = 15 * 1024 * 1024
FREEMAIL = {"gmail.com", "googlemail.com", "web.de", "gmx.de", "gmx.net", "icloud.com", "me.com", "mac.com", "outlook.com",
            "hotmail.com", "hotmail.de", "live.com", "live.de", "t-online.de", "yahoo.com", "yahoo.de", "aol.com", "freenet.de",
            "posteo.de", "proton.me", "protonmail.com", "mail.de"}
ANHANG_ENDUNGEN = {".pdf", ".xml", ".jpg", ".jpeg", ".png", ".heic", ".webp", ".tif", ".tiff", ".gif", ".docx", ".doc",
                   ".xlsx", ".xls", ".pptx", ".ppt", ".odt", ".ods", ".odp", ".txt", ".csv", ".key", ".pages", ".numbers"}
_BILD = {".jpg", ".jpeg", ".png", ".heic", ".webp", ".tif", ".tiff", ".gif"}
_BEZUG = re.compile(r"^(RE|AN|AB|RG|MA|ZE|ER|EB)-[A-Z0-9\-]{3,30}$")


def _domain(url_oder_mail: str) -> str:
    s = (url_oder_mail or "").strip().lower()
    if "@" in s:
        return s.rsplit("@", 1)[1]
    s = re.sub(r"^https?://", "", s).split("/")[0]
    return s[4:] if s.startswith("www.") else s


def firma_zu_adresse(firmen: list[dict], adresse: str) -> str:
    """Firma zu einer Mailadresse: exakte Adresse (Rechnungs-Mail, Absender, Ansprechpartner) > Domain (nicht Freemail)."""
    a = (adresse or "").strip().lower()
    if "@" not in a:
        return ""
    dom = _domain(a)
    for f in firmen:
        adressen = {x.strip().lower() for x in re.split(r"[,;\s]+", " ".join(
            [f.get("rechnungsmail") or "", f.get("rechnungs_absender") or ""]
            + [p.get("mail") or "" for p in f.get("ansprechpartner_liste") or []])) if "@" in x}
        if a in adressen:
            return f["nummer"]
    if dom in FREEMAIL:
        return ""
    for f in firmen:
        doms = {_domain(f.get("website") or "")} | {_domain(x) for x in re.split(r"[,;\s]+", " ".join(
            [f.get("rechnungsmail") or "", f.get("rechnungs_absender") or ""]
            + [p.get("mail") or "" for p in f.get("ansprechpartner_liste") or []])) if x.strip()}
        doms.discard("")
        if any(dom == d or dom.endswith("." + d) for d in doms):
            return f["nummer"]
    # Gleicher Markenname unter anderer Endung (handsofgod.de <-> handsofgod.football, mail-sports.com <-> mailsports.de);
    # nur bei genau einer passenden Firma und Namen ab 5 Zeichen.
    kern = _marke(dom)
    if len(kern) < 5:
        return ""
    treffer = {f["nummer"] for f in firmen for d in [_domain(f.get("website") or "")] + [_domain(x) for x in re.split(
        r"[,;\s]+", " ".join([f.get("rechnungsmail") or "", f.get("rechnungs_absender") or ""]
                             + [p.get("mail") or "" for p in f.get("ansprechpartner_liste") or []])) if x.strip()]
               if d and d not in FREEMAIL and _marke(d) == kern}
    return treffer.pop() if len(treffer) == 1 else ""


def _marke(domain: str) -> str:
    """„mail-sports.com“ -> „mailsports“ (vorletzter Teil ohne Bindestriche)."""
    teile = (domain or "").split(".")
    return teile[-2].replace("-", "") if len(teile) >= 2 else ""


def mail_anhaenge(roh: bytes) -> list[tuple[str, bytes]]:
    """Anhaenge einer Mail fuer die Akte -- auch inline/verschachtelt (Apple Mail, BF-36) und aus weitergeleiteten
    Mails. Eingebettete Bilder aus dem HTML (Logos, Signaturen: Content-ID oder < 20 KB) und Dubletten entfallen."""
    m = email.message_from_bytes(roh, policy=policy.default)
    out, gesehen = [], set()
    for teil in m.walk():
        if teil.is_multipart():
            continue
        name = PurePath(str(teil.get_filename() or "").replace("\\", "/")).name
        endung = PurePath(name).suffix.lower()
        if endung not in ANHANG_ENDUNGEN:
            continue
        daten = teil.get_payload(decode=True) or b""
        if not daten:
            continue
        if endung in _BILD and teil.get_content_disposition() != "attachment" and (teil.get("Content-ID") or len(daten) < 20_000):
            continue
        sha = hashlib.sha256(daten).hexdigest()
        if sha not in gesehen:
            gesehen.add(sha)
            out.append((name, daten))
    return out


def _anhaenge_einfuegen(x: dict, neu: list[dict]) -> None:
    """Nachgetragene Anhaenge vor die `.eml` (Reihenfolge: PDF-Ansicht, Anhaenge, Original)."""
    alt = list(x.get("dateien") or [])
    eml = [d for d in alt if str(d.get("name", "")).lower().endswith(".eml")]
    x["dateien"] = [d for d in alt if d not in eml] + list(neu) + eml


def _falte(eintraege: list[dict]) -> tuple[dict, dict]:
    """-> (dokumente {id: doc}, offene Mails {id: mail})."""
    docs, offen = {}, {}
    for e in eintraege:
        d, t = e["daten"], e["typ"]
        if t == "akte_dokument":
            docs[d["id"]] = dict(d) | {"ts": e["ts"], "von": e.get("von", "")}
        elif t == "akte_mail_offen":
            offen[d["id"]] = dict(d) | {"ts": e["ts"]}
        elif t == "akte_anhaenge" and (d.get("id") in docs or d.get("id") in offen):
            _anhaenge_einfuegen(docs.get(d["id"]) or offen[d["id"]], d.get("dateien") or [])
        elif t == "akte_mail_zugeordnet" and d.get("id") in offen:
            m = offen.pop(d["id"])
            if d.get("firma"):
                docs[d["id"]] = m | {"firma": d["firma"], "ts": m["ts"]}
    return docs, offen


def ohne_firma(eintraege: list[dict]) -> dict:
    """Mails, die bei der Zuordnung „keiner Firma“ bekamen -- bleiben gespeichert, stehen aber in keiner Akte
    (GLOBALE_SUCHE: trotzdem auffindbar)."""
    offen, out = {}, {}
    for e in eintraege:
        d, t = e["daten"], e["typ"]
        if t == "akte_mail_offen":
            offen[d["id"]] = dict(d) | {"ts": e["ts"]}
        elif t == "akte_anhaenge" and d.get("id") in offen:
            _anhaenge_einfuegen(offen[d["id"]], d.get("dateien") or [])
        elif t == "akte_mail_zugeordnet" and d.get("id") in offen:
            m = offen.pop(d["id"])
            if not d.get("firma"):
                out[m["id"]] = m | {"zugeordnet_am": e["ts"]}
    return out


def bekannte_mail_ids(eintraege: list[dict]) -> set[str]:
    return {e["daten"].get("mail_id") for e in eintraege
            if e["typ"] in ("akte_dokument", "akte_mail_offen") and e["daten"].get("mail_id")}


class Firmenakte:
    def __init__(self, bh, kunden):
        self.bh, self.kunden = bh, kunden

    def akte(self, firma: str) -> list[dict]:
        f = self.kunden.firma(firma)
        if not f:
            raise KeyError(firma)
        docs, _ = _falte(self.bh.eintraege())
        return sorted((x for x in docs.values() if x["firma"] == f["nummer"]), key=lambda x: (x.get("datum") or "", x["ts"]),
                      reverse=True)

    def zu_bezug(self, bezug: str) -> list[dict]:
        docs, _ = _falte(self.bh.eintraege())
        return [x for x in docs.values() if x.get("bezug") == (bezug or "").upper()]

    def offene(self) -> list[dict]:
        return sorted(_falte(self.bh.eintraege())[1].values(), key=lambda x: x["ts"], reverse=True)

    def dokument(self, did: str) -> dict | None:
        return _falte(self.bh.eintraege())[0].get(did)

    def hochladen(self, firma: str, daten: bytes, name: str, *, titel: str = "", art: str = "sonstiges", datum: str = "",
                  bezug: str = "", notiz: str = "", von: str = "") -> dict:
        f = self.kunden.firma(firma)
        if not f:
            raise KeyError(firma)
        if not daten:
            raise ValueError("Leere Datei.")
        if len(daten) > MAX_BYTES:
            raise ValueError("Datei groesser als 15 MB.")
        if art not in ARTEN:
            raise ValueError("Unbekannte Dokumentart.")
        bezug = (bezug or "").strip().upper()
        if bezug and not _BEZUG.match(bezug):
            raise ValueError("Bezug bitte als Belegnummer (z. B. RG-11052026, RE-2026-0001, AB-2026-0001).")
        tag = (datum or "")[:10] or jetzt().date().isoformat()
        titel = (titel or "").strip()[:200] or name
        b = self.bh.beleg_ablegen(daten, name or "dokument", jahr=int(tag[:4]), art="geschaeftsbrief", bezug=f["nummer"],
                                  von=von)["daten"]
        did = "D-" + uuid.uuid4().hex[:8]
        self.bh.erfassen("akte_dokument", {"id": did, "firma": f["nummer"], "titel": titel, "art": art, "datum": tag,
                                           "bezug": bezug, "notiz": (notiz or "").strip()[:500], "quelle": "upload",
                                           "dateien": [{"pfad": b["pfad"], "sha256": b["sha256"], "name": name}]}, von=von)
        return {"id": did, "firma": f["nummer"]}

    # -- Mails -------------------------------------------------------------------------------------------------------

    def _firmen_mit_ansprechpartnern(self) -> list[dict]:
        """`firmen()` liefert die Ansprechpartner nicht mit -- fuer die Zuordnung ueber deren Mailadressen noetig."""
        return [self.kunden.firma(f["nummer"]) or f for f in self.kunden.firmen()]

    def mail_aufnehmen(self, roh: bytes, mid: str, *, eigene: list[str], weitergeleitet: bool, von: str = "LUNA-Mail",
                       bezug: str = "", firma: str = "", ansprechpartner: str = "") -> dict:
        """Mail in die Akte (oder „zuordnen“). `eigene` = Adressen des CEO und von LUNA (zaehlen nie als Firma).
        Weitergeleitet: Firma aus dem Original-Absender, Text darueber = Notiz. Rueckgabe {id, firma|""}."""
        from .eingangsbelege import mail_pdf, mail_text, weiterleitung, zweck_aus_mail
        eigene = [a.lower() for a in eigene if a]
        m = email.message_from_bytes(roh, policy=policy.default)
        text = mail_text(roh)
        orig, rest, markiert = weiterleitung(roh, text)
        firmen = self._firmen_mit_ansprechpartnern()
        if weitergeleitet and markiert:
            kandidaten = [orig.get("von", "")]
            o = (orig.get("von") or "").lower()
            if not o or o in eigene or any(o.endswith("@" + _domain(x)) and _domain(x) not in FREEMAIL for x in eigene):
                kandidaten = list(orig.get("an") or [])        # weitergeleitete EIGENE Mail -> Firma = Empfaenger
            notiz = zweck_aus_mail(roh)
        else:
            kandidaten = [a for _, a in getaddresses([str(m.get(h)) for h in ("From", "To", "Cc", "Reply-To") if m.get(h)])]
            notiz = ""
        treffer = []
        for a in kandidaten:
            a = (a or "").lower()
            if a and a not in eigene and not any(a.endswith("@" + _domain(x)) and _domain(x) not in FREEMAIL for x in eigene):
                nr = firma_zu_adresse(firmen, a)
                if nr and nr not in treffer:
                    treffer.append(nr)
        betreff = re.sub(r"^\s*(?:fwd?|wg|wtr|aw|re)\s*:\s*", "", orig.get("betreff") or str(m.get("Subject", "")),
                         flags=re.I).strip()[:200] or "(ohne Betreff)"
        forderung, bezug = bezug, ""
        if forderung:                                         # BF-49: Post zu eigener Rechnung -> Firma dieser Rechnung
            bezug, nr = self._beleg_firma(forderung)
            if nr:
                treffer = [nr]
        if len(treffer) != 1:                                 # Belegnummer im Betreff/Text -> Firma dieses Belegs
            bezug, nr = self._beleg_firma(f"{betreff}\n{rest[:3000]}")
            if nr:
                treffer = [nr]
        if firma and self.kunden.firma(firma):                # Firma steht fest (z. B. Vorstellungs-Mail, V1)
            treffer = [self.kunden.haupt(self.kunden._stand()[0], firma) or firma]
        datum = jetzt().date().isoformat()
        try:
            from email.utils import parsedate_to_datetime
            datum = parsedate_to_datetime(str(m.get("Date"))).date().isoformat()
        except Exception:
            pass
        stamm = re.sub(r"[^\w.-]+", "_", betreff, flags=re.UNICODE).strip("_")[:50] or "Mail"
        ablegen = lambda inhalt, name: self._datei(inhalt, name, int(datum[:4]), mid, von)
        pdf = mail_pdf(orig, rest, parseaddr(str(m.get("From", "")))[1] if weitergeleitet else "")
        dateien = ([ablegen(pdf, f"Mail-{stamm}.pdf")] + [ablegen(d, n) for n, d in mail_anhaenge(roh)]
                   + [ablegen(roh, f"Mail-{stamm}.eml")])            # PDF-Ansicht zuerst, Anhaenge, .eml dahinter
        did = "D-" + uuid.uuid4().hex[:8]
        daten = {"id": did, "titel": betreff, "art": "mail", "datum": datum, "bezug": bezug, "notiz": notiz, "quelle": "mail",
                 "mail_id": mid, "mail_von": orig.get("von") or parseaddr(str(m.get("From", "")))[1],
                 "dateien": dateien}
        if ansprechpartner:
            daten["ansprechpartner"] = str(ansprechpartner).upper()               # KONTAKTE K3: Verlauf am Ansprechpartner
        if len(treffer) == 1:
            self.bh.erfassen("akte_dokument", daten | {"firma": treffer[0]}, von=von)
            return {"id": did, "firma": treffer[0]}
        self.bh.erfassen("akte_mail_offen", daten | {"kandidaten": treffer}, von=von)
        return {"id": did, "firma": ""}

    def _datei(self, inhalt: bytes, name: str, jahr: int, mid: str, von: str) -> dict:
        b = self.bh.beleg_ablegen(inhalt, name, jahr=jahr, art="geschaeftsbrief", bezug=mid, von=von)["daten"]
        return {"pfad": b["pfad"], "sha256": b["sha256"], "name": name}

    def anhaenge_nachtragen(self, did: str, roh: bytes, *, von: str = "LUNA-Mail", nur: set[str] | None = None) -> list[str]:
        """Fehlende Anhaenge einer schon abgelegten (oder wartenden) Mail nachtragen -- fuer Mails, die vor dem
        2026-12-03 nur als `.eml` abgelegt wurden. Schon vorhandene Dateien (gleicher Hash) bleiben. -> neue Namen."""
        docs, offen = _falte(self.bh.eintraege())
        x = docs.get(did) or offen.get(did)
        if not x:
            raise KeyError(did)
        bekannt = {d.get("sha256") for d in x.get("dateien") or []}
        jahr = int(str(x.get("datum") or jetzt().date().isoformat())[:4])
        neu = [self._datei(daten, name, jahr, x.get("mail_id", ""), von) for name, daten in mail_anhaenge(roh)
               if hashlib.sha256(daten).hexdigest() not in bekannt
               and (nur is None or hashlib.sha256(daten).hexdigest() in nur)]   # UNTERLAGEN U3: nur geplante
        if neu:
            self.bh.erfassen("akte_anhaenge", {"id": did, "dateien": neu}, von=von)
        return [d["name"] for d in neu]

    def _beleg_firma(self, text: str) -> tuple[str, str]:
        """„Angebot AN-2026-0002“ -> (AN-2026-0002, Firma des Angebots); auch Auftrag, Rechnung (auch Altrechnung RG-...)."""
        from .angebote import AngebotStore
        from .beauftragung import AuftragBuch
        from .rechnungen import RechnungStore
        e = self.bh.eintraege()
        belege = {**{k: v["firma"] for k, v in AngebotStore._falte(e).items()},
                  **{k: v["firma"] for k, v in AuftragBuch._falte(e).items()},
                  **{k: v["firma"] for k, v in RechnungStore._falte(e)[1].items()}}
        for nr in re.findall(r"\b(?:AN|AB|RE|MA)-\d{4}-\d{4}\b|\bRG-\d{6,8}\b", text or "", flags=re.I):
            if nr.upper() in belege:
                return nr.upper(), belege[nr.upper()]
        return "", ""

    def zuordnen(self, did: str, firma: str, *, von: str = "") -> dict:
        f = self.kunden.firma(firma) if firma else None
        if firma and not f:
            raise KeyError(firma)
        if did not in _falte(self.bh.eintraege())[1]:
            raise ValueError("Diese Mail wartet nicht (mehr) auf eine Zuordnung.")
        self.bh.erfassen("akte_mail_zugeordnet", {"id": did, "firma": f["nummer"] if f else ""}, von=von)
        return {"id": did, "firma": f["nummer"] if f else ""}


_FORDERUNG = re.compile(r"(?i)offene forderung|mahnverfahren|mahnbescheid|zahlungsverzug|rechtsanw[aä]lt|anwaltskanzlei|"
                        r"inkasso|mandant(?:in|en)?\b")
_EIGENE_KOSTEN = re.compile(r"(?i)kostennote|verg[üu]tungs(?:berechnung|rechnung)|honorar(?:rechnung|note)")
_RECHTSFORM_W = {"gmbh", "mbh", "ug", "ag", "kg", "ohg", "co", "ek", "gbr", "haftungsbeschraenkt", "gastro", "und"}


def _stamm(name: str) -> str:
    """„Kiez Alm Gastro GmbH“ -> „kiezalm“ (erste zwei Woerter ohne Rechtsform, nur Buchstaben/Ziffern)."""
    w = [x for x in re.findall(r"[a-z0-9äöüß]+", (name or "").lower()) if x not in _RECHTSFORM_W]
    return "".join(w[:2])


def eigene_forderung(text: str, eintraege: list[dict]) -> str:
    """BF-49 (Etappe 28): Ist das Post zu einer EIGENEN Ausgangsrechnung (Anwalt, Mahnverfahren, Kunde)? -> Rechnungsnummer,
    sonst ''. Erkennt die volle Nummer (RG-11052026, RE-2026-0007), „Rechnung Nr. 11052026“ ohne Praefix sowie
    Forderungs-/Anwaltsvokabular zusammen mit dem Namen einer Firma, die eine offene eigene Rechnung hat. Eine Kosten-
    oder Honorarnote AN UNS bleibt ein Beleg."""
    from .rechnungen import RechnungStore
    t = text or ""
    if _EIGENE_KOSTEN.search(t):
        return ""
    rechnungen = {k: v for k, v in RechnungStore._falte(eintraege)[1].items() if v.get("art") != "storno"}
    for nr in re.findall(r"\b(?:RE-\d{4}-\d{4}|RG-\d{6,8})\b", t, flags=re.I):
        if nr.upper() in rechnungen:
            return nr.upper()
    ziffern = {re.sub(r"\D", "", k): k for k in rechnungen if k.upper().startswith("RG-")}
    for m in re.finditer(r"(?i)rechnung(?:s?-?nummer|s?-?nr\.?)?\s*(?:nr\.?|nummer)?\s*[:#]?\s*([A-Z]{0,2}-?\d{6,8})\b", t):
        if (k := ziffern.get(re.sub(r"\D", "", m.group(1)))):
            return k
    if _FORDERUNG.search(t):
        norm = re.sub(r"[^a-z0-9äöüß]", "", t.lower())
        namen: dict[str, str] = {}
        for e in eintraege:
            if e["typ"] == "firma_angelegt":
                namen[e["daten"]["nummer"]] = e["daten"].get("name", "")
        offen = [(k, v) for k, v in rechnungen.items() if v.get("status") == "offen"]
        for k, v in sorted(offen, key=lambda x: x[1].get("rechnungsdatum", "")):
            st = _stamm(namen.get(v.get("firma", ""), ""))
            if len(st) >= 5 and st in norm:
                return k
    return ""


def anhang_texte(roh: bytes) -> str:
    """Text aller PDF-/Bild-Anhaenge einer Mail (fuer die Zuordnung; OCR nur wenn noetig)."""
    from .eingangsbelege import anhaenge, auslesen
    teile = []
    for name, daten in anhaenge(roh):
        try:
            teile.append(auslesen(daten, name).get("text") or "")
        except Exception:
            continue
    return "\n".join(teile)


def akte_ablage(bh, *, ceo: list[str], luna: str):
    """BF-113: Ablage-Funktion fuer den Beleg-Abruf -- weitergeleitete CEO-Mail mit Nicht-Rechnungs-Anhaengen in die Akte."""
    from .kunden import KundenStore
    eigene = [a.strip().lower() for a in ceo if "@" in a] + ([luna.strip().lower()] if luna else [])

    def ablegen(roh: bytes, mid: str) -> dict:
        return Firmenakte(bh, KundenStore(bh)).mail_aufnehmen(roh, mid, eigene=eigene, weitergeleitet=True)
    return ablegen


def mails_pruefen(akte: Firmenakte, google, *, ceo: list[str], luna: str, tage: int = 14, gesehen: set | None = None) -> list[str]:
    """LUNAs Postfach: Mails mit LUNA in CC/BCC oder vom CEO weitergeleitete Nicht-Beleg-Mails in die Akte.
    Beleg-Mails (schon im Kassenbuch) und bereits abgelegte Mails werden uebersprungen. Rueckgabe: neue Dokument-IDs."""
    if google is None or not google.verfuegbar() or not luna:
        return []
    ceo = [a.strip().lower() for a in ceo if "@" in a]
    luna = luna.strip().lower()
    from .eingangsbelege import EingangStore, absender_echt, mail_ist_beleg, mail_text, weiterleitung
    eintraege = akte.bh.eintraege()
    bekannt = bekannte_mail_ids(eintraege) | {x.get("mail_id") for x in EingangStore._falte(eintraege).values()}
    gesehen = gesehen if gesehen is not None else set()
    r = google.mail_suchen(f"in:anywhere -in:trash -in:spam newer_than:{tage}d {{cc:{luna} bcc:{luna} from:({' OR '.join(ceo)})}}",
                           max_results=50)
    neu = []
    for m in r.get("mails", []) if r.get("ok") else []:
        mid = m.get("id", "")
        if not mid or mid in bekannt or mid in gesehen:
            continue
        gesehen.add(mid)
        roh = google.mail_roh(mid)
        if not roh.get("ok"):
            gesehen.discard(mid)
            continue
        roh = roh["roh"]
        kopf = email.message_from_bytes(roh, policy=policy.default)
        von_ceo = parseaddr(str(kopf.get("From", "")))[1].lower() in ceo
        cc = luna in " ".join(str(kopf.get(h, "")) for h in ("Cc", "Bcc", "Delivered-To", "X-Original-To")).lower()
        orig, rest, markiert = weiterleitung(roh, mail_text(roh))
        if von_ceo and markiert:
            if not absender_echt(roh, ceo):
                continue                                         # gefaelscht
            fo = eigene_forderung(f"{orig.get('betreff', '')}\n{rest}\n{anhang_texte(roh)}", eintraege)   # BF-49
            if not fo and mail_ist_beleg(orig.get("betreff", ""), rest):
                continue                                         # Beleg -> Beleg-Abruf ist zustaendig
            neu.append(akte.mail_aufnehmen(roh, mid, eigene=ceo + [luna], weitergeleitet=True, bezug=fo)["id"])
        elif cc or von_ceo:
            neu.append(akte.mail_aufnehmen(roh, mid, eigene=ceo + [luna], weitergeleitet=False)["id"])
    return neu


_GMAIL_ID = re.compile(r"[0-9a-f]{12,20}")


def akte_mails_wegsortieren(akte: Firmenakte, google) -> list[dict]:
    """CEO 2026-11-19: erledigte Akten-Mails in LUNAs Gmail als gelesen markieren und nach `LUNA/Akte/<Jahr>` verschieben
    (wie die Beleg-Mails, `eingangsbelege.mails_ablegen`). Erledigt = bei einer Firma abgelegt oder „gehoert zu keiner
    Firma“; Mails unter „Mail zuordnen“ bleiben im Posteingang (sie warten auf den CEO). Nachholend und idempotent, nur
    Gmail-Mails (keine IMAP-/All-Inkl-Kennungen); bei Fehler versucht es der naechste Lauf erneut."""
    from .eingangsbelege import MAIL_ABGELEGT, MAIL_ORDNER, _abgelegt
    if google is None or not google.verfuegbar() or not hasattr(google, "mail_ablegen"):
        return []
    eintraege = akte.bh.eintraege()
    fertig = _abgelegt(eintraege)
    docs, offen_jetzt = _falte(eintraege)
    erledigt = {d["mail_id"]: (d["id"], d.get("datum") or d["ts"]) for d in docs.values() if d.get("mail_id")}
    offen_alt = {}
    for e in eintraege:                                   # „gehoert zu keiner Firma“ ist auch erledigt
        d = e["daten"]
        if e["typ"] == "akte_mail_offen":
            offen_alt[d["id"]] = d
        elif e["typ"] == "akte_mail_zugeordnet" and not d.get("firma") and d.get("id") in offen_alt:
            m = offen_alt[d["id"]]
            if m.get("mail_id"):
                erledigt[m["mail_id"]] = (m["id"], m.get("datum") or e["ts"])
    out = []
    for mid, (did, datum) in sorted(erledigt.items()):
        if mid in fertig or not _GMAIL_ID.fullmatch(mid or ""):
            continue
        ordner = f"{MAIL_ORDNER}/Akte/{str(datum)[:4]}"
        try:
            r = google.mail_ablegen(mid, ordner)
        except Exception:
            continue
        if r.get("ok"):
            akte.bh.erfassen(MAIL_ABGELEGT, {"mail_id": mid, "ordner": ordner, "akte": did}, von="LUNA-Mail")
            out.append({"mail_id": mid, "ordner": ordner})
    return out
