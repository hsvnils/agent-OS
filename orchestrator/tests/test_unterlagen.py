"""UNTERLAGEN_ROADMAP U1 (CEO-Go 2026-12-04): jede Datei der Firmenakte einzeln, erhalten/gesendet, nach Art sortiert --
Regeln statt KI, Art je Datei zwischengespeichert. Nachgebaute Texte, keine echten Kundendaten."""
import tempfile
import unittest
from pathlib import Path

from orchestrator.core.firmenakte import Firmenakte
from orchestrator.core.eingangsbelege import auslesen
from orchestrator.core.unterlagen import ArtSpeicher, Nachleser, art_erkennen, gesendete_belege, richtung, unterlagen
from orchestrator.tests.test_angebote import ApiBasis
from orchestrator.tests.test_beleg_art import ANGEBOT, ENTWURF, ZERTIFIKAT
from orchestrator.tests.test_eingangsbelege import TEXT, _pdf
from orchestrator.tests.test_mail_belege import MOIN, _mail

EIGENE = ["moin@hanserautisch.de", "luna@hanserautisch.de", "hsvnils@icloud.com"]


class Art(unittest.TestCase):
    def test_aus_dem_text(self):
        self.assertEqual(art_erkennen("IK_HRTS2026_1_HT.pdf", ENTWURF), "entwurf")
        self.assertEqual(art_erkennen("25.HDE.38269-de.pdf", ZERTIFIKAT), "zertifikat")
        self.assertEqual(art_erkennen("Sonderproduktion.pdf", ANGEBOT), "angebot")
        self.assertEqual(art_erkennen("DN-2026-0815.pdf", TEXT), "rechnung")
        self.assertEqual(art_erkennen("x.pdf", "Rahmenvertrag zwischen den Vertragspartnern A und B"), "vertrag")
        self.assertEqual(art_erkennen("x.pdf", "Produktinformation Strandtuch, Pflegehinweise, Masse 100 x 180"), "info")

    def test_aus_name_und_endung(self):
        self.assertEqual(art_erkennen("Preisübersicht OceanTowel 03-2026.pdf", ""), "angebot")
        self.assertEqual(art_erkennen("Mediadaten_2026.pdf", ""), "info")
        self.assertEqual(art_erkennen("logo.ai", ""), "entwurf")
        self.assertEqual(art_erkennen("Pitch.pptx", ""), "praesentation")
        self.assertEqual(art_erkennen("OceanTowel Banderole.jpg", ""), "bild")
        self.assertEqual(art_erkennen("scan.pdf", ""), "sonstiges")
        self.assertEqual(art_erkennen("Rechnung_4711.pdf", ANGEBOT), "rechnung")        # Name schlaegt Text

    def test_angebot_mit_preisen_ist_keine_rechnung(self):
        self.assertEqual(art_erkennen("x.pdf", ANGEBOT + "\nGesamtbetrag 4.770,00 EUR"), "angebot")


class Richtung(unittest.TestCase):
    def test_absender_entscheidet(self):
        self.assertEqual(richtung({"quelle": "mail", "mail_von": "Patrick <patrick@muster-textil.example>"}, EIGENE), "erhalten")
        self.assertEqual(richtung({"quelle": "mail", "mail_von": "moin@hanserautisch.de"}, EIGENE), "gesendet")
        self.assertEqual(richtung({"quelle": "mail", "mail_von": "nils@hanserautisch.de"}, EIGENE), "gesendet")  # eigene Domain
        self.assertEqual(richtung({"quelle": "mail", "mail_von": "fremd@icloud.com"}, EIGENE), "erhalten")       # Freemail nie per Domain
        self.assertEqual(richtung({"quelle": "upload", "art": "bericht"}, EIGENE), "gesendet")
        self.assertEqual(richtung({"quelle": "upload", "art": "anwalt"}, EIGENE), "erhalten")


