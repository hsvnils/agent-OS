"""FIRMENSEITE F2/F5 (CEO 2026-12-04): „Als Naechstes“ (ueberfaellige Rechnungen, Angebote nachfassen, gelieferte Auftraege
ohne Rechnung, offene Eingangsbelege) und die Zeitachse (alles mit der Firma, Gruppen, Rechte, alte Firmennummern).
Nachgebaute Daten."""
import unittest

from orchestrator.core.firma_kennzahlen import naechstes
from orchestrator.core.zeitachse import zeitachse
from orchestrator.tests.test_angebote import ApiBasis
from orchestrator.tests.test_firma_kennzahlen import FIRMEN_L, LIEF
from orchestrator.tests.test_projekte import EV, FIRMEN, _ev

EIGENE = ["moin@hanserautisch.de"]
MEHR = [
    _ev("rechnung_festgeschrieben", "2026-11-01T10:00:00+01:00", nummer="RE-2026-0020", firma="K-00001", rechnungsdatum="2026-11-01",
        faellig_am="2026-11-15", summe_cent=10000, titel="Reel"),
    _ev("rechnung_bezahlt", "2026-11-20T10:00:00+01:00", nummer="RE-2026-0020", datum="2026-11-20", betrag_cent=4000),
    _ev("angebot_angelegt", "2026-11-20T10:00:00+01:00", nummer="AN-2026-0030", firma="K-00001", titel="Winter", positionen=[],
        nachfassen_tage=7, gueltig_bis="2026-12-31"),
    _ev("angebot_status", "2026-11-21T10:00:00+01:00", nummer="AN-2026-0030", status="versendet", mail={"an": "anna@brandx.de"}),
    _ev("auftrag_status", "2026-11-22T10:00:00+01:00", nummer="AB-2026-0002", status="erledigt", datum="2026-11-22"),
    _ev("rechnung_festgeschrieben", "2026-11-30T10:00:00+01:00", nummer="RE-2026-0021", firma="K-00001", rechnungsdatum="2026-11-30",
        faellig_am="2026-12-20", summe_cent=5000),                              # offen, aber noch nicht faellig
    _ev("auftrag_status", "2026-11-23T10:00:00+01:00", nummer="AB-2026-0001", status="erledigt", datum="2026-11-23"),   # schon abgerechnet
    _ev("firma_angelegt", "2026-01-05T10:00:00+01:00", nummer="K-00001", name="Brand X GmbH"),
    _ev("firma_geaendert", "2026-03-01T10:00:00+01:00", nummer="K-00001", felder={"ort": "Hamburg", "telefon": ""}),
]


def _firmen():
    from orchestrator.core.kunden import KundenStore
    f = KundenStore._falte([e | {"seq": i} for i, e in enumerate(MEHR)])[0]
    return {**FIRMEN, "K-00001": FIRMEN["K-00001"] | {"verlauf": f["K-00001"]["verlauf"]}}


class AlsNaechstes(unittest.TestCase):
    def test_kunde(self):
        n = naechstes(EV + MEHR, FIRMEN, "K-00001", heute="2026-12-04")
        self.assertEqual([(x["titel"], x["dringend"]) for x in n],
                         [("RE-2026-0020 überfällig", True), ("AN-2026-0030 nachfassen", True), ("AB-2026-0002 abrechnen", False)])
        self.assertEqual((n[0]["betrag_cent"], n[0]["text"]), (6000, "seit 19 Tagen fällig · Reel"))
        self.assertEqual(n[1]["datum"], "2026-11-28")                                    # Versand 21.11. + 7 Tage

    def test_nachgefasst_und_rechte(self):
        ev = EV + MEHR + [_ev("angebot_nachgefasst", "2026-11-29T10:00:00+01:00", nummer="AN-2026-0030", notiz="angerufen")]
        self.assertNotIn("AN-2026-0030 nachfassen", [x["titel"] for x in naechstes(ev, FIRMEN, "K-00001", heute="2026-12-04")])
        self.assertEqual([x["art"] for x in naechstes(EV + MEHR, FIRMEN, "K-00001", apps=["kunden", "angebote"], heute="2026-12-04")],
                         ["angebot", "auftrag"])
        self.assertEqual(naechstes(EV + MEHR, FIRMEN, "K-00002", heute="2026-12-04"), [])
        ev = EV + MEHR + [_ev("angebot_status", "2026-11-02T10:00:00+01:00", nummer="AN-2026-0001", status="versendet")]
        self.assertNotIn("AN-2026-0001 nachfassen", [x["titel"] for x in naechstes(ev, FIRMEN, "K-00001", heute="2026-12-04")])  # hat Auftrag

    def test_lieferant(self):
        n = naechstes(LIEF, FIRMEN_L, "L-00001", heute="2026-12-04")
        self.assertEqual([(x["titel"], x["betrag_cent"], x["act"]) for x in n], [("ER-2026-0001 bezahlen", 5000, "bl-detail")])


