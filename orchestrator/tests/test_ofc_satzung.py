"""OFC_PORTAL MP0a: Satzung in LUNA -- Import aus PDF-Text, Korrekturen E16, freigegebene Fassungen unveraenderlich, nur
eine gueltige Fassung, PDF im HSVInside-Layout, Logo nie geloescht; HSV-Mitglied nur Ja/Nein (E9d). Erfundener Text."""
import tempfile
import unittest
from pathlib import Path

from orchestrator.core import ofc_satzung as sz
from orchestrator.core import ofc_verzeichnis as ov
from orchestrator.core.ofc_store import OfcStore
from orchestrator.tests.test_angebote import ApiBasis

TEXT = """Satzung- & Beitragsordnung des Fanclubs „Testclub“ - Ausgabestand: 10.03.2025\t
Satzung- & Beitragsordnung, des OFC „Testclub“,
offizieller Fanclub des Beispielvereins
§ 1 Name und Sitz\t
2
§ 2 Erwerb der Mitgliedschaft\t
2
§ 3 Wirksamkeit\t 3
Seite  von 1 3
Satzung- & Beitragsordnung des Fanclubs „Testclub“ - Ausgabestand: 10.03.2025\t
§ 1 Name und Sitz
Der Fanclub heißt „Testclub“ und sitzt in
Musterstadt.
§ 2 Erwerb der Mitgliedschaft
(1) Die Mitgliedschaft kann jede natürliche Person durch Einreichung des Digitalen Mitgliedsantrags via „GoogleForms“-Formular, anfragen.
(2) Pro Gold-Mitglied kann 1 Karte auf HSV-
Karten bestellt werden.
a) erster Punkt
b) zweiter Punkt
Seite  von 2 3
§ 3 Wirksamkeit
Gilt ab dem Ausgabestand.
Musterstadt, 26.12.2025
Der Vorstand

Erika Beispiel
Seite  von 3 3
"""


