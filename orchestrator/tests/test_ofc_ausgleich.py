"""OFC Auslagen-Ausgleich per Verwendungszweck (CEO 2026-12-15): Ueberweisung vom OFC-PayPal an den CEO mit Code der
Auslage -> Abgang in der Kasse (mit Transaktionscode) + Auslage als erstattet verbunden. Ohne Code / falscher Betrag /
fremde Mails -> nichts bzw. nur gebucht. Kein Netz."""
import unittest
from datetime import date
from email.message import EmailMessage

from orchestrator.core import ofc_ausgleich as oa
from orchestrator.core import ofc_zahlung as oz
from orchestrator.core.ofc_ablage import bewerten
from orchestrator.core.ofc_kasse import buchungen, kassenbuch
from orchestrator.tests.test_ofc_tv4 import _Basis

SP = "HSV vs FCB"
HEUTE = date.today().isoformat()


def mail(betrag="246,00", an="Nils Krüger", tc="15T11156CM928523F", mitteilung="", betreff="Du hast eine Zahlung gesendet",
         absender="service@paypal.de"):
    m = EmailMessage()
    m["From"], m["Subject"], m["Date"] = absender, betreff, "Tue, 15 Dec 2026 08:50:20 +0100"
    m["Message-ID"] = f"<{tc}@paypal>"
    teile = [betreff, f"Du hast {betrag} € EUR an {an} gesendet"]
    if mitteilung:
        teile += ["Mitteilung", mitteilung]
    teile += ["Transaktionsdetails", "Transaktionscode", tc, "Transaktionsdatum", "15. Dezember 2026",
              "Geld gesendet", f"{betrag} € EUR", "Gebühr", "0,00 € EUR"]
    m.set_content("\n".join(teile))
    return {"roh": m.as_bytes(), "ordner": "INBOX"}


class _A(_Basis):
    def auslage(self, betrag=24600):
        return oz.hand_vermerken(self.st, SP, weg="privat", datum=HEUTE, betrag_cent=betrag, notiz="Privates PayPal")["id"]

    def offen(self):
        return {a["id"]: a["erstattet"] for a in oz.auslagen(self.st.stand())}


class TestLesen(unittest.TestCase):
    def test_1_echte_form_wird_gelesen(self):
        u = oa.ueberweisung_lesen(mail(mitteilung="AD3FE")["roh"])
        self.assertEqual((u["betrag_cent"], u["empfaenger"], u["transaktionscode"], u["datum"], u["code"]),
                         (24600, "Nils Krüger", "15T11156CM928523F", "2026-12-15", "AD3FE"))
        self.assertEqual(oa.ueberweisung_lesen(mail()["roh"])["code"], "")                   # ohne Text: kein Code

    def test_2_fremde_mails_nicht(self):
        self.assertIsNone(oa.ueberweisung_lesen(mail(absender="service@paypal-fake.de")["roh"]))
        self.assertIsNone(oa.ueberweisung_lesen(mail(an="Eventim Live GmbH")["roh"]))        # -> O4
        self.assertIsNone(oa.ueberweisung_lesen(mail(betreff="Rückzahlung an Max gesendet")["roh"]))   # -> O5

    def test_3_code_und_zweck(self):
        self.assertEqual(oa.code("h-d3fe62b87a"), "AD3FE")
        self.assertEqual(oa.zweck("h-d3fe62b87a", "Hamburger SV - FC Schalke 04"), "AD3FE")          # nur die Kennung
        u = oa.ueberweisung_lesen(mail(mitteilung="Auslage AD3FE Schalke")["roh"])                     # lang geht auch
        self.assertEqual(u["code"], "AD3FE")
        self.assertEqual(oa.gegner("Hamburger SV - Bayer 04 Leverkusen"), "Leverkusen")


