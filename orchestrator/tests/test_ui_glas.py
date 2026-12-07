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
        self.assertIn('glas = localStorage.getItem("luna-v2-stil") !== "jarvis"', kopf)   # Standard Glas, vor dem ersten Bild
        self.assertIn('var glas = true;', kopf)                                            # auch ohne Speicher (Safari privat)
        self.assertIn('classList.add("v2-glas")', kopf)
        self.assertIn('id="v2-tabbar"', html)

    def test_2b_standard_glas(self):
        self.assertIn('localStorage.getItem("luna-v2-stil") === "jarvis" ? "jarvis" : "glas"; } catch { return "glas"; }', JS)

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
        self.assertNotIn("tab-luna", JS)                                                   # G6: LUNA-Knopf unten ganz raus

    def test_4_leiste_schlank_nur_glas_iphone(self):
        self.assertIn(".v2-tabbar { display: none; }", CSS)                               # Jarvis/Rechner: keine Leiste
        g6 = CSS.split("GLAS G6 (CEO 2026-12-07)")[-1]
        m = re.search(r"@media \(max-width: 700px\) \{\s*html\.v2-glas \.v2-tabbar \{([^}]*)\}", g6)
        self.assertTrue(m, "Leiste nur im Glas-Stil auf schmalen Bildschirmen")
        regel = m.group(1)
        self.assertIn("height: 56px", regel)                                              # schlank
        self.assertIn("env(safe-area-inset-bottom", regel)                                # iPhone-Rand unten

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
    """Letzte Definition gewinnt (wie im Browser): G3 ueberschreibt G1/G2."""
    m = list(re.finditer(name + r":\s*(#[0-9a-fA-F]{6}|rgba\(([^)]*)\))", block))[-1]
    return m.group(1) if m.group(1).startswith("#") else m.group(2)


def _bloecke(css, kopf):
    """Alle Regel-Koerper mit genau diesem Selektor, aneinandergehaengt (spaetere zuletzt)."""
    return "\n".join(re.findall(r"(?m)^" + re.escape(kopf) + r" \{([^}]*)\}", css))


class TestGlasG2(unittest.TestCase):
    """GLAS G2 (Glas-Pruefung 2026-12-07): Lesbarkeit >= 4,5:1 ueber allen Hintergrundfarben, Glas nur auf der Bedienebene,
    Weichen fuer „Transparenz reduzieren“ und „Kontrast erhoehen“."""
    G = CSS.split("GLAS G1 (CEO 2026-12-07)")[1]
    HELL = _bloecke(G, "html.v2-glas")
    DUNKEL = _bloecke(G, "html.v2-glas.v2-dark")
    # Hintergrundfarben aus dem CSS lesen (letzte Regel gewinnt) -- G3 hat den Hintergrund aufgehellt
    GRUND_HELL = re.findall(r"#[0-9a-fA-F]{6}(?= 0%)", re.findall(r"(?m)^html\.v2-glas #v2-bg \{([^}]*)\}", G)[-1])
    GRUND_DUNKEL = re.findall(r"#[0-9a-fA-F]{6}(?= 0%)", re.findall(r"(?m)^html\.v2-glas\.v2-dark #v2-bg \{([^}]*)\}", G)[-1])

    def _min(self, block, grund, flaeche, farbe):
        fl, a = _rgba(_token(block, flaeche))
        return min(_kontrast(_hex(farbe), _mix(fl, a, _hex(b))) for b in grund)

    def test_1_kontrast_inhalt_hell(self):
        for t in ("--v2-red", "--v2-green", "--v2-amber", "--v2-faint"):
            self.assertGreaterEqual(self._min(self.HELL, self.GRUND_HELL, "--v2-card", _token(self.HELL, t)), 4.5, t)
        self.assertGreaterEqual(self._min(self.HELL, self.GRUND_HELL, "--v2-card", _token(self.HELL, "--v2-muted") if "--v2-muted" in self.HELL else "#56657c"), 4.5)   # Nebentext (muted)

    def test_2_kontrast_inhalt_dunkel(self):
        for t in ("--v2-red", "--v2-green", "--v2-amber", "--v2-faint", "--v2-muted"):
            self.assertGreaterEqual(self._min(self.DUNKEL, self.GRUND_DUNKEL, "--v2-card", _token(self.DUNKEL, t)), 4.5, t)

    def test_3_kontrast_leisten(self):
        self.assertGreaterEqual(self._min(self.HELL, self.GRUND_HELL, "--g-glas", _token(self.HELL, "--v2-muted") if "--v2-muted" in self.HELL else "#56657c"), 4.5)
        self.assertGreaterEqual(self._min(self.DUNKEL, self.GRUND_DUNKEL, "--g-glas", _token(self.DUNKEL, "--v2-muted")), 4.5)

    def test_4_inhalt_mattes_material_bedienung_glas(self):
        self.assertEqual((len(self.GRUND_HELL), len(self.GRUND_DUNKEL)), (4, 4))          # Hintergrund wirklich gelesen
        g3 = self.G.split("GLAS G3")[1]
        inhalt = re.search(r"html\.v2-glas :is\(\.v2-tile, \.v2-card, \.v2-bereich-k, \.v2-sprung-k\) \{([^}]*)\}", g3).group(1)
        self.assertIn("backdrop-filter: blur(20px);", inhalt)                     # matt: Unschaerfe ...
        self.assertNotIn("saturate", inhalt)                                      # ... ohne Glas-Saettigung
        bedienung = re.search(r"html\.v2-glas :is\(\.v2-nav, \.v2-unter button[^)]*\) \{([^}]*)\}", self.G).group(1)
        self.assertIn("saturate(150%)", bedienung)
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


