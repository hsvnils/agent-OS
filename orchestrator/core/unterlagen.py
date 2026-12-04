"""Unterlagen je Firma (UNTERLAGEN_ROADMAP U1, CEO 2026-12-04).

Aus der Firmenakte wird eine Liste aller **Einzeldateien** gebildet -- Mail-Anhaenge und hochgeladene Dokumente, ohne die
lesbare Mail-PDF und die Original-`.eml` --, getrennt nach **Richtung** (von der Firma erhalten / an die Firma gesendet)
und sortiert nach **Art** (Angebot, Info, Entwurf, Zertifikat, Vertrag, Praesentation, Rechnung, Bild, Sonstiges).

- Richtung: Mail vom CEO oder von LUNA (eigene Adressen) = gesendet, sonst erhalten. Uploads: Berichte, Konzepte,
  Leitfaeden = gesendet (eigene Dokumente), alles andere erhalten.
- Art: Regeln auf Dateiendung, Dateiname und ausgelesenem Text (`eingangsbelege.auslesen`, PDF-Text bzw. OCR) -- keine KI.
  Das Ergebnis wird je Datei (SHA-256) in `<Buchhaltung>/unterlagen_art.json` zwischengespeichert, damit nicht jedes
  Oeffnen neu ausliest. Der Zwischenspeicher enthaelt nur Hash -> Art, keinen Text.
- BF-112: Hochgeladene Dokumente behalten die beim Hochladen gewaehlte Art (Anwalt/Schreiben -> Schreiben, Bericht/Konzept/
  Leitfaden/Notiz -> Bericht, Vertrag -> Vertrag); nur „Sonstiges“ wird erkannt.
- BF-111: Beim Abruf wird nur schnell gelesen (Endung, Name, eingebetteter PDF-Text) -- keine Texterkennung, die auf der NAS
  Minuten dauert. Bleibt eine Datei ohne Treffer und braucht OCR (Scan-PDF, Foto), steht sie vorlaeufig unter „Wird
  erkannt“ (PDF) bzw. „Bild/Foto“ und wird von einem einzelnen Hintergrund-Faden (`Nachleser`) mit OCR nachgelesen; die
  endgueltige Art erscheint beim naechsten Oeffnen.

U2: Unter „Gesendet“ stehen zusaetzlich versendete Angebote, festgeschriebene Rechnungen und Mahnungen der Firma
(`gesendete_belege`, Link auf den PDF-Endpunkt; nur fuer Nutzer mit Recht auf Angebote bzw. Rechnungen).

U3: Art, Richtung und Ausblenden je Datei korrigierbar (Ereignis `unterlage_korrigiert`, Schluessel Dokument-ID + Index,
letzte Korrektur je Feld gilt, Verlauf bleibt in der Kette). Nachholen: Anhaenge alter Akten-Mails aus der gespeicherten
`.eml` als Einzeldateien ablegen (`nachhol_plan` = Trockenlauf, `nachholen` nur nach CEO-Go), idempotent ueber SHA-256.

Anzeige ansonsten: nichts wird veraendert oder geloescht. Abruf der Dateien ueber `/api/crm/akte/{id}/datei?i=N`.
"""
from __future__ import annotations

import json
import queue
import re
import threading
from pathlib import Path, PurePath

ARTEN = {"angebot": "Angebot/Preisliste", "info": "Info-/Produktunterlagen", "entwurf": "Entwurf/Design",
         "zertifikat": "Zertifikat", "vertrag": "Vertrag", "praesentation": "Präsentation", "rechnung": "Rechnung",
         "mahnung": "Mahnung/Zahlungserinnerung", "schreiben": "Schreiben/Korrespondenz", "bericht": "Bericht/Konzept", "bild": "Bild/Foto", "sonstiges": "Sonstiges",
         "offen": "Wird erkannt …"}
RICHTUNGEN = {"erhalten": "Erhalten", "gesendet": "Gesendet"}

