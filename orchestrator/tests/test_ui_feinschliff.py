"""UI_FEINSCHLIFF F0 (Pruefwerkzeug) und F1 (Kennzahl-Reihe), CEO-Go 2026-12-07.

F1 wurde headless mit echten Daten gemessen (80 Ansichten, iPhone 402 px + Rechner 1440 px): 23 von 29 Reihen-Luecken weg,
keine neuen Befunde. Hier werden die Bausteine geprueft (kein Browser noetig) und der Testserver aus F0 echt gestartet.
"""
import http.client
import importlib.util
import json
import os
import pathlib
import re
import tempfile
import threading
import unittest
from unittest import mock

from orchestrator.channels.web.app import STATIC

ROOT = pathlib.Path(__file__).resolve().parents[2]
JS = (STATIC / "app-v2.js").read_text(encoding="utf-8")
CSS = (STATIC / "style-v2.css").read_text(encoding="utf-8")
WERKZEUG = ROOT / "scripts" / "ui_pruefung"


def _funktion(name):
    return JS.split(f"function {name}(")[1].split("\n}\n")[0]


class TestF1KennzahlReihe(unittest.TestCase):
    def test_1_nur_reine_kennzahl_kacheln(self):
        f = _funktion("istKennzahl")
        self.assertIn('t.hasAttribute("data-wid")', f)                     # Dashboard (frei anordenbar) bleibt aussen vor
        self.assertIn('t.matches(".w8, .w12, .tall")', f)                  # breite Kacheln sind keine Kennzahlen
        self.assertIn('[...t.children].every(c => c.matches(KZ_TEILE))', f)  # Kacheln mit Liste/Tabelle bleiben, wie sie sind
        self.assertIn(".v2-re-balken, .v2-ak-ziel", JS)                     # Fortschrittsbalken (Rechnungen, App) gehoeren dazu

    def test_2_nur_ganze_reihen(self):
        f = _funktion("kennzahlReihen")
        # zusammengefasst wird nur, was am Reihenanfang beginnt und mit der Reihe endet (sonst entstuende eine neue Luecke)
        self.assertIn("if (lauf.length >= 2 && start === 0 && zeilenende) {", f)
        self.assertIn("const sp = kzSpalten(c), neueReihe = pos + sp > 12; if (neueReihe) pos = 0;", f)
        self.assertIn('String(n <= 6 ? n : Math.ceil(n / Math.ceil(n / 5)))', f)   # 7 -> 4+3, 9 -> 5+4
        # Regression aus dem Prototyp: ein Zeilenkommentar hatte das Einfuegen der Reihe verschluckt
        zeile = [z for z in f.splitlines() if "--kz-n" in z][0]
        self.assertNotIn("//", zeile)
        self.assertIn("lauf[0].before(r);", zeile)

    def test_3_nach_jedem_seitenaufbau_vor_dem_zeichnen(self):
        self.assertRegex(JS, r"new MutationObserver\(\(\) => \{ kennzahlReihen\(a\);[^}]*\}\)\.observe\(a, \{ childList: true, subtree: true \}\);")

    def test_4_breiten(self):
        self.assertIn(".v2-kz-reihe { grid-column: 1 / -1; display: grid; gap: 16px; "
                      "grid-template-columns: repeat(var(--kz-n, 4), minmax(0, 1fr)); min-width: 0; }", CSS)
        # muss staerker sein als .v2-tile.w3, das weiter unten steht (sonst verrutschen die App-Kacheln)
        self.assertIn(".v2-grid .v2-kz-reihe > .v2-tile { grid-column: auto; min-width: 0; }", CSS)
        self.assertGreater(CSS.index(".v2-tile.w3 { grid-column: span 3; }"), CSS.index(".v2-grid .v2-kz-reihe > .v2-tile"))
        iphone = CSS.split("@media (max-width: 620px) {\n  .v2-kz-reihe")[1].split("\n}\n")[0]
        self.assertIn("grid-template-columns: repeat(2, minmax(0, 1fr));", iphone)          # iPhone 2 Spalten
        self.assertIn(".v2-grid .v2-kz-reihe > .v2-tile:last-child:nth-child(odd) { grid-column: 1 / -1; }", iphone)

    def test_5_cache_neu(self):
        html = (STATIC / "index-v2.html").read_text(encoding="utf-8")
        self.assertGreaterEqual(int(re.search(r"app-v2\.js\?v=(\d+)", html).group(1)), 239)
        self.assertGreaterEqual(int(re.search(r"style-v2\.css\?v=(\d+)", html).group(1)), 129)


