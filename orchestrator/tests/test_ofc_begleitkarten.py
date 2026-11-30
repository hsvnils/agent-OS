"""OFC_PORTAL MP1a: Begleitkarten -- Besteller (zahlt, bekommt die Mails) und Inhaber (Name auf dem Ticket) getrennt.
Zwei Karten ueber eine Mail-Adresse = genau eine Zahlungsbitte und eine Ticketmail mit beiden Karten; der Inhabername
steht in Mail und Datei; ohne Besteller keine Begleitkarte; normale Zuordnung hebt die Begleitkarte auf. Erfundene Daten."""
import unittest

from orchestrator.core import ofc_versand
from orchestrator.core.ofc_store import bestellt_ueber, inhaber_setzen, mitglied_setzen, namen_setzen
from orchestrator.core.ofc_wallet import wallet_von_hand
from orchestrator.tests.test_angebote import ApiBasis
from orchestrator.tests.test_ofc_tv4 import _Basis
from orchestrator.tests.test_ofc_versand import MITGLIEDER, FakePf

T1, T2 = "262236181415-1", "262236181415-2"
SP = "HSV vs FCB"


class _BK(_Basis):
    def begleit(self, nr=T2, name="Bea Beispiel", besteller="1004", ref=""):
        mitglied_setzen(self.st, nr, besteller)
        namen_setzen(self.st, nr, name, self.saison)
        return inhaber_setzen(self.st, nr, True, ref)


class TestSpeicher(_BK):
    def test_regeln(self):
        mitglied_setzen(self.st, T2, "")
        self.assertFalse(inhaber_setzen(self.st, T2, True)["ok"])                         # ohne Besteller nicht
        self.assertTrue(self.begleit()["ok"])
        t = self.st.stand()["tickets"][T2]
        self.assertEqual((t["begleit"], t["inhaber"], t["mitglied"], t["name"]), (True, "", "1004", "Bea Beispiel"))
        self.assertFalse(inhaber_setzen(self.st, T2, True, "1004")["ok"])                 # Inhaberin = Besteller -> nein
        n = len(self.st.eintraege())
        self.assertFalse(inhaber_setzen(self.st, T2, True, "")["geaendert"])              # nicht doppelt
        self.assertEqual(len(self.st.eintraege()), n)
        inhaber_setzen(self.st, T2, False, "1007")                                          # aufheben: Inhaber leer
        t = self.st.stand()["tickets"][T2]
        self.assertEqual((t["begleit"], t["inhaber"]), (False, ""))

    def test_bestellt_ueber_vorschlag(self):
        self.begleit(ref="1007")
        self.assertEqual(bestellt_ueber(self.st.stand()), {"1007": "1004"})
        inhaber_setzen(self.st, T2, False)
        self.assertEqual(bestellt_ueber(self.st.stand()), {})


class TestEineMail(_BK):
    def test_eine_zahlungsbitte_mit_beiden_namen(self):
        namen_setzen(self.st, T1, "Anna Muster", self.saison)
        self.begleit()
        p = ofc_versand.plan(self.st.stand(), SP, MITGLIEDER)
        self.assertEqual([(g["nummer"], len(g["tickets"]), g["betrag_cent"]) for g in p["gruppen"]], [("1004", 2, 2 * self.preis)])
        v = ofc_versand.vorschau(self.st.stand(), SP, "1004", MITGLIEDER)
        self.assertIn("Bea Beispiel", v["text"])
        self.assertIn("Anna Muster", v["text"])
        self.assertIn("11-1004", v["text"])

    def test_eine_ticketmail_mit_beiden_pdfs(self):
        self.begleit()
        for nr in (T1, T2):
            wallet_von_hand(self.st, nr, f"https://www.eventimsports.de/wallet/{nr}/x")
        self.eingang("11-1004", 2 * self.preis)
        g = ofc_versand.tickets_plan(self.st.stand(), SP, MITGLIEDER)["gruppen"]
        self.assertEqual([(x["nummer"], len(x["tickets"]), x["status"]) for x in g], [("1004", 2, "bereit")])
        pf = FakePf()
        r = ofc_versand.tickets_senden(self.st, pf, SP, "1004", MITGLIEDER)
        self.assertTrue(r["ok"], r)
        self.assertEqual(len(pf.gesendet), 1)
        an, _betreff, text, kw = pf.gesendet[0]
        self.assertEqual((an, len(kw["anhaenge"])), ("anna@example.org", 2))
        self.assertIn("Bea Beispiel", text)
        self.assertTrue(any("Bea Beispiel" in name for name, _d, _t in kw["anhaenge"]))      # Datei traegt den Inhabernamen

    def test_gegenprobe_eigene_person_zwei_mails(self):
        mitglied_setzen(self.st, T2, "1005")                                                 # ohne Begleitkarte: zwei Gruppen
        g = ofc_versand.plan(self.st.stand(), SP, MITGLIEDER)["gruppen"]
        self.assertEqual(sorted(x["nummer"] for x in g), ["1004", "1005"])


class TestApi(ApiBasis):
    def test_begleitkarte_ueber_api(self):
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
                with mock.patch.object(self.w, "_ofc_store", return_value=st), \
                        mock.patch.object(self.w, "_ofc_mitglieder_daten", return_value={"ok": True, "mitglieder": MITGLIEDER}):
                    url = f"/api/ofc/ticket/{T2}/name"
                    r = self.c.post(url, json={"bestaetigt": True, "name": "Bea Beispiel", "inhaber": {"begleit": True}}).json()
                    self.assertFalse(r["ok"])                                                # ohne Besteller abgelehnt
                    r = self.c.post(url, json={"bestaetigt": True, "name": "", "mitglied": "1004", "inhaber": {"begleit": True}}).json()
                    self.assertFalse(r["ok"])                                                # ohne Namen abgelehnt
                    self.assertNotIn("begleit", st.stand()["tickets"][T2])
                    r = self.c.post(url, json={"bestaetigt": True, "name": "Bea Beispiel", "mitglied": "1004",
                                               "inhaber": {"begleit": True, "ref": "1007"}}).json()
                    self.assertTrue(r["ok"], r)
                    t = st.stand()["tickets"][T2]
                    self.assertEqual((t["mitglied"], t["begleit"], t["inhaber"], t["name"]), ("1004", True, "1007", "Bea Beispiel"))
                    self.assertEqual(self.c.get("/api/ofc/namen").json()["bestellt_ueber"], {"1007": "1004"})
                    self.c.post(url, json={"bestaetigt": True, "name": "Bert Ohne", "mitglied": "1005"})   # normale Zuordnung
                    t = st.stand()["tickets"][T2]
                    self.assertEqual((t["mitglied"], t["begleit"]), ("1005", False))


if __name__ == "__main__":
    unittest.main()
