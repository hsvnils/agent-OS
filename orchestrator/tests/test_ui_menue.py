"""MENUE M1-M3 (CEO 2026-12-07): Hauptpunkt „Selbststaendigkeit“ (Saeulen, Plan & Meilensteine, Kneipen), Zeit nicht mehr
im Seitenmenue, Hauptmenue frei anordnen (Ziehen am Griff), Leiste unten in den Einstellungen waehlen und anordnen.
Prueft die Bausteine in JS und CSS (kein Browser noetig; Ziehen wurde headless mit Pointer-Events geprueft)."""
import re
import unittest

from orchestrator.channels.web.app import STATIC

JS = (STATIC / "app-v2.js").read_text(encoding="utf-8")
CSS = (STATIC / "style-v2.css").read_text(encoding="utf-8")


def _funktion(name):
    return JS.split(f"function {name}(")[1].split("\n}\n")[0]


class TestMenueM1Selbststaendigkeit(unittest.TestCase):
    def test_1_neuer_bereich(self):
        self.assertIn('{ id: "weg", icon: "🏛", label: "Selbstständigkeit", teile: ["saeulen", "meilensteine", "kneipen"] }', JS)
        for sid, app in (("saeulen", "finanzen"), ("meilensteine", "finanzen"), ("kneipen", "finanzen")):
            self.assertRegex(JS, r'\{ id: "%s", icon: "[^"]+", label: "[^"]+", app: "%s" \}' % (sid, app))
        self.assertIn("RENDER.saeulen = RENDER.meilensteine = RENDER.kneipen = renderFinanzen;", JS)
        self.assertIn('const WEG_TEIL = { saeulen: "saeulen", meilensteine: "plan", kneipen: "kneipen" };', JS)

    def test_2_nur_noch_an_einer_stelle(self):
        tabs = re.search(r'tabs\("finanzen", \[(.*?)\]\)', JS).group(1)
        for alt in ('"saeulen"', '"plan"', '"kneipen"'):
            self.assertNotIn(alt, tabs)                                     # nicht doppelt in den Finanzen
        self.assertIn('if (b.id === "weg") {', JS)                         # Bereichsseite mit eigenen Kennzahlen
        self.assertIn('plan: () => einmal("plan", () => darf("finanzen") ? jget("/api/finanzen/plan")', JS)

    def test_3_zeit_nicht_im_seitenmenue(self):
        self.assertNotIn("zt-fenster", _funktion("ladeAuf"))
        self.assertIn('tile("⏱ Zeit", `<div id="v2-zeit-kachel"', JS)      # Startseite
        self.assertIn('data-act="zeit-start" data-id="${esc(nr)}">▶️ Zeit starten</button>', JS)   # am Auftrag


class TestMenueM2Anordnen(unittest.TestCase):
    def test_1_reihenfolge_ueberall(self):
        self.assertIn("function bereicheSichtbar() {", JS)
        self.assertEqual(JS.count("BEREICHE.filter(b => teilErlaubt(b).length)"), 1)   # nur noch in bereicheSichtbar
        self.assertIn('$("#v2-nav").innerHTML = bereicheSichtbar().map(', JS)
        self.assertIn("const karten = await Promise.all(bereicheSichtbar().map(", JS)
        self.assertIn(": bereicheSichtbar().map(b => {", _funktion("ladeAuf"))
        # neue Bereiche, die noch nicht in der gespeicherten Reihenfolge stehen, kommen ans Ende statt zu fehlen
        self.assertIn("...alle.filter(b => !wunsch.includes(b.id))", _funktion("bereicheSichtbar"))

    def test_2_ziehen_am_griff(self):
        self.assertIn('document.addEventListener("pointerdown", e => {\n  const g = e.target.closest(".v2-sort .v2-griff");', JS)
        self.assertIn('if (sortIds(liste).join() !== vorher) sortiertGespeichert(liste.dataset.sort, sortIds(liste));', JS)
        self.assertRegex(CSS, r"\.v2-griff \{[^}]*touch-action: none")      # Finger zieht, Seite scrollt nicht
        self.assertRegex(CSS, r"\.v2-griff \{[^}]*flex: 0 0 44px; height: 44px")   # Tippflaeche
        self.assertIn('(e.key !== "ArrowUp" && e.key !== "ArrowDown")', JS)   # auch per Tastatur

    def test_3_speichern_geraeteuebergreifend(self):
        f = _funktion("sortiertGespeichert")
        self.assertIn('prefsSpeichern({ menue: ids }); buildShell();', f)
        self.assertIn('jpost("/api/prefs", { prefs: PREFS })', _funktion("prefsSpeichern"))

    def test_4_im_seitenmenue_und_in_den_einstellungen(self):
        lade = _funktion("ladeAuf")
        self.assertIn('sortListe("menue", bereicheSichtbar()', lade)
        self.assertIn('data-act="lade-anordnen">↕ Menü anordnen</button>', lade)
        self.assertIn('${tile("☰ Hauptmenü", menueEinstellHtml(), "w6")}', JS)


class TestMenueM3LeisteUnten(unittest.TestCase):
    def test_1_einstellungen(self):
        self.assertIn('${tile("📱 Leiste unten (iPhone)", leisteEinstellHtml(), "w6")}', JS)
        h = _funktion("leisteEinstellHtml")
        self.assertIn('sortListe("leiste", leisteGeordnet()', h)
        self.assertIn('data-act="leiste-an"', h)

    def test_2_leiste_folgt_der_wahl(self):
        tb = _funktion("buildTabbar")
        self.assertIn("leisteGeordnet().filter(z => z.an)", tb)
        g = _funktion("leisteGeordnet")
        self.assertIn("!aus.includes(z.id)", g)
        self.assertIn('{ id: "start", go: "dash"', _funktion("leistenZiele"))

    def test_3_mindestens_ein_punkt(self):
        self.assertIn("Mindestens ein Punkt bleibt in der Leiste.", _funktion("leisteSetzen"))


class TestKopfzeileAchtBereiche(unittest.TestCase):
    """Mit 8 Bereichen passt die Kopfzeile am Rechner erst ab ~1700 px (gemessen) -- darunter nur Symbole."""

    def test_glas_und_jarvis(self):
        self.assertIn("@media (min-width: 901px) and (max-width: 1680px) {", CSS)
        self.assertIn("@media (min-width: 901px) and (max-width: 1320px) { .v2-nav button .t { display: none; } "
                      ".v2-nav button.active .t { display: inline; } }", CSS)


if __name__ == "__main__":
    unittest.main()
