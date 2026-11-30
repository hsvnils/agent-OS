"""OFC E1/E2: eigene Zahlung von Hand (z. B. privat per PayPal bezahlt, keine Mail im Fanclub-Postfach) -- nur mit Text,
Aendern/Zuruecknehmen nur mit Grund (Verlauf bleibt); ausgelegt (privat/bar) -> kein Abgang in der Kasse, offene Auslage bis
zur zugeordneten Erstattung; vom Fanclub-Konto -> Abgang wie eine PayPal-Zahlung. Kein Netz, kein echter Versand."""
import unittest
from datetime import date

from orchestrator.core import ofc_zahlung as oz
from orchestrator.core.ofc_kasse import buchung_anlegen, buchungen, storno
from orchestrator.core.ofc_saison import saison_summen
from orchestrator.core.ofc_store import spiel_detail
from orchestrator.tests.test_angebote import ApiBasis
from orchestrator.tests.test_ofc_tv4 import _Basis

SP = "HSV vs FCB"
HEUTE = date.today().isoformat()


class _Hand(_Basis):
    def vermerken(self, weg="privat", betrag=5000, notiz="privat per PayPal, Comdirect"):
        return oz.hand_vermerken(self.st, SP, weg=weg, datum=HEUTE, betrag_cent=betrag, notiz=notiz)

    def kasse_ids(self):
        return [b["id"] for b in buchungen(self.st.stand()) if b["quelle"] == "zahlung"]


class TestVermerken(_Hand):
    def test_nur_mit_text_und_gueltigen_feldern(self):
        self.assertIn("Eigene Zahlung nicht zugeordnet", spiel_detail(self.st, SP)["hinweise"])
        for kw in ({"notiz": ""}, {"notiz": " ab "}, {"betrag": 0}, {"betrag": -5}, {"weg": "kredit"}):
            self.assertFalse(self.vermerken(**kw)["ok"], kw)
        self.assertFalse(oz.hand_vermerken(self.st, SP, weg="privat", datum="31.12.", betrag_cent=1, notiz="abc")["ok"])
        self.assertFalse(oz.hand_vermerken(self.st, "gibts nicht", weg="privat", datum=HEUTE, betrag_cent=1, notiz="abc")["ok"])
        self.assertEqual(self.st.stand()["zahlungen"], {})                                     # nichts gespeichert
        r = self.vermerken()
        self.assertTrue(r["ok"] and r["auslage"], r)
        d = spiel_detail(self.st, SP)
        self.assertNotIn("Eigene Zahlung nicht zugeordnet", d["hinweise"])                     # Hinweis weg
        z = d["zahlungen"][0]
        self.assertEqual((z["notiz"], z["weg_text"], d["bezahlt_cent"]), ("privat per PayPal, Comdirect",
                                                                           oz.WEGE["privat"], 5000))
        self.assertEqual(d["zahlung_verlauf"][0]["aktion"], "vermerkt")

    def test_privat_nicht_in_kasse_fanclub_schon(self):
        self.vermerken(weg="privat")
        self.vermerken(weg="bar", betrag=1000, notiz="bar am Schalter")
        self.assertEqual(self.kasse_ids(), [])                                                   # Kasse unberuehrt
        r = self.vermerken(weg="fanclub", betrag=700, notiz="Lastschrift Fanclub-Konto")
        self.assertEqual(self.kasse_ids(), [f"zahlung:{r['id']}"])                               # Gegenprobe: Abgang
        b = [b for b in buchungen(self.st.stand()) if b["quelle"] == "zahlung"][0]
        self.assertEqual(b["betrag_cent"], -700)
        self.assertIn("(von Hand)", b["text"])
        su = saison_summen(self.st.stand())
        self.assertEqual((su["eigene_zahlungen_cent"], su["ausgelegt_offen_cent"]), (6700, 6000))

    def test_zuordnen_der_liste_greift_nicht(self):
        zid = self.vermerken()["id"]
        self.assertFalse(oz.zuordnen(self.st, zid, "")["ok"])
        self.assertEqual(self.st.stand()["zahlungen"][zid]["spiel"], SP)