class TestF2KurzeKacheln(unittest.TestCase):
    def test_1_kurze_kachel_endet_mit_inhalt(self):
        f = _funktion("kurzeKacheln")
        self.assertIn("const KURZ_GRENZE = 110;", JS)
        self.assertIn("if (reihe.length < 2) return;", f)                    # nur neben einem Nachbarn
        self.assertIn('if (leer > KURZ_GRENZE) c.classList.add("v2-kurz");', f)
        self.assertIn(".v2-grid > .v2-tile.v2-kurz { align-self: start; }", CSS)
        self.assertIn("new MutationObserver(() => { kennzahlReihen(a); kurzeKacheln(a);", JS)

    def test_2_zeit_als_leiste_ueber_dem_handlungsbedarf(self):
        start = JS.split("const hbKachel = ")[1].split(";\n")[0]
        self.assertIn('"w12 v2-zeit-leiste"', start)
        self.assertLess(start.index("⏱ Zeit"), start.index("⚡ Handlungsbedarf"))    # Zeit oben, auch auf dem iPhone
        self.assertNotIn('"w8"', start)
        self.assertRegex(CSS, r"\.v2-tile\.v2-zeit-leiste \{ display: flex;")

    def test_3_einstellungen_ausgeglichen(self):
        self.assertIn('${tile("🏦 Echtes Depot (Beratung)", a, "w6")}', JS)
        self.assertIn('${tile("💼 Paper-Depot (Spielgeld)", b, "w6")}', JS)
        self.assertIn('${tile("🔔 Benachrichtigungen & Briefings", `<div class="v2-set-zwei">${c}</div>`, "w12")}', JS)
        self.assertIn(".v2-set-zwei { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));", CSS)

    def test_4_investment_stapel(self):
        self.assertIn('${tile("Shortlist (letzter Screen)", `<div class="v2-zwei-spalten">${sl}</div>`, "w8")}', JS)
        self.assertIn('${stapel("w4", tile("Vorschläge (Risk-geprüft)", sug, "w12") + tile("Insider-Signale (SEC Form 4)", ins, "w12"))}', JS)
        self.assertRegex(CSS, r"\.v2-stapel \{[^}]*flex-direction: column[^}]*align-self: start")
        self.assertIn("@media (max-width: 1000px) { .v2-stapel.w4, .v2-stapel.w6, .v2-stapel.w8 { grid-column: span 12; } }", CSS)


