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


class TestHinterProxy(TestServer):
    """MP6 Teil A: echte Absender-IP nur mit Schalter (sonst Kopf ignoriert), HSTS nur bei HTTPS."""

    def anmelden(self, ip=None, https=False):
        h = {"Content-Type": "application/x-www-form-urlencoded"} | ({"X-Real-IP": ip} if ip else {}) | (
            {"X-Forwarded-Proto": "https"} if https else {})
        req = urllib.request.Request(self.url + "/anmelden", data=b"email=a%40example.org", headers=h)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers)

    def test_ohne_schalter_kopf_ignoriert(self):
        codes = [self.anmelden(ip=f"203.0.113.{i}")[0] for i in range(11)]
        self.assertEqual(codes[-1], 429)                                         # alle zaehlen als dieselbe Adresse
        self.assertNotIn("Strict-Transport-Security", self.anmelden(https=True)[1])

    def test_mit_schalter_je_echter_ip(self):
        with mock.patch.object(sv, "HINTER_PROXY", True):
            codes = [self.anmelden(ip=f"203.0.113.{i}")[0] for i in range(11)]
            self.assertEqual(set(codes), {200})                                  # je echter IP eigene Grenze
            codes = [self.anmelden(ip="198.51.100.7")[0] for _ in range(11)]
            self.assertEqual(codes[-1], 429)
            self.assertIn("Strict-Transport-Security", self.anmelden(ip="198.51.100.8", https=True)[1])
        self.assertIn(b"hsvinside.de/datenschutz/", urllib.request.urlopen(self.url + "/").read())


