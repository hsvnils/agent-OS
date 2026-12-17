"""EUeR wie in WISO Steuer: gleiche Seiten, Feldnamen und Reihenfolge wie dort, damit der CEO Feld fuer Feld uebertragen kann.

Quelle der Bezeichnungen: Bildschirmfotos des CEO aus WISO Steuer (Web, 2026-12-17, Steuerjahr 2025), am selben Tag mit der Ausgabe fuer 2026 abgeglichen. Nur gelesen und gefaltet;
die Zahlen sind dieselben wie in `Finanzen.euer`. Jede Buchung bekommt ein Standardfeld (Kategorie + Text). Der CEO kann eine Buchung in ein
anderes Feld legen: additives Ereignis `wiso_feld` in der Hash-Kette, der letzte Eintrag gilt. Das aendert die Kategorie ueberall in der EUeR
mit (WISO-Sicht, amtliche Zeilen, Export), aber **nie einen Betrag** -- Felder mit anderer Rechenregel (Abschreibung, Bewirtung 70 %,
Privatanteil) sind deshalb gesperrt.
"""
from __future__ import annotations

import re
from datetime import date

EREIGNIS = "wiso_feld"

# key -> (Feldname in WISO, Kategorie bei Umsortierung)
FELDER = {
    "waren": ("Waren, Rohstoffe und Hilfsmittel einschließlich der Nebenkosten", "wareneinkauf"),
    "fremd": ("Bezogene Fremdleistungen", "fremdleistungen"),
    "afa": ("AfA auf bewegliche Wirtschaftsgüter (ohne Kraftfahrzeuge)", ""),
    "gwg": ("Sofortabschreibungen auf geringwertige Wirtschaftsgüter", "gwg"),
    "kfz": ("Sonstige tatsächliche Fahrzeugkosten (ohne AfA und Schuldzinsen)", "fahrzeug"),
    "oepnv": ("Fahrtkosten für öffentliche und andere Verkehrsmittel (ohne Wege zwischen Wohnung und Betriebsstätte)", "fahrzeug"),
    "telefon": ("Internet und Telefon", "telekommunikation"),
    "porto": ("Porto", "buero"),
    "buero": ("Bürobedarf und sonstige Arbeitsmittel (ausschließlich zum Betriebsvermögen gehörend)", "buero"),
    "gemischt": ("Gemischt genutzte Arbeitsmittel (nicht ausschließlich zum Betriebsvermögen gehörend)", "buero"),
    "literatur": ("Fachliteratur", "buero"),
    "fortbildung": ("Fortbildungen", "fortbildung"),
    "beratung": ("Rechts- und Steuerberatung, Buchführung", "sonstiges"),
    "miete": ("Miete und Leasing (ohne Gebäude und Kfz)", "sonstiges"),
    "beitraege": ("Beiträge, Gebühren, Abgaben und Versicherungen (ohne Gebäude und Kfz)", "gebuehren"),
    "edv": ("Laufende EDV-Kosten", "software"),
    "abfall": ("Kosten für Abfallbeseitigung und Entsorgung", "sonstiges"),
    "verpackung": ("Kosten für Verpackung und Transport", "buero"),
    "werbung": ("Werbekosten", "werbung"),
    "weitere": ("Weitere Betriebsausgaben", "sonstiges"),
    "bewirtung": ("Bewirtungskosten insgesamt", ""),
    "reise": ("Reisekosten und Aufwendungen bei doppelter Haushaltsführung", "reise"),
    "ein_ku": ("Betriebseinnahmen als umsatzsteuerlicher Kleinunternehmer", ""),
    "ein_davon": ("Davon nicht steuerbare Umsätze und steuerfreie Umsätze nach § 19 Abs. 2 Satz 1 Nr. 1 und Nr. 2 sowie Satz 2 UStG", ""),
    "ein_abgang": ("Verkauf oder Entnahme von Anlagevermögen", ""),
}
GESPERRT = {"afa", "bewirtung"}                                    # andere Rechenregel -> nie Ziel oder Quelle
WAEHLBAR = [k for k, (_, kat) in FELDER.items() if kat and k not in GESPERRT]

_STANDARD = {"wareneinkauf": "waren", "fremdleistungen": "fremd", "anlage": "afa", "gwg": "gwg", "fahrzeug": "kfz",
             "telekommunikation": "telefon", "buero": "buero", "fortbildung": "fortbildung", "gebuehren": "beitraege",
             "software": "edv", "werbung": "werbung", "sonstiges": "weitere", "bewirtung": "bewirtung", "reise": "reise"}
