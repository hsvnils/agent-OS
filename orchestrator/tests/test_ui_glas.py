"""GLAS G1 (CEO 2026-12-07): Umschalter Jarvis/Glas je Geraet, im Glas-Stil LUNAs Bild statt Orb/Hologramm und auf dem
iPhone eine schlanke, symmetrische Menueleiste unten. Prueft die Bausteine in HTML, JS und CSS (kein Browser noetig)."""
import re
import unittest

from fastapi.testclient import TestClient

from orchestrator.channels.web.app import STATIC, app

JS = (STATIC / "app-v2.js").read_text(encoding="utf-8")
CSS = (STATIC / "style-v2.css").read_text(encoding="utf-8")


class TestGlasStil(unittest.TestCase):
    def test_1_flackerfrei_im_kopf(self):
        html = TestClient(app).get("/").text
        kopf = html.split("</head>")[0]
        self.assertIn('localStorage.getItem("luna-v2-stil") === "glas"', kopf)        # vor dem ersten Bild gesetzt
        self.assertIn('classList.add("v2-glas")', kopf)
        self.assertIn('id="v2-tabbar"', html)

    def test_2_umschalter_in_den_einstellungen(self):
        self.assertIn('seg("stil-setzen", stilWahl(), [["jarvis", "✦ Jarvis"], ["glas", "◌ Glas"]])', JS)
        self.assertIn('case "stil-setzen": stilSetzen(val); return renderEinstellungen();', JS)
        self.assertIn('localStorage.setItem("luna-v2-stil", s === "glas" ? "glas" : "jarvis")', JS)
        self.assertIn("applyTheme(); applyStil();", JS)                                   # beim Start angewendet

    def test_3_luna_als_bild_statt_orb_und_hologramm(self):
        self.assertIn('PREFS.avatar === "hologramm" && !istGlas()', JS)                   # kein Hologramm im Glas-Stil
        self.assertRegex(CSS, r'html\.v2-glas \.v2-orb \{[^}]*luna-portrait\.png')
        self.assertRegex(CSS, r'html\.v2-glas \.v2-orb \.moon \{ display: none; \}')
        self.assertRegex(CSS, r'html\.v2-glas \.luna-holo \{ display: none !important; \}')
        self.assertIn('case "tab-luna": toggleVoice(); return;', JS)                      # LUNA in der Leiste = Sprechen

    def test_4_leiste_schlank_symmetrisch_nur_glas_iphone(self):
        self.assertIn(".v2-tabbar { display: none; }", CSS)                               # Jarvis/Rechner: keine Leiste
        m = re.search(r"@media \(max-width: 700px\) \{\s*html\.v2-glas \.v2-tabbar \{([^}]*)\}", CSS)
        self.assertTrue(m, "Leiste nur im Glas-Stil auf schmalen Bildschirmen")
        regel = m.group(1)
        self.assertIn("repeat(var(--tabs, 5), 1fr)", regel)                               # gleich breite Felder
        self.assertIn("height: 54px", regel)                                              # schlank
        self.assertIn("env(safe-area-inset-bottom", regel)                                # iPhone-Rand unten
        # Symmetrie: gerade Zahl Ziele, LUNA genau in der Mitte
        self.assertIn("ziele.length - (ziele.length % 2)", JS)
        self.assertIn("wahl.slice(0, wahl.length / 2).map(knopf).join(\"\") + mitte + wahl.slice(wahl.length / 2)", JS)

    def test_5_jarvis_unveraendert(self):
        # Alle Glas-Regeln haengen an html.v2-glas -> ohne die Klasse bleibt Jarvis wie bisher
        block = CSS.split("GLAS G1 (CEO 2026-12-07)")[1]
        for sel in re.findall(r"^([^@\s/{}][^{]*)\{", block, re.M):
            sel = sel.strip()
            if sel.startswith(("0%", "50%", "@keyframes")) or sel == ".v2-tabbar":
                continue
            teile = re.split(r",(?![^()]*\))", sel)                                     # Kommas in :is(...) nicht trennen
            self.assertTrue(all("v2-glas" in t for t in teile if t.strip()), sel)


if __name__ == "__main__":
    unittest.main()
