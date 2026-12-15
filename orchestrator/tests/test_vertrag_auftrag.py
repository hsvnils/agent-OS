"""VERTRAGSWERK V3: Kooperationsvertrag je Auftrag -- nur gepruefte Vorlage und vollstaendige Angaben, AGB immer dabei,
Fassung festgeschrieben, Unterschrift in der Akte, Erinnerung, Belegverfolgung. Offline (Google-Attrappe)."""
import base64
import email
import unittest
from datetime import date, timedelta
from unittest import mock

from orchestrator.core import vertrag_auftrag as va
from orchestrator.core.todos import geschaefts_todos
from orchestrator.core.vertraege import VertragStore
from orchestrator.tests.test_angebote import POS, ApiBasis

PAR = [{"titel": "§ 1", "text": "{Auftragnehmer}, {Auftragnehmer_Anschrift} und {Kunde}, {Kunde_Anschrift}: {Auftrag}"},
       {"titel": "§ 2", "text": "{Leistungen} {Leistungszeitraum} {Freigabe} {Verguetung} {Zahlungsbedingungen} "
                                "{Nutzungsrechte} {Exklusivitaet}"}]
MAIL = {"an": "anna@brandx.de", "betreff": "B", "text": "T", "bestaetigt": True}
AGB = "AGB_Hanserautisch_Stand_07-12-2026.pdf"
DATEI = {"name": "scan.pdf", "daten": base64.b64encode(b"%PDF-1.4 x").decode()}