_OEPNV = re.compile(r"(?i)\b(db fernverkehr|deutsche bahn|bahnticket|bahnfahrt|hvv|taxi|uber|free ?now|bvg|öpnv|deutschlandticket|flixbus|flixtrain)\b")
_REGELN = (                                                        # nur innerhalb der Sammel-Kategorien „Sonstiges“/„Arbeitsmittel“
    ({"sonstiges"}, "miete", re.compile(r"(?i)\b(geräte)?miete\b|gerätemiete|\bleasing\b|\bmietrate\b")),
    ({"sonstiges"}, "beratung", re.compile(r"(?i)steuerberat|rechtsanw|rechtsberat|anwaltskanzlei|buchführung")),
    ({"buero"}, "verpackung", re.compile(r"(?i)versand(beutel|tasche|karton|material)|verpackung|luftpolster")),
    ({"buero"}, "porto", re.compile(r"(?i)\bporto\b|briefmarke|paketmarke|deutsche post")),
    ({"buero", "fortbildung"}, "literatur", re.compile(r"(?i)fachliteratur|fachbuch|fachzeitschrift")),
)
GERAET_KLEIN_CENT = 29750                                          # 250 € netto + 19 %: in WISO kein GWG, sondern Arbeitsmittel
_GEMISCHT = re.compile(r"(?i)amazon|ebay|selgros|transgourmet|\bmetro\b|kaufland|rewe|edeka|\blidl\b|\baldi\b|mediamarkt|media markt|saturn|\botto\b|temu")
_PARKEN = re.compile(r"(?i)easypark|paybyphone|parkster|parkgebühr|parkhaus|parkschein")


def standard(kategorie: str, text: str = "", gegenpartei: str = "") -> str:
    """Feld einer Ausgabe ohne Eingriff des CEO."""
    t = f"{gegenpartei} {text}"
    if kategorie in ("fahrzeug", "reise") and _OEPNV.search(t):
        return "oepnv"
    for kats, feld, muster in _REGELN:
        if kategorie in kats and muster.search(t):
            return feld
    return _STANDARD.get(kategorie, "weitere")


def zuordnungen(eintraege: list[dict]) -> dict[tuple[str, str], str]:
    """{(Beleg, Standardfeld): gewaehltes Feld} -- der letzte Eintrag gilt."""
    out = {}
    for e in eintraege:
        if e.get("typ") == EREIGNIS:
            d = e.get("daten") or {}
            out[(d.get("bezug"), d.get("von_feld"))] = d.get("feld")
    return out


def anwenden(z: dict, wahl: dict) -> None:
    """Setzt an einer Ausgaben-Zeile `wiso_standard` und `wiso`; eine Umsortierung zieht die Kategorie mit."""
    z["wiso_standard"] = z["wiso"] = std = standard(z["kategorie"], z.get("text", ""), z.get("gegenpartei", ""))
    neu = wahl.get((z["bezug"], std))
    if neu in WAEHLBAR and neu != std and std not in GESPERRT:
        z["wiso"] = neu
        if FELDER[neu][1] != z["kategorie"]:
            z["kategorie_vorher"], z["kategorie"] = z["kategorie"], FELDER[neu][1]


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9äöüß ]", " ", str(name or "").lower()).strip()


def _gleiche_firma(a: str, b: str) -> bool:
    a, b = _norm(a), _norm(b)
    return bool(a and b) and (a == b or (min(len(a), len(b)) >= 6 and (a in b or b in a)))


def vorschlag(z: dict, alle: list[dict]) -> dict | None:
    """Faellt eine Buchung aus der Reihe? Regeln: Geraete bis 250 € netto -> Arbeitsmittel, Parken -> Weitere (das Feld
    Fahrzeugkosten verlangt in WISO ein Betriebsfahrzeug); sonst das Feld, in dem dieselbe Firma sonst liegt (nicht bei Haendlern mit
    gemischtem Sortiment)."""
    if z["wiso"] in GESPERRT or z["wiso"] != z["wiso_standard"]:
        return None                                                # gesperrt oder vom CEO bereits entschieden
    if _PARKEN.search(f"{z['gegenpartei']} {z['text']}"):
        return None if z["wiso"] == "weitere" else {"feld": "weitere", "grund": "Parken ohne Firmenauto: WISO hat dafür kein eigenes Feld"}
    if z["wiso"] == "gwg" and abs(z["betrag_cent"]) <= GERAET_KLEIN_CENT:
        return {"feld": "buero", "grund": "Geräte bis 250 € netto gehören in WISO zu den Arbeitsmitteln"}
    if _GEMISCHT.search(z["gegenpartei"]):
        return None
    felder = {x["bezug"]: x["wiso"] for x in alle if x["bezug"] != z["bezug"] and _gleiche_firma(x["gegenpartei"], z["gegenpartei"])}
    n = len(felder)
    if n < 3:
        return None
    top = max(set(felder.values()), key=lambda f: (list(felder.values()).count(f), f))
    anzahl = list(felder.values()).count(top)
    if top != z["wiso"] and top in WAEHLBAR and anzahl >= 0.8 * n:
        return {"feld": top, "grund": f"{anzahl} andere Buchungen dieser Firma liegen dort"}
    return None