class TestAendern(_Hand):
    def test_aendern_und_zuruecknehmen_nur_mit_grund(self):
        zid = self.vermerken()["id"]
        self.assertFalse(oz.hand_aendern(self.st, zid, grund="", betrag_cent=4000)["ok"])
        self.assertFalse(oz.hand_aendern(self.st, zid, grund="x", zuruecknehmen=True)["ok"])
        self.assertEqual(self.st.stand()["zahlungen"][zid]["betrag_cent"], 5000)
        r = oz.hand_aendern(self.st, zid, grund="Gebuehr vergessen", betrag_cent=5250, weg="fanclub")
        self.assertEqual(r["geaendert"], 2)
        self.assertEqual(self.kasse_ids(), [f"zahlung:{zid}"])                                   # jetzt Kasse
        self.assertEqual(oz.hand_aendern(self.st, zid, grund="nochmal", betrag_cent=5250)["geaendert"], 0)
        self.assertTrue(oz.hand_aendern(self.st, zid, grund="doppelt erfasst", zuruecknehmen=True)["ok"])
        d = spiel_detail(self.st, SP)
        self.assertEqual((d["zahlungen"], d["bezahlt_cent"], self.kasse_ids()), ([], 0, []))
        self.assertIn("Eigene Zahlung nicht zugeordnet", d["hinweise"])                         # Hinweis wieder da
        self.assertEqual([v["aktion"] for v in d["zahlung_verlauf"]], ["zurückgenommen", "geändert", "vermerkt"])
        self.assertIn(zid, self.st.stand()["zahlungen"])                                         # nichts geloescht
        self.assertFalse(oz.hand_aendern(self.st, zid, grund="wieder", betrag_cent=1)["ok"])

    def test_paypal_zahlung_nicht_hier_aenderbar(self):
        self.st.erfassen("ofc_zahlung", {"id": "p-1", "art": "gesendet", "betrag_cent": 100, "datum": HEUTE, "spiel": SP,
                                         "zuordnung": "auto"})
        self.assertFalse(oz.hand_aendern(self.st, "p-1", grund="test", zuruecknehmen=True)["ok"])


class TestErstattung(_Hand):
    def rueckzahlung(self, betrag=-5000, text="Rueckzahlung Auslage an Nils"):
        buchung_anlegen(self.st, datum=HEUTE, betrag_cent=betrag, kategorie="auslagen", text=text)
        return [b["id"] for b in buchungen(self.st.stand()) if b["text"].startswith(text)][0]

    def test_zuordnen_loesen_und_nie_doppelt(self):
        a1 = self.vermerken()["id"]
        a2 = self.vermerken(betrag=3000, notiz="zweite Auslage")["id"]
        self.assertEqual(oz.auslagen_offen_cent(self.st.stand()), 8000)
        self.assertFalse(oz.erstattung_kandidaten(self.st.stand(), a1)["kandidaten"])          # noch keine Abgaenge
        bid = self.rueckzahlung()
        self.rueckzahlung(-100, "Gebuehr")
        fz = self.vermerken(weg="fanclub", betrag=5000, notiz="Fanclub zahlt Eventim")["id"]
        k = oz.erstattung_kandidaten(self.st.stand(), a1)["kandidaten"]
        self.assertEqual((k[0]["id"], k[0]["passt"]), (bid, True))                              # passender Betrag zuerst
        self.assertNotIn(f"zahlung:{fz}", [x["id"] for x in k])                                  # Eventim-Zahlung keine Erstattung
        self.assertFalse(oz.erstattung_setzen(self.st, a1, "kasse:gibtsnicht")["ok"])
        self.assertTrue(oz.erstattung_setzen(self.st, a1, bid)["ok"])
        st = self.st.stand()
        self.assertEqual(oz.auslagen_offen_cent(st), 3000)
        self.assertEqual(saison_summen(st)["ausgelegt_offen_cent"], 3000)
        self.assertIn("Erstattung Auslage", [b for b in buchungen(st) if b["id"] == bid][0]["text"])
        self.assertNotIn(bid, [b["id"] for b in oz.erstattung_kandidaten(st, a2)["kandidaten"]])  # nie doppelt
        self.assertFalse(oz.erstattung_setzen(self.st, a2, bid)["ok"])
        self.assertFalse(oz.hand_aendern(self.st, a1, grund="Betrag", betrag_cent=1)["ok"])      # erst Erstattung loesen
        self.assertFalse(oz.erstattung_setzen(self.st, a1, "", grund="")["ok"])                  # loesen nur mit Grund
        self.assertTrue(oz.erstattung_setzen(self.st, a1, "", grund="falsche Buchung")["ok"])
        self.assertEqual(oz.auslagen_offen_cent(self.st.stand()), 8000)

    def test_kassenbuch_zeigt_schuld_und_bericht_bleibt_stimmig(self):
        from orchestrator.core.ofc_kasse import anfangsbestand_setzen, kassenbericht, kassenbuch
        anfangsbestand_setzen(self.st, "2026-01-01", 20000)
        a1 = self.vermerken()["id"]
        kb = kassenbuch(self.st.stand())
        self.assertEqual((kb["kassenstand_cent"], kb["auslagen_offen_cent"], kb["verfuegbar_cent"]), (20000, 5000, 15000))
        self.assertEqual([a["id"] for a in kb["auslagen"]], [a1])
        jahr = int(HEUTE[:4])
        self.assertEqual(kassenbericht(self.st.stand(), jahr)["auslagen_offen_cent"], 5000)
        bid = self.rueckzahlung()                                                                # Kategorie Auslagen
        oz.erstattung_setzen(self.st, a1, bid)
        kb = kassenbuch(self.st.stand())
        self.assertEqual((kb["kassenstand_cent"], kb["auslagen_offen_cent"], kb["verfuegbar_cent"]), (15000, 0, 15000))
        self.assertEqual([b for b in kb["buchungen"] if b["id"] == bid][0]["kategorie"], "tickets")   # einmal Ausgabe Tickets
        kb_ = kassenbericht(self.st.stand(), jahr)
        self.assertEqual((kb_["endbestand_cent"], kb_["ausgaben_cent"], kb_["auslagen_offen_cent"]), (15000, -5000, 0))

    def test_stornierte_buchung_zaehlt_nicht_als_erstattung(self):
        a1 = self.vermerken()["id"]
        bid = self.rueckzahlung()
        oz.erstattung_setzen(self.st, a1, bid)
        self.assertEqual(oz.auslagen_offen_cent(self.st.stand()), 0)
        storno(self.st, bid.split(":", 1)[1])
        self.assertEqual(oz.auslagen_offen_cent(self.st.stand()), 5000)                          # Gegenprobe

    def test_fanclub_zahlung_ist_keine_auslage(self):
        z = self.vermerken(weg="fanclub")["id"]
        self.assertFalse(oz.erstattung_kandidaten(self.st.stand(), z)["ok"])
        self.assertEqual(oz.auslagen(self.st.stand()), [])