class _OhneWeiter(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class TestBereich(TestServer):
    """MP2: Anmeldung und Mitgliederbereich -- nur eigene Daten (B3), nur eigene PDFs (B4), Cookie, Abmelden mit CSRF."""
    SID = "S" * 43

    def setUp(self):
        super().setUp()
        a = self.daten / "auszug"
        (a / "m").mkdir()
        (a / "t").mkdir()
        self.pdf_eigen, self.pdf_fremd = "a" * 32, "b" * 32
        (a / "t" / f"{self.pdf_eigen}.pdf").write_bytes(b"%PDF-eigen")
        (a / "t" / f"{self.pdf_fremd}.pdf").write_bytes(b"%PDF-fremd")
        t = {"spiel": "HSV – Test", "datum": "2026-12-11", "pdf": self.pdf_eigen, "wallet": "https://wallet.example/x",
             "rolle": "besteller", "kommend": True}
        (a / "m" / "0001.json").write_text(json.dumps({"nr": "0001", "vorname": "Gordon", "nachname": "Test", "tickets": [t],
                                                       "whatsapp": [{"titel": "Gruppe", "url": "https://chat.whatsapp.com/X"}]}))
        (a / "m" / "0003.json").write_text(json.dumps({"nr": "0003", "vorname": "Erika", "nachname": "Fremd",
                                                       "tickets": [t | {"pdf": self.pdf_fremd}]}))
        self.sitzung({sv._h(self.SID): {"nrs": ["0001"], "ablauf": "2099-01-01T00:00:00+00:00"}})
        self.op = urllib.request.build_opener(_OhneWeiter)

    def sitzung(self, s):
        (self.daten / "auszug" / "sitzungen.json").write_text(json.dumps(s))

    def hole(self, pfad, sid=None, daten=None):
        h = {"Cookie": f"hsvi={sid}"} if sid else {}
        body = urllib.parse.urlencode(daten).encode() if daten is not None else None
        if body is not None:
            h["Content-Type"] = "application/x-www-form-urlencoded"
        try:
            with self.op.open(urllib.request.Request(self.url + pfad, data=body, headers=h)) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()

    def test_ohne_sitzung_zur_anmeldung(self):
        for sid in (None, "kaputt", "X" * 43):
            code, h, _ = self.hole("/mein/tickets", sid)
            self.assertEqual((code, h.get("Location")), (303, "/anmelden"))
        self.sitzung({sv._h(self.SID): {"nrs": ["0001"], "ablauf": "2020-01-01T00:00:00+00:00"}})   # abgelaufen
        self.assertEqual(self.hole("/mein", self.SID)[0], 303)

    def test_nur_eigene_daten_und_pdfs(self):
        code, _, body = self.hole("/mein", self.SID)
        self.assertEqual(code, 200)
        self.assertIn(b"Gordon", body)
        self.assertIn(b"https://chat.whatsapp.com/X", body)
        code, _, body = self.hole("/mein/daten?nr=0003", self.SID)                    # fremde Nummer in der Adresse
        self.assertNotIn(b"Erika", body)
        self.assertIn(b"Gordon", body)
        self.assertEqual(self.hole(f"/mein/ticket/{self.pdf_eigen}.pdf", self.SID)[2], b"%PDF-eigen")
        self.assertEqual(self.hole(f"/mein/ticket/{self.pdf_fremd}.pdf", self.SID)[0], 404)
        self.assertEqual(self.hole(f"/mein/ticket/{self.pdf_fremd}.pdf?nr=0003", self.SID)[0], 404)
        self.assertEqual(self.hole("/mein/ticket/../m/0003.json", self.SID)[0], 404)

    def test_anmelden_immer_gleiche_antwort(self):
        a = self.hole("/anmelden", daten={"email": "gibts@example.org"})[2]
        b = self.hole("/anmelden", daten={"email": "gibtsnicht@example.org"})[2]
        self.assertEqual(a, b)
        self.assertEqual(sorted((j["art"], j["email"]) for j in self.jobs()),        # gleiche Sekunde -> Reihenfolge offen
                         [("login", "gibts@example.org"), ("login", "gibtsnicht@example.org")])

    def test_login_setzt_cookie_und_abmelden_braucht_csrf(self):
        def luna():
            for _ in range(80):
                j = [x for x in self.jobs() if x["art"] == "login_einloesen"]
                if j:
                    s = json.loads((self.daten / "auszug" / "sitzungen.json").read_text())
                    s[j[0]["sitzung"]] = {"nrs": ["0001"], "ablauf": "2099-01-01T00:00:00+00:00"}
                    self.sitzung(s)
                    e = self.daten / "queue" / "ergebnis"
                    e.mkdir(parents=True, exist_ok=True)
                    (e / f"{j[0]['id']}.json").write_text(json.dumps({"ok": True, "grund": "angemeldet"}))
                    return
                time.sleep(0.05)
        self.assertIn(b'method="post"', self.hole("/login?t=" + "A" * 43)[2])          # GET loest nichts aus
        self.assertEqual(self.jobs(), [])
        threading.Thread(target=luna, daemon=True).start()
        code, h, _ = self.hole("/login", daten={"t": "A" * 43})
        self.assertEqual((code, h["Location"]), (303, "/mein"))
        ck = h["Set-Cookie"]
        self.assertIn("HttpOnly", ck)
        self.assertIn("SameSite=Strict", ck)
        sid = ck.split(";")[0].split("=", 1)[1]
        self.assertEqual(self.hole("/mein", sid)[0], 200)
        self.hole("/abmelden", sid, {"c": "falsch"})                                   # ohne gueltiges CSRF-Token
        self.assertFalse(any(j["art"] == "abmelden" for j in self.jobs()))
        code, h, _ = self.hole("/abmelden", sid, {"c": sv.csrf(sid)})
        self.assertIn("Max-Age=0", h["Set-Cookie"])
        self.assertTrue(any(j["art"] == "abmelden" and j["sitzung"] == sv._h(sid) for j in self.jobs()))


class TestAendern(TestBereich):
    """MP4/MP5: Formulare nur mit Sitzung, CSRF-Token und eigener Nummer; Kuendigung nur mit Haken."""

    def test_ohne_csrf_oder_fremde_nummer_kein_auftrag(self):
        for daten in ({"nr": "0001", "handy": "1"}, {"nr": "0003", "c": sv.csrf(self.SID)}):
            code, h, _ = self.hole("/mein/daten", self.SID, daten)
            self.assertEqual((code, h.get("Location")), (303, "/anmelden"))
        self.assertEqual(self.hole("/mein/daten", None, {"nr": "0001", "c": sv.csrf(self.SID)})[0], 303)
        self.assertEqual(self.jobs(), [])

    def test_kuendigung_braucht_haken_und_daten_gehen_als_auftrag(self):
        _, _, body = self.hole("/mein/kuendigen", self.SID, {"nr": "0001", "c": sv.csrf(self.SID)})
        self.assertIn("Bitte bestätige".encode(), body)
        self.assertEqual(self.jobs(), [])
        _, _, body = self.hole("/mein/email", self.SID, {"nr": "0001", "c": sv.csrf(self.SID), "email": "kaputt"})
        self.assertIn("gültige E-Mail".encode(), body)
        self.assertEqual(self.jobs(), [])
        with mock.patch.object(sv.Handler, "_warten", staticmethod(lambda jid: {"ok": True, "grund": "gespeichert"})):
            _, _, body = self.hole("/mein/daten", self.SID, {"nr": "0001", "c": sv.csrf(self.SID), "handy": "0170 1"})
        self.assertIn(b"Gespeichert.", body)
        j = self.jobs()[0]
        self.assertEqual((j["art"], j["nr"], j["sitzung"], j["felder"]["handy"]), ("daten", "0001", sv._h(self.SID), "0170 1"))

    def test_seiten_und_stil_mit_version(self):
        _, _, body = self.hole("/mein/daten", self.SID)
        self.assertIn(b"Mitgliedsnummer:", body)
        self.assertIn(f"/style.css?v={sv.CSS_V}".encode(), body)
        self.assertIn(b"Mitgliedschaft k\xc3\xbcndigen", body)
        self.assertEqual(self.hole("/mein/kuendigen", self.SID)[0], 200)
        self.assertIn(b'method="post"', self.hole("/mail-bestaetigen?t=" + "A" * 43)[2])
        self.assertEqual(self.jobs(), [])


    def test_karten_bewerben_und_verbinden(self):
        m = json.loads((self.daten / "auszug" / "m" / "0001.json").read_text())
        m["karten"] = {"spiele": [{"kennung": "22", "titel": "22. Spieltag", "gegner": "TSG <X>", "heim": True, "von": "2027-02-19",
                                   "bis": "2027-02-21", "frist": "2026-12-13", "offen": True, "hinweis": ""}],
                       "bewerbungen": {}, "berechtigt": {"0001": [], "0002": []}, "namen": {"0001": "Gordon", "0002": "Ute"},
                       "verbunden": {"aktiv": [{"vid": "V-1", "nr": "0002", "name": "Ute", "rolle": "besteller"}], "eingehend": [],
                                     "ausgehend": []}, "besteller": "", "hinweise": ["Keine Stehplätze."], "max_verbunden": 3}
        (self.daten / "auszug" / "m" / "0001.json").write_text(json.dumps(m))
        _, _, body = self.hole("/mein/karten", self.SID)
        self.assertIn(b'name="fuer" value="0002"', body)
        self.assertIn("TSG &lt;X&gt;".encode(), body)
        self.assertIn("Bewerben bis 13.12.2026".encode(), body)
        with mock.patch.object(sv.Handler, "_warten", staticmethod(lambda jid: {"ok": True, "grund": "beworben"})):
            body = urllib.parse.urlencode([("c", sv.csrf(self.SID)), ("nr", "0001"), ("kennung", "22"), ("fuer", "0001"),
                                           ("fuer", "0002")]).encode()
            req = urllib.request.Request(self.url + "/mein/karten/bewerben", data=body, headers={
                "Cookie": f"hsvi={self.SID}", "Content-Type": "application/x-www-form-urlencoded"})
            with self.op.open(req) as r:
                self.assertIn("Bewerbung ist eingegangen".encode(), r.read())
        j = self.jobs()[0]
        self.assertEqual((j["art"], j["kennung"], j["fuer"], j["nr"]), ("bewerben", "22", ["0001", "0002"], "0001"))
        self.hole("/mein/verbinden", self.SID, {"nr": "0001", "c": "falsch", "ziel": "0005"})   # ohne CSRF kein Auftrag
        self.assertEqual(len(self.jobs()), 1)


if __name__ == "__main__":
    unittest.main()
