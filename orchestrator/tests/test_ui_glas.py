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


def _lin(c):
    c = c / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def _kontrast(a, b):
    la, lb = sorted([0.2126 * _lin(x[0]) + 0.7152 * _lin(x[1]) + 0.0722 * _lin(x[2]) for x in (a, b)], reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _hex(s):
    return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))


def _rgba(s):
    r, g, b, a = [float(x) for x in s.split(",")]
    return (r, g, b), a


def _mix(fg, a, bg):
    return tuple(round(f * a + x * (1 - a)) for f, x in zip(fg, bg))


def _token(block, name):
    m = re.search(name + r":\s*(#[0-9a-fA-F]{6}|rgba\(([^)]*)\))", block)
    return m.group(1) if m.group(1).startswith("#") else m.group(2)


class TestGlasG2(unittest.TestCase):
    """GLAS G2 (Glas-Pruefung 2026-12-07): Lesbarkeit >= 4,5:1 ueber allen Hintergrundfarben, Glas nur auf der Bedienebene,
    Weichen fuer „Transparenz reduzieren“ und „Kontrast erhoehen“."""
    G = CSS.split("GLAS G1 (CEO 2026-12-07)")[1]
    HELL = G.split("html.v2-glas {")[1].split("}")[0]
    DUNKEL = G.split("html.v2-glas.v2-dark {")[1].split("}")[0]
    GRUND_HELL = ["#8fb2ff", "#7fd3ff", "#c7b5ff", "#8ff0dd"]
    GRUND_DUNKEL = ["#1b3fbf", "#0b6fc6", "#3a1d8f", "#08867f"]

    def _min(self, block, grund, flaeche, farbe):
        fl, a = _rgba(_token(block, flaeche))
        return min(_kontrast(_hex(farbe), _mix(fl, a, _hex(b))) for b in grund)

    def test_1_kontrast_inhalt_hell(self):
        for t in ("--v2-red", "--v2-green", "--v2-amber", "--v2-faint"):
            self.assertGreaterEqual(self._min(self.HELL, self.GRUND_HELL, "--v2-card", _token(self.HELL, t)), 4.5, t)
        self.assertGreaterEqual(self._min(self.HELL, self.GRUND_HELL, "--v2-card", "#56657c"), 4.5)   # Nebentext (muted)

    def test_2_kontrast_inhalt_dunkel(self):
        for t in ("--v2-red", "--v2-green", "--v2-amber", "--v2-faint", "--v2-muted"):
            self.assertGreaterEqual(self._min(self.DUNKEL, self.GRUND_DUNKEL, "--v2-card", _token(self.DUNKEL, t)), 4.5, t)

    def test_3_kontrast_leisten(self):
        self.assertGreaterEqual(self._min(self.HELL, self.GRUND_HELL, "--g-glas", "#56657c"), 4.5)
        self.assertGreaterEqual(self._min(self.DUNKEL, self.GRUND_DUNKEL, "--g-glas", _token(self.DUNKEL, "--v2-muted")), 4.5)

    def test_4_glas_nur_bedienebene(self):
        regel = re.search(r"html\.v2-glas :is\(([^)]*)\) \{\s*-webkit-backdrop-filter: none;", self.G)
        self.assertTrue(regel, "Inhaltskarten ohne Unschaerfe")
        for k in (".v2-tile", ".v2-card", ".v2-bereich-k", ".v2-sprung-k"):
            self.assertIn(k, regel.group(1))
        unscharf = re.search(r"html\.v2-glas :is\(([^)]*)\) \{\s*-webkit-backdrop-filter: blur", self.G).group(1)
        for k in (".v2-tile", ".v2-card"):
            self.assertNotIn(k, unscharf)
        self.assertNotIn("saturate(180%)", self.G)

    def test_5_bedienungshilfen(self):
        self.assertIn("@media (prefers-reduced-transparency: reduce), (prefers-contrast: more)", self.G)
        block = self.G.split("@media (prefers-reduced-transparency: reduce), (prefers-contrast: more)")[1]
        self.assertIn("backdrop-filter: none !important", block)
        self.assertIn("@media (prefers-contrast: more)", self.G)

    def test_6_weisse_schrift_auf_status_dunkel(self):
        for sel, farbe in ((r":is\(\.v2-btn\.ok, \.v2-check\.done \.mark\) \{ background: (#[0-9a-f]{6})", None),
                           (r":is\(\.v2-btn\.danger, \.v2-zaehler, \.v2-zeit-chip\) \{ background: (#[0-9a-f]{6})", None)):
            m = re.search(r"html\.v2-glas\.v2-dark " + sel, self.G)
            self.assertTrue(m, sel)
            self.assertGreaterEqual(_kontrast((255, 255, 255), _hex(m.group(1))), 4.5)


if __name__ == "__main__":
    unittest.main()
