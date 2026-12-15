"""OFC_KASSE KA7: weitere PayPal-Bewegungen aus Mails (Auszahlung, anderer Haendler, Ueberweisung an Person) -> gelernte
Haendler automatisch buchen, sonst per Telegram-Knopf fragen; nie doppelt (Transaktionscode). Kein Netz."""
import unittest
from datetime import date
from email.message import EmailMessage

from orchestrator.core import ofc_bewegung as ob
from orchestrator.core import ofc_zahlung as oz
from orchestrator.core.ofc_ablage import bewerten
from orchestrator.core.ofc_kasse import buchungen
from orchestrator.tests.test_ofc_tv4 import _Basis

SP = "HSV vs FCB"
DATUM = "Sun, 20 Dec 2026 10:00:00 +0100"


def _mail(betreff, zeilen, absender="service@paypal.de", datum=DATUM):
    m = EmailMessage()
    m["From"], m["Subject"], m["Date"], m["Message-ID"] = absender, betreff, datum, f"<{abs(hash(betreff + str(zeilen)))}@pp>"
    m.set_content("\n".join(zeilen))
    return {"roh": m.as_bytes(), "ordner": "INBOX"}


def auszahlung(betrag="330,80", tc="57535518S4465383E", datum=DATUM):
    return _mail("Wir haben den gewünschten Betrag auf Ihr Bankkonto überwiesen",
                 ["Wir haben den gewünschten Betrag auf Ihr Bankkonto überwiesen", f"{betrag} € EUR", "Bankkonto",
                  "Transaktionscode", tc], datum=datum)


def haendler(an="Lightspeed Netherlan...", betrag="5,95", tc="3AB12345CD6789012"):
    return _mail(f"Beleg für Ihre Zahlung an {an}", [f"Sie haben {betrag} € EUR an {an} gezahlt", "Transaktionscode", tc,
                                                     "Transaktionsdatum", "20. Dezember 2026"])


def person(an="Nils Krüger", betrag="200,00", tc="15T11156CM928523F", mitteilung=""):
    z = ["Du hast eine Zahlung gesendet", f"Du hast {betrag} € EUR an {an} gesendet"]
    z += ["Mitteilung", mitteilung] if mitteilung else []
    return _mail("Du hast eine Zahlung gesendet", z + ["Transaktionscode", tc, "Transaktionsdatum", "20. Dezember 2026"])


class TestLesen(unittest.TestCase):
    def test_1_drei_arten(self):
        a, h, p = (ob.bewegung_lesen(m["roh"]) for m in (auszahlung(), haendler(), person()))
        self.assertEqual((a["art"], a["betrag_cent"], a["transaktionscode"], a["datum"]), ("auszahlung", 33080, "57535518S4465383E", "2026-12-20"))
        self.assertEqual((h["art"], h["betrag_cent"], h["gegenueber"]), ("haendler", 595, "Lightspeed Netherlan"))
        self.assertEqual((p["art"], p["betrag_cent"], p["gegenueber"]), ("person", 20000, "Nils Krüger"))

    def test_2_nicht_zustaendig(self):
        self.assertIsNone(ob.bewegung_lesen(haendler(an="CTS EVENTIM Sports G...")["roh"]))           # O4
        self.assertIsNone(ob.bewegung_lesen(auszahlung()["roh"].replace(b"paypal.de", b"paypal-x.de")))
        self.assertIsNone(ob.bewegung_lesen(_mail("Rückzahlung an Max gesendet", ["Du hast 10,00 € EUR an Max gesendet",
                                                                                  "Transaktionscode", "1A2B3C4D5E6F7G8H9"])["roh"]))
        self.assertIsNone(ob.bewegung_lesen(_mail("Ihre PayPal-Zahlung konnte nicht eingezogen werden",
                                                  ["Wir konnten Ihre Zahlung über 330,80 € EUR nicht einziehen"])["roh"]))


class _B(_Basis):
    def entscheide(self, bid, wahl):
        return ob.entscheiden(self.st, bid, wahl)

    def hand(self):
        return [x for x in buchungen(self.st.stand()) if x["quelle"] == "hand"]


