"""OFC_PORTAL MP0a / E16 (CEO-Go 2026-11-30): Satzung des Fanclubs HSVInside in LUNA -- gegliederter Text mit Fassungen.

- Eine Fassung = Titel, Ausgabestand, Paragrafen (Nummer, Titel, Absaetze), Ort/Unterzeichner. Gespeichert als Ereignis
  `ofc_satzung` im Fanclub-Protokoll (NAS, nicht im Git); Freigabe als `ofc_satzung_freigabe`.
- **Freigegebene Fassungen sind unveraenderlich**; bearbeitet wird nur ein Entwurf. Gueltig ist die zuletzt freigegebene
  Fassung (Freigabe durch den CEO = Vorstandsbeschluss § 20; Ausgabestand = Datum der Freigabe, § 22).
- Erst-Import aus dem Text der bisherigen PDF (lokal extrahiert); danach ein Entwurf mit den Korrekturen aus E16
  (Online-Formular statt „GoogleForms“, einheitlicher Ausgabestand).
- PDF im HSVInside-Layout (A4 hochkant, Logo aus `fanclub/satzung/logo.png`, Farben des Logos). Keine KI am Text."""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

BLAU = (0, 64, 135)                                   # aus dem HSVInside-Logo gemessen
ROT = (226, 0, 26)
GRAU_TEXT = (70, 70, 70)
LOGO_NAME = "logo.png"


# -- Import aus PDF-Text ---------------------------------------------------------------------------------------------
_KOPF = re.compile(r"^Satzung- & Beitragsordnung des Fanclubs .*Ausgabestand:.*$")
_SEITE = re.compile(r"^Seite\s+von\s+\d+\s+\d+\s*$")
_PARA = re.compile(r"^§\s*(\d+)\s+(.+?)\s*$")
_ABSATZ = re.compile(r"^(\(\d+\)|\([a-z]\)|[a-z]\))\s*")


def _sauber(z: str) -> str:
    z = z.replace("ﬂ", "fl").replace("ﬁ", "fi").replace("\t", " ").replace(" ", " ")
    return re.sub(r"\s+", " ", z).strip()


def _datum(text: str) -> str:
    m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", text or "")
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else ""


def aus_text(text: str) -> dict:
    """Text der bisherigen Satzungs-PDF -> Fassung (ohne Inhaltsverzeichnis, Kopf-/Seitenzeilen; Absaetze neu umbrochen)."""
    zeilen = [_sauber(z) for z in (text or "").splitlines()]
    ausgabe = next((_datum(z) for z in zeilen if _KOPF.match(z)), "")
    zeilen = [z for z in zeilen if z and not _KOPF.match(z) and not _SEITE.match(z)]
    erste = [i for i, z in enumerate(zeilen) if (m := _PARA.match(z)) and m.group(1) == "1"]
    if not erste:
        return {"ok": False, "hinweis": "Kein „§ 1“ im Text gefunden."}
    start = erste[-1]                                          # das letzte „§ 1“ ist der Text, davor das Inhaltsverzeichnis
    kopf = [z for z in zeilen[:erste[0]] if not z.isdigit()]
    titel = kopf[0].rstrip(", ") if kopf else "Satzung"
    untertitel = kopf[1] if len(kopf) > 1 else ""
    paras, ort, datum_u, unterzeichner = [], "", "", ""
    rest = zeilen[start:]
    for i, z in enumerate(rest):
        if re.match(r"^[A-ZÄÖÜ][\wäöüß -]+,\s*\d{1,2}\.\d{1,2}\.\d{4}$", z) and paras:   # „Hamburg, 26.12.2025“
            ort, datum_u = z.split(",")[0].strip(), _datum(z)
            nach = [x for x in rest[i + 1:] if x and x != "Der Vorstand"]
            unterzeichner = nach[0] if nach else ""
            break
        m = _PARA.match(z)
        if m and (not paras or int(m.group(1)) == paras[-1]["nr"] + 1):
            paras.append({"nr": int(m.group(1)), "titel": m.group(2), "absaetze": []})
            continue
        if not paras:
            continue
        ab = paras[-1]["absaetze"]
        if not ab or _ABSATZ.match(z):
            ab.append(z)
        else:
            ab[-1] += ("" if re.search(r"[A-Za-zÄÖÜäöü]-$", ab[-1]) else " ") + z   # „HSV-“ + „Karten“ -> „HSV-Karten“
    for p in paras:
        p["absaetze"] = [re.sub(r"\s+([,.;:])", r"\1", a).strip() for a in p["absaetze"] if a.strip()]
    if not paras:
        return {"ok": False, "hinweis": "Keine Paragrafen erkannt."}
    return {"ok": True, "titel": titel, "untertitel": untertitel, "ausgabestand": ausgabe, "ort": ort,
            "datum_unterschrift": datum_u, "unterzeichner": unterzeichner, "paragraphen": paras}