class TestVertrag(ApiBasis):
    def setUp(self):
        super().setUp()
        self.bh = self.w.kunden_store.bh
        self.vs = VertragStore(self.bh)

    def _vorlage(self, art, par=PAR):
        v = self.vs.version_anlegen(art, titel=art, paragraphen=par)["version"]
        self.vs.status_setzen(art, v, "geprueft", pruefer="CEO", datum="2026-12-07")

    def _beide(self):
        self._vorlage("agb", [{"titel": "§ 1", "text": "x"}]); self._vorlage("kooperation")

    def _ab(self, bis="2027-02-28", **kw):
        r = self.c.post("/api/crm/auftraege", json={"leistung_von": "2027-01-15", "leistung_bis": bis, "auftrag": {
            "firma": self.k, "ansprechpartner": self.ap, "titel": "Herbst", "positionen": POS} | kw}).json()
        self.assertTrue(r["ok"], r)
        return r["nummer"]

    def _stand(self, nr):
        return self.c.get(f"/api/crm/auftraege/{nr}/vertrag").json()

    def _post(self, nr, was, **kw):
        return self.c.post(f"/api/crm/auftraege/{nr}/{was}", json=kw).json()

    def _namen(self):
        return [a[0] for a in self.g.gesendet[-1]["anhaenge"]]

    def test_1_ohne_gepruefte_vorlage_oder_agb_kein_versand(self):
        self.vs.version_anlegen("kooperation", titel="K", paragraphen=PAR)            # nur Entwurf
        nr = self._ab()
        self.assertIn("Vorlage", " ".join(self._stand(nr)["fehlt"]))
        self.assertEqual(self.c.get(f"/api/crm/auftraege/{nr}/vertrag/pdf").status_code, 409)
        self.assertFalse(self._post(nr, "vertrag/senden", **MAIL)["ok"])
        self._vorlage("kooperation")
        self.assertIn("geprüfte AGB", " ".join(self._stand(nr)["fehlt"]))
        self.assertFalse(self._post(nr, "vertrag/senden", **MAIL)["ok"])
        self.assertEqual(self.g.gesendet, [])

    def test_2_senden_akte_fassung_unterschrift(self):
        self._beide()
        nr = self._ab()
        self.assertEqual(self._stand(nr)["fehlt"], [])
        self.assertFalse(self._post(nr, "vertrag/senden", **(MAIL | {"bestaetigt": False}))["ok"])
        self.assertFalse(self._post(nr, "vertrag/unterschrieben", datei=DATEI, datum="2027-01-10")["ok"])    # noch nichts gesendet
        r = self._post(nr, "vertrag/senden", **MAIL)
        self.assertEqual((r["ok"], r["version"]), (True, 1), r)
        self.assertEqual(self._namen(), [f"Kooperationsvertrag_{nr}.pdf", AGB])
        gesendet = self.g.gesendet[-1]["anhaenge"][0][1]
        akte = self.c.get(f"/api/crm/akte/{r['akte_id']}/datei").content
        self.assertEqual(len(akte), gesendet)                                         # Attrappe merkt sich die Groesse
        with mock.patch.object(va, "pdf", side_effect=AssertionError("neu erzeugt")):  # unveraendert: Original aus der Akte
            self.assertEqual(self.c.get(f"/api/crm/auftraege/{nr}/vertrag/pdf").content, akte)
        self.assertEqual(self._post(nr, "vertrag/senden", **MAIL)["version"], 1)      # unveraendert: dieselbe Fassung
        self.assertEqual(self.g.gesendet[-1]["anhaenge"][0][1], gesendet)
        self.assertEqual(len(self._stand(nr)["vertraege"]), 1)
        u = self._post(nr, "vertrag/unterschrieben", datei=DATEI, datum="2027-01-10")
        self.assertTrue(u["ok"], u)
        s = self._stand(nr)
        self.assertEqual((s["unterschrieben"]["datum"], s["offen"]), ("2027-01-10", False))
        self.assertFalse(self._post(nr, "vertrag/unterschrieben", datei=DATEI, datum="2027-01-10")["ok"])
        self.w._auftraege().aendern(nr, {"positionen": POS[:1]})                      # Auftrag geaendert -> neue Fassung, wieder offen
        self.assertTrue(self._stand(nr)["geaendert"])
        self.assertEqual(self._post(nr, "vertrag/senden", **MAIL)["version"], 2)
        self.assertEqual(self._namen()[0], f"Kooperationsvertrag_{nr}_v2.pdf")
        self.assertTrue(self._stand(nr)["offen"])
        self.assertEqual(self.bh.pruefe_kette(), [])

    def test_3_fehlende_angaben_sperren(self):
        self._beide()
        self.assertIn("Leistungszeitraum", " ".join(self._stand(self._ab(bis="", zuschlaege=[{"name": "Whitelisting / Paid Ads", "prozent": 60}]))["fehlt"]))
        self.assertEqual(self._stand(self._ab(bis=""))["fehlt"], [])
        self.assertIn("Nutzungsrechte TV", " ".join(self._stand(self._ab(zuschlaege=[{"name": "Nutzungsrechte TV", "prozent": 5}]))["fehlt"]))
        s = self._stand(self._ab(zuschlaege=[{"name": "Wochenende", "prozent": 5}]))
        self.assertEqual((s["fehlt"], len(s["hinweise"])), ([], 1))
        nr = self._ab()
        self.w._auftraege().status_setzen(nr, "erledigt")
        self.assertIn("geliefert", self._stand(nr)["fehlt"][0])
        k2 = self.w.kunden_store.firma_anlegen({"name": "Ohne Adresse"})["nummer"]
        nr = self._ab(firma=k2, ansprechpartner="")
        self.assertIn("Straße des Kunden", self._stand(nr)["fehlt"])
        r = self._post(nr, "vertrag/senden", **MAIL)
        self.assertIn("Straße des Kunden", r["hinweis"])
        self.assertEqual(self.c.post(f"/api/crm/mailentwurf/vertrag/{nr}/eml", json=MAIL).status_code, 409)

    def test_4_texte_aus_zuschlaegen(self):
        z = lambda *n: {"zuschlaege": [{"name": x} for x in n]}
        voll = z("Nutzungsrechte Social, 6 Monate", "Whitelisting / Paid Ads", "Nutzung außerhalb Social", "Branchenexklusivität, 3 Monate", "Vorgegebenes Skript")
        t = va.nutzungsrechte(voll)
        for teil in ("6 Monate ab Veröffentlichung des jeweiligen Inhalts", "während des Leistungszeitraums", "außerhalb von Social Media"):
            self.assertIn(teil, t)
        self.assertIn("3 Monate ab der ersten Veröffentlichung", va.exklusivitaet(voll))
        self.assertIn("Skript", va.freigabe(voll))
        self.assertIn("eine Korrekturschleife", va.freigabe({}))
        self.assertIn("nicht vereinbart", va.nutzungsrechte({}))
        self.assertIn("nicht vereinbart", va.exklusivitaet(z("Nutzungsrechte Social, 6 Monate")))
        self.assertEqual(va.verguetung({"summe_cent": 100000, "ware_cent": 40000, "ware": {"text": "Trikots"}}),
                         "1.000,00 €, davon 400,00 € in Ware (Trikots) und 600,00 € in Geld")

    def test_5_mit_auftragsbestaetigung(self):
        self._beide()
        nr = self._ab()
        v = self.c.get(f"/api/crm/auftraege/{nr}/versandvorschau").json()
        self.assertEqual((v["vertrag"]["mit"], v["vertrag"]["fehlt"]), (False, []))
        self.assertNotIn("Kooperationsvertrag", v["text"])
        v = self.c.get(f"/api/crm/auftraege/{nr}/versandvorschau?vertrag=1").json()
        self.assertIn(va.AB_SATZ, v["text"])
        self.assertLess(v["text"].index(va.AB_SATZ), v["text"].index("Grüßen"))
        self.assertTrue(self._post(nr, "senden", **MAIL)["ok"])
        self.assertEqual(self._namen(), [f"Auftragsbestaetigung_{nr}.pdf", AGB])      # ohne Haken kein Vertrag
        self.assertEqual(self._stand(nr)["vertraege"], [])
        r = self.c.post(f"/api/crm/mailentwurf/auftrag/{nr}/eml", json=MAIL | {"vertrag": True})
        self.assertEqual([p.get_filename() for p in email.message_from_bytes(r.content).walk() if p.get_content_type() == "application/pdf"],
                         [f"Auftragsbestaetigung_{nr}.pdf", f"Kooperationsvertrag_{nr}.pdf", AGB])
        self.assertTrue(self._post(nr, "senden", **(MAIL | {"vertrag": True}))["ok"])
        self.assertEqual(self._namen(), [f"Auftragsbestaetigung_{nr}.pdf", f"Kooperationsvertrag_{nr}.pdf", AGB])
        self.assertTrue(self._stand(nr)["vertraege"][0]["mit_ab"])
        k2 = self.w.kunden_store.firma_anlegen({"name": "Ohne Adresse"})["nummer"]
        nr = self._ab(firma=k2, ansprechpartner="")
        n = len(self.g.gesendet)
        self.assertFalse(self._post(nr, "senden", **(MAIL | {"vertrag": True}))["ok"])     # unvollstaendig: auch die AB geht nicht raus
        self.assertEqual(len(self.g.gesendet), n)

    def test_6_erinnerung_und_belegverfolgung(self):
        self._beide()
        nr = self._ab()
        self._post(nr, "vertrag/senden", **MAIL)
        heute = date.today()
        ids = lambda tage: [t["id"] for t in geschaefts_todos(self.bh, self.w.kunden_store, heute=heute + timedelta(days=tage))]
        self.assertNotIn(f"ab-vertrag:{nr}", ids(3))
        self.assertIn(f"ab-vertrag:{nr}", ids(8))
        k = self.c.get(f"/api/crm/belege/{nr}/verfolgung").json()
        self.assertEqual([x["nummer"] for x in k["knoten"]], [nr, "Vertrag"])
        self._post(nr, "vertrag/unterschrieben", datei=DATEI, datum=heute.isoformat())
        self.assertNotIn(f"ab-vertrag:{nr}", ids(8))
        k = self.c.get(f"/api/crm/belege/{nr}/verfolgung").json()
        self.assertEqual([x["nummer"] for x in k["knoten"]], [nr, "Vertrag", "Vertrag unterschrieben"])
        nr = self._ab()
        self._post(nr, "vertrag/senden", **MAIL)
        self.assertFalse(self._post(nr, "vertrag/erledigt", grund="")["ok"])
        self.assertTrue(self._post(nr, "vertrag/erledigt", grund="per Mail zugestimmt")["ok"])
        self.assertNotIn(f"ab-vertrag:{nr}", ids(8))

    def test_7_nur_ceo(self):
        self._beide()
        nr = self._ab()
        with mock.patch.object(self.w, "hat_modul", return_value=False):
            for was in ("vertrag/senden", "vertrag/unterschrieben", "vertrag/erledigt"):
                self.assertFalse(self._post(nr, was, **MAIL)["ok"])
        self.assertEqual(self.g.gesendet, [])


if __name__ == "__main__":
    unittest.main()
