"""EUeR wie in WISO: gleiche Summen wie die EUeR, richtige Felder, Umsortieren protokolliert und ohne Betragsaenderung."""
import unittest
from unittest import mock

from orchestrator.core import wiso
from orchestrator.core.buchhaltung import jetzt
from orchestrator.tests.test_angebote import ApiBasis
from orchestrator.tests.test_finanzen import VJ, ProbejahrBasis, _beleg, d


def _felder(a):
    return {f["key"]: f for s in a["seiten"] for ab in s["abschnitte"] for f in ab["felder"]}


class TestZuordnung(unittest.TestCase):
    def test_1_standardfelder(self):
        for kat, text, firma, soll in (
                ("sonstiges", "Grover Gerätemiete (monatlich)", "Grover Group GmbH", "miete"), ("sonstiges", "Vermietung eines Saals", "X", "weitere"),
                ("buero", "HVDHYY Versandbeutel Blickdicht", "Amazon.de", "verpackung"), ("buero", "LAN Kabel 1m", "Amazon.de", "buero"),
                ("buero", "Briefmarken", "Deutsche Post", "porto"), ("fahrzeug", "Parken", "EasyPark", "kfz"),
                ("fahrzeug", "Taxi zum Dreh", "Hansa", "oepnv"), ("reise", "Hotel Berlin", "Ibis", "reise"), ("software", "Abo", "Canva", "edv"),
                ("gebuehren", "AppleCare+", "Apple", "beitraege"), ("anlage", "Kamera", "X", "afa"), ("unbekannt", "", "", "weitere")):
            self.assertEqual(wiso.standard(kat, text, firma), soll, (kat, text))

    def test_2_jedes_feld_steht_genau_einmal_auf_einer_seite(self):
        auf = [k for _, _, ab in wiso.SEITEN for _, ks in ab for k in ks]
        self.assertEqual(sorted(auf), sorted(wiso.FELDER))
        from orchestrator.core.eingangsbelege import KATEGORIEN
        self.assertEqual(set(wiso._STANDARD), set(KATEGORIEN))                              # neue Kategorie braucht ein Feld
        self.assertTrue(all(wiso.FELDER[k][1] in KATEGORIEN for k in wiso.WAEHLBAR))