# -- Korrekturen E16 --------------------------------------------------------------------------------------------------
_GOOGLE = re.compile(r"des\s+[Dd]igitalen\s+Mitgliedsantrags\s+via\s+„?GoogleForms“?-?Formular,?\s*anfragen", re.I)


def korrigiert(f: dict) -> tuple[dict, list[str]]:
    """E16: „GoogleForms“ -> Online-Formular des Fanclubs; Ausgabestand/Unterschrift erst bei der Freigabe (einheitlich)."""
    neu = {k: v for k, v in f.items() if k not in ("id", "ts", "von", "freigegeben_am", "status")}
    neu["paragraphen"] = [p | {"absaetze": list(p["absaetze"])} for p in f["paragraphen"]]
    hinweise = []
    for p in neu["paragraphen"]:
        for i, a in enumerate(p["absaetze"]):
            b = _GOOGLE.sub("des digitalen Mitgliedsantrags über das Online-Formular des Fanclubs anfragen", a)
            if b == a and "GoogleForms" in a:
                b = re.sub(r"via\s+„?GoogleForms“?-?Formular", "über das Online-Formular des Fanclubs", a)
            if b != a:
                p["absaetze"][i] = b
                hinweise.append(f"§ {p['nr']}: Online-Formular statt „GoogleForms“")
    neu["ausgabestand"] = neu["datum_unterschrift"] = ""
    hinweise.append("Ausgabestand und Datum der Unterschrift = Tag der Freigabe (einheitlich, § 22)")
    return neu, hinweise


# -- Speicher ---------------------------------------------------------------------------------------------------------
def fassungen(st: dict) -> list[dict]:
    return sorted((st.get("satzung") or {}).values(), key=lambda f: int(f["id"][1:]) if f["id"][1:].isdigit() else 0)


def gueltige(st: dict) -> dict | None:
    fr = [f for f in fassungen(st) if f.get("freigegeben_am")]
    return max(fr, key=lambda f: f.get("freigabe_seq", 0)) if fr else None


def entwurf(st: dict) -> dict | None:
    return next((f for f in reversed(fassungen(st)) if not f.get("freigegeben_am")), None)


def _naechste_id(st: dict) -> str:
    return "F" + str(1 + max((int(f["id"][1:]) for f in fassungen(st) if f["id"][1:].isdigit()), default=0))


_INHALT = ("titel", "untertitel", "ausgabestand", "ort", "datum_unterschrift", "unterzeichner", "paragraphen", "basis", "hinweise")


def importieren(store, daten: dict, *, von: str = "") -> dict:
    """Erst-Import: bisherige Satzung als gueltige Fassung F1 (wie unterschrieben), dazu Entwurf F2 mit den Korrekturen."""
    st = store.stand()
    if fassungen(st):
        return {"ok": False, "hinweis": "Die Satzung ist schon in LUNA – Änderungen bitte im Entwurf."}
    if not daten.get("paragraphen"):
        return {"ok": False, "hinweis": "Keine Paragrafen."}
    alt = {k: daten.get(k, "") for k in _INHALT if k not in ("basis", "hinweise")}
    store.erfassen("ofc_satzung", {"id": "F1", **alt, "basis": "", "hinweise": ["bisherige Fassung (PDF)"]}, von=von)
    store.erfassen("ofc_satzung_freigabe", {"id": "F1", "datum": alt.get("datum_unterschrift") or alt.get("ausgabestand")
                                            or date.today().isoformat(), "import": True}, von=von)
    neu, hinweise = korrigiert(alt)
    store.erfassen("ofc_satzung", {"id": "F2", **{k: neu.get(k, "") for k in _INHALT if k not in ("basis", "hinweise")},
                                   "basis": "F1", "hinweise": hinweise}, von=von)
    return {"ok": True, "gueltig": "F1", "entwurf": "F2", "korrekturen": hinweise}