class TestF3DirektZu(unittest.TestCase):
    def test_1_karten_fuellen_die_breite_ausgeglichen(self):
        f = _funktion("renderBereich")
        self.assertIn("const nSp = teilErlaubt(b).length, spSpalten = nSp <= 4 ? nSp : Math.ceil(nSp / Math.ceil(nSp / 4));", f)
        self.assertIn('class="v2-sprung v2-sprung-reihe" style="--sp-n:${spSpalten}" data-n="${nSp}"', f)
        self.assertIn(".v2-sprung.v2-sprung-reihe { grid-template-columns: repeat(var(--sp-n, 4), minmax(0, 1fr)); }", CSS)
        # Rechnung wie im Browser: 3 -> 3, 7 -> 4+3, 11 -> 4+4+3
        sp = lambda n: n if n <= 4 else -(-n // -(-n // 4))
        self.assertEqual([sp(n) for n in (3, 7, 11)], [3, 4, 4])

    def test_2_ipad_und_iphone_zwei_spalten(self):
        ipad = CSS.split("@media (max-width: 1000px) {\n  .v2-sprung.v2-sprung-reihe")[1].split("\n}\n")[0]
        self.assertIn("grid-template-columns: repeat(2, minmax(0, 1fr));", ipad)
        self.assertIn("> .v2-sprung-k:last-child:nth-child(odd) { grid-column: 1 / -1; }", ipad)
        iphone = CSS.split("@media (max-width: 620px) {\n  .v2-sprung.v2-sprung-reihe")[1].split("\n}\n")[0]
        self.assertIn("grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px;", iphone)
        self.assertIn(".v2-sprung-reihe .v2-sprung-k { padding: 12px 14px;", iphone)

    def test_3_ein_seiten_bereich_direkt(self):
        self.assertIn("if (teilErlaubt(b).length === 1) return go(teilErlaubt(b)[0]);", _funktion("renderBereich"))


class TestF4Iphone(unittest.TestCase):
    IPHONE = CSS.split("UI_FEINSCHLIFF F4 (CEO 2026-12-07)")[1].split("\n}\n")[0]

    def test_1_nur_listen_tabellen_werden_karten(self):
        f = _funktion("kartenTabellen")
        self.assertIn('if (!kopf.length || !zeilen.some(r => r.matches(".klick, [data-act]"))) return;', f)   # Rechentabellen bleiben
        self.assertIn("if (kopf[i]) td.dataset.label = kopf[i];", f)
        self.assertIn('td.dataset.rolle = "status"', f)

    def test_2_karten_darstellung_nur_iphone(self):
        self.assertIn("@media (max-width: 620px) {", self.IPHONE)
        self.assertIn("#v2-app .v2-karten-tab thead { display: none; }", self.IPHONE)
        self.assertIn("content: attr(data-label); float: left;", self.IPHONE)       # Bezeichnung links, Wert rechts
        self.assertIn('#v2-app .v2-karten-tab td[data-rolle="status"] { grid-column: 2; grid-row: 1; }', self.IPHONE)

    def test_3_gequetschte_zeilen_gestapelt(self):
        f = _funktion("gestapelteZeilen")
        self.assertIn("if (!SCHMAL.matches) return;", f)                            # Rechner und iPad unveraendert
        self.assertIn("g.getBoundingClientRect().width < zb * 0.6", f)
        self.assertIn('const SCHMAL = matchMedia("(max-width: 620px)");', JS)
        self.assertIn("#v2-app .v2-zeile-stapel > .grow { flex: 1 1 100%; order: 2; min-width: 0; }", self.IPHONE)
        self.assertIn("flex-direction: row;", self.IPHONE)                          # OFC: Datum und Betrag in einer Zeile

    def test_4_im_seitenaufbau(self):
        self.assertIn("kennzahlReihen(a); kurzeKacheln(a); kartenTabellen(a); gestapelteZeilen(a);", JS)


class TestF5Rechner(unittest.TestCase):
    def test_1_jede_verwendete_breite_ist_definiert(self):
        # Team und Preisliste nutzten w5/w7, die es nicht gab -> nur ein Viertel breit
        benutzt = set(re.findall(r'"w(\d+)[ "]', JS))
        definiert = set(re.findall(r"\.v2-tile\.w(\d+) \{ grid-column: span", CSS))
        self.assertEqual(benutzt - definiert, set())
        self.assertIn("@media (max-width: 1000px) { .v2-tile.w5, .v2-tile.w7 { grid-column: span 12; } }", CSS)
        self.assertIn("for (const w of [12, 8, 7, 6, 5, 4, 3])", JS)              # Kennzahl-Reihe rechnet mit

    def test_2_ofc_listen_zweispaltig_nur_breit(self):
        f = _funktion("zweispaltigeListen")
        self.assertIn('if (!BREIT.matches || AKTIV !== "ofc") return;', f)
        self.assertIn("if (zeilen.length >= 6 && zeilen.length >= kinder.length * 0.8)", f)
        self.assertIn('const BREIT = matchMedia("(min-width: 1200px)");', JS)
        self.assertIn("#v2-app .v2-liste-zwei { columns: 2; column-gap: 28px; }", CSS)
        self.assertIn("zweispaltigeListen(a);", JS.split("new MutationObserver(() => { kennzahlReihen(a);")[1].split(".observe(")[0])

    def test_3_vertragswerk_volle_breite(self):
        self.assertIn("#v2-app .v2-vt-liste { max-width: none; grid-template-columns: repeat(2, minmax(0, 1fr)); }", CSS)

    def test_4_seiten(self):
        self.assertIn('${tile("Formate", `<div class="v2-form v2-zwei-spalten">${wahl}</div>`, "w7")}', JS)
        self.assertIn(".v2-form.v2-zwei-spalten { display: block; }", CSS)
        self.assertIn('${stapel("w4", (u.verlustvortrag ? tile("Verlustvortrag aus "', JS)
        self.assertIn('letzteUngerade = alle.length % 2 === 1 && i === alle.length - 1', JS)
        self.assertIn('kpiTile("Firmen gesamt", String(u.firmen_gesamt || 0), null, "im CRM").replace(\'class="v2-tile \', \'class="v2-tile w6 \')', JS)
        self.assertIn('c.classList.contains("v2-stapel")', _funktion("kurzeKacheln"))   # Stapel zaehlt als Nachbar


class TestF6Karten(unittest.TestCase):
    def test_1_bf120_html_codes_werden_zeichen(self):
        from orchestrator.channels.web import app as web
        roh = [{"id": "1", "title": "7 tools &#x2014; and they&#039;re FREE &#x1f4d3;", "summary": "a &amp; b", "score": 5}]
        aus = web._ohne_html_codes(roh)
        self.assertEqual(aus[0]["title"], "7 tools \u2014 and they're FREE \U0001f4d3")
        self.assertEqual((aus[0]["summary"], aus[0]["score"]), ("a & b", 5))
        self.assertEqual(roh[0]["summary"], "a &amp; b")                                # Daten bleiben unveraendert
        with mock.patch.object(web.aiinbox_store, "list", return_value=roh):
            self.assertNotIn("&#", json.dumps(web.ai_inbox(), ensure_ascii=False))

    def test_2_mauerwerk(self):
        f = _funktion("mauerwerk")
        self.assertIn("const an = !SCHMAL.matches;", f)                               # iPhone ohne Mauerwerk
        self.assertIn("mauerSpanne(c);", f)
        self.assertIn('"span " + Math.ceil((c.getBoundingClientRect().height + MAUER_ABSTAND) / (MAUER_ZEILE + MAUER_ABSTAND))', _funktion("mauerSpanne"))
        self.assertIn("#v2-app .v2-cards.v2-mauer { grid-auto-rows: 8px; grid-auto-flow: row dense; row-gap: 16px; align-items: start; }", CSS)
        self.assertIn("mauerwerk(a); }", JS)

    def test_2b_karte_waechst_nach_dem_aufbau(self):
        """BF-134: Video laedt nach -> Karte neu vermessen, sonst verdeckt die naechste Karte den Freigabe-Knopf."""
        self.assertIn("new ResizeObserver(es => es.forEach(e => mauerSpanne(e.target)))", JS)
        self.assertIn("MAUER_WAECHTER.observe(c)", _funktion("mauerwerk"))
        self.assertIn("aspect-ratio:9/16;max-height:60vh", _funktion("renderReels"))        # Platz von Anfang an

    def test_3_ipad_zwei_spalten_und_umbruch(self):
        self.assertIn("@media (min-width: 621px) and (max-width: 1000px) { #v2-app .v2-cards { grid-template-columns: repeat(2, minmax(0, 1fr)); } }", CSS)
        self.assertIn("#v2-app .v2-cards .v2-card-h { flex-wrap: wrap; }", CSS)
        self.assertIn("#v2-app .v2-cards .v2-card { overflow-wrap: anywhere; min-width: 0; }", CSS)

    def test_4_ai_inbox_gekuerzt(self):
        self.assertIn('<div class="v2-kuerzen">${esc(it.summary || "")}</div><button class="v2-mehr" data-act="mehr-zeigen" hidden>mehr …</button>', JS)
        self.assertIn('case "mehr-zeigen":', JS)
        self.assertRegex(CSS, r"\.v2-kuerzen \{[^}]*-webkit-line-clamp: 6")
        self.assertRegex(CSS, r"#v2-app \.v2-ai-inbox \.v2-card-h b \{[^}]*-webkit-line-clamp: 4")


class TestF7Kleinigkeiten(unittest.TestCase):
    def test_1_leere_zustaende_als_hinweiskarte(self):
        self.assertIn("#v2-app .v2-cards > .v2-empty { grid-column: 1 / -1; }", CSS)            # Roadmap: nicht in Spalte 1
        self.assertIn(".v2-tile > .v2-tile-h + .v2-empty:last-child, .v2-tile > .v2-empty:only-child)::before { content: \"◌\";", CSS)

    def test_2_iphone_organigramm_eingepasst(self):
        self.assertIn('data-act="mm-gross">🔍 Vergrößern</button>', JS)
        self.assertIn('case "mm-gross":', JS)
        iphone = CSS.split("UI_FEINSCHLIFF F7 (CEO 2026-12-07)")[1].split("\n}\n")[0]
        self.assertIn("#v2-app .v2-mm-scroll:not(.gross) .v2-mm-svg { min-width: 0 !important; width: 100%; height: auto; }", iphone)
        self.assertIn(".v2-nur-schmal { display: inline-flex;", iphone)
        self.assertIn(".v2-nur-schmal { display: none; }", CSS)                                  # Rechner/iPad ohne Knopf

    def test_3_iphone_gate_leiter_zwei_spalten(self):
        iphone = CSS.split("UI_FEINSCHLIFF F7 (CEO 2026-12-07)")[1].split("\n}\n")[0]
        self.assertIn("#v2-app .v2-pl-leiter { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); overflow: visible; }", iphone)

    def test_4_journal_ohne_umbruch(self):
        self.assertIn('<table class="v2-table v2-zahl-tab"><thead><tr><th>Bezahlt am</th><th>Beleg</th>', JS)
        self.assertIn("#v2-app .v2-zahl-tab td:nth-child(-n+2) { white-space: nowrap; }", CSS)


class TestNacharbeitVierReihen(unittest.TestCase):
    """Nacharbeit nach der Gesamtmessung (CEO-Go 2026-12-07): die vier groessten ungleichen Reihen."""

    def test_1_saeulen_stunden_als_leiste(self):
        self.assertIn('${tile("Stunden ohne Auftrag", stunden, "w12 v2-sl v2-sl-std")}\n    ${tile("Belege zuordnen", zuordnen, "w12 v2-sl")}', JS)
        self.assertIn('<div class="v2-zwei-spalten">${ein.map(beleg).join("")}</div>', JS)
        self.assertIn("#v2-app .v2-sl-std .v2-an-zeile.v2-sl-stdform { grid-template-columns: repeat(4, minmax(0, 1fr)); }", CSS)

    def test_2_euer_mit_summen(self):
        self.assertIn('stapel("w4", kpiTile("Einnahmen " + jahr, cent2eur(e.einnahmen_cent)', JS)
        self.assertIn('kpiTile((e.gewinn_cent >= 0 ? "Gewinn " : "Verlust ") + jahr, cent2eur(e.gewinn_cent)', JS)

    def test_3_investment_stapel_und_quellen(self):
        self.assertIn('${stapel("w6", depotEchtTile(DP)', JS)
        self.assertIn("#v2-app #inv-quellen { columns: 2; column-gap: 28px; }", CSS)   # Liste wird nachgeladen -> am Behaelter

    def test_4_reichweiten_zielgruppe_zweispaltig(self):
        self.assertIn('const ziel = (z.geschlecht || []).length ? `<div class="v2-mz-zwei"><div><h3 class="v2-h3">Geschlecht</h3>', JS)


def _lade(name):
    spec = importlib.util.spec_from_file_location(f"ui_pruefung_{name}", WERKZEUG / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestF0Werkzeug(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = pathlib.Path(self.tmp.name)
        (d / "daten.json").write_text(json.dumps({"/api/kunden": {"kunden": [1]}}), encoding="utf-8")
        alt = os.environ.get("UI_PRUEFUNG_DATEN")
        os.environ["UI_PRUEFUNG_DATEN"] = str(d)
        self.addCleanup(lambda: os.environ.__setitem__("UI_PRUEFUNG_DATEN", alt) if alt else os.environ.pop("UI_PRUEFUNG_DATEN", None))
        self.srv = _lade("server")
        self.http = self.srv.http.server.ThreadingHTTPServer(("127.0.0.1", 0), self.srv.H)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.addCleanup(self.http.shutdown)
        self.d = d

    def _get(self, pfad, methode="GET"):
        c = http.client.HTTPConnection("127.0.0.1", self.http.server_address[1], timeout=5)
        c.request(methode, pfad)
        r = c.getresponse()
        return r.status, r.read().decode("utf-8", "replace"), r.getheader("Cache-Control")

    def test_1_seite_mit_messskript_und_ohne_zwischenspeicher(self):
        code, text, cache = self._get("/?seite=kunden&mess=1")
        self.assertEqual(code, 200)
        self.assertIn("window.__audit = function", text)
        self.assertIn('src="/static/app-v2.js', text)
        self.assertEqual(cache, "no-store")                                  # sonst misst der Browser einen alten Stand

    def test_2_daten_nur_aus_der_datei_und_fehlende_werden_notiert(self):
        self.assertEqual(json.loads(self._get("/api/kunden")[1]), {"kunden": [1]})
        self.assertEqual(self._get("/api/gibtsnicht?x=1")[1], "{}")
        self.assertIn("/api/gibtsnicht?x=1", (self.d / "fehlt.txt").read_text())

    def test_3_keine_dateien_ausserhalb_von_static(self):
        self.assertEqual(self._get("/static/../app.py")[0], 404)
        self.assertEqual(self._get("/static/%2e%2e/app.py")[0], 404)

    def test_4_schreibt_nichts(self):
        vorher = sorted(p.name for p in self.d.iterdir())
        self.assertEqual(json.loads(self._get("/api/kunden", "POST")[1]), {"ok": True})
        self.assertEqual(sorted(p.name for p in self.d.iterdir()), vorher)

    def test_5_iphone_rahmen(self):
        code, text, _ = self._get("/rahmen?seite=kunden&h=1200")
        self.assertIn('style="width:402px;height:1200px', text)
        self.assertIn("seite=kunden", text)

    def test_6_daten_nie_im_repo(self):
        self.assertTrue(str(_lade("daten_holen").ORDNER).startswith(str(self.d)))
        self.assertNotIn(str(ROOT), str(self.d))
        self.assertFalse(list(WERKZEUG.glob("*.json")))                      # keine Geschaeftsdaten neben dem Werkzeug
        holen = (WERKZEUG / "daten_holen.py").read_text(encoding="utf-8")
        self.assertNotIn("print(env", holen)                                  # Zugangsdaten werden nie ausgegeben
        self.assertIn('urllib.request.Request("http://localhost:8765" + p', holen)   # nur GET (kein data=)
        self.assertNotIn("data=", holen)

    def test_7_auswertung_vergleicht(self):
        a = _lade("auswerten")
        for lauf, b in (("vorher", [{"art": "reihe-luecke", "frei": 51, "n": 2, "kacheln": ["A"], "y": 1}]), ("nachher", [])):
            (self.d / lauf / "mess").mkdir(parents=True)
            (self.d / lauf / "mess" / "kunden.rechner.json").write_text(json.dumps({"b": b}))
        a.ORDNER = self.d
        self.assertEqual(len(a.befunde("vorher")["kunden.rechner"]["b"]), 1)
        self.assertEqual(a.befunde("nachher")["kunden.rechner"]["b"], [])
        self.assertIn("Luecke rechts 51 %", a.zeile(a.befunde("vorher")["kunden.rechner"]["b"][0]))


if __name__ == "__main__":
    unittest.main()