class TestGlasG3(unittest.TestCase):
    """GLAS G3 (CEO 2026-12-07: „zartes Feeling, leicht wirken“): eine Glasleiste ohne Kasten im Kasten, Untermenue ohne
    Einzelkaesten, aktiver Unterpunkt lesbar."""
    G3 = CSS.split("GLAS G3")[1]
    T = TestGlasG2

    def _regel(self, sel):
        return re.search(r"(?m)^" + re.escape(sel) + r" \{([^}]*)\}", self.G3).group(1)

    def test_1_menue_ohne_eigenen_kasten(self):
        # per ID: die aeltere Regel `html.v2-glas :is(.v2-nav, .v2-unter button)` ist spezifischer als `html.v2-glas .v2-nav`
        # und gewann sonst (Fehler der ersten G3-Fassung, im Screenshot gefunden)
        r = self._regel("html.v2-glas #v2-nav")
        for teil in ("background: transparent", "border: 0", "box-shadow: none", "backdrop-filter: none"):
            self.assertIn(teil, r)

    def test_2_untermenue_ohne_einzelkaesten(self):
        r = self._regel("html.v2-glas .v2-unter button")
        self.assertIn("background: transparent", r)
        self.assertIn("border-color: transparent", r)

    def test_3_aktiver_unterpunkt_lesbar(self):
        r = self._regel("html.v2-glas .v2-unter button.active")
        self.assertIn("color: var(--v2-accent)", r)                              # nicht mehr weiss auf weiss
        self.assertIn("html.v2-glas.v2-dark .v2-unter button.active { color: var(--v2-fg); }", self.G3)
        for block, grund, schrift in ((self.T.HELL, self.T.GRUND_HELL, "--v2-accent"), (self.T.DUNKEL, self.T.GRUND_DUNKEL, "--v2-fg")):
            fl, a = _rgba(_token(block, "--g-pille"))
            farbe = _hex(_token(block, schrift))
            self.assertGreaterEqual(min(_kontrast(farbe, _mix(fl, a, _hex(b))) for b in grund), 4.5, schrift)

    def test_5_weisse_schrift_auf_akzent_im_dunkeln(self):
        m = re.search(r"html\.v2-glas\.v2-dark :is\(\.v2-btn\.pri[^)]*\) \{ background: (#[0-9a-f]{6}); \}", self.G3)
        self.assertTrue(m)
        self.assertGreaterEqual(_kontrast((255, 255, 255), _hex(m.group(1))), 4.5)
        self.assertLess(_kontrast((255, 255, 255), _hex(_token(self.T.DUNKEL, "--v2-accent"))), 4.5)   # ohne Regel zu schwach

    def test_4_karten_durchscheinend(self):
        fl, a = _rgba(_token(self.T.HELL, "--v2-card"))
        self.assertLessEqual(a, 0.7)                                              # leicht, nicht deckend
        fl, a = _rgba(_token(self.T.DUNKEL, "--v2-card"))
        self.assertLessEqual(a, 0.7)