class Liste(unittest.TestCase):
    def test_einzeldateien_ohne_mail_pdf_und_eml_mit_zwischenspeicher(self):
        basis = Path(tempfile.mkdtemp())
        for n in ("m.pdf", "a.pdf", "b.jpg", "m.eml"):
            (basis / n).write_bytes(n.encode())
        doc = {"id": "D-1", "quelle": "mail", "mail_von": "p@muster-textil.example", "datum": "2026-12-03", "titel": "Muster",
               "dateien": [{"pfad": n, "name": n, "sha256": "h-" + n} for n in ("m.pdf", "a.pdf", "b.jpg", "m.eml")]}
        gelesen = []
        lesen = lambda daten, name: gelesen.append(name) or {"text": ENTWURF if name == "a.pdf" else ""}
        sp = ArtSpeicher(basis / "art.json")
        r = unterlagen([doc], basis=basis, eigene=EIGENE, speicher=sp, lesen=lesen)
        self.assertEqual(r["gesendet"], [])
        self.assertEqual([(x["name"], x["art"], x["i"]) for x in r["erhalten"]], [("b.jpg", "bild", 2), ("a.pdf", "entwurf", 1)])
        self.assertEqual(sorted(gelesen), ["a.pdf", "b.jpg"])
        unterlagen([doc], basis=basis, eigene=EIGENE, speicher=sp, lesen=lesen)
        self.assertEqual(len(gelesen), 2)                         # zweiter Aufruf liest nichts neu
        self.assertEqual(sp.laden(), {"h-a.pdf": "entwurf", "h-b.jpg": "bild"})


RECHNUNGSBEZUG = ("Sehr geehrte Damen und Herren, wir vertreten die Interessen unserer Mandantin. Die Rechnung Nr. 4711 "
                  "vom 01.08.2026 ueber 1.190,00 EUR ist weiterhin offen. Gesamtbetrag 1.190,00 EUR.")


class HochgeladeneArt(unittest.TestCase):
    """BF-112: Anwaltsschreiben und Projektberichte nennen Rechnungsnummer und Betrag -- trotzdem keine Rechnung."""

    def test_name_bericht_und_schreiben(self):
        self.assertEqual(art_erkennen("Projektbericht_AB-2026-0001.pdf", RECHNUNGSBEZUG), "bericht")
        self.assertEqual(art_erkennen("Anwaltsschreiben_Muster_2026-09-08.pdf", RECHNUNGSBEZUG), "schreiben")
        self.assertEqual(art_erkennen("Mahnung_4711.pdf", RECHNUNGSBEZUG), "schreiben")
        self.assertEqual(art_erkennen("scan_0815.pdf", RECHNUNGSBEZUG), "schreiben")     # BF-113: aus dem Text
        self.assertEqual(art_erkennen("Briefing_Kampagne.pdf", ""), "info")              # Briefing bleibt Info
        self.assertEqual(art_erkennen("Produktbeschreibung.pdf", ""), "info")

    def test_gewaehlte_art_geht_vor_dem_text(self):
        basis = Path(tempfile.mkdtemp())
        for n in ("a.pdf", "b.pdf", "c.pdf"):
            (basis / n).write_bytes(n.encode())
        docs = [{"id": f"D-{n}", "quelle": "upload", "art": art, "datum": "2026-09-08", "titel": n,
                 "dateien": [{"pfad": n, "name": n, "sha256": "h-" + n}]}
                for n, art in (("a.pdf", "anwalt"), ("b.pdf", "bericht"), ("c.pdf", "sonstiges"))]
        gelesen = []
        lesen = lambda daten, name: gelesen.append(name) or {"text": RECHNUNGSBEZUG}
        r = unterlagen(docs, basis=basis, eigene=EIGENE, speicher=ArtSpeicher(basis / "art.json"), lesen=lesen)
        self.assertEqual([(x["name"], x["art"]) for x in r["erhalten"]], [("c.pdf", "schreiben"), ("a.pdf", "schreiben")])
        self.assertEqual([(x["name"], x["art"]) for x in r["gesendet"]], [("b.pdf", "bericht")])
        self.assertEqual(gelesen, ["c.pdf"])                                            # gewaehlte Art: nichts lesen


def _ev(typ, ts, **daten):
    return {"typ": typ, "ts": ts, "von": "test", "daten": daten}


