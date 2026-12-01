"""HSVINSIDE_WEBSITE_ROADMAP W1/W2: statische Website -- alle Seiten, keine fremden Quellen, kein Skript, interne Links
gueltig, Entwurf nicht indexierbar, Sicherheits-Header in `.htaccess`. Erfundene Texte."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("website_bauen", ROOT / "website" / "bauen.py")
wb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(wb)

INHALT = {
    "seite": {"titel": "T", "beschreibung": "B", "instagram": "hsvinside", "mail": "moin@hsvinside.de",
              "mitglieder_url": "https://mitglieder.hsvinside.de"},
    "start": {"ueberschrift": "Moin <b>", "einleitung": "E", "punkte": [["A", "a"], ["B", "b"], ["C", "c"]]},
    "ueber_uns": {"absaetze": ["seit 2014"]},
    "mitgliedschaft": {"einleitung": "E", "arten": [["Gold", "40 €", "x"]], "hinweise": ["h"], "knopf": "Mitglied werden"},
    "karten": {"einleitung": "E", "schritte": [["S", "s"]], "regeln": ["r"]},
    "satzung": {"einleitung": "E", "stand": "Ausgabestand 30.11.2026"},
    "kontakt": {"einleitung": "E"},
}


class TestWebsite(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ziel = Path(self.tmp.name) / "dist"
        self.pdf = Path(self.tmp.name) / "s.pdf"
        self.pdf.write_bytes(b"%PDF-test")
        wb.SATZUNG_PDF = self.pdf
        wb.RECHT = Path(self.tmp.name) / "recht.json"
        wb.RECHT.write_text(json.dumps({"impressum": [{"titel": "Angaben", "absaetze": ["Fanclub, Muster-Vorstand"]}],
                                        "datenschutz": [{"titel": "", "absaetze": ["Stand: <<Datum der Veröffentlichung>>"]}]}))

    def tearDown(self):
        self.tmp.cleanup()

    def test_bauen_und_pruefen(self):
        seiten = wb.bauen(INHALT, self.ziel)
        self.assertEqual(len(seiten), 8)
        r = wb.pruefen(self.ziel)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["seiten"], 9)                                               # + 404
        start = (self.ziel / "index.html").read_text(encoding="utf-8")
        self.assertIn("Moin &lt;b&gt;", start)                                         # Texte escaped
        self.assertNotIn("Entwurf", start)
        self.assertIn('href="https://mitglieder.hsvinside.de/"', start)
        self.assertIn("Sitemap:", (self.ziel / "robots.txt").read_text())
        h = (self.ziel / ".htaccess").read_text()
        for x in ("Strict-Transport-Security", "default-src 'none'", "X-Frame-Options", "R=301", "Options -Indexes"):
            self.assertIn(x, h)
        self.assertTrue((self.ziel / "assets" / "HSVInside-Satzung.pdf").is_file())
        self.assertIn("Wird vor dem Start ergänzt", (self.ziel / "impressum" / "index.html").read_text(encoding="utf-8"))

    def test_entwurf_nicht_indexierbar(self):
        wb.bauen(INHALT, self.ziel, entwurf=True)
        self.assertIn("noindex", (self.ziel / "karten" / "index.html").read_text(encoding="utf-8"))
        self.assertIn("Disallow: /", (self.ziel / "robots.txt").read_text())

    def test_impressum_nach_freigabe(self):
        wb.bauen(INHALT | {"impressum": [{"titel": "Angaben", "absaetze": ["HSVInside"]}]}, self.ziel)
        self.assertIn("<h2>Angaben</h2>", (self.ziel / "impressum" / "index.html").read_text(encoding="utf-8"))

    def test_gegenproben(self):
        wb.bauen(INHALT, self.ziel)
        (self.ziel / "satzung" / "index.html").unlink()
        self.assertTrue(any("satzung" in x for x in wb.pruefen(self.ziel)["tote_links"]))
        wb.bauen(INHALT, self.ziel)
        k = self.ziel / "kontakt" / "index.html"
        k.write_text(k.read_text(encoding="utf-8").replace("</body>", '<img src="https://fremd.example/x.png"><script>x</script></body>'),
                     encoding="utf-8")
        r = wb.pruefen(self.ziel)
        self.assertEqual((len(r["fremde_quellen"]), len(r["skripte"]), r["ok"]), (1, 1, False))
        wb.bauen(INHALT | {"seite": INHALT["seite"] | {"mitglieder_url": "https://boese.example"}}, self.ziel)
        self.assertFalse(wb.pruefen(self.ziel)["ok"])                                  # nur erlaubte externe Links


    def test_freigegebene_texte_bauen(self):
        i, entwurf = wb.inhalt_laden(None)
        self.assertFalse(entwurf)                                                      # website/inhalt.json (CEO-frei)
        self.assertEqual(i["start"]["ueberschrift"], "Moin & Willkommen bei HSVInside")
        wb.bauen(i, self.ziel)
        r = wb.pruefen(self.ziel)
        self.assertTrue(r["ok"], r)
        t = (self.ziel / "index.html").read_text(encoding="utf-8")
        self.assertIn('<details class="menue">', t)                                     # Handy-Menue ohne JavaScript
        inhalt = [p for p in self.ziel.rglob("*.html") if p.parent.name not in ("impressum", "datenschutz")]
        self.assertNotIn("Krüger", "".join(p.read_text(encoding="utf-8") for p in inhalt))   # Name nur im Impressum


    def test_w3_recht_mit_stand(self):
        i, _ = wb.inhalt_laden(None, "05.12.2026")
        wb.bauen(i, self.ziel)
        self.assertIn("Stand: 05.12.2026", (self.ziel / "datenschutz" / "index.html").read_text(encoding="utf-8"))
        self.assertIn("Muster-Vorstand", (self.ziel / "impressum" / "index.html").read_text(encoding="utf-8"))
        wb.RECHT.write_text(json.dumps({"impressum": [{"titel": "", "absaetze": ["<<offen>>"]}]}))
        with self.assertRaises(ValueError):                                     # Platzhalter nie veroeffentlichen
            wb.inhalt_laden(None)


if __name__ == "__main__":
    unittest.main()
