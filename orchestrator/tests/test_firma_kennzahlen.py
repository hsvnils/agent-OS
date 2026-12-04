"""FIRMENSEITE F1 (CEO 2026-12-04): Kennzahlen im Kopf der Firmenseite -- Kunde (Umsatz, Offen, laufende Projekte, letzter
Kontakt) und Lieferant (Ausgaben, zu zahlen, Belege, letzter Kontakt), Geldwerte nur mit Recht, alte Firmennummern.
Nachgebaute Daten."""
import unittest

from orchestrator.core.firma_kennzahlen import _laufend, kennzahlen
from orchestrator.tests.test_angebote import ApiBasis
from orchestrator.tests.test_projekte import EV, FIRMEN, _ev

EIGENE = ["moin@hanserautisch.de"]
FIRMEN_L = FIRMEN | {"L-00001": {"nummer": "L-00001", "nummern": ["L-00001"], "typ": "lieferant"}}
LIEF = [
    _ev("eingang_angelegt", "2026-11-02T10:00:00+01:00", nummer="ER-2026-0001"),
    _ev("eingang_gebucht", "2026-11-02T11:00:00+01:00", nummer="ER-2026-0001",
        felder={"lieferant_firma": "L-00001", "rechnungsdatum": "2026-11-01", "betrag_cent": 5000, "art": "ausgabe"}),
    _ev("eingang_angelegt", "2026-11-03T10:00:00+01:00", nummer="ER-2026-0002"),
    _ev("eingang_gebucht", "2026-11-03T11:00:00+01:00", nummer="ER-2026-0002",
        felder={"lieferant_firma": "L-00001", "rechnungsdatum": "2026-11-03", "betrag_cent": 2000, "art": "ausgabe"}),
    _ev("eingang_bezahlt", "2026-11-04T11:00:00+01:00", nummer="ER-2026-0002", datum="2026-11-04"),
    _ev("eingang_angelegt", "2026-11-05T10:00:00+01:00", nummer="ER-2026-0003"),
    _ev("eingang_gebucht", "2026-11-05T11:00:00+01:00", nummer="ER-2026-0003",
        felder={"lieferant_firma": "L-00001", "rechnungsdatum": "2025-12-20", "betrag_cent": 999, "art": "ausgabe"}),
    _ev("eingang_verworfen", "2026-11-05T12:00:00+01:00", nummer="ER-2026-0003", grund="kein Beleg"),
    _ev("akte_dokument", "2026-11-20T09:00:00+01:00", id="D-1", firma="K-00001", quelle="mail", datum="2026-11-20",
        titel="Re: Kampagne", mail_von="Anna Muster <anna@brandx.de>", dateien=[]),
    _ev("akte_dokument", "2026-11-21T09:00:00+01:00", id="D-2", firma="K-00001", quelle="mail", datum="2026-11-21",
        titel="Unser Angebot", mail_von="moin@hanserautisch.de", dateien=[]),
]