class TestGlasG4(unittest.TestCase):
    """GLAS G4 (CEO 2026-12-07): am Rechner jeder Hauptmenuepunkt ein eigener, frei stehender Glas-Chip -- keine gemeinsame
    Pille, keine durchgehende Kopfleiste."""
    G4 = CSS.split("GLAS G4")[1]
    T = TestGlasG2

    def test_1_keine_kopfleiste_am_rechner(self):
        self.assertIn("@media (min-width: 901px)", self.G4)
        r = re.search(r"html\.v2-glas #v2-top \{([^}]*)\}", self.G4).group(1)
        for teil in ("background: transparent", "border: 0", "box-shadow: none", "backdrop-filter: none"):
            self.assertIn(teil, r)

    def test_2_jeder_menuepunkt_ein_chip(self):
        r = re.search(r"html\.v2-glas #v2-nav button, html\.v2-glas #v2-top \.v2-brand[^{]*\{([^}]*)\}", self.G4).group(1)
        for teil in ("background-color: var(--g-chip)", "border: 1px solid var(--g-rand)", "border-radius: 999px",
                     "backdrop-filter: blur(18px)"):
            self.assertIn(teil, r)
        self.assertIn("html.v2-glas #v2-nav { gap: 8px; }", self.G4)               # Abstand: frei stehend
        self.assertIn("html.v2-glas #v2-top .v2-pills { flex-shrink: 0; overflow: visible; }", self.G4)   # nichts abgeschnitten

    def test_4_schmaler_rechner_nur_symbole(self):
        teil = self.G4.split("@media (min-width: 901px) and (max-width: 1680px)")[1].split("\n}\n")[0]
        self.assertIn("html.v2-glas #v2-nav button .t { display: none; }", teil)
        self.assertIn("html.v2-glas #v2-nav button.active .t { display: inline; }", teil)

    def test_3_chip_schrift_lesbar(self):
        chip_hell = _token(_bloecke(self.G4, "html.v2-glas"), "--g-chip")
        chip_dunkel = _token(_bloecke(self.G4, "html.v2-glas.v2-dark"), "--g-chip")
        for block, grund, chip in ((self.T.HELL, self.T.GRUND_HELL, chip_hell), (self.T.DUNKEL, self.T.GRUND_DUNKEL, chip_dunkel)):
            fl, a = _rgba(chip)
            muted = _hex(_token(block, "--v2-muted"))
            self.assertGreaterEqual(min(_kontrast(muted, _mix(fl, a, _hex(b))) for b in grund), 4.5)


class TestGlasG5(unittest.TestCase):
    """GLAS G5 (CEO 2026-12-07): LUNA-Logo und Schriftzug oben links komplett freigestellt."""

    def test_logo_ohne_chip(self):
        g4 = CSS.split("GLAS G4")[1]
        regeln = re.findall(r"html\.v2-glas #v2-top \.v2-brand \{([^}]*)\}", g4)
        letzte = regeln[-1]                                                       # letzte Regel gewinnt
        for teil in ("background: none", "border: 0", "box-shadow: none", "backdrop-filter: none"):
            self.assertIn(teil, letzte)
        # die Chip-Regel davor nennt die Marke noch -> die Freistellung muss danach stehen
        self.assertGreater(g4.index("html.v2-glas #v2-top .v2-brand { height: 40px; padding: 0 6px 0 0;"),
                           g4.index("html.v2-glas #v2-nav button, html.v2-glas #v2-top .v2-brand"))