def umsortieren(bh, zeilen: list[dict], bezug: str, von_feld: str, feld: str, von: str = "CEO") -> dict:
    """Buchung in ein anderes WISO-Feld legen (protokolliert). `zeilen` = Journal, damit nur Vorhandenes umsortiert wird."""
    treffer = [z for z in zeilen if z["bezug"] == bezug and z.get("wiso_standard") == von_feld and not z["storniert"]]
    if not treffer:
        raise ValueError("Buchung nicht gefunden.")
    if feld not in WAEHLBAR or von_feld in GESPERRT:
        raise ValueError("Dieses Feld geht hier nicht: Abschreibung und Bewirtung werden anders berechnet -- bitte die Buchung selbst ändern.")
    from .eingangsbelege import GWG_GRENZE_CENT
    if feld == "gwg" and von_feld != "gwg" and any(abs(z["betrag_cent"]) > GWG_GRENZE_CENT for z in treffer):
        raise ValueError("Zu teuer für ein geringwertiges Wirtschaftsgut -- das Gerät muss abgeschrieben werden.")
    bh.erfassen(EREIGNIS, {"bezug": bezug, "von_feld": von_feld, "feld": feld}, von=von)
    return {"bezug": bezug, "feld": feld, "label": FELDER[feld][0]}


# Seiten in der Reihenfolge, in der WISO sie zeigt: (Titel, Weg in WISO, [(Abschnitt, [Felder])])
_EUER = "Selbständige › Gewerbebetriebe › SocialMedia › Einnahmen-Überschuss-Rechnung"
SEITEN = (
    ("Betriebseinnahmen", f"{_EUER} › Betriebseinnahmen",
     [("Allgemeine Betriebseinnahmen", ["ein_ku", "ein_davon"]), ("Eigenverbrauch", ["ein_abgang"])]),
    ("Betriebsausgaben", f"{_EUER} › Betriebsausgaben", [("Allgemeine Betriebsausgaben", ["waren", "fremd"])]),
    ("Abschreibungen", "Betriebsausgaben › AfA, Abschreibungen", [("Abschreibungen", ["afa", "gwg"])]),
    ("Fahrtkosten", "Betriebsausgaben › Fahrzeugkosten und andere Fahrtkosten",
     [("Fahrzeugkosten und andere Fahrtkosten", ["kfz", "oepnv"])]),
    ("Sonstige Betriebsausgaben", "Betriebsausgaben › Sonstige Betriebsausgaben (Porto, Telefon, Bürobedarf …)",
     [("Sonstige Betriebsausgaben", ["telefon", "porto", "buero", "gemischt", "literatur", "fortbildung", "beratung", "miete",
                                     "beitraege", "edv", "abfall", "verpackung", "werbung", "weitere"])]),
    ("Beschränkt abziehbare Betriebsausgaben", "Betriebsausgaben › Geschenke, Bewirtungsaufwendungen, Reisekosten oder Ähnliches",
     [("Bewirtung", ["bewirtung"]), ("Reisekosten und doppelter Haushalt", ["reise"])]),
)
HINWEISE = {
    "afa": "Geräte einzeln anlegen: Einnahmen-Überschuss-Rechnung › Betriebsvermögen › Übriges Anlagevermögen › Zum Betriebsvermögen gehörend. "
           "WISO rechnet die Abschreibung selbst; hier steht, was herauskommen soll.",
    "bewirtung": "Vollen Rechnungsbetrag eintragen, WISO kürzt selbst auf 70 %.",
    "gwg": "Nur Geräte über 250 € netto, jedes einzeln. Günstigere gehören in WISO zu „Bürobedarf und sonstige Arbeitsmittel“.",
    "kfz": "Nur mit Firmenauto: WISO verlangt dafür ein angelegtes Betriebsfahrzeug.",
    "ein_davon": "Nur nachrichtlich – ist im Feld darüber schon enthalten.",
    "gemischt": "Nur Geräte, die du auch privat nutzt. LUNA sortiert hier nichts von selbst ein.",
}