class Kunde(unittest.TestCase):
    def test_zahlen(self):
        k = kennzahlen(EV + LIEF, FIRMEN, "K-00001", je_jahr={"2026": {"einnahmen_cent": 119000, "ausgaben_cent": 0}},
                       heute="2026-12-04", eigene=EIGENE)
        self.assertEqual((k["typ"], k["umsatz_cent"], k["offen_cent"], k["offen_anzahl"], k["aeltest_faellig"]),
                         ("kunde", 119000, 124000, 2, ""))           # RE-2026-0001 (alte L-Nummer) + RG-01092026, ohne Faelligkeit
        self.assertEqual((k["projekte_laufend"], k["warten"]), (3, {"zahlung": 2, "arbeit": 1}))
        self.assertEqual(k["letzter_kontakt"], {"datum": "2026-11-21", "text": "Mail gesendet"})

    def test_letzter_kontakt_von_der_firma(self):
        k = kennzahlen(EV + LIEF[:-1], FIRMEN, "K-00001", heute="2026-12-04", eigene=EIGENE)
        self.assertEqual(k["letzter_kontakt"]["text"], "Mail von Anna Muster")

    def test_ohne_recht_keine_geldwerte(self):
        k = kennzahlen(EV, FIRMEN, "K-00001", apps=["kunden", "angebote"], heute="2026-12-04")
        self.assertEqual((k["umsatz_cent"], k["offen_cent"]), (None, None))
        self.assertEqual(k["warten"], {"arbeit": 2})                  # ohne Rechnungen nur die Auftraege


    def test_teil_und_storno(self):
        ev = EV + [
            _ev("rechnung_festgeschrieben", "2026-11-25T10:00:00+01:00", nummer="RE-2026-0010", firma="K-00001", teil=True,
                rechnungsdatum="2026-11-25", faellig_am="2026-11-30", summe_cent=30000),
            _ev("rechnung_festgeschrieben", "2026-11-26T10:00:00+01:00", nummer="RE-2026-0011", firma="K-00001",
                folge_zu="RE-2026-0010", rechnungsdatum="2026-11-26", faellig_am="2026-12-10", summe_cent=20000),
            _ev("rechnung_festgeschrieben", "2026-11-27T10:00:00+01:00", nummer="RE-2026-0012", firma="K-00001", art="storno",
                bezug="RG-01092026", rechnungsdatum="2026-11-27", summe_cent=-5000)]
        k = kennzahlen(ev, FIRMEN, "K-00001", heute="2026-12-04")
        self.assertEqual((k["offen_cent"], k["offen_anzahl"], k["aeltest_faellig"]), (169000, 3, "2026-11-30"))
        # RE-0001 1.190 + Teil RE-0010 300 (trotz Folgerechnung) + Folge RE-0011 200; RG-01092026 storniert, Storno selbst nicht


class Lieferant(unittest.TestCase):
    def test_zahlen(self):
        k = kennzahlen(LIEF, FIRMEN_L, "L-00001", je_jahr={"2026": {"einnahmen_cent": 0, "ausgaben_cent": 7000}},
                       heute="2026-12-04")
        self.assertEqual((k["typ"], k["ausgaben_cent"], k["zu_zahlen_cent"], k["zu_zahlen_anzahl"], k["belege_jahr"]),
                         ("lieferant", 7000, 5000, 1, 2))                # bezahlt und verworfen zaehlen nicht
        self.assertIsNone(kennzahlen(LIEF, FIRMEN_L, "L-00001", apps=["kunden"], heute="2026-12-04")["zu_zahlen_cent"])


class Laufend(unittest.TestCase):
    def test_stand(self):
        t = lambda *x: {"teile": [{"art": a, "status": s} for a, s in x]}
        self.assertEqual(_laufend(t(("angebot", "Versendet"))), "auftrag")
        self.assertEqual(_laufend(t(("angebot", "Abgelehnt"))), "")
        self.assertEqual(_laufend(t(("angebot", "Angenommen"), ("auftrag", "Beauftragt"))), "arbeit")
        self.assertEqual(_laufend(t(("auftrag", "Geliefert"))), "rechnung")
        self.assertEqual(_laufend(t(("auftrag", "Storniert"))), "")
        self.assertEqual(_laufend(t(("auftrag", "Geliefert"), ("rechnung", "Offen"))), "zahlung")
        self.assertEqual(_laufend(t(("auftrag", "Geliefert"), ("rechnung", "Bezahlt"))), "")


class Api(ApiBasis):
    def test_endpunkt(self):
        r = self.c.get(f"/api/crm/kunden/{self.k}/kennzahlen")
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.json()["offen_cent"], r.json()["projekte_laufend"]), (0, 0))
        self._neu()
        self.assertEqual(self.c.get(f"/api/crm/kunden/{self.k}/kennzahlen").json()["warten"], {"auftrag": 1})
        self.assertEqual(self.c.get("/api/crm/kunden/K-99999/kennzahlen").status_code, 404)


if __name__ == "__main__":
    unittest.main()