class TestApi(ApiBasis):
    def test_endpunkte_nur_ceo_und_mit_bestaetigung(self):
        import tempfile
        from pathlib import Path
        from unittest import mock

        from orchestrator.core import ofc
        from orchestrator.core.ofc_store import OfcStore, import_anwenden
        from orchestrator.tests.test_ofc import _pdf_als_text
        from orchestrator.tests.test_ofc_store import _saison
        with tempfile.TemporaryDirectory() as tmp:
            saison = _saison(Path(tmp))
            st = OfcStore(Path(tmp) / "fanclub")
            with mock.patch.object(ofc, "pdf_text", _pdf_als_text), mock.patch.object(ofc, "nas_ordner", return_value=saison):
                import_anwenden(st, saison)
                with mock.patch.object(self.w, "_ofc_store", return_value=st):
                    url = f"/api/ofc/spiel/{SP}/eigene_zahlung"
                    body = {"weg": "privat", "datum": HEUTE, "betrag_cent": 5000, "notiz": "privat bezahlt"}
                    self.assertFalse(self.c.post(url, json=body).json()["ok"])
                    self.assertEqual(st.stand()["zahlungen"], {})
                    zid = self.c.post(url, json=body | {"bestaetigt": True}).json()["id"]
                    self.assertTrue(self.c.get(f"/api/ofc/spiel/{SP}").json()["zahlungen"][0]["hand"])
                    self.assertEqual(self.c.get("/api/ofc/auslagen").json()["offen_cent"], 5000)
                    self.assertTrue(self.c.get(f"/api/ofc/zahlung/{zid}/erstattung").json()["ok"])
                    r = self.c.post(f"/api/ofc/zahlung/{zid}/hand", json={"bestaetigt": True, "zuruecknehmen": True}).json()
                    self.assertFalse(r["ok"])
                    r = self.c.post(f"/api/ofc/zahlung/{zid}/hand", json={"bestaetigt": True, "zuruecknehmen": True,
                                                                         "grund": "doppelt"}).json()
                    self.assertTrue(r["ok"], r)
                    with mock.patch.object(self.w, "_ceo_user", return_value={"role": "team", "allowed_modules": ["ofc"]}):
                        self.assertEqual(self.c.post(url, json=body | {"bestaetigt": True}).status_code, 403)
                        self.assertEqual(self.c.get("/api/ofc/auslagen").status_code, 403)
                        self.assertEqual(self.c.post(f"/api/ofc/zahlung/{zid}/erstattung",
                                                     json={"bestaetigt": True, "buchung": "x"}).status_code, 403)


if __name__ == "__main__":
    unittest.main()
