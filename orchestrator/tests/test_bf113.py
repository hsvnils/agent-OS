"""BF-113 (CEO-Go 2026-12-04): Mahnungen und Anwaltsschreiben werden nie zum Eingangsbeleg; Nicht-Rechnungs-Anhaenge einer
vom CEO weitergeleiteten Mail (auch neben einer Rechnung) landen in der Firmenakte statt nirgends.
Nachgebaute Texte, keine echten Kundendaten."""
import unittest

from orchestrator.core.eingangsbelege import MAIL_KEIN_BELEG, anhang_ist_rechnung, ist_schreiben, mail_eingang_pruefen
from orchestrator.tests.test_beleg_art import ENTWURF
from orchestrator.tests.test_eingangsbelege import TEXT, _pdf, _store
from orchestrator.tests.test_mail_belege import ABS, MOIN, _G, _mail

MAHNUNG = """Zahlungserinnerung
Sehr geehrter Herr Muster, sicher haben Sie es nur uebersehen: Unsere Rechnung Nr. 4711 vom 01.08.2026 ueber
1.190,00 EUR ist noch offen. Bitte ueberweisen Sie den Betrag bis zum 15.12.2026."""
ANWALT = """Kanzlei Muster & Partner Rechtsanwaelte
In der Sache Muster GmbH ./. Hanserautisch: Wir vertreten die Interessen unserer Mandantin. Die Rechnung Nr. 4711
ueber 1.190,00 EUR ist trotz Faelligkeit nicht beglichen. Gesamtbetrag 1.190,00 EUR."""
KANZLEI_RECHNUNG = """Kanzlei Muster & Partner Rechtsanwaelte
Rechnung Nr. 2026-115  Rechnungsdatum 01.12.2026
Beratung im Mandat Vertragspruefung, 2 Stunden    400,00 EUR
zzgl. Umsatzsteuer 19 %    76,00 EUR
Gesamtbetrag    476,00 EUR   (wir vertreten Sie gern auch weiterhin)"""


class Erkennen(unittest.TestCase):
    def test_schreiben_sind_keine_rechnung(self):
        for t in (MAHNUNG, ANWALT):
            self.assertTrue(ist_schreiben(t))
            self.assertFalse(anhang_ist_rechnung({"text": t}), t[:30])

    def test_rechnung_einer_kanzlei_bleibt_rechnung(self):
        self.assertFalse(ist_schreiben(KANZLEI_RECHNUNG))
        self.assertTrue(anhang_ist_rechnung({"text": KANZLEI_RECHNUNG}))
        self.assertTrue(anhang_ist_rechnung({"text": TEXT}))


class InDieAkte(unittest.TestCase):
    def _mail(self, *anhaenge, text="Anbei die Unterlagen."):
        return _mail(MOIN, "WG: Muster Textil", text="Anfang der weitergeleiteten Nachricht:\n\n"
                     "Von: info@muster-textil.example\nBetreff: Muster\n\n" + text, anhaenge=list(anhaenge))

    def _lauf(self, st, g, akte):
        meldungen = []
        neu = mail_eingang_pruefen(st, g, absender=ABS, notify=lambda t, **k: meldungen.append(t), akte=akte)
        return neu, meldungen

    def test_gemischte_mail_rechnung_wird_beleg_rest_in_die_akte(self):
        st, akte = _store(), []
        g = _G({"m1": self._mail(("Entwurf_1.pdf", _pdf(ENTWURF)), ("Rechnung_DN-2026-0815.pdf", _pdf(TEXT)))})
        neu, meldungen = self._lauf(st, g, lambda roh, mid: akte.append(mid) or {"firma": "K-00042"})
        self.assertEqual(len(neu), 1)
        self.assertEqual(akte, ["m1"])
        self.assertTrue(any("Firmenakte" in m and "Entwurf_1.pdf (K-00042)" in m for m in meldungen))
        self.assertFalse([m for m in meldungen if "Nicht als Rechnung" in m])

    def test_mahnung_als_anhang_kein_beleg_aber_akte(self):
        st, akte = _store(), []
        g = _G({"m2": self._mail(("Mahnung_4711.pdf", _pdf(MAHNUNG)))})
        neu, meldungen = self._lauf(st, g, lambda roh, mid: akte.append(mid) or {"firma": ""})
        self.assertEqual((neu, st.liste(), akte), ([], [], ["m2"]))
        self.assertTrue([e for e in st.bh.eintraege() if e["typ"] == MAIL_KEIN_BELEG])
        self.assertTrue(any("(zuordnen)" in m for m in meldungen))
        self.assertEqual(self._lauf(st, g, lambda roh, mid: akte.append(mid))[0], [])
        self.assertEqual(akte, ["m2"])                                  # nicht doppelt

    def test_mahnung_im_mailtext_kein_beleg(self):
        st, akte = _store(), []
        g = _G({"m3": self._mail(text=MAHNUNG)})
        neu, _ = self._lauf(st, g, lambda roh, mid: akte.append(mid) or {"firma": "K-00042"})
        self.assertEqual((neu, st.liste(), akte), ([], [], ["m3"]))

    def test_schon_in_der_akte_nicht_doppelt(self):
        st, akte = _store(), []
        st.bh.erfassen("akte_dokument", {"id": "D-1", "mail_id": "m4", "firma": "K-00042", "dateien": []}, von="test")
        g = _G({"m4": self._mail(("Entwurf_1.pdf", _pdf(ENTWURF)))})
        self._lauf(st, g, lambda roh, mid: akte.append(mid))
        self.assertEqual(akte, [])

    def test_ohne_akte_wie_bisher_nur_meldung(self):
        st = _store()
        g = _G({"m5": self._mail(("Entwurf_1.pdf", _pdf(ENTWURF)))})
        _, meldungen = self._lauf(st, g, None)
        self.assertTrue([m for m in meldungen if "Nicht als Rechnung" in m])


if __name__ == "__main__":
    unittest.main()
