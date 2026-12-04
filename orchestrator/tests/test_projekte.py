"""UNTERLAGEN U6 (CEO 2026-12-04): Projekte auf der Firmenseite -- Angebot -> Auftrag -> Rechnung -> Mahnung je Vorgang,
Auftraege/Rechnungen ohne Vorgaenger als eigene Vorgaenge, Zuordnung auch ueber alte Firmennummern, Teile je Nutzerrecht.
Nachgebaute Daten."""
import unittest

from orchestrator.core.projekte import projekte
from orchestrator.tests.test_angebote import ApiBasis


def _ev(typ, ts, **daten):
    return {"typ": typ, "ts": ts, "von": "test", "daten": daten}


FIRMEN = {"K-00001": {"nummer": "K-00001", "nummern": ["K-00001", "L-00007"]}, "K-00002": {"nummer": "K-00002", "nummern": ["K-00002"]}}
EV = [
    _ev("angebot_angelegt", "2026-11-01T10:00:00+01:00", nummer="AN-2026-0001", firma="K-00001", titel="Kampagne Herbst",
        datum="2026-11-01", positionen=[]),
    _ev("auftrag_angelegt", "2026-11-05T10:00:00+01:00", nummer="AB-2026-0001", angebot="AN-2026-0001", firma="K-00001",
        datum="2026-11-05", titel="Kampagne Herbst"),
    _ev("rechnung_festgeschrieben", "2026-11-10T10:00:00+01:00", nummer="RE-2026-0001", firma="L-00007", auftrag="AB-2026-0001",
        rechnungsdatum="2026-11-10", summe_cent=119000, belege=[{"pfad": "x"}]),
    _ev("mahnung_erstellt", "2026-12-01T08:00:00+01:00", nummer="ZE-2026-0001", firma="K-00001", rechnung="RE-2026-0001",
        stufe=0, datum="2026-12-01"),
    _ev("auftrag_angelegt", "2026-10-01T10:00:00+01:00", nummer="AB-2026-0002", angebot="", firma="K-00001", datum="2026-10-01",
        titel="Reel ohne Angebot"),
    _ev("rechnung_festgeschrieben", "2026-09-01T10:00:00+01:00", nummer="RG-01092026", firma="K-00001", rechnungsdatum="2026-11-20",
        summe_cent=5000, titel="Altrechnung"),                       # neuer als der Reel-Auftrag -> steht davor
    _ev("rechnung_festgeschrieben", "2026-11-12T10:00:00+01:00", nummer="RE-2026-0002", firma="K-00002", rechnungsdatum="2026-11-12",
        summe_cent=100),
]


class Projekte(unittest.TestCase):
    def kette(self, p):
        return [(x["titel"], [(t["nummer"], t["act"]) for t in x["teile"]]) for x in p]

    def test_vorgaenge_der_firma(self):
        self.assertEqual(self.kette(projekte(EV, FIRMEN, "K-00001")), [
            ("Kampagne Herbst", [("AN-2026-0001", "an-detail"), ("AB-2026-0001", "ab-detail"), ("RE-2026-0001", "re-detail"),
                                 ("ZE-2026-0001", "ma-detail")]),
            ("Altrechnung", [("RG-01092026", "re-detail")]),
            ("Reel ohne Angebot", [("AB-2026-0002", "ab-detail")])])
        self.assertEqual(self.kette(projekte(EV, FIRMEN, "K-00002")), [("RE-2026-0002", [("RE-2026-0002", "re-detail")])])

    def test_status_und_datum(self):
        p = projekte(EV, FIRMEN, "K-00001")[0]
        self.assertEqual(p["datum"], "2026-12-01")
        self.assertEqual([t["status"] for t in p["teile"]], ["Entwurf", "Beauftragt", "Offen", ""])   # Mahnung ohne Status
        self.assertEqual(p["teile"][2]["summe_cent"], 119000)

    def test_nur_mit_recht(self):
        self.assertEqual(self.kette(projekte(EV, FIRMEN, "K-00001", apps=["kunden", "angebote"])),
                         [("Kampagne Herbst", [("AN-2026-0001", "an-detail"), ("AB-2026-0001", "ab-detail")]),
                          ("Reel ohne Angebot", [("AB-2026-0002", "ab-detail")])])
        self.assertEqual(projekte(EV, FIRMEN, "K-00001", apps=["kunden"]), [])


class Api(ApiBasis):
    def test_endpunkt(self):
        r = self.c.get(f"/api/crm/kunden/{self.k}/projekte")
        self.assertEqual((r.status_code, r.json()), (200, {"projekte": []}))
        self.assertEqual(self.c.get("/api/crm/kunden/K-99999/projekte").status_code, 404)
        nr = self._neu()
        p = self.c.get(f"/api/crm/kunden/{self.k}/projekte").json()["projekte"]
        self.assertEqual([(x["titel"], [t["nummer"] for t in x["teile"]]) for x in p], [("Herbst", [nr])])
        self.assertGreater(p[0]["teile"][0]["summe_cent"], 0)


if __name__ == "__main__":
    unittest.main()
