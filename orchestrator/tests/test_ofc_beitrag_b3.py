"""OFC_BEITRAGSLAUF B3 / E-B6 (CEO 2026-12-08): PayPal-Eingang mit Verwendungszweck „Jahr-Nummer“ in verschiedenen
Schreibweisen -> Beitrag automatisch bezahlt; Ueberzahlung -> bezahlt + Hinweis; **Teilzahlung wird nicht angenommen**
(kein Abhaken, kein Vorschlag, auch nicht von Hand); falsche Nummer -> nichts. Fixtures ohne echte Daten."""
from orchestrator.core import ofc_beitraege as ob
from orchestrator.core import ofc_eingang as oe
from orchestrator.tests.test_ofc_beitraege import MITGLIEDER, _KA1Basis
from orchestrator.tests.test_ofc_eingang import _erhalten


class TestZweck(_KA1Basis):
    def test_1_schreibweisen(self):
        for zweck in ("2027-0011", "2027 0011", "20270011", "2027/0011", "2027_0011", "2027.0011", "2027 – 011", "Beitrag 2027-11 x"):
            e = self.plan(_erhalten("Fremder Zahler", "40,00", zweck))[0]
            erwartet = ("offen", []) if zweck.endswith("x") else ("auto", [("11", 2027, 4000)])   # 2 Ziffern: zu unsicher
            self.assertEqual((e["zuordnung"], [(b["nummer"], b["jahr"], b["cent"]) for b in e["beitrag"]]), erwartet, zweck)

    def test_2_falsche_nummer_oder_jahr(self):
        for zweck in ("2027-0099", "2026-0011", "2029-0011"):
            e = self.plan(_erhalten("Fremder Zahler", "40,00", zweck))[0]
            self.assertNotEqual(e["art"], "beitrag", zweck)

    def test_3_ueberzahlung_bezahlt_mit_hinweis(self):
        e = self.plan(_erhalten("Fremder Zahler", "50,00", "2027-0011"))[0]
        self.assertEqual((e["zuordnung"], e["beitrag"][0]["cent"]), ("auto", 4000))
        self.assertEqual(e["ueberzahlung"], {"nummer": "11", "jahr": 2027, "cent": 1000})
        self.assertIn("10,00 € mehr gezahlt", e["beitrag_hinweis"])
        oe.eingang_anwenden(self.st, [_erhalten("Fremder Zahler", "50,00", "2027-0011")], mitglieder=MITGLIEDER)
        m = {x["nummer"]: x for x in ob.jahr_stand(self.st.stand(), MITGLIEDER, 2027)["mitglieder"]}["11"]
        self.assertEqual((m["status"], m["bezahlt_cent"], m["ueberzahlung_cent"]), ("bezahlt", 4000, 1000))
        self.assertIn("10,00 € mehr gezahlt als der Beitrag (z. B. Spende)", m["hinweise"])

    def test_4_teilzahlung_mit_zweck_nicht_angenommen(self):
        e = self.plan(_erhalten("Paul Muster", "20,00", "2027-0011"))[0]
        self.assertNotEqual(e["art"], "beitrag")
        self.assertEqual(e["beitrag_vorschlaege"], [])
        self.assertIn("Teilzahlung 2027-11: 20,00 € statt 40,00 € – wird nicht angenommen", e["beitrag_hinweis"])
        oe.eingang_anwenden(self.st, [_erhalten("Paul Muster", "20,00", "2027-0011")], mitglieder=MITGLIEDER)
        m = {x["nummer"]: x for x in ob.jahr_stand(self.st.stand(), MITGLIEDER, 2027)["mitglieder"]}["11"]
        self.assertEqual((m["status"], m["offen_cent"], m["bezahlt_cent"]), ("offen", 4000, 0))


class TestVonHand(_KA1Basis):
    def _eingang(self, betrag, tc):
        oe.eingang_anwenden(self.st, [_erhalten("Ganz Anders", betrag, tc=tc, mid=f"<{tc}@p>")], mitglieder=MITGLIEDER)
        return "e-" + tc

    def test_1_teilzahlung_von_hand_abgelehnt(self):
        eid = self._eingang("30,00", "7TT77777TT7777777")
        r = oe.eingang_art(self.st, eid, "beitrag", beitrag=[{"nummer": "10", "jahr": 2027}], mitglieder=MITGLIEDER)
        self.assertFalse(r["ok"])
        self.assertNotEqual(self.st.stand()["eingaenge"][eid].get("art"), "beitrag")
        self.assertTrue(oe.eingang_art(self.st, eid, "sonstiges", mitglieder=MITGLIEDER)["ok"])   # Ausweg: Sonstiges

    def test_2_ueberzahlung_von_hand_gekappt(self):
        eid = self._eingang("45,00", "8UU88888UU8888888")
        r = oe.eingang_art(self.st, eid, "beitrag", beitrag=[{"nummer": "10", "jahr": 2027}], mitglieder=MITGLIEDER)
        self.assertEqual((r["ok"], r["beitrag"][0]["cent"]), (True, 4000))
        e = self.st.stand()["eingaenge"][eid]
        self.assertEqual((e["ueberzahlung"], e["beitrag_hinweis"][:5]), ({"nummer": "10", "jahr": 2027, "cent": 500}, "5,00 "))
        self.assertEqual(ob.ueberzahlungen(self.st.stand()), {"10|2027": 500})

    def test_3_zwei_mitglieder_genau(self):
        eid = self._eingang("80,00", "9VV99999VV9999999")
        r = oe.eingang_art(self.st, eid, "beitrag", beitrag=[{"nummer": "10", "jahr": 2027}, {"nummer": "12", "jahr": 2027}],
                           mitglieder=MITGLIEDER)
        self.assertEqual([b["cent"] for b in r["beitrag"]], [4000, 4000])
        self.assertEqual(self.st.stand()["eingaenge"][eid]["ueberzahlung"], {})
