"""OFC_PORTAL MP3: Formular-Container -- Sicherheits-Header, Fallenfeld, Mindestzeit, Grenzen, Vorpruefung, Auftrag in der
Warteschlange, Bestaetigung nur per Knopf (POST), keine Imports aus `orchestrator/`. Erfundene Daten."""
import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock

from ofc_portal import server as sv

SATZUNG = {"id": "F2", "ausgabestand": "2026-11-30", "titel": "Satzung", "untertitel": "",
           "paragraphen": [{"nr": 1, "titel": "Name", "absaetze": ["Der Fanclub heißt <Test>."]}]}


def gueltig(**k):
    d = {"anrede": "Frau", "vorname": "Erika", "nachname": "Beispiel", "email": "erika@example.org", "handy": "0170 1234567",
         "strasse": "Musterweg 1", "plz": "22889", "ort": "Musterstadt", "geburtstag": "1990-05-04", "mitgliedschaft": "gold",
         "hsv_mitglied": "nein", "satzung_ok": "1", "datenschutz_ok": "1", "satzung_fassung": "F2"}
    return d | k


class TestOhneServer(unittest.TestCase):
    def test_keine_imports_aus_orchestrator(self):
        quelle = Path(sv.__file__).read_text(encoding="utf-8")
        self.assertNotIn("orchestrator", quelle.replace("`orchestrator/`", ""))

    def test_vorpruefen(self):
        self.assertEqual(sv.vorpruefen(gueltig()), {})
        self.assertIn("foerder_betrag", sv.vorpruefen(gueltig(mitgliedschaft="foerder", foerder_betrag="40")))
        self.assertEqual(sv.vorpruefen(gueltig(mitgliedschaft="foerder", foerder_betrag="40,01")), {})
        self.assertEqual(set(sv.vorpruefen(gueltig(geburtstag="2015-01-01"))), {"erz_name", "erz_email", "erz_ok"})

    def test_zeitmarke(self):
        m = sv.zeit_marke()
        self.assertFalse(sv.zeit_ok(m))                                          # zu schnell (< 5 s)
        self.assertTrue(sv.zeit_ok(m, time.time() + 10))
        self.assertFalse(sv.zeit_ok(m.split(".")[0] + ".falsch", time.time() + 10))   # gefaelscht
        self.assertFalse(sv.zeit_ok(m, time.time() + 7 * 3600))                  # zu alt

    def test_grenze(self):
        sv._ZAEHLER.clear()
        self.assertTrue(all(sv.grenze_ok("antrag", "1.2.3.4") for _ in range(5)))
        self.assertFalse(sv.grenze_ok("antrag", "1.2.3.4"))
        self.assertTrue(sv.grenze_ok("antrag", "5.6.7.8"))


class TestServer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.daten = Path(self.tmp.name)
        (self.daten / "auszug").mkdir()
        (self.daten / "auszug" / "satzung.json").write_text(json.dumps(SATZUNG), encoding="utf-8")
        (self.daten / "auszug" / "satzung.pdf").write_bytes(b"%PDF-test")
        self.p = mock.patch.object(sv, "DATEN", self.daten)
        self.p.start()
        sv._ZAEHLER.clear()
        self.srv = sv.ThreadingHTTPServer(("127.0.0.1", 0), sv.Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.p.stop()
        self.tmp.cleanup()

    def get(self, pfad):
        try:
            with urllib.request.urlopen(self.url + pfad) as r:
                return r.status, dict(r.headers), r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read().decode()

    def post(self, pfad, daten):
        body = urllib.parse.urlencode(daten).encode()
        req = urllib.request.Request(self.url + pfad, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def jobs(self):
        return [json.loads(p.read_text()) for p in sorted((self.daten / "queue" / "eingang").glob("*.json"))] \
            if (self.daten / "queue" / "eingang").is_dir() else []

    def test_formular_header_und_escaping(self):
        code, h, body = self.get("/")
        self.assertEqual(code, 200)
        self.assertIn("default-src 'none'", h["Content-Security-Policy"])
        self.assertEqual((h["X-Frame-Options"], h["Referrer-Policy"]), ("DENY", "no-referrer"))
        self.assertIn("Der Fanclub heißt &lt;Test&gt;.", body)                   # Satzung escaped
        self.assertNotIn("<script", body)
        self.assertIn('name="satzung_fassung" value="F2"', body)
        self.assertEqual(self.get("/satzung.pdf")[0], 200)
        self.assertEqual(self.get("/../auszug/satzung.json")[0], 404)

    def test_antrag_landet_in_der_warteschlange(self):
        marke = sv.zeit_marke()
        with mock.patch.object(sv.time, "time", return_value=time.time() + 10):
            code, body = self.post("/antrag", gueltig(t=marke))
        self.assertEqual(code, 200)
        self.assertIn("Fast geschafft", body)
        j = self.jobs()
        self.assertEqual((len(j), j[0]["art"], j[0]["daten"]["email"]), (1, "antrag", "erika@example.org"))

    def test_gegenproben_falle_zu_schnell_fehler(self):
        self.post("/antrag", gueltig(t=sv.zeit_marke()))                         # zu schnell
        marke = sv.zeit_marke()
        with mock.patch.object(sv.time, "time", return_value=time.time() + 10):
            self.post("/antrag", gueltig(t=marke, webseite="http://spam"))       # Fallenfeld
            code, body = self.post("/antrag", gueltig(t=marke, email="kaputt"))  # Fehler -> Formular mit Hinweis
        self.assertIn("Bitte eine gültige E-Mail-Adresse.", body)
        self.assertEqual(self.jobs(), [])

    def test_bestaetigung_nur_per_knopf(self):
        tok = "A" * 43
        code, _h, body = self.get(f"/bestaetigen?t={tok}")
        self.assertEqual(code, 200)
        self.assertIn('method="post"', body)
        self.assertEqual(self.jobs(), [])                                        # GET loest nichts aus (Mail-Scanner)

        def antwort():                                                           # LUNA-OS spielen
            for _ in range(40):
                j = self.jobs()
                if j:
                    e = self.daten / "queue" / "ergebnis"
                    e.mkdir(parents=True, exist_ok=True)
                    (e / f"{j[0]['id']}.json").write_text(json.dumps({"ok": True, "grund": "bestaetigt"}))
                    return
                time.sleep(0.05)
        threading.Thread(target=antwort, daemon=True).start()
        code, body = self.post("/bestaetigen", {"t": tok})
        self.assertIn("bestätigt", body)
        self.assertEqual(self.jobs()[0]["token"], tok)

    def test_groesse_und_grenze(self):
        code, _ = self.post("/antrag", {"x": "y" * 40000})
        self.assertEqual(code, 400)
        for _ in range(5):
            self.post("/antrag", gueltig())
        self.assertEqual(self.post("/antrag", gueltig())[0], 429)


if __name__ == "__main__":
    unittest.main()
