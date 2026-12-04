"""Unterlagen je Firma (UNTERLAGEN_ROADMAP U1, CEO 2026-12-04).

Aus der Firmenakte wird eine Liste aller **Einzeldateien** gebildet -- Mail-Anhaenge und hochgeladene Dokumente, ohne die
lesbare Mail-PDF und die Original-`.eml` --, getrennt nach **Richtung** (von der Firma erhalten / an die Firma gesendet)
und sortiert nach **Art** (Angebot, Info, Entwurf, Zertifikat, Vertrag, Praesentation, Rechnung, Bild, Sonstiges).

- Richtung: Mail vom CEO oder von LUNA (eigene Adressen) = gesendet, sonst erhalten. Uploads: Berichte, Konzepte,
  Leitfaeden = gesendet (eigene Dokumente), alles andere erhalten.
- Art: Regeln auf Dateiendung, Dateiname und ausgelesenem Text (`eingangsbelege.auslesen`, PDF-Text bzw. OCR) -- keine KI.
  Das Ergebnis wird je Datei (SHA-256) in `<Buchhaltung>/unterlagen_art.json` zwischengespeichert, damit nicht jedes
  Oeffnen neu ausliest. Der Zwischenspeicher enthaelt nur Hash -> Art, keinen Text.

Reine Anzeige: nichts wird veraendert oder geloescht. Abruf der Dateien ueber `/api/crm/akte/{id}/datei?i=N`.
"""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path, PurePath

ARTEN = {"angebot": "Angebot/Preisliste", "info": "Info-/Produktunterlagen", "entwurf": "Entwurf/Design",
         "zertifikat": "Zertifikat", "vertrag": "Vertrag", "praesentation": "Präsentation", "rechnung": "Rechnung",
         "bild": "Bild/Foto", "sonstiges": "Sonstiges"}
RICHTUNGEN = {"erhalten": "Erhalten", "gesendet": "Gesendet"}

_GRAFIK = {".ai", ".psd", ".eps", ".svg", ".indd", ".sketch", ".fig", ".cdr"}
_FOLIEN = {".ppt", ".pptx", ".key", ".odp"}
_BILD = {".jpg", ".jpeg", ".png", ".heic", ".webp", ".tif", ".tiff", ".gif"}
_EIGENE_UPLOADS = {"bericht", "konzept", "leitfaden"}          # Firmenakte-Arten, die wir selbst erstellen

# Reihenfolge = Vorrang. Name: Dateiname ohne Endung; Text: Anfang des ausgelesenen Inhalts.
_NAME = [
    ("rechnung", r"rechnung|invoice|quittung|receipt"),
    ("angebot", r"angebot|offerte?|quote|quotation|kostenvoranschlag|preisliste|preis_?(?:ue|ü)bersicht|price_?list"),
    ("vertrag", r"vertrag|vereinbarung|contract|agreement|\bnda\b|\bagb\b"),
    ("zertifikat", r"zertifikat|certificate|oeko_?tex|zertifizierung"),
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
    from .eingangsbelege import _RECHNUNG_KENNUNG, anhang_ist_rechnung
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


def unterlagen(docs: list[dict], *, basis: Path, eigene: list[str], speicher: ArtSpeicher | None = None,
               lesen=None) -> dict:
    """Akten-Dokumente einer Firma -> {"erhalten": [...], "gesendet": [...]} je Datei, neueste zuerst.
    `lesen(daten, name) -> {text}` ist austauschbar (Tests); Standard `eingangsbelege.auslesen`."""
    if lesen is None:
        from .eingangsbelege import auslesen as lesen
    bekannt = speicher.laden() if speicher else {}
    neu, out = {}, {"erhalten": [], "gesendet": []}
    for doc in docs:
        r = richtung(doc, eigene)
        for i, d in einzeldateien(doc):
            name = str(d.get("name") or PurePath(d.get("pfad", "")).name)
            sha = d.get("sha256") or ""
            art = bekannt.get(sha) or neu.get(sha)
            if not art:
                text = ""
                if PurePath(name).suffix.lower() not in _GRAFIK | _FOLIEN:
                    try:
                        text = (lesen((Path(basis) / d["pfad"]).read_bytes(), name) or {}).get("text") or ""
                    except Exception:
                        text = ""
                art = art_erkennen(name, text)
                if sha:
                    neu[sha] = art
            out[r].append({"id": doc["id"], "i": i, "name": name, "art": art, "datum": doc.get("datum") or "",
                           "titel": doc.get("titel") or "", "quelle": doc.get("quelle") or "",
                           "von": doc.get("mail_von") or ""})
    if speicher:
        speicher.speichern(neu)
    for liste in out.values():
        liste.sort(key=lambda x: (x["datum"], x["name"]), reverse=True)
    return out