_GRAFIK = {".ai", ".psd", ".eps", ".svg", ".indd", ".sketch", ".fig", ".cdr"}
_FOLIEN = {".ppt", ".pptx", ".key", ".odp"}
_BILD = {".jpg", ".jpeg", ".png", ".heic", ".webp", ".tif", ".tiff", ".gif"}
_EIGENE_UPLOADS = {"bericht", "konzept", "leitfaden"}          # Firmenakte-Arten, die wir selbst erstellen
# BF-112: Beim Hochladen gewaehlte Firmenakte-Art geht vor dem Text (ein Anwaltsschreiben nennt oft Rechnungsnummer + Betrag)
_UPLOAD_ART = {"anwalt": "schreiben", "schreiben": "schreiben", "vertrag": "vertrag", "bericht": "bericht",
               "konzept": "bericht", "leitfaden": "bericht", "notiz": "bericht"}

# Reihenfolge = Vorrang. Name: Dateiname ohne Endung; Text: Anfang des ausgelesenen Inhalts.
_NAME = [
    ("rechnung", r"rechnung|invoice|quittung|receipt"),
    ("angebot", r"angebot|offerte?|quote|quotation|kostenvoranschlag|preisliste|preis_?(?:ue|ü)bersicht|price_?list"),
    ("vertrag", r"vertrag|vereinbarung|contract|agreement|\bnda\b|\bagb\b"),
    ("zertifikat", r"zertifikat|certificate|oeko_?tex|zertifizierung"),
    ("bericht", r"bericht|report|konzept|protokoll"),
    ("schreiben", r"anwalt|kanzlei|mahnung|schreiben|letter|brief(?!ing)"),
    ("entwurf", r"entwurf|dessin|mock_?up|layout|design|draft|korrektur|proof|scribble|visual"),
    ("praesentation", r"pr(?:ae|ä)sentation|presentation|pitch|deck|slides"),
    ("info", r"mediadaten|media_?kit|datenblatt|data_?sheet|katalog|catalog|brosch|flyer|info|produkt_?(?:info|blatt|beschreibung)|merkblatt|"
             r"leitfaden|guideline|briefing|exposee|expos(?:e|é)|steckbrief"),
]
_TEXT = [
    ("angebot", r"\bangebot\b|\bangebots|kostenvoranschlag|\bpreisliste\b|preis(?:ue|ü)bersicht|\bquotation\b|\boffer\b"),
    ("vertrag", r"\bvertrag\b|\bvertragspartner|\bvereinbarung\b|\bcontract\b|\bagreement\b"),
    ("zertifikat", r"\bzertifikat\b|\bcertificate\b|\bzertifizierung\b|\bzertifiziert\b"),
    ("entwurf", r"\bentwurf\b|\bentwurfs|\bdessin\b|\bmock-?up\b|\blayout\b|\bdraft\b"),
    ("praesentation", r"\bpr(?:ae|ä)sentation\b|\bpresentation\b"),
    ("info", r"produktinformation|\bdatenblatt\b|\bdata sheet\b|\bmediadaten\b|\bmedia kit\b|\bkatalog\b|\bbrosch|"
             r"\bmerkblatt\b|\bleitfaden\b|\bbriefing\b|\bfactsheet\b|\bportfolio\b"),
]
_NAME_RX = [(a, re.compile(r, re.I)) for a, r in _NAME]
_TEXT_RX = [(a, re.compile(r, re.I)) for a, r in _TEXT]