class Zeitachse(unittest.TestCase):
    def test_reihenfolge_und_gruppen(self):
        z = zeitachse(EV + MEHR + LIEF, _firmen(), "K-00001", eigene=EIGENE)
        self.assertEqual([x["datum"] for x in z], sorted((x["datum"] for x in z), reverse=True))
        self.assertEqual({x["gruppe"] for x in z}, {"projekte", "mails", "zahlungen", "stammdaten"})
        titel = [x["titel"] for x in z]
        for t in ("Zahlungserinnerung ZE-2026-0001", "Zahlung erhalten · 40,00 €", "Angebot AN-2026-0030 versendet",
                  "Auftrag AB-2026-0002 geliefert", "Rechnung RE-2026-0001 · 1.190,00 €", "Stammdaten geändert", "Firma angelegt"):
            self.assertIn(t, titel)
        mail = [x for x in z if x["gruppe"] == "mails"]
        self.assertEqual([(x["art"], x["text"]) for x in mail], [("mail_raus", "gesendet"), ("mail_rein", "von Anna Muster")])
        geaendert = next(x for x in z if x["titel"] == "Stammdaten geändert")
        self.assertEqual(geaendert["text"], "ort")                                       # leere Felder zaehlen nicht

    def test_rechte_und_andere_firma(self):
        z = zeitachse(EV + MEHR + LIEF, _firmen(), "K-00001", apps=["kunden"], eigene=EIGENE)
        self.assertEqual({x["gruppe"] for x in z}, {"mails", "stammdaten"})          # ohne Recht keine Belege/Zahlungen
        self.assertFalse([x for x in zeitachse(EV + MEHR, FIRMEN, "K-00002") if "AN-2026-0030" in x["titel"]])

    def test_lieferant_belege_und_zahlungen(self):
        z = zeitachse(LIEF, FIRMEN_L, "L-00001")
        self.assertEqual(sorted(x["titel"] for x in z), ["Beleg ER-2026-0001 · 50,00 €", "Beleg ER-2026-0002 · 20,00 €", "Bezahlt · 20,00 €"])


class Api(ApiBasis):
    def test_endpunkte(self):
        nr = self._neu()
        r = self.c.get(f"/api/crm/kunden/{self.k}/zeitachse").json()
        self.assertIn(f"Angebot {nr} angelegt", [x["titel"] for x in r["eintraege"]])
        self.assertEqual(set(r["gruppen"]), {"projekte", "dokumente", "mails", "zahlungen", "stammdaten"})
        nur = self.c.get(f"/api/crm/kunden/{self.k}/zeitachse?gruppe=stammdaten").json()
        self.assertTrue(nur["eintraege"] and all(x["gruppe"] == "stammdaten" for x in nur["eintraege"]))
        self.assertEqual(self.c.get("/api/crm/kunden/K-99999/zeitachse").status_code, 404)
        self.assertIn("naechstes", self.c.get(f"/api/crm/kunden/{self.k}/kennzahlen").json())


if __name__ == "__main__":
    unittest.main()
