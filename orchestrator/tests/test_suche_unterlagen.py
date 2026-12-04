"""UNTERLAGEN U4/U5 (CEO 2026-12-04): Dokumente, die keine Belege sind, erscheinen in der globalen Suche nicht als
„ER-… · Ausgaben“; jede Akten-Datei ist einzeln nach Name, Art und Firma auffindbar. Nachgebaute Daten."""
import unittest

from orchestrator.core.firmenakte import Firmenakte
from orchestrator.core.kunden import KundenStore
from orchestrator.core.suche import suchen
from orchestrator.core.unterlagen import ArtSpeicher, unterlagen
from orchestrator.tests.test_beleg_art import ENTWURF, ZERTIFIKAT
from orchestrator.tests.test_eingangsbelege import TEXT, _pdf, _store
from orchestrator.tests.test_mail_belege import _mail

EIGENE = ["moin@hanserautisch.de", "luna@hanserautisch.de"]


class SucheUnterlagen(unittest.TestCase):
    def setUp(self):
        self.st = _store()
        self.ks = KundenStore(self.st.bh)
        self.k = self.ks.firma_anlegen({"name": "Muster Textil GmbH", "rechnungsmail": "info@muster-textil.example"})["nummer"]
        rein = _mail("Anna <info@muster-textil.example>", "Muster Strandtuch", text="Hallo, anbei.",
                     anhaenge=[("IK_2026_1.pdf", _pdf(ENTWURF)), ("25.HDE.1234-de.pdf", _pdf(ZERTIFIKAT))])
        self.assertEqual(Firmenakte(self.st.bh, self.ks).mail_aufnehmen(rein, "m1", eigene=EIGENE, weitergeleitet=False)["firma"],
                         self.k)
        akte = Firmenakte(self.st.bh, self.ks).akte(self.k)              # Art merken wie beim Oeffnen der Unterlagen
        unterlagen(akte, basis=self.st.bh.dir, eigene=EIGENE, speicher=ArtSpeicher(self.st.bh.dir / "unterlagen_art.json"))
        self.er = self.st.aufnehmen(_pdf(TEXT), "IK_2026_1.pdf", von="test")["nummer"]
        self.st.verwerfen(self.er, "kein Beleg, Entwurf", von="test")

    def _gruppen(self, q, apps=None):
        return {g["id"]: g["treffer"] for g in suchen(self.st.bh, self.ks, q, apps=apps)["gruppen"]}

    def test_u4_verworfen_nicht_als_ausgabe(self):
        self.assertNotIn("ausgaben", self._gruppen("IK_2026_1"))
        self.assertEqual([t["act_id"] for t in self._gruppen(self.er)["ausgaben"]], [self.er])   # exakte Nummer: auffindbar

    def test_u5_datei_nach_name_art_und_firma(self):
        u = self._gruppen("Zertifikat")["unterlagen"]
        self.assertEqual([(t["titel"], t["act"], t["act_id"]) for t in u], [("25.HDE.1234-de.pdf", "kunde-unterlagen", self.k)])
        self.assertIn("Muster Textil GmbH", u[0]["info"])
        self.assertEqual(sorted(t["titel"] for t in self._gruppen("muster textil")["unterlagen"]),
                         ["25.HDE.1234-de.pdf", "IK_2026_1.pdf"])
        self.assertEqual([t["titel"] for t in self._gruppen("IK_2026")["unterlagen"]], ["IK_2026_1.pdf"])

    def test_u5_nur_mit_recht_auf_kunden(self):
        self.assertNotIn("unterlagen", self._gruppen("Zertifikat", apps=["belege"]))


if __name__ == "__main__":
    unittest.main()