class TestAnsicht(ProbejahrBasis, unittest.TestCase):
    def _summe(self, a):
        return sum(s["summe_cent"] for s in a["seiten"][1:]) - a["bewirtung_nicht_abziehbar_cent"]

    def test_3_summen_wie_euer(self):
        self._probejahr()
        a, eu = wiso.ansicht(self.f, VJ), self.f.euer(VJ)
        self.assertEqual((a["seiten"][0]["summe_cent"], self._summe(a)), (eu["einnahmen_cent"], eu["ausgaben_cent"]))
        f = _felder(a)
        self.assertEqual((f["bewirtung"]["cent"], f["afa"]["cent"], f["gwg"]["cent"], f["waren"]["cent"]), (10000, 163333, 10000, 11900))
        self.assertEqual({z["geraet"]["kosten_cent"] for z in f["afa"]["zeilen"]}, {150000, 120000})
        for monat in (3, 9):                                                                # laufendes Jahr: AfA nur bis heute
            with mock.patch("orchestrator.core.finanzen.jetzt", return_value=jetzt().replace(year=VJ + 1, month=monat, day=15)):
                a, eu = wiso.ansicht(self.f, VJ + 1), self.f.euer(VJ + 1)
            self.assertEqual(self._summe(a), eu["ausgaben_cent"], monat)

    def _abos(self):
        nrn = []
        for i, kat in enumerate(("software", "software", "software", "werbung")):
            nr = _beleg(self.eb, f"Cloud {i}", "19,99", kat, d(f"0{i + 1}-09"), lieferant="Dropbox")
            self.eb.bezahlt(nr, d(f"0{i + 1}-09"))
            nrn.append(nr)
        return nrn

    def test_4_vorschlag_und_umsortieren(self):
        nrn = self._abos()
        a, vorher = wiso.ansicht(self.f, VJ), self.f.euer(VJ)
        w = _felder(a)["werbung"]["zeilen"]
        self.assertEqual((a["vorschlaege"], w[0]["vorschlag"]["feld"]), (1, "edv"))
        self.assertFalse(any(z.get("vorschlag") for z in _felder(a)["edv"]["zeilen"]))
        wiso.umsortieren(self.bh, self.f.journal(), nrn[3], "werbung", "edv")
        a, eu = wiso.ansicht(self.f, VJ), self.f.euer(VJ)
        self.assertEqual((_felder(a)["edv"]["cent"], _felder(a)["werbung"]["cent"], a["vorschlaege"]), (7996, 0, 0))
        self.assertEqual({p["kategorie"]: p["betrag_cent"] for p in eu["ausgaben"]}, {"software": 7996})   # amtliche Zeilen ziehen mit
        self.assertEqual(eu["gewinn_cent"], vorher["gewinn_cent"])
        self.assertEqual([z for z in self.f.journal(VJ) if z["bezug"] == nrn[3]][0]["kategorie_vorher"], "werbung")
        wiso.umsortieren(self.bh, self.f.journal(), nrn[3], "werbung", "werbung")            # zurueck
        self.assertEqual(_felder(wiso.ansicht(self.f, VJ))["werbung"]["cent"], 1999)
        self.assertEqual(self.bh.pruefe_kette(), [])

    def test_5_sperren(self):
        self._probejahr()
        j = self.f.journal()
        bew = next(z for z in j if z["kategorie"] == "bewirtung")
        ware = next(z for z in j if z["kategorie"] == "wareneinkauf")
        for bezug, von, ziel in ((bew["bezug"], "bewirtung", "weitere"), (ware["bezug"], "waren", "bewirtung"),
                                 (ware["bezug"], "waren", "afa"), (ware["bezug"], "waren", "quatsch"), ("ER-1900-0001", "waren", "edv"),
                                 (ware["bezug"], "edv", "werbung")):
            with self.assertRaises(ValueError, msg=(von, ziel)):
                wiso.umsortieren(self.bh, j, bezug, von, ziel)
        teuer = _beleg(self.eb, "Regal", "1.000,00", "wareneinkauf", d("02-01"))
        self.eb.bezahlt(teuer, d("02-01"))
        with self.assertRaises(ValueError):
            wiso.umsortieren(self.bh, self.f.journal(), teuer, "waren", "gwg")

    def test_6_aufgeteilter_beleg_eine_zeile_je_feld(self):
        nr = _beleg(self.eb, "Markt", "30,00", "wareneinkauf", d("02-01"), aufteilung=[
            {"text": "Brot", "betrag": "10,00", "kategorie": "wareneinkauf"}, {"text": "Käse", "betrag": "5,00", "kategorie": "wareneinkauf"},
            {"text": "Batterien", "betrag": "8,00", "kategorie": "buero"}, {"text": "Privates", "betrag": "7,00", "kategorie": "privat"}])
        self.eb.bezahlt(nr, d("02-01"))
        f = _felder(wiso.ansicht(self.f, VJ))
        self.assertEqual([(z["cent"], "2 Positionen" in z["bezeichnung"]) for z in f["waren"]["zeilen"]], [(1500, True)])
        self.assertEqual([z["cent"] for z in f["buero"]["zeilen"]], [800])

    def test_7b_vorschlaege_geraete_parken_haendler(self):
        def zeile(gp, kat, text="x", cent=5000, bezug="N"):
            z = {"gegenpartei": gp, "text": text, "kategorie": kat, "betrag_cent": cent, "bezug": bezug}
            wiso.anwenden(z, {})
            return z
        feld = lambda z, alle=(): (wiso.vorschlag(z, list(alle)) or {}).get("feld")
        self.assertEqual([feld(zeile("X", "gwg", cent=c)) for c in (29750, 29751)], ["buero", None])
        self.assertEqual([feld(zeile("EasyPark GmbH", k)) for k in ("werbung", "fahrzeug", "sonstiges")], ["weitere", "weitere", None])
        for firma, soll in (("Amazon.de", None), ("Dropbox Inc", "edv")):
            alle = [zeile(firma, "software", bezug=str(i)) for i in range(4)]
            self.assertEqual(feld(zeile(firma, "werbung"), alle), soll, firma)

    def test_7c_gebuchter_beleg_ganz_privat(self):
        teil = [{"text": "Einkauf", "betrag": "50,00", "kategorie": "privat"}]
        nr = _beleg(self.eb, "Markt", "50,00", "wareneinkauf", d("02-01"))
        self.eb.bezahlt(nr, d("02-01"))
        self.assertEqual(self.f.euer(VJ)["ausgaben_cent"], 5000)
        self.eb.buchen(nr, {"lieferant": "Markt", "rechnungsdatum": d("02-01"), "betrag": "50,00", "aufteilung": teil})
        eu, x = self.f.euer(VJ), self.eb.get(nr)
        self.assertEqual((eu["ausgaben_cent"], x["status"], x["bezahlt_am"], x["bezahlt_cent"]), (0, "gebucht", d("02-01"), 5000))
        self.assertFalse(any(f["cent"] for f in _felder(wiso.ansicht(self.f, VJ)).values()))
        with self.assertRaises(ValueError):                                                  # neuer Beleg: weiter „verwerfen“
            _beleg(self.eb, "Markt 2", "50,00", "wareneinkauf", d("02-02"), aufteilung=teil)

    def test_7_gwg_grenze_netto(self):
        _beleg(self.eb, "Objektiv", "952,00", "gwg", d("03-01"))                             # 800 € netto + 19 %
        with self.assertRaises(ValueError):
            _beleg(self.eb, "Objektiv 2", "952,01", "gwg", d("03-01"))


class TestApi(ApiBasis):
    def test_8_api(self):
        r = self.c.get("/api/finanzen/wiso?jahr=2026").json()
        self.assertEqual((r["jahr"], len(r["seiten"]), r["vorschlaege"]), (2026, 6, 0))
        r = self.c.post("/api/finanzen/wiso/feld", json={"bezug": "ER-2026-0001", "von_feld": "waren", "feld": "edv"}).json()
        self.assertEqual((r["ok"], r["hinweis"]), (False, "Buchung nicht gefunden."))


if __name__ == "__main__":
    unittest.main()