class TestGlasG6(unittest.TestCase):
    """GLAS G6 (CEO 2026-12-07): Seite verschiebt sich nicht seitlich, Menuebaender wischen und blenden am Rand aus,
    Leiste unten mit allen Bereichen ohne LUNA-Knopf, Seitenmenue klappbar und aus Glas."""
    G6 = CSS.split("GLAS G6 (CEO 2026-12-07)")[-1]

    def test_1_knopfleiste_schiebt_seite_nicht(self):
        # Ursache: schmal .v2-sec-head { flex-wrap: wrap; align-items: flex-start } -> Leiste in voller Knopfbreite
        self.assertIn(".v2-sec-head.stapel { flex-wrap: nowrap; }", CSS)
        self.assertIn(".v2-sec-head.stapel .actions { align-self: stretch; min-width: 0; }", CSS)
        self.assertIn("@media (max-width: 900px) { html, body { overflow-x: clip; } }", CSS)   # Sicherheitsnetz

    def test_2_baender_wischen_und_blenden_aus(self):
        self.assertIn('const BAND_SEL = "#v2-unter, .v2-sec-head.stapel .actions, #v2-tabbar .v2-tabbar-band";', JS)
        self.assertIn('el.classList.toggle("rand-l", max > 1 && el.scrollLeft > 2);', JS)
        self.assertIn('el.classList.toggle("rand-r", max > 1 && el.scrollLeft < max - 2);', JS)
        self.assertIn("requestAnimationFrame(() => baender(true));", JS)                  # aktiver Punkt in die Mitte
        self.assertIn("mask-image: linear-gradient(90deg, transparent 0, #000 var(--g-fl), #000 calc(100% - var(--g-fr)), transparent 100%);", self.G6)
        self.assertIn(".rand-l { --g-fl: var(--g-rand-fade); }", self.G6)
        self.assertIn(".rand-r { --g-fr: var(--g-rand-fade); }", self.G6)
        # randlos bis an den Bildschirmrand, damit die Punkte dort verschwinden
        self.assertIn("margin: -6px calc(-1 * var(--g-app-rand, 16px)) -14px;", self.G6)

    def test_3_leiste_unten_alle_bereiche_ohne_luna(self):
        b = JS.split("function buildTabbar() {")[1].split("\n}\n")[0]
        self.assertIn("leisteGeordnet()", b)                                         # MENUE M3: Inhalt aus den Einstellungen
        self.assertIn("bereicheSichtbar().map(", JS.split("function leistenZiele() {")[1].split("\n}\n")[0])   # alle Bereiche waehlbar
        self.assertNotIn("mitte", b)
        self.assertIn('<div class="v2-tabbar-band">', b)
        self.assertIn("html.v2-glas .v2-tabbar-band > button { flex: 0 0 66px; height: 48px; }", self.G6)

    def test_4_seitenmenue_klappbar_standard_zu(self):
        lade = JS.split("function ladeAuf() {")[1].split("function ladeZu()")[0]
        self.assertIn('data-act="lade-gruppe" aria-expanded="false"', lade)
        self.assertIn('class="v2-lade-unter" id="${uid}" inert>', lade)                  # zugeklappt nicht erreichbar
        self.assertNotIn('v2-lade-unter offen', lade)
        self.assertIn('u.classList.toggle("offen", auf); u.inert = !auf;', lade)
        self.assertIn('case "lade-gruppe": return ladeGruppe(el);', JS)
        # Unterpunkte deutlich anders: kleiner, eingerueckt an einer Linie
        self.assertIn(".v2-lade-e.haupt { font-size: 16px;", CSS)
        self.assertIn(".v2-lade-e.unter { font-size: 14px;", CSS)
        self.assertRegex(CSS, r"\.v2-lade-unter > div \{[^}]*border-left: 2px solid")

    def test_5_seitenmenue_ist_glas_und_lesbar(self):
        regel = re.findall(r"(?m)^html\.v2-glas \.v2-lade \{([^}]*)\}", self.G6)[-1]
        self.assertIn("backdrop-filter: blur(30px)", regel)
        self.assertIn("var(--g-lade)", regel)
        hell, dunkel = _bloecke(self.G6, "html.v2-glas"), _bloecke(self.G6, "html.v2-glas.v2-dark")
        g2 = TestGlasG2()
        for blk, alle, grund in ((hell, TestGlasG2.HELL, TestGlasG2.GRUND_HELL), (dunkel, TestGlasG2.DUNKEL, TestGlasG2.GRUND_DUNKEL)):
            self.assertGreaterEqual(g2._min(blk, grund, "--g-lade", _token(alle, "--v2-muted")), 4.5)
        self.assertIn("html.v2-glas .v2-lade-gruppe.drin { color: var(--v2-fg);", self.G6)   # Akzentblau waere < 4,5:1
        self.assertRegex(self.G6, r"prefers-reduced-transparency: reduce\)[^{]*\{\s*html\.v2-glas \.v2-lade \{[^}]*backdrop-filter: none !important")


if __name__ == "__main__":
    unittest.main()