class _S(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.st = OfcStore(self.d / "fanclub")

    def tearDown(self):
        self.tmp.cleanup()


class TestImport(_S):
    def test_text_wird_gegliedert(self):
        d = sz.aus_text(TEXT)
        self.assertTrue(d["ok"])
        self.assertEqual([(p["nr"], p["titel"]) for p in d["paragraphen"]],
                         [(1, "Name und Sitz"), (2, "Erwerb der Mitgliedschaft"), (3, "Wirksamkeit")])   # ohne Inhaltsverzeichnis
        self.assertEqual(d["paragraphen"][0]["absaetze"], ["Der Fanclub heißt „Testclub“ und sitzt in Musterstadt."])
        self.assertEqual(len(d["paragraphen"][1]["absaetze"]), 4)
        self.assertIn("HSV-Karten", d["paragraphen"][1]["absaetze"][1])                              # Trennstrich verbunden
        self.assertEqual((d["ausgabestand"], d["ort"], d["datum_unterschrift"], d["unterzeichner"]),
                         ("2025-03-10", "Musterstadt", "2025-12-26", "Erika Beispiel"))
        self.assertNotIn("Seite", " ".join(a for p in d["paragraphen"] for a in p["absaetze"]))

    def test_import_mit_korrektur_und_nur_einmal(self):
        r = sz.importieren(self.st, sz.aus_text(TEXT))
        self.assertTrue(r["ok"], r)
        st = self.st.stand()
        self.assertEqual(sz.gueltige(st)["id"], "F1")
        e = sz.entwurf(st)
        self.assertEqual(e["id"], "F2")
        a = e["paragraphen"][1]["absaetze"][0]
        self.assertIn("über das Online-Formular des Fanclubs anfragen", a)
        self.assertNotIn("GoogleForms", a)
        self.assertIn("GoogleForms", sz.gueltige(st)["paragraphen"][1]["absaetze"][0])                # Original unveraendert
        self.assertEqual((e["ausgabestand"], e["datum_unterschrift"]), ("", ""))
        self.assertEqual(sz.uebersicht(st)["entwurf_geaendert"], [2])
        self.assertFalse(sz.importieren(self.st, sz.aus_text(TEXT))["ok"])                           # kein zweiter Import


class TestFassungen(_S):
    def setUp(self):
        super().setUp()
        sz.importieren(self.st, sz.aus_text(TEXT))

    def test_freigegebene_fassung_unveraenderlich(self):
        n = len(self.st.eintraege())
        self.assertFalse(sz.paragraph_setzen(self.st, "F1", 1, "Neu", ["x"])["ok"])
        self.assertEqual(len(self.st.eintraege()), n)
        self.assertTrue(sz.paragraph_setzen(self.st, "F2", 1, "Name und Sitz", ["Neuer Text."])["geaendert"])
        self.assertFalse(sz.paragraph_setzen(self.st, "F2", 1, "Name und Sitz", ["Neuer Text."])["geaendert"])   # nicht doppelt
        self.assertFalse(sz.paragraph_setzen(self.st, "F2", 1, "", ["x"])["ok"])                     # ohne Titel nein

    def test_freigabe_macht_entwurf_gueltig_eine_gueltige(self):
        self.assertFalse(sz.freigeben(self.st, "F1")["ok"])                                          # schon freigegeben
        self.assertFalse(sz.freigeben(self.st, "F2", "31.12.2026")["ok"])
        r = sz.freigeben(self.st, "F2", "2026-12-01")
        self.assertTrue(r["ok"], r)
        st = self.st.stand()
        g = sz.gueltige(st)
        self.assertEqual((g["id"], g["ausgabestand"], g["datum_unterschrift"]), ("F2", "2026-12-01", "2026-12-01"))
        self.assertIsNone(sz.entwurf(st))
        self.assertEqual(sum(1 for f in sz.uebersicht(st)["fassungen"] if f["gueltig"]), 1)
        self.assertFalse(sz.paragraph_setzen(self.st, "F2", 1, "X", ["y"])["ok"])                    # jetzt gesperrt
        self.assertEqual(sz.entwurf_anlegen(self.st)["id"], "F3")
        self.assertFalse(sz.entwurf_anlegen(self.st)["ok"])                                          # nur ein Entwurf

    def test_pdf_mit_logo_und_entwurf(self):
        from PIL import Image
        Image.new("RGBA", (400, 400), (0, 64, 135, 255)).save(self.d / "l.png")
        o = self.d / "satzung"
        r = sz.logo_speichern(o, (self.d / "l.png").read_bytes())
        self.assertTrue(r["ok"], r)
        self.assertTrue(sz.logo_speichern(o, (self.d / "l.png").read_bytes())["ok"])
        self.assertEqual(len(list(o.glob("logo*.png"))), 2)                                           # altes Logo umbenannt
        self.assertFalse(sz.logo_speichern(o, b"kein bild")["ok"])
        st = self.st.stand()
        for fid in ("F1", "F2"):
            b = sz.pdf(st["satzung"][fid], o / "logo.png")
            self.assertTrue(b.startswith(b"%PDF"))
        from pypdf import PdfReader
        import io
        t = PdfReader(io.BytesIO(sz.pdf(st["satzung"]["F2"], o / "logo.png"))).pages[0].extract_text()
        self.assertIn("ENTWURF", t)
        t1 = PdfReader(io.BytesIO(sz.pdf(st["satzung"]["F1"], None))).pages[0].extract_text()
        self.assertNotIn("ENTWURF", t1)
        self.assertIn("10.03.2025", t1)


class TestHsvJaNein(_S):
    def test_nur_ja_nein_leer(self):
        r = ov.speichern(self.st, "", {"vorname": "Anna", "nachname": "Muster", "hsv_mitglied": "Ja"})
        self.assertTrue(r["ok"], r)
        self.assertEqual(self.st.stand()["verzeichnis"][r["id"]]["hsv_mitglied"], "ja")
        self.assertFalse(ov.speichern(self.st, r["id"], {"hsv_mitglied": "vielleicht"})["ok"])
        self.assertTrue(ov.speichern(self.st, r["id"], {"hsv_mitglied": "nein"})["ok"])
        self.assertTrue(ov.speichern(self.st, r["id"], {"hsv_mitglied": ""})["ok"])


class TestApi(ApiBasis):
    def test_satzung_ueber_api(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            st = OfcStore(Path(tmp) / "fanclub")
            with mock.patch.object(self.w, "_ofc_store", return_value=st), \
                    mock.patch.object(self.w, "_ofc_satzung_ordner", return_value=Path(tmp) / "satzung"):
                self.assertIsNone(self.c.get("/api/ofc/satzung").json()["gueltig"])
                self.assertFalse(self.c.post("/api/ofc/satzung/import", json={"text": TEXT}).json()["ok"])   # ohne Bestaetigung
                self.assertTrue(self.c.post("/api/ofc/satzung/import", json={"bestaetigt": True, "text": TEXT}).json()["ok"])
                d = self.c.get("/api/ofc/satzung").json()
                self.assertEqual((d["gueltig"]["id"], d["entwurf"]["id"], d["logo"]), ("F1", "F2", False))
                r = self.c.get("/api/ofc/satzung/F2/pdf")
                self.assertEqual((r.status_code, r.headers["content-type"]), (200, "application/pdf"))
                self.assertFalse(self.c.post("/api/ofc/satzung/F2/freigeben", json={"datum": "2026-12-01"}).json()["ok"])
                self.assertTrue(self.c.post("/api/ofc/satzung/F2/freigeben", json={"bestaetigt": True, "datum": "2026-12-01"}).json()["ok"])
                self.assertEqual(self.c.get("/api/ofc/satzung").json()["gueltig"]["id"], "F2")


if __name__ == "__main__":
    unittest.main()
