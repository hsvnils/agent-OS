"""OFC_NACHRICHTEN N4: Loeschen mit den Loeschfristen (MP10) nimmt gespeicherte Mails und Anhaenge der Person mit;
geteilte Mails (Familie) werden nur entkoppelt; geloeschte Mails werden nie wieder eingelesen. Erfundene Daten."""
import tempfile
import unittest
from datetime import date
from pathlib import Path

from orchestrator.core import ofc_loeschung as ol
from orchestrator.core import ofc_nachrichten as on
from orchestrator.core.ofc_store import OfcStore
from orchestrator.tests.test_ofc_nachrichten import _mail


class TestN4(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.st = OfcStore(Path(self.tmp.name) / "fanclub")
        e = lambda pid, **k: self.st.erfassen("ofc_verzeichnis", {"id": pid, "vorname": "Vor" + pid, "nachname": "Nach" + pid} | k)
        e("P2", nummer="0002", email="p2@example.org", paypal="familie@example.org", status="archiv", gekuendigt_am="2025-06-30")
        e("P5", nummer="0005", email="familie@example.org", status="mitglied")
        e("P4", nummer="0004", email="p4@example.org", status="mitglied")
        self.ns = on.NachrichtenStore(self.st.dir)
        self.idx = on.adressen_index(self.st.stand())
        pdf = (("ausweis.pdf", b"%PDF-1.4 test", "application/pdf"),)
        self.eigen = on.speichern(self.ns, _mail("p2@example.org", "moin@hsvinside.de", "m1", text="Geheim P2", anh=pdf), "moin", "rein", self.idx)
        self.raus = on.speichern(self.ns, _mail("moin@hsvinside.de", "p2@example.org", "m2", text="Antwort an P2"), "moin", "raus", self.idx)
        self.fam = on.speichern(self.ns, _mail("familie@example.org", "moin@hsvinside.de", "m3", text="Familie"), "moin", "rein", self.idx)
        self.p4 = on.speichern(self.ns, _mail("p4@example.org", "moin@hsvinside.de", "m4", text="Von P4"), "moin", "rein", self.idx)
        on.gesehen(self.ns, "P2")
        on.gesehen(self.ns, "P4")
        self.heute = date(2027, 1, 2)

    def tearDown(self):
        self.tmp.cleanup()

    def test_1_vorschau_zaehlt(self):
        v = ol.vorschau(self.st, "P2", heute=self.heute)
        self.assertEqual(v["nachrichten"], {"mails": 2, "anhaenge": 1, "geteilt": 1})
        self.assertEqual(len(self.ns.alle()), 4)                                          # Trockenlauf aendert nichts

    def test_2_loeschen_entfernt_mails_und_anhaenge(self):
        anh = self.ns.dir / "anhaenge" / self.eigen["id"]
        self.assertTrue(anh.is_dir())
        r = ol.loeschen(self.st, "P2", heute=self.heute, von="ceo")
        self.assertTrue(r["ok"])
        self.assertEqual(r["nachrichten"], {"mails": 2, "anhaenge": 1, "geteilt": 1})
        roh = self.ns.pfad.read_text(encoding="utf-8")
        for x in ("Geheim P2", "Antwort an P2", "ausweis.pdf"):
            self.assertNotIn(x, roh)
        self.assertFalse(anh.exists())
        self.assertNotIn('"P2"', (self.ns.dir / "gesehen.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(on.person(self.ns, "P2")["zahl"], 0)

    def test_3_geteilte_und_fremde_bleiben(self):
        ol.loeschen(self.st, "P2", heute=self.heute, von="ceo")
        fam = [n for n in self.ns.alle() if n["id"] == self.fam["id"]][0]
        self.assertEqual([p["pid"] for p in fam["personen"]], ["P5"])                    # nur entkoppelt
        self.assertEqual(on.person(self.ns, "P4")["zahl"], 1)
        self.assertEqual(on.person(self.ns, "P5")["zahl"], 1)
        self.assertIn('"P4"', (self.ns.dir / "gesehen.jsonl").read_text(encoding="utf-8"))

    def test_4_nie_wieder_einlesen(self):
        ol.loeschen(self.st, "P2", heute=self.heute, von="ceo")
        idx = {"p2@example.org": [{"pid": "P9", "nummer": "0009"}]}                     # selbst wenn die Adresse wieder passt
        self.assertIsNone(on.speichern(self.ns, _mail("p2@example.org", "moin@hsvinside.de", "m1"), "moin", "rein", idx))
        self.assertIsNotNone(on.speichern(self.ns, _mail("p2@example.org", "moin@hsvinside.de", "m9"), "moin", "rein", idx))

    def test_5_gegenproben_ohne_bestaetigung_nichts(self):
        self.assertFalse(ol.loeschen(self.st, "P4", heute=self.heute)["ok"])              # aktives Mitglied nie
        self.assertEqual(len(self.ns.alle()), 4)
        self.assertEqual(on.person(self.ns, "P4")["zahl"], 1)


if __name__ == "__main__":
    unittest.main()