FIRMEN = {"K-00001": {"nummer": "K-00001", "nummern": ["K-00001", "L-00007"]}, "K-00002": {"nummer": "K-00002", "nummern": ["K-00002"]}}
BELEG_EV = [
    _ev("angebot_angelegt", "2026-11-01T10:00:00+01:00", nummer="AN-2026-0001", firma="K-00001", titel="Kampagne", positionen=[]),
    _ev("angebot_pdf_abgelegt", "2026-11-01T10:05:00+01:00", nummer="AN-2026-0001", pfad="b/an1.pdf", sha256="x"),
    _ev("angebot_status", "2026-11-02T09:00:00+01:00", nummer="AN-2026-0001", status="versendet", mail={"an": "anna@brandx.de"}),
    _ev("angebot_angelegt", "2026-11-03T10:00:00+01:00", nummer="AN-2026-0002", firma="K-00001", positionen=[]),   # Entwurf
    _ev("rechnung_festgeschrieben", "2026-11-10T10:00:00+01:00", nummer="RE-2026-0001", firma="L-00007", titel="Kampagne",
        rechnungsdatum="2026-11-10", belege=[{"pfad": "b/re1.pdf"}], summe_cent=100),
    _ev("rechnung_versendet", "2026-11-11T08:00:00+01:00", nummer="RE-2026-0001", mail={"an": "buchhaltung@brandx.de"}),
    _ev("mahnung_erstellt", "2026-12-01T08:00:00+01:00", nummer="ZE-2026-0001", firma="K-00001", rechnung="RE-2026-0001",
        stufe=0, datum="2026-12-01", belege=[{"pfad": "b/ze1.pdf"}]),
    _ev("rechnung_festgeschrieben", "2026-11-12T10:00:00+01:00", nummer="RE-2026-0002", firma="K-00002",
        rechnungsdatum="2026-11-12", belege=[{"pfad": "b/re2.pdf"}], summe_cent=100),
]


class Gesendet(unittest.TestCase):
    """U2: versendete Angebote, festgeschriebene Rechnungen und Mahnungen der Firma unter „Gesendet“."""

    def test_eigene_belege_nur_bei_der_richtigen_firma(self):
        r = gesendete_belege(BELEG_EV, FIRMEN, "K-00001")
        self.assertEqual(sorted((x["name"], x["art"], x["datum"], x["an"]) for x in r),
                         [("Angebot_AN-2026-0001.pdf", "angebot", "2026-11-02", "anna@brandx.de"),
                          ("Rechnung_RE-2026-0001.pdf", "rechnung", "2026-11-11", "buchhaltung@brandx.de"),   # alte L-Nummer
                          ("Zahlungserinnerung_ZE-2026-0001.pdf", "mahnung", "2026-12-01", "")])
        self.assertEqual({x["url"] for x in r}, {"/api/crm/angebote/AN-2026-0001/pdf?archiv=1",
                                                  "/api/finanzen/rechnungen/RE-2026-0001/pdf",
                                                  "/api/finanzen/mahnungen/ZE-2026-0001/pdf"})
        self.assertEqual([x["name"] for x in gesendete_belege(BELEG_EV, FIRMEN, "K-00002")], ["Rechnung_RE-2026-0002.pdf"])

    def test_nur_mit_recht(self):
        self.assertEqual([x["art"] for x in gesendete_belege(BELEG_EV, FIRMEN, "K-00001", apps=["kunden", "angebote"])],
                         ["angebot"])
        self.assertEqual(gesendete_belege(BELEG_EV, FIRMEN, "K-00001", apps=["kunden"]), [])

    def test_in_der_liste_nach_datum(self):
        r = unterlagen([], basis=Path(tempfile.mkdtemp()), eigene=EIGENE, gesendet=gesendete_belege(BELEG_EV, FIRMEN, "K-00001"))
        self.assertEqual([x["datum"] for x in r["gesendet"]], ["2026-12-01", "2026-11-11", "2026-11-02"])