def _bezeichnung(z: dict, n: int) -> str:
    text, firma = " ".join(str(z.get("text") or "").split()), str(z.get("gegenpartei") or "").strip()
    if n > 1:
        text = f"{n} Positionen"
    elif re.match(r"(?i)beleg für ihre zahlung|kauf [\d.,]+ [a-z]{3}\b", text):
        text = ""                                                  # PayPal-Standardtext sagt nichts
    if text and firma and _norm(firma.split()[0]) in _norm(text):
        firma = ""
    kurz = ": ".join(x for x in (firma, text) if x)
    return (kurz[:69] + "…" if len(kurz) > 70 else kurz) + f" ({z['bezug']})"


def ansicht(f, jahr: int) -> dict:
    """Die ganze EUeR in WISO-Gliederung. `cent` = Betrag zum Eintragen, Summe ueber alle Felder = EUeR."""
    st = f._stand()
    posten = [z for z in f.posten(jahr, st=st) if not z["storniert"]]
    eu = f.euer(jahr, st=st)
    je: dict[str, list[dict]] = {}
    for z in posten:
        if z["art"] == "einnahme":
            je.setdefault("ein_abgang" if z["kategorie"] == "anlage_abgang" else "ein_ku", []).append(z)
            if z["kategorie"] == "nebenforderung":
                je.setdefault("ein_davon", []).append(z)
        elif z["abziehbar_cent"] and z.get("wiso"):
            je.setdefault(z["wiso"], []).append(z)
    ausgaben = [z for z in posten if z["art"] == "ausgabe" and z.get("wiso") and z["abziehbar_cent"]]

    def feld(key: str) -> dict:
        zeilen = []
        if key == "afa":
            zeilen = [{"datum": a["anschaffung"], "bezeichnung": a["bezeichnung"], "cent": a["afa_cent"], "bezug": a["beleg"],
                       "geraet": {"kosten_cent": a["ak_cent"], "jahre": a["nutzungsdauer_jahre"], "rest_cent": a["ak_cent"] - a["bis_cent"]}}
                      for a in _geraete(f, jahr, st)]
        else:
            gruppen: dict[tuple, list[dict]] = {}
            for z in je.get(key, []):                              # gleicher Beleg + gleicher Tag = eine Zeile in WISO
                gruppen.setdefault((z["datum"], z["bezug"], z.get("wiso_standard", ""), z["index"]), []).append(z)
            for (datum, bezug, std, _), g in gruppen.items():
                v = vorschlag(g[0], ausgaben) if g[0]["art"] == "ausgabe" else None
                zeilen.append({"datum": datum, "bezeichnung": _bezeichnung(g[0], len(g)), "cent": sum(z["betrag_cent"] for z in g),
                               "bezug": bezug, "von_feld": std, "umsortiert": bool(std and std != key),
                               **({"vorschlag": v | {"label": FELDER[v["feld"]][0]}} if v else {})})
        return {"key": key, "label": FELDER[key][0], "cent": sum(z["cent"] for z in zeilen), "hinweis": HINWEISE.get(key, ""),
                "zeilen": zeilen, "aenderbar": key in WAEHLBAR}
    seiten, offen = [], 0
    for titel, pfad, abschnitte in SEITEN:
        ab = [{"titel": t, "felder": [feld(k) for k in ks]} for t, ks in abschnitte]
        fs = [x for a in ab for x in a["felder"]]
        offen += sum(1 for x in fs for z in x["zeilen"] if z.get("vorschlag"))
        seiten.append({"titel": titel, "pfad": pfad, "abschnitte": ab,
                       "summe_cent": sum(x["cent"] for x in fs if x["key"] != "ein_davon")})
    return {"jahr": jahr, "einnahmen_cent": eu["einnahmen_cent"], "ausgaben_cent": eu["ausgaben_cent"], "gewinn_cent": eu["gewinn_cent"],
            "bewirtung_nicht_abziehbar_cent": eu["bewirtung_nicht_abziehbar_cent"], "seiten": seiten, "vorschlaege": offen,
            "waehlbar": {k: FELDER[k][0] for k in WAEHLBAR}}


def _geraete(f, jahr: int, st: dict) -> list[dict]:
    """Je Anlagegut die Abschreibung, die auch in der EUeR steht (laufendes Jahr: bis zum aktuellen Monat)."""
    from .finanzen import jetzt
    out = []
    heute = jetzt().date()
    monat = 12 if jahr < heute.year else heute.month
    for a in f.anlagen(jahr, st):
        an = date.fromisoformat(a["anschaffung"])
        bis = f._afa_bis_monat(a["ak_cent"], an, a["nutzungsdauer_jahre"], jahr, monat) if jahr <= heute.year else 0
        cent = bis - f._afa_bis_monat(a["ak_cent"], an, a["nutzungsdauer_jahre"], jahr - 1, 12)
        if cent > 0:
            out.append(a | {"afa_cent": cent, "bis_cent": bis})
    return out
