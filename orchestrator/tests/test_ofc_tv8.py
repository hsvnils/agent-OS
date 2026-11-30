"""OFC_TICKETVERSAND TV8: Die Automatik sendet auch nach einer Zuordnung von Hand und nach „bezahlt“ von Hand --
nur wenn alle Karten der Person im Spiel bezahlt sind, nur einmal, nicht bei „nicht bezahlt“, nur fuer Hand-Aktionen der
letzten 14 Tage und nie mit ausgeschaltetem Schalter. Kein echter Versand."""
import unittest
from datetime import date, timedelta
from unittest import mock

from orchestrator.core import ofc_versand
from orchestrator.core.ofc_eingang import eingang_zuordnen
from orchestrator.core.ofc_store import bezahlt_markieren
from orchestrator.core.ofc_wallet import wallet_von_hand
from orchestrator.tests.test_ofc_tv4 import AN, _Basis
from orchestrator.tests.test_ofc_versand import MITGLIEDER, FakePf

T1, T2 = "262236181415-1", "262236181415-2"


class _TV8(_Basis):
    def setUp(self):
        super().setUp()
        for nr in (T1, T2):
            wallet_von_hand(self.st, nr, f"https://www.eventimsports.de/wallet/{nr}/x")
        self.pf = FakePf()

    def lauf(self, env=AN, heute=None):
        return ofc_versand.auto_lauf(self.st, self.pf, MITGLIEDER, env=env, heute=heute)


class TestHandBezahlt(_TV8):
    def test_beide_karten_bezahlt_sendet_einmal(self):
        bezahlt_markieren(self.st, [T1, T2], True, art="bar", notiz="bar am Stadion")
        self.assertEqual(self.lauf()["gesendet"], 1)
        an, betreff, text, kw = self.pf.gesendet[-1]
        self.assertEqual(an, "anna@example.org")
        self.assertEqual(len(kw["anhaenge"]), 2)
        self.assertIn("danke für deine Zahlung", text)
        self.assertEqual(self.lauf()["gesendet"], 0)                                   # nie doppelt
        self.assertEqual(len(self.pf.gesendet), 1)

    def test_nur_eine_karte_bezahlt_sendet_nicht(self):
        bezahlt_markieren(self.st, [T1], True, art="bar", notiz="bar am Stadion")
        self.assertEqual(self.lauf()["gesendet"], 0)
        self.assertEqual(self.pf.gesendet, [])
        bezahlt_markieren(self.st, [T2], True, art="bar", notiz="Rest bar")           # Gegenprobe: dann ja
        self.assertEqual(self.lauf()["gesendet"], 1)

    def test_schalter_aus_sendet_nicht(self):
        bezahlt_markieren(self.st, [T1, T2], True, art="bar", notiz="bar")
        self.assertTrue(self.lauf(env={})["aus"])
        self.assertEqual(self.pf.gesendet, [])

    def test_nicht_bezahlt_sendet_nicht(self):
        bezahlt_markieren(self.st, [T1, T2], True, art="bar", notiz="bar")
        bezahlt_markieren(self.st, [T1], False, nicht=True, notiz="Schein falsch")
        self.assertEqual(self.lauf()["gesendet"], 0)
        bezahlt_markieren(self.st, [T1], False, notiz="doch ok")                      # zuruecknehmen -> wieder offen
        self.assertEqual(self.lauf()["gesendet"], 0)
        bezahlt_markieren(self.st, [T1], True, art="bar", notiz="jetzt bar bezahlt")  # Gegenprobe: bezahlt -> senden
        self.assertEqual(self.lauf()["gesendet"], 1)

    def test_alte_markierung_loest_nicht_aus(self):
        bezahlt_markieren(self.st, [T1, T2], True, art="bar", notiz="bar")
        spaeter = date.today() + timedelta(days=ofc_versand.AUTO_TAGE + 1)
        self.assertEqual(self.lauf(heute=spaeter)["gesendet"], 0)
        self.assertEqual(self.lauf(heute=date.today())["gesendet"], 1)                # Gegenprobe

    def test_ohne_wallet_sendet_nicht(self):
        wallet_von_hand(self.st, T2, "")
        bezahlt_markieren(self.st, [T1, T2], True, art="bar", notiz="bar")
        self.assertEqual(self.lauf()["gesendet"], 0)
        self.assertEqual(self.pf.gesendet, [])


class TestHandZuordnung(_TV8):
    def test_zuordnung_von_hand_sendet(self):
        self.eingang("Tickets Anna", 2 * self.preis)                                   # ohne Zweck -> offen
        self.assertEqual(self.lauf()["gesendet"], 0)
        self.assertEqual(eingang_zuordnen(self.st, "e-1", [T1, T2])["ok"], True)
        self.assertEqual(self.st.stand()["eingaenge"]["e-1"]["zugeordnet_am"], date.today().isoformat())
        self.assertEqual(self.lauf()["gesendet"], 1)
        self.assertEqual(self.lauf()["gesendet"], 0)

    def test_teilzuordnung_sendet_nicht(self):
        self.eingang("Tickets Anna", self.preis)
        eingang_zuordnen(self.st, "e-1", [T1])
        self.assertEqual(self.lauf()["gesendet"], 0)

    def test_alte_zuordnung_ohne_datum_loest_nicht_aus(self):
        self.eingang("Tickets Anna", 2 * self.preis)
        with mock.patch("orchestrator.core.ofc_eingang.date") as d:                    # Zuordnung vor TV8: ohne Datum
            d.today.return_value.isoformat.return_value = ""
            eingang_zuordnen(self.st, "e-1", [T1, T2])
        self.assertEqual(self.lauf()["gesendet"], 0)

    def test_ignoriert_sendet_nicht(self):
        self.eingang("Tickets Anna", 2 * self.preis)
        eingang_zuordnen(self.st, "e-1", [], ignorieren=True)
        self.assertEqual(self.lauf()["gesendet"], 0)


if __name__ == "__main__":
    unittest.main()