class OhneWartezeit(unittest.TestCase):
    """BF-111: Abruf ohne OCR; Scan-PDFs und Fotos ohne Treffer werden im Hintergrund nachgelesen."""

    def test_schnell_lesen_macht_keine_texterkennung(self):
        self.assertEqual(auslesen(b"%PDF-1.4 nur Bild", "scan.pdf", ocr=False)["text_quelle"], "ohne-ocr")
        self.assertEqual(auslesen(b"\xff\xd8\xff", "foto.jpg", ocr=False)["text_quelle"], "ohne-ocr")
        self.assertEqual(auslesen(_pdf(ENTWURF), "a.pdf", ocr=False)["text_quelle"], "pdf-text")

    def test_scan_erst_offen_dann_aus_dem_hintergrund(self):
        basis = Path(tempfile.mkdtemp())
        for n in ("m.pdf", "scan.pdf", "foto.jpg", "Preisliste.pdf"):
            (basis / n).write_bytes(n.encode())
        doc = {"id": "D-1", "quelle": "mail", "mail_von": "p@muster-textil.example", "datum": "2026-12-03", "titel": "Muster",
               "dateien": [{"pfad": n, "name": n, "sha256": "h-" + n} for n in ("m.pdf", "scan.pdf", "foto.jpg", "Preisliste.pdf")]}
        schnell = lambda daten, name: {"text": "", "text_quelle": "ohne-ocr"}
        voll = []
        nl = Nachleser(lesen=lambda daten, name: voll.append(name) or {"text": ZERTIFIKAT if name == "scan.pdf" else ""})
        sp = ArtSpeicher(basis / "art.json")
        r = unterlagen([doc], basis=basis, eigene=EIGENE, speicher=sp, lesen=schnell, nachleser=nl)
        self.assertEqual(sorted((x["name"], x["art"]) for x in r["erhalten"]),
                         [("Preisliste.pdf", "angebot"), ("foto.jpg", "bild"), ("scan.pdf", "offen")])
        self.assertTrue(nl.leer())
        self.assertEqual(sorted(voll), ["foto.jpg", "scan.pdf"])        # Name-Treffer braucht kein OCR
        self.assertEqual(sp.laden(), {"h-Preisliste.pdf": "angebot", "h-foto.jpg": "bild", "h-scan.pdf": "zertifikat"})
        r = unterlagen([doc], basis=basis, eigene=EIGENE, speicher=sp, lesen=schnell, nachleser=nl)
        self.assertEqual(sorted((x["name"], x["art"]) for x in r["erhalten"]),
                         [("Preisliste.pdf", "angebot"), ("foto.jpg", "bild"), ("scan.pdf", "zertifikat")])
        self.assertEqual(len(voll), 2)                                  # nichts doppelt nachgelesen


class Api(ApiBasis):
    def test_erhalten_und_gesendet_nur_bei_der_eigenen_firma(self):
        akte = Firmenakte(self.w.kunden_store.bh, self.w.kunden_store)
        rein = _mail("Anna <anna@brandx.de>", "Unterlagen zur Kampagne", text="Hallo, anbei die Unterlagen.",
                     anhaenge=[("Entwurf_Plakat.pdf", _pdf(ENTWURF)), ("Preisliste_2027.pdf", _pdf(ANGEBOT))])
        self.assertEqual(akte.mail_aufnehmen(rein, "m1", eigene=EIGENE, weitergeleitet=False)["firma"], self.k)
        raus = _mail(MOIN, "Unser Konzept", text="Hallo Anna, anbei.", anhaenge=[("Pitch_Brand_X.pptx", b"PK\x03\x04folien")],
                     koepfe={"To": "anna@brandx.de"})
        self.assertEqual(akte.mail_aufnehmen(raus, "m2", eigene=EIGENE, weitergeleitet=False)["firma"], self.k)
        r = self.c.get(f"/api/crm/kunden/{self.k}/unterlagen").json()
        self.assertEqual(sorted((x["name"], x["art"]) for x in r["erhalten"]),
                         [("Entwurf_Plakat.pdf", "entwurf"), ("Preisliste_2027.pdf", "angebot")])
        self.assertEqual([(x["name"], x["art"]) for x in r["gesendet"]], [("Pitch_Brand_X.pptx", "praesentation")])
        self.assertEqual(set(r["arten"]), {"angebot", "info", "entwurf", "zertifikat", "vertrag", "praesentation", "rechnung", "mahnung",
                                           "schreiben", "bericht", "bild", "sonstiges", "offen"})
        x = next(x for x in r["erhalten"] if x["name"] == "Entwurf_Plakat.pdf")
        f = self.c.get(f"/api/crm/akte/{x['id']}/datei?i={x['i']}")
        self.assertEqual((f.status_code, f.headers["content-type"]), (200, "application/pdf"))
        andere = self.w.kunden_store.firma_anlegen({"name": "Andere GmbH"})["nummer"]
        a = self.c.get(f"/api/crm/kunden/{andere}/unterlagen").json()
        self.assertEqual((a["erhalten"], a["gesendet"]), ([], []))
        self.assertEqual(self.c.get("/api/crm/kunden/K-99999/unterlagen").status_code, 404)


if __name__ == "__main__":
    unittest.main()
