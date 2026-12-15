"""VERTRAGSWERK V4 (CEO-Go 2026-12-15): AGB am Angebot und an der Auftragsbestaetigung.

- Nur die **gepruefte** AGB-Version (`VertragStore.in_kraft("agb")`) geht an Kunden; ohne gepruefte Version: kein Verweis,
  kein Anhang (Grundsatz des Vertragswerks).
- Verweis im Beleg: „Es gelten unsere Allgemeinen Geschaeftsbedingungen (Stand TT.MM.JJJJ), die diesem Angebot beiliegen.“
- Anhang beim Senden: die AGB als eigenes PDF (A4 hochkant, Hanserautisch-Kopf), Platzhalter aus den Firmendaten.
- Festschreiben: beim (ersten) Senden wird die Version am Beleg gespeichert; erneutes Senden und die AB nutzen dieselbe.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

BELEG_TEXT = {"angebot": "diesem Angebot", "auftrag": "dieser Auftragsbestätigung"}


def werte(firmendaten: dict) -> dict:
    fd = firmendaten or {}
    name = " ".join(x for x in (fd.get("firma"), fd.get("zusatz")) if x) or fd.get("inhaber") or "der Auftragnehmer"
    return {"Auftragnehmer": name, "Gerichtsstand": fd.get("gerichtsstand") or fd.get("ort") or "der Sitz des Auftragnehmers"}


def _fuellen(text: str, w: dict) -> str:
    """In einem Durchgang -- Klammern in eingesetzten Werten werden nicht noch einmal ersetzt."""
    from .vertraege import PLATZHALTER
    return PLATZHALTER.sub(lambda m: str(w.get(m.group(1), m.group(0))), text)


def stand_de(iso: str) -> str:
    try:
        return date.fromisoformat(str(iso)[:10]).strftime("%d.%m.%Y")
    except ValueError:
        return ""


def aktuell(vs) -> dict | None:
    """Gepruefte AGB-Version zum Festschreiben -> {version, stand, titel} oder None."""
    try:
        v = vs.in_kraft("agb")
    except KeyError:
        return None
    if not v:
        return None
    return {"version": int(v["version"]), "stand": str(v.get("datum") or v.get("angelegt") or "")[:10], "titel": v["titel"]}


def fassung(vs, agb: dict | None) -> dict | None:
    """Die festgeschriebene Version mit Paragraphen (fuer das PDF). Geprueft war sie beim Festschreiben (`aktuell`);
    sie bleibt auch abrufbar, wenn sie spaeter ausser Kraft gesetzt wird -- Versionen aendern sich nie."""
    if not agb:
        return None
    return next((x for x in vs.vorlage("agb")["versionen"] if int(x["version"]) == int(agb["version"])), None)


def verweis(agb: dict | None, beleg: str = "angebot") -> str:
    if not agb or not agb.get("stand"):
        return ""
    return (f"Es gelten unsere Allgemeinen Geschäftsbedingungen (Stand {stand_de(agb['stand'])}), "
            f"die {BELEG_TEXT.get(beleg, 'diesem Beleg')} beiliegen.")


def anzeige(agb: dict | None) -> str:
    """Fuer das Belegblatt: „Stand 07.12.2026 (Version 2)“."""
    return f"Stand {stand_de(agb['stand'])} (Version {agb['version']})" if agb else ""


def anhang(vs, agb: dict | None, firmendaten: dict, logo: Path | None = None) -> list[tuple[str, bytes, str]]:
    """Mail-Anhang zur festgeschriebenen Version -> [] oder [(Dateiname, PDF, Typ)]. Fehlt die Version, wird nicht
    gesendet (sonst verweist der Beleg auf eine Beilage, die nicht dabei ist)."""
    if not agb:
        return []
    v = fassung(vs, agb)
    if not v:
        raise ValueError(f"AGB Version {agb['version']} nicht gefunden -- bitte im Vertragswerk pruefen.")
    return [(dateiname(agb), pdf(v, agb, firmendaten, logo), "application/pdf")]


def dateiname(agb: dict) -> str:
    return f"AGB_Hanserautisch_Stand_{stand_de(agb['stand']).replace('.', '-')}.pdf"


def pdf(v: dict, agb: dict, firmendaten: dict, logo: Path | None = None) -> bytes:
    """AGB als PDF: Kopf wie Angebot/Rechnung, Titel, Stand, Paragraphen; Fuss mit Stand und Seitenzahl."""
    w, stand = werte(firmendaten), stand_de(agb["stand"])
    return paragraphen_pdf(v, w, firmendaten, logo=logo, titel=v.get("titel") or "Allgemeine Geschäftsbedingungen",
                           unterzeile=f"Stand: {stand} · {w['Auftragnehmer']}",
                           fuss=f"Allgemeine Geschäftsbedingungen · Stand {stand}")


def paragraphen_pdf(v: dict, w: dict, firmendaten: dict, *, titel: str, unterzeile: str, fuss: str, logo: Path | None = None,
                    unterschriften: list[tuple[str, str]] | None = None) -> bytes:
    """Gemeinsam fuer AGB (V4) und Vertrag (V3). `unterschriften` = [(Zeile unter dem Strich, Partei)] nebeneinander."""
    from fpdf import FPDF
    from .beleg_pdf import DEJAVU, _latin1, absender_zeile, hanserautisch_kopf
    uni = (DEJAVU / "DejaVuSans.ttf").exists() and (DEJAVU / "DejaVuSans-Bold.ttf").exists()
    T = (lambda x: str(x or "")) if uni else _latin1

    class _Pdf(FPDF):
        def footer(self):
            self.set_y(-13)
            self.set_font(S, size=7)
            self.set_text_color(120, 120, 120)
            self.cell(0, 4, T(f"{fuss} · Seite {self.page_no()}/{{nb}}"), align="C")

    p = _Pdf(format="A4")                                   # hochkant (CEO 2026-10-08)
    S = "Helvetica"
    if uni:
        p.add_font("DejaVu", "", str(DEJAVU / "DejaVuSans.ttf"))
        p.add_font("DejaVu", "B", str(DEJAVU / "DejaVuSans-Bold.ttf"))
        S = "DejaVu"
    p.set_margins(18, 14, 18)
    p.set_auto_page_break(True, margin=18)
    p.alias_nb_pages()
    p.add_page()
    y = hanserautisch_kopf(p, logo=logo if logo and Path(logo).exists() else None, x=18, y=12, logo_breite=50)
    p.set_xy(18, y + 4)
    p.set_font(S, "", 6.8)
    p.set_text_color(136, 136, 136)
    p.cell(0, 3.2, T(absender_zeile(firmendaten or {})), new_x="LMARGIN", new_y="NEXT")
    p.ln(4)
    p.set_text_color(0, 64, 135)
    p.set_font(S, "B", 15)
    p.multi_cell(0, 7, T(titel), align="L", new_x="LMARGIN", new_y="NEXT")
    p.set_text_color(40, 40, 40)
    p.set_font(S, "", 9)
    p.multi_cell(0, 5, T(unterzeile), new_x="LMARGIN", new_y="NEXT")
    p.ln(2)
    for par in v.get("paragraphen") or []:
        if p.get_y() > 262:
            p.add_page()
        p.set_font(S, "B", 9.5)
        p.multi_cell(0, 5, T(_fuellen(par.get("titel", ""), w)), new_x="LMARGIN", new_y="NEXT")
        p.set_font(S, "", 9)
        p.multi_cell(0, 4.5, T(_fuellen(par.get("text", ""), w)), new_x="LMARGIN", new_y="NEXT")
        p.ln(1.2)
    if unterschriften:
        if p.get_y() > 235:                                 # Block nie trennen
            p.add_page()
        y, breite = p.get_y() + 22, 80
        p.set_draw_color(60, 60, 60)
        for i, (name, partei) in enumerate(unterschriften):
            x = 18 + i * (breite + 14)
            p.line(x, y, x + breite, y)
            p.set_xy(x, y + 1.5)
            p.set_font(S, "", 8)
            p.multi_cell(breite, 4, T("Ort, Datum, Unterschrift"), align="L", new_x="LEFT", new_y="NEXT")
            p.set_font(S, "B", 8.5)
            p.multi_cell(breite, 4.4, T(partei), align="L", new_x="LEFT", new_y="NEXT")
            p.set_font(S, "", 8.5)
            p.multi_cell(breite, 4.4, T(name), align="L", new_x="LEFT", new_y="NEXT")
    return bytes(p.output())