class TestAnwenden(_B):
    def test_3_frage_offen_dann_gebucht(self):
        r = ob.anwenden(self.st, [auszahlung()])
        self.assertEqual(r["neu"], ["b-57535518S4465383E"])
        self.assertEqual(self.hand(), [])                                                   # erst nach der Antwort
        self.assertEqual([b["id"] for b in ob.zu_fragen(self.st.stand())], ["b-57535518S4465383E"])
        text, kb = ob.frage(self.st.stand(), self.st.stand()["bewegungen"]["b-57535518S4465383E"])
        self.assertIn("330,80 €", text)
        self.assertTrue(all(len(k["callback_data"].encode()) <= 64 for r_ in kb for k in r_))
        res = ob.knopf(self.st, "obw:b-57535518S4465383E:z")
        self.assertIn("Auszahlung", res)
        b = self.hand()[0]
        self.assertEqual((b["betrag_cent"], b["kategorie"], b["transaktionscode"], b["herkunft"]),
                         (-33080, "auszahlung", "57535518S4465383E", "PayPal-Mail"))
        self.assertIn("Schon entschieden", ob.knopf(self.st, "obw:b-57535518S4465383E:t"))   # kein zweites Mal
        self.assertEqual(len(self.hand()), 1)
        self.assertEqual(ob.anwenden(self.st, [auszahlung()])["neu"], [])                    # Mail erneut: nichts

    def test_4_vor_einfuehrung_und_bekannter_code_nichts(self):
        self.assertEqual(ob.anwenden(self.st, [auszahlung(datum="Mon, 14 Dec 2026 10:00:00 +0100")])["neu"], [])
        from orchestrator.core.ofc_kasse import buchung_anlegen
        buchung_anlegen(self.st, datum="2026-12-20", betrag_cent=-33080, kategorie="tickets", text="Import",
                        transaktionscode="57535518S4465383E", import_id="i1")
        self.assertEqual(ob.anwenden(self.st, [auszahlung()])["neu"], [])

    def test_5_haendler_lernt_kategorie(self):
        ob.anwenden(self.st, [haendler()])
        ob.knopf(self.st, "obw:b-3AB12345CD6789012:g")
        r = ob.anwenden(self.st, [haendler(tc="9ZZ12345CD6789012")])                       # naechster Monat: automatisch
        self.assertEqual((r["neu"], r["auto"]), ([], ["b-9ZZ12345CD6789012"]))
        self.assertEqual([x["kategorie"] for x in self.hand()], ["gebuehren", "gebuehren"])
        m = ob.zu_melden(self.st.stand())
        self.assertEqual([x["id"] for x in m], ["b-9ZZ12345CD6789012"])
        self.assertIn("automatisch gebucht", ob.meldung(m[0]))
        self.assertEqual(ob.anwenden(self.st, [haendler(an="Anderer Shop", tc="8YY12345CD6789012")])["neu"],
                         ["b-8YY12345CD6789012"])                                            # fremder Haendler: fragen

    def test_6_auszahlung_als_auslage(self):
        zid = oz.hand_vermerken(self.st, SP, weg="privat", datum=date.today().isoformat(), betrag_cent=33080, notiz="privat")["id"]
        ob.anwenden(self.st, [auszahlung()])
        _, kb = ob.frage(self.st.stand(), self.st.stand()["bewegungen"]["b-57535518S4465383E"])
        self.assertEqual(kb[0][0]["callback_data"], f"obw:b-57535518S4465383E:a:{zid}")
        self.assertTrue(kb[0][0]["text"].endswith("✓"))                                     # Betrag passt
        self.assertIn("erstattet", ob.knopf(self.st, f"obw:b-57535518S4465383E:a:{zid}"))
        self.assertEqual({a["id"]: a["erstattet"] for a in oz.auslagen(self.st.stand())}, {zid: True})

    def test_7_schon_gebucht(self):
        ob.anwenden(self.st, [person()])
        self.assertIn("Nicht gebucht", ob.knopf(self.st, "obw:b-15T11156CM928523F:x"))
        self.assertEqual(self.hand(), [])
        self.assertEqual(self.st.stand()["bewegungen"]["b-15T11156CM928523F"]["status"], "ignoriert")

    def test_8_ablage(self):
        m = haendler()
        self.assertEqual(bewerten(self.st.stand(), m["roh"]), "offen")
        ob.anwenden(self.st, [m])
        self.assertEqual(bewerten(self.st.stand(), m["roh"]), "offen")
        ob.knopf(self.st, "obw:b-3AB12345CD6789012:s")
        self.assertEqual(bewerten(self.st.stand(), m["roh"]), "erledigt")
        alt = auszahlung(datum="Mon, 14 Dec 2026 10:00:00 +0100", tc="1CG41846S75645451")
        self.assertEqual(bewerten(self.st.stand(), alt["roh"]), "unbekannt")                 # vor Einfuehrung bleibt liegen

    def test_9_ausgleich_mit_kennung_hat_vorrang(self):
        from orchestrator.core import ofc_ausgleich as oa
        zid = oz.hand_vermerken(self.st, SP, weg="privat", datum=date.today().isoformat(), betrag_cent=20000, notiz="privat")["id"]
        m = person(mitteilung=oa.code(zid))
        oa.anwenden(self.st, [m])
        self.assertEqual(ob.anwenden(self.st, [m])["neu"], [])                               # schon vom Ausgleich gebucht
        self.assertEqual(len(self.hand()), 1)


if __name__ == "__main__":
    unittest.main()