def entwurf_anlegen(store, *, von: str = "") -> dict:
    st = store.stand()
    if entwurf(st):
        return {"ok": False, "hinweis": "Es gibt schon einen Entwurf."}
    g = gueltige(st)
    if not g:
        return {"ok": False, "hinweis": "Noch keine gültige Fassung."}
    fid = _naechste_id(st)
    store.erfassen("ofc_satzung", {"id": fid, **{k: g.get(k, "") for k in _INHALT if k not in ("basis", "hinweise")},
                                   "ausgabestand": "", "datum_unterschrift": "", "basis": g["id"], "hinweise": []}, von=von)
    return {"ok": True, "id": fid}


def paragraph_setzen(store, fid: str, nr: int, titel: str, absaetze: list[str], *, von: str = "") -> dict:
    """Nur im Entwurf: Titel und Absaetze eines Paragrafen aendern (Absatz leer = entfaellt)."""
    st = store.stand()
    f = (st.get("satzung") or {}).get(fid)
    if not f:
        return {"ok": False, "hinweis": "Fassung nicht gefunden."}
    if f.get("freigegeben_am"):
        return {"ok": False, "hinweis": "Freigegebene Fassungen bleiben unverändert – bitte einen Entwurf anlegen."}
    titel = _sauber(titel)[:200]
    ab = [re.sub(r"[ \t]+", " ", str(a)).strip()[:4000] for a in (absaetze or []) if str(a).strip()]
    if not titel or not ab:
        return {"ok": False, "hinweis": "Titel und mindestens ein Absatz."}
    paras = [dict(p) for p in f["paragraphen"]]
    p = next((x for x in paras if x["nr"] == nr), None)
    if not p:
        return {"ok": False, "hinweis": "Paragraf nicht gefunden."}
    if (p["titel"], p["absaetze"]) == (titel, ab):
        return {"ok": True, "geaendert": False}
    p.update(titel=titel, absaetze=ab)
    store.erfassen("ofc_satzung", {"id": fid, "paragraphen": paras}, von=von)
    return {"ok": True, "geaendert": True}


def freigeben(store, fid: str, datum: str = "", *, von: str = "") -> dict:
    """CEO-Freigabe (Vorstandsbeschluss § 20): Entwurf wird gueltig, Ausgabestand = Unterschrift = Datum."""
    st = store.stand()
    f = (st.get("satzung") or {}).get(fid)
    if not f or f.get("freigegeben_am"):
        return {"ok": False, "hinweis": "Kein offener Entwurf."}
    datum = (datum or date.today().isoformat())[:10]
    try:
        date.fromisoformat(datum)
    except ValueError:
        return {"ok": False, "hinweis": "Datum als JJJJ-MM-TT."}
    store.erfassen("ofc_satzung", {"id": fid, "ausgabestand": datum, "datum_unterschrift": datum}, von=von)
    store.erfassen("ofc_satzung_freigabe", {"id": fid, "datum": datum}, von=von)
    return {"ok": True, "id": fid, "ausgabestand": datum}


def unterschiede(alt: dict | None, neu: dict) -> list[int]:
    """Paragrafen-Nummern, die sich gegenueber der Vorlage geaendert haben."""
    a = {p["nr"]: (p["titel"], p["absaetze"]) for p in (alt or {}).get("paragraphen") or []}
    return [p["nr"] for p in neu.get("paragraphen") or [] if a.get(p["nr"]) != (p["titel"], p["absaetze"])]