class TestAnwenden(_A):
    def test_4_mit_code_buchen_und_verbinden(self):
        zid = self.auslage()
        z = oz.auslagen(self.st.stand())[0]["zweck"]                                     # in der Anzeige
        self.assertEqual(z, oa.code(zid))
        r = oa.anwenden(self.st, [mail(mitteilung=z)])
        self.assertEqual((len(r["gebucht"]), r["verbunden"]), (1, [zid]))
        b = [x for x in buchungen(self.st.stand()) if x["quelle"] == "hand"][0]
        self.assertEqual((b["betrag_cent"], b["herkunft"], b["transaktionscode"], b["kategorie"]),
                         (-24600, "PayPal-Mail", "15T11156CM928523F", "tickets"))
        self.assertEqual(self.offen(), {zid: True})
        self.assertEqual(kassenbuch(self.st.stand())["auslagen_offen_cent"], 0)
        r2 = oa.anwenden(self.st, [mail(mitteilung=z)])                                     # idempotent
        self.assertEqual(r2["gebucht"], [])
        self.assertEqual(len([x for x in buchungen(self.st.stand()) if x["quelle"] == "hand"]), 1)

    def test_5_ohne_code_oder_unbekannt_nichts(self):
        zid = self.auslage()
        for m in (mail(), mail(mitteilung="AFFFF", tc="9X1111111111111A")):
            self.assertEqual(oa.anwenden(self.st, [m])["gebucht"], [])
        self.assertEqual([x for x in buchungen(self.st.stand()) if x["quelle"] == "hand"], [])
        self.assertEqual(self.offen(), {zid: False})

    def test_5b_zwei_kennungen_mehrdeutig_nichts(self):
        z1, z2 = self.auslage(), self.auslage(betrag=1000)
        c1, c2 = oa.code(z1), oa.code(z2)
        self.assertEqual(oa.anwenden(self.st, [mail(mitteilung=f"{c1} {c2}")])["gebucht"], [])
        self.assertEqual(self.offen(), {z1: False, z2: False})

    def test_6_betrag_weicht_ab_nur_gebucht(self):
        zid = self.auslage()
        r = oa.anwenden(self.st, [mail(betrag="200,00", mitteilung=oz.auslagen(self.st.stand())[0]['zweck'])])
        self.assertEqual((len(r["gebucht"]), r["verbunden"], r["abweichend"][0]["grund"]), (1, [], "Betrag weicht ab"))
        self.assertEqual(self.offen(), {zid: False})

    def test_7_ablage_erst_nach_buchung(self):
        zid = self.auslage()
        m = mail(mitteilung=oz.auslagen(self.st.stand())[0]['zweck'])
        self.assertEqual(bewerten(self.st.stand(), m["roh"]), "offen")
        oa.anwenden(self.st, [m])
        self.assertEqual(bewerten(self.st.stand(), m["roh"]), "erledigt")
        self.assertEqual(bewerten(self.st.stand(), mail(tc="7Y2222222222222B")["roh"]), "unbekannt")   # ohne Code bleibt liegen


class TestVormerkungErsetzen(_Basis):
    def _spaeter(self):
        st = self.st
        st.erfassen("ofc_zahlung", {"id": "z-sp1", "spiel": SP, "art": "spaeter", "betrag_cent": 32800, "datum": "2026-09-28",
                                    "faellig": "2026-10-28", "haendler": "Eventim", "zuordnung": "auto"})
        st.erfassen("ofc_zahlung", {"id": "z-f1", "art": "abbuchung_fehler", "betrag_cent": 32800, "datum": "2026-10-28",
                                    "zuordnung": "info"})
        return "zahlung:z-sp1"

    def test_9_ersetzt_vormerkung(self):
        from orchestrator.core.ofc_kasse import vormerkung_ersetzen
        q = self._spaeter()
        kb = lambda: kassenbuch(self.st.stand())
        self.assertEqual(kb()["vorgemerkt_cent"], -32800)
        self.assertFalse(vormerkung_ersetzen(self.st, "zahlung:gibtsnicht", datum="2026-12-14", betrag_cent=-32800,
                                             kategorie="tickets", text="x y z")["ok"])
        self.assertFalse(vormerkung_ersetzen(self.st, q, datum="2026-12-14", betrag_cent=-32800, kategorie="tickets",
                                             text="xyz", transaktionscode="kaputt!")["ok"])
        r = vormerkung_ersetzen(self.st, q, datum="2026-12-14", betrag_cent=-32800, kategorie="tickets",
                                text="Gladbach ueber Bankkonto", transaktionscode="57535518S4465383E")
        self.assertTrue(r["ok"], r)
        self.assertEqual(kb()["vorgemerkt_cent"], 0)                                          # Vormerkung weg
        ids = [b["id"] for b in buchungen(self.st.stand())]
        self.assertNotIn(q, ids)
        self.assertIn(f"kasse:{r['id']}", ids)
        self.assertFalse(vormerkung_ersetzen(self.st, q, datum="2026-12-14", betrag_cent=-32800, kategorie="tickets",
                                             text="nochmal")["ok"])                          # nicht doppelt


if __name__ == "__main__":
    unittest.main()