def art_erkennen(name: str, text: str | None) -> str:
    """Art einer Datei aus Endung, Name und Text. Ohne Treffer: Bild bei Bildern, sonst Sonstiges."""
    from .eingangsbelege import _RECHNUNG_KENNUNG, anhang_ist_rechnung, ist_schreiben
    p = PurePath(str(name or ""))
    endung, stamm = p.suffix.lower(), p.stem.replace("-", "_").replace(" ", "_")
    if endung in _GRAFIK:
        return "entwurf"
    if endung in _FOLIEN:
        return "praesentation"
    for art, rx in _NAME_RX:
        if rx.search(stamm):
            return art
    t = str(text or "").strip()
    if t:
        kopf = t[:3000]
        rechnung = anhang_ist_rechnung({"text": t})
        if rechnung and (_RECHNUNG_KENNUNG.search(t) or not _TEXT_RX[0][1].search(kopf)):
            return "rechnung"
        if ist_schreiben(t):                                          # BF-113: Mahnung, Anwaltsschreiben
            return "schreiben"
        for art, rx in _TEXT_RX:
            if rx.search(kopf):
                return art
    return "bild" if endung in _BILD else "sonstiges"


def _adresse(a: str) -> str:
    m = re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", str(a or ""))
    return m.group(0).lower() if m else ""


def richtung(doc: dict, eigene: list[str]) -> str:
    """gesendet, wenn die Mail vom CEO/LUNA stammt (gleiche Adresse oder eigene Firmen-Domain), sonst erhalten."""
    from .firmenakte import FREEMAIL, _domain
    if doc.get("quelle") != "mail":
        return "gesendet" if doc.get("art") in _EIGENE_UPLOADS else "erhalten"
    von = _adresse(doc.get("mail_von") or "")
    eig = [_adresse(x) for x in eigene if _adresse(x)]
    if von and (von in eig or any(_domain(x) not in FREEMAIL and von.endswith("@" + _domain(x)) for x in eig)):
        return "gesendet"
    return "erhalten"


def einzeldateien(doc: dict) -> list[tuple[int, dict]]:
    """(Index, Datei) ohne Mail-PDF (erste Datei einer Mail) und ohne `.eml`."""
    out = []
    for i, d in enumerate(doc.get("dateien") or []):
        name = str(d.get("name") or d.get("pfad") or "")
        if name.lower().endswith(".eml"):
            continue
        if doc.get("quelle") == "mail" and i == 0:
            continue
        out.append((i, d))
    return out