def uebersicht(st: dict) -> dict:
    alle = fassungen(st)
    g, e = gueltige(st), entwurf(st)
    kurz = lambda f: {k: f.get(k) for k in ("id", "ausgabestand", "freigegeben_am", "ts", "basis", "hinweise")} | {
        "paragraphen": len(f.get("paragraphen") or [])}
    return {"ok": True, "gueltig": g, "entwurf": e,
            "entwurf_geaendert": unterschiede((st.get("satzung") or {}).get((e or {}).get("basis")), e) if e else [],
            "fassungen": [kurz(f) | {"gueltig": bool(g and f["id"] == g["id"])} for f in reversed(alle)]}


# -- PDF im HSVInside-Layout ------------------------------------------------------------------------------------------
def _de(d: str) -> str:
    return f"{d[8:10]}.{d[5:7]}.{d[:4]}" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d or "") else ""


def pdf(f: dict, logo: Path | None = None, *, schrift_dir: Path | None = None) -> bytes:
    from fpdf import FPDF
    from .beleg_pdf import DEJAVU, _latin1
    sd = Path(schrift_dir) if schrift_dir else DEJAVU
    uni = (sd / "DejaVuSans.ttf").exists() and (sd / "DejaVuSans-Bold.ttf").exists()
    T = (lambda x: str(x or "")) if uni else _latin1
    ist_entwurf = not f.get("freigegeben_am")
    stand = _de(f.get("ausgabestand", ""))
    fuss = f"Satzung- & Beitragsordnung OFC HSVInside · " + (f"Ausgabestand {stand}" if stand else "ENTWURF")
    logo = logo if logo and Path(logo).is_file() else None
    S = "DejaVu" if uni else "Helvetica"

    class _Pdf(FPDF):
        def header(self):
            b = self.w - 40
            self.set_fill_color(*BLAU); self.rect(20, 10, b / 2, 1.4, style="F")
            self.set_fill_color(*ROT); self.rect(20 + b / 2, 10, b / 2, 1.4, style="F")
            if self.page_no() > 1:
                if logo:
                    self.image(str(logo), x=self.w - 20 - 11, y=13, w=11, h=11)
                self.set_xy(20, 15); self.set_font(S, "B", 8.5); self.set_text_color(*BLAU)
                self.cell(0, 5, T("Satzung- & Beitragsordnung · HSVInside"))
            if ist_entwurf:
                self.set_xy(20, 13); self.set_font(S, "B", 8); self.set_text_color(*ROT)
                self.cell(self.w - 40 - (14 if self.page_no() > 1 else 0), 4, T("ENTWURF – noch nicht freigegeben"), align="R")
            self.set_y(30 if self.page_no() > 1 else 18)

        def footer(self):
            self.set_y(-16)
            self.set_draw_color(*BLAU); self.set_line_width(0.2); self.line(20, self.get_y(), self.w - 20, self.get_y())
            self.set_font(S, "", 7.5); self.set_text_color(*GRAU_TEXT)
            self.cell(0, 6, T(fuss), new_x="LMARGIN")
            self.cell(0, 6, T(f"Seite {self.page_no()} von {{nb}}"), align="R")

    p = _Pdf(format="A4", orientation="P")
    if uni:
        p.add_font("DejaVu", "", str(sd / "DejaVuSans.ttf")); p.add_font("DejaVu", "B", str(sd / "DejaVuSans-Bold.ttf"))
    p.set_title(T(f.get("titel") or "Satzung")); p.set_author("HSVInside"); p.set_creator("LUNA-OS")
    p.set_margins(20, 30, 20); p.set_auto_page_break(True, margin=22); p.alias_nb_pages()
    p.add_page()
    y = 18
    if logo:
        p.image(str(logo), x=(p.w - 42) / 2, y=y, w=42, h=42); y += 46
    p.set_xy(20, y); p.set_font(S, "B", 17); p.set_text_color(*BLAU)
    p.multi_cell(0, 8, T(f.get("titel") or "Satzung"), align="C", new_x="LMARGIN", new_y="NEXT")
    if f.get("untertitel"):
        p.set_font(S, "", 10.5); p.set_text_color(*GRAU_TEXT)
        p.multi_cell(0, 6, T(f["untertitel"]), align="C", new_x="LMARGIN", new_y="NEXT")
    p.ln(1); p.set_font(S, "B", 9.5); p.set_text_color(*ROT)
    p.cell(0, 6, T(f"Ausgabestand: {stand}" if stand else "Ausgabestand: wird mit der Freigabe gesetzt"), align="C",
           new_x="LMARGIN", new_y="NEXT")
    p.ln(4)
    p.set_font(S, "B", 11); p.set_text_color(*BLAU); p.cell(0, 7, T("Inhalt"), new_x="LMARGIN", new_y="NEXT")
    p.set_font(S, "", 9.5); p.set_text_color(30, 30, 30)
    paras = f.get("paragraphen") or []
    halb, sp = (len(paras) + 1) // 2, (p.w - 40) / 2
    y0 = p.get_y()
    for i, x in enumerate(paras):
        p.set_xy(20 + (sp if i >= halb else 0), y0 + (i % halb) * 5.4)
        p.cell(sp - 2, 5.4, T(f"§ {x['nr']}  {x['titel']}"))
    p.set_y(y0 + halb * 5.4 + 4)
    for x in paras:
        if p.get_y() > p.h - 50:
            p.add_page()
        p.ln(2); p.set_font(S, "B", 11.5); p.set_text_color(*BLAU)
        p.multi_cell(0, 6.5, T(f"§ {x['nr']} {x['titel']}"), new_x="LMARGIN", new_y="NEXT")
        p.set_draw_color(*ROT); p.set_line_width(0.4); p.line(20, p.get_y(), 34, p.get_y()); p.ln(1.6)
        p.set_font(S, "", 10); p.set_text_color(25, 25, 25)
        for a in x["absaetze"]:
            m = _ABSATZ.match(a)
            einr = 6 if m and re.fullmatch(r"\(?[a-z]\)", m.group(1)) else 0
            p.set_x(20 + einr)
            p.multi_cell(p.w - 40 - einr, 5.1, T(a), align="J", new_x="LMARGIN", new_y="NEXT")
            p.ln(1.2)
    p.ln(6)
    if p.get_y() > p.h - 50:
        p.add_page()
    p.set_font(S, "", 10); p.set_text_color(25, 25, 25)
    du = _de(f.get("datum_unterschrift", ""))
    p.cell(0, 6, T(f"{f.get('ort') or 'Hamburg'}, {du or '__.__.____'}"), new_x="LMARGIN", new_y="NEXT")
    p.cell(0, 6, T("Der Vorstand"), new_x="LMARGIN", new_y="NEXT"); p.ln(8)
    p.set_draw_color(*BLAU); p.line(20, p.get_y(), 90, p.get_y()); p.ln(1)
    p.set_font(S, "", 9); p.cell(0, 5, T(f.get("unterzeichner") or ""))
    return bytes(p.output())


def logo_speichern(ordner: Path, daten: bytes) -> dict:
    """Logo (PNG/JPEG) pruefen, auf hoechstens 1200 px verkleinern und als PNG ablegen; ein altes Logo wird umbenannt, nie
    geloescht."""
    import io
    from datetime import datetime
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(daten))
        im.load()
    except Exception:
        return {"ok": False, "hinweis": "Keine Bilddatei (PNG oder JPEG)."}
    if im.format not in ("PNG", "JPEG") or min(im.size) < 100:
        return {"ok": False, "hinweis": "Bitte ein PNG oder JPEG mit mindestens 100 px."}
    im = im.convert("RGBA")
    im.thumbnail((1200, 1200))
    ordner.mkdir(parents=True, exist_ok=True)
    ziel = ordner / LOGO_NAME
    if ziel.exists():
        ziel.rename(ordner / f"logo-{datetime.now().strftime('%Y%m%d-%H%M%S')}.png")
    im.save(ziel, "PNG", optimize=True)
    return {"ok": True, "groesse": list(im.size)}
