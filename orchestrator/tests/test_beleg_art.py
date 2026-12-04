"""BF-109 (CEO 2026-12-04): Anhaenge einer an LUNA weitergeleiteten Mail werden nur Belege, wenn sie wie eine Rechnung
aussehen. Entwuerfe, Angebote/Preislisten, Zertifikate und Fotos ohne Schrift bleiben draussen; der CEO bekommt eine
Meldung, die Mail wird nicht wieder und wieder geprueft. Nachgebaute Texte, keine echten Kundendaten."""
import unittest

from orchestrator.core.eingangsbelege import MAIL_KEIN_BELEG, anhang_ist_rechnung, mail_eingang_pruefen
from orchestrator.tests.test_eingangsbelege import TEXT, _pdf, _store
from orchestrator.tests.test_mail_belege import ABS, MOIN, _G, _mail

ENTWURF = """Dieser Entwurf ist die Simulation eines Gewebes. Die Weitergabe ist untersagt und wird mit einer Strafe
in Hoehe von 3.000 Euro je Verstoss festgelegt und ist Bestandteil unserer AGB.
DESSIN: AB 2026.1 HT  Strandtuch 100 x 180 cm, Farbe marine/weiss
by Muster Textil GmbH & Co KG"""
ANGEBOT = """A N G E B O T - H A E N D L E R
Alle Artikel nur auf Wunsch und gegen Berechnung in Folie.
Angebotsgueltigkeit: bis 4 Wochen nach Erhalt der eMail. Einzelpreise in EUR zzgl. MwSt.
Strandtuch recycelt, Sonderanfertigung   ab 300 Stueck 16,82 EUR   ab 500 Stueck 15,90 EUR"""
ZERTIFIKAT = """OEKO-TEX STANDARD 100 Zertifikat Nr. 12.ABC.34567
Hiermit wird bestaetigt, dass die Artikel geprueft wurden. Gueltig bis 31.05.2027.
Badetuecher, Handtuecher aus recycelter Baumwolle"""


class Erkennen(unittest.TestCase):
    def test_rechnungen(self):
        self.assertTrue(anhang_ist_rechnung({"text": TEXT}))
        self.assertTrue(anhang_ist_rechnung({"text": "RechnungBelegnummer:\n123456\nSumme EUR 64,71\nSelgros Musterstadt"}))
        self.assertTrue(anhang_ist_rechnung({"text": "Ihre Kassenrechnung vom 19.09.2026, Betrag 12,50 EUR, vielen Dank"}))
        self.assertTrue(anhang_ist_rechnung({"text": "", "e_rechnung": {"betrag": "1,00"}}))     # E-Rechnung immer
        self.assertTrue(anhang_ist_rechnung(None))                                              # nicht auslesbar: wie bisher
        self.assertTrue(anhang_ist_rechnung({"text": "Rechnungsnummer R-7 zu Ihrem Angebot vom 01.11.\nGesamt 119,00 EUR"}))

    def test_keine_rechnungen(self):
        for t in (ENTWURF, ANGEBOT, ZERTIFIKAT, "", "OCEAN TOWEL"):
            self.assertFalse(anhang_ist_rechnung({"text": t}), t[:30])
        self.assertFalse(anhang_ist_rechnung({"text": "Merkblatt fuer Haendler: Folienverpackung nur gegen Berechnung, "
                                                      "Aufpreis 0,15 EUR je Stueck. Lieferung ab Lager."}))


class MailEingang(unittest.TestCase):
    def _mail(self, *anhaenge):
        return _mail(MOIN, "WG: Muster Textil / Strandtuch", text="Anfang der weitergeleiteten Nachricht:\n\n"
                     "Von: info@muster-textil.example\nBetreff: Muster\n\nAnbei die Entwuerfe.", anhaenge=list(anhaenge))

    def test_nur_die_rechnung_wird_beleg_und_der_ceo_erfaehrt_den_rest(self):
        st, meldungen = _store(), []
        g = _G({"m1": self._mail(("Entwurf_1.pdf", _pdf(ENTWURF)), ("Preisuebersicht.pdf", _pdf(ANGEBOT)),
                                 ("Rechnung_DN-2026-0815.pdf", _pdf(TEXT)))})
        neu = mail_eingang_pruefen(st, g, absender=ABS, notify=lambda t, **k: meldungen.append(t))
        self.assertEqual(len(neu), 1)
        self.assertEqual(st.get(neu[0])["dateiname"], "Rechnung_DN-2026-0815.pdf")
        nicht = [m for m in meldungen if "Nicht als Rechnung" in m]
        self.assertEqual(len(nicht), 1)
        self.assertIn("Entwurf_1.pdf", nicht[0])
        self.assertIn("Preisuebersicht.pdf", nicht[0])

    def test_mail_ohne_rechnung_legt_nichts_an_und_wird_nicht_wieder_geprueft(self):
        st, meldungen = _store(), []
        g = _G({"m2": self._mail(("Entwurf_1.pdf", _pdf(ENTWURF)), ("Zertifikat.pdf", _pdf(ZERTIFIKAT)))})
        self.assertEqual(mail_eingang_pruefen(st, g, absender=ABS, notify=lambda t, **k: meldungen.append(t)), [])
        self.assertEqual(st.liste(), [])
        ev = [e for e in st.bh.eintraege() if e["typ"] == MAIL_KEIN_BELEG]
        self.assertEqual([(e["daten"]["mail_id"], e["daten"]["dateien"]) for e in ev],
                         [("m2", ["Entwurf_1.pdf", "Zertifikat.pdf"])])
        self.assertFalse([e for e in st.bh.eintraege() if e["typ"] == "eingang_angelegt"])
        abrufe = len(g.abrufe)
        self.assertEqual(mail_eingang_pruefen(st, g, absender=ABS, notify=lambda t, **k: meldungen.append(t)), [])
        self.assertEqual(len(g.abrufe), abrufe)                 # bekannt: nicht erneut geladen
        self.assertEqual(len([m for m in meldungen if "Nicht als Rechnung" in m]), 1)


if __name__ == "__main__":
    unittest.main()