class ArtSpeicher:
    """Zwischenspeicher SHA-256 -> Art (nur Ableitung, kein Inhalt)."""
    _sperre = threading.Lock()

    def __init__(self, pfad: Path):
        self.pfad = Path(pfad)

    def laden(self) -> dict:
        try:
            return json.loads(self.pfad.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def speichern(self, neu: dict) -> None:
        if not neu:
            return
        with self._sperre:
            alt = self.laden()
            alt.update(neu)
            tmp = self.pfad.with_suffix(".tmp")
            tmp.write_text(json.dumps(alt, ensure_ascii=False, sort_keys=True), encoding="utf-8")
            tmp.replace(self.pfad)


def _voll_lesen(daten: bytes, name: str) -> dict:
    from .eingangsbelege import auslesen
    return auslesen(daten, name)


def _schnell_lesen(daten: bytes, name: str) -> dict:
    from .eingangsbelege import auslesen
    return auslesen(daten, name, ocr=False)


class Nachleser:
    """Ein Hintergrund-Faden, der Dateien mit OCR nachliest und die Art in den Zwischenspeicher schreibt (BF-111).
    Immer nur eine Datei zugleich (schont die NAS); jede Datei steht hoechstens einmal in der Schlange."""

    def __init__(self, lesen=_voll_lesen):
        self.lesen = lesen
        self._schlange: queue.Queue = queue.Queue()
        self._offen: set[str] = set()
        self._sperre = threading.Lock()
        self._faden: threading.Thread | None = None

    def einreihen(self, sha: str, pfad: Path, name: str, speicher: ArtSpeicher) -> None:
        with self._sperre:
            if not sha or sha in self._offen:
                return
            self._offen.add(sha)
            self._schlange.put((sha, Path(pfad), name, speicher))
            if self._faden is None or not self._faden.is_alive():
                self._faden = threading.Thread(target=self._lauf, name="unterlagen-ocr", daemon=True)
                self._faden.start()

    def eins(self, sha: str, pfad: Path, name: str, speicher: ArtSpeicher) -> str:
        try:
            text = (self.lesen(pfad.read_bytes(), name) or {}).get("text") or ""
        except Exception:
            text = ""
        art = art_erkennen(name, text)
        speicher.speichern({sha: art})
        return art

    def _lauf(self) -> None:
        while True:
            try:
                auftrag = self._schlange.get(timeout=30)
            except queue.Empty:
                with self._sperre:
                    if self._schlange.empty():
                        self._faden = None
                        return
                continue
            try:
                self.eins(*auftrag)
            finally:
                with self._sperre:
                    self._offen.discard(auftrag[0])

    def leer(self, timeout: float = 30) -> bool:
        """Fuer Tests: wartet, bis die Schlange abgearbeitet ist."""
        import time
        ende = time.monotonic() + timeout
        while time.monotonic() < ende:
            with self._sperre:
                if not self._offen:
                    return True
            time.sleep(0.02)
        return False


NACHLESER = Nachleser()


def gesendete_belege(eintraege: list[dict], firmen: dict, firma: str, *, apps: list[str] | None = None) -> list[dict]:
    """U2: eigene Belege, die an die Firma gingen -- Angebote (versendet, abgelegtes PDF), festgeschriebene Rechnungen,
    Mahnungen/Zahlungserinnerungen mit PDF. Nur Verweise auf die vorhandenen PDF-Endpunkte; Zuordnung ueber die
    Firmennummer des Belegs (auch alte K-/L-/P-Nummern). `apps`: nur Bereiche, die der Nutzer sehen darf (None = alle)."""
    from .angebote import AngebotStore
    from .kunden import KundenStore
    from .mahnungen import MahnStore
    from .rechnungen import RechnungStore
    darf = lambda a: apps is None or a in apps
    passt = lambda nr: bool(nr) and KundenStore.haupt(firmen, nr) == firma
    tag = lambda *w: str(next((x for x in w if x), ""))[:10]
    out = []
    if darf("angebote"):
        for nr, a in AngebotStore._falte(eintraege).items():
            if passt(a.get("firma")) and a.get("versendet_am") and a.get("pdfs"):
                out.append({"name": f"Angebot_{nr}.pdf", "art": "angebot", "datum": tag(a.get("versendet_am")),
                            "titel": a.get("titel") or "", "quelle": "angebot", "nummer": nr,
                            "an": (a.get("versendet_mail") or {}).get("an", ""), "url": f"/api/crm/angebote/{nr}/pdf?archiv=1"})
    if darf("rechnungen"):
        for nr, r in RechnungStore._falte(eintraege)[1].items():
            if passt(r.get("firma")) and r.get("belege"):
                out.append({"name": f"Rechnung_{nr}.pdf", "art": "rechnung",
                            "datum": tag(r.get("versendet_am"), r.get("rechnungsdatum"), r.get("datum"), r.get("festgeschrieben_am")),
                            "titel": (r.get("titel") or "") + (" (storniert)" if r.get("status") == "storniert" else ""),
                            "quelle": "rechnung", "nummer": nr, "an": (r.get("versendet_mail") or {}).get("an", ""),
                            "url": f"/api/finanzen/rechnungen/{nr}/pdf"})
        for nr, m in MahnStore._falte(eintraege).items():
            if passt(m.get("firma")) and m.get("belege"):
                wort = "Zahlungserinnerung" if m.get("erinnerung") or m.get("stufe") == 0 else "Mahnung"
                out.append({"name": f"{wort}_{nr}.pdf", "art": "mahnung", "datum": tag(m.get("versendet_am"), m.get("datum")),
                            "titel": f"zu {m.get('rechnung')}" if m.get("rechnung") else "", "quelle": "mahnung", "nummer": nr,
                            "an": (m.get("mail") or {}).get("an", ""), "url": f"/api/finanzen/mahnungen/{nr}/pdf"})
    return out


KORREKTUR = "unterlage_korrigiert"


def korrekturen(eintraege: list[dict]) -> dict[str, dict]:
    """U3: „<Dokument-ID>:<Index>“ -> {art?, richtung?, ausgeblendet?}; je Feld gilt die letzte Korrektur."""
    out: dict[str, dict] = {}
    for e in eintraege:
        if e["typ"] == KORREKTUR:
            d = e["daten"]
            out.setdefault(f"{d['id']}:{d['i']}", {}).update({k: d[k] for k in ("art", "richtung", "ausgeblendet") if k in d})
    return out


def korrigieren(bh, did: str, i: int, *, art: str | None = None, richtung: str | None = None,
                ausgeblendet: bool | None = None, von: str = "") -> dict:
    """U3: Korrektur einer Akten-Datei protokollieren (additiv, nichts wird geaendert oder geloescht)."""
    from .firmenakte import _falte as akte_falte
    docs, offen = akte_falte(bh.eintraege())
    doc = docs.get(did) or offen.get(did)
    if not doc:
        raise KeyError(did)
    if int(i) not in {k for k, _ in einzeldateien(doc)}:
        raise ValueError("Diese Datei gibt es in dem Dokument nicht.")
    daten: dict = {"id": did, "i": int(i)}
    if art is not None:
        if art not in ARTEN or art == "offen":
            raise ValueError(f"Unbekannte Art: {art}")
        daten["art"] = art
    if richtung is not None:
        if richtung not in RICHTUNGEN:
            raise ValueError(f"Unbekannte Richtung: {richtung}")
        daten["richtung"] = richtung
    if ausgeblendet is not None:
        daten["ausgeblendet"] = bool(ausgeblendet)
    if len(daten) == 2:
        raise ValueError("Nichts zu korrigieren.")
    bh.erfassen(KORREKTUR, daten, von=von)
    return daten


def nachhol_plan(bh) -> list[dict]:
    """U3 Trockenlauf: je Akten-Mail die Anhaenge, die in der gespeicherten `.eml` stecken, aber bei dieser Firma noch nicht
    als Einzeldatei liegen (gleiche Regeln wie beim Eingang: Signatur-/Logo-Bilder entfallen; dieselbe Datei aus mehreren
    Mails nur einmal, an der neuesten Mail). Liest nur."""
    import hashlib
    from .firmenakte import _falte as akte_falte, mail_anhaenge
    docs, offen = akte_falte(bh.eintraege())
    plan = []
    # je Firma (bzw. je wartender Mail) jede Datei nur einmal: schon abgelegte und schon geplante Hashes zaehlen
    schon: dict[str, set] = {}
    for d in list(docs.values()) + list(offen.values()):
        schon.setdefault(d.get("firma") or d["id"], set()).update(x.get("sha256") for x in d.get("dateien") or [])
    for d in sorted(list(docs.values()) + list(offen.values()), key=lambda x: (x.get("datum") or "", x.get("ts") or ""), reverse=True):
        dateien = d.get("dateien") or []
        eml = next((x for x in reversed(dateien) if str(x.get("name") or x.get("pfad") or "").lower().endswith(".eml")), None)
        if d.get("quelle") != "mail" or not eml:
            continue
        try:
            roh = (Path(bh.dir) / eml["pfad"]).read_bytes()
        except OSError:
            plan.append({"id": d["id"], "firma": d.get("firma", ""), "titel": d.get("titel", ""), "datum": d.get("datum", ""),
                         "neu": [], "fehler": "Original (.eml) nicht lesbar"})
            continue
        bekannt = schon[d.get("firma") or d["id"]]
        neu, shas = [], []
        for n, daten in mail_anhaenge(roh):
            h = hashlib.sha256(daten).hexdigest()
            if h not in bekannt:
                bekannt.add(h)
                neu.append(n)
                shas.append(h)
        if neu:
            plan.append({"id": d["id"], "firma": d.get("firma", ""), "titel": d.get("titel", ""), "datum": d.get("datum", ""),
                         "neu": neu, "sha256": shas})
    return sorted(plan, key=lambda x: (x["firma"], x["datum"]))


def nachholen(akte, *, von: str = "U3-Nachholen") -> list[dict]:
    """U3 produktiv (nur nach CEO-Go): Anhaenge laut `nachhol_plan` ablegen; idempotent (bekannte SHA-256 bleiben)."""
    from .firmenakte import _falte as akte_falte
    out = []
    for p in nachhol_plan(akte.bh):
        if p.get("fehler"):
            continue
        docs, offen = akte_falte(akte.bh.eintraege())
        d = docs.get(p["id"]) or offen.get(p["id"])
        eml = next(x for x in reversed(d["dateien"]) if str(x.get("name") or x.get("pfad") or "").lower().endswith(".eml"))
        namen = akte.anhaenge_nachtragen(p["id"], (Path(akte.bh.dir) / eml["pfad"]).read_bytes(), von=von, nur=set(p["sha256"]))
        out.append({"id": p["id"], "firma": p["firma"], "abgelegt": namen})
    return out


def unterlagen(docs: list[dict], *, basis: Path, eigene: list[str], speicher: ArtSpeicher | None = None,
               lesen=None, nachleser: Nachleser | None = None, gesendet: list[dict] | None = None,
               korr: dict | None = None) -> dict:
    """Akten-Dokumente einer Firma -> {"erhalten": [...], "gesendet": [...]} je Datei, neueste zuerst.
    `lesen(daten, name) -> {text, text_quelle}` ist austauschbar (Tests); Standard: schnell, ohne OCR. Liefert der schnelle
    Lauf `text_quelle == "ohne-ocr"` und keinen Treffer, wird die Datei dem `nachleser` (Standard `NACHLESER`) gegeben."""
    if lesen is None:
        lesen = _schnell_lesen
    if nachleser is None:
        nachleser = NACHLESER
    bekannt = speicher.laden() if speicher else {}
    neu, out = {}, {"erhalten": [], "gesendet": [], "ausgeblendet": []}
    korr = korr or {}
    for doc in docs:
        r0 = richtung(doc, eigene)
        for i, d in einzeldateien(doc):
            k = korr.get(f"{doc['id']}:{i}") or {}
            r = k.get("richtung") or r0
            name = str(d.get("name") or PurePath(d.get("pfad", "")).name)
            sha = d.get("sha256") or ""
            art = _UPLOAD_ART.get(doc.get("art")) if doc.get("quelle") != "mail" else None
            art = art or bekannt.get(sha) or neu.get(sha)
            if not art:
                gelesen: dict = {}
                if PurePath(name).suffix.lower() not in _GRAFIK | _FOLIEN:
                    try:
                        gelesen = lesen((Path(basis) / d["pfad"]).read_bytes(), name) or {}
                    except Exception:
                        gelesen = {}
                art = art_erkennen(name, gelesen.get("text") or "")
                if gelesen.get("text_quelle") == "ohne-ocr" and art in ("sonstiges", "bild"):
                    if speicher and sha:                              # vorlaeufig; OCR im Hintergrund, nicht merken
                        nachleser.einreihen(sha, Path(basis) / d["pfad"], name, speicher)
                    art = "bild" if art == "bild" else "offen"
                elif sha:
                    neu[sha] = art
            if k.get("art"):
                art = k["art"]                                        # U3: Korrektur schlaegt Erkennung
            eintrag = {"id": doc["id"], "i": i, "name": name, "art": art, "datum": doc.get("datum") or "",
                       "titel": doc.get("titel") or "", "quelle": doc.get("quelle") or "", "von": doc.get("mail_von") or "",
                       "richtung": r, "korrigiert": bool(k)}
            out["ausgeblendet" if k.get("ausgeblendet") else r].append(eintrag)
    if speicher:
        speicher.speichern(neu)
    out["gesendet"] += list(gesendet or [])                        # U2: eigene Belege aus den Fach-Stores
    for liste in out.values():
        liste.sort(key=lambda x: (x["datum"], x["name"]), reverse=True)
    return out
