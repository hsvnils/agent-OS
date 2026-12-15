"""VERTRAGSWERK V4: AGB am Angebot und an der Auftragsbestaetigung -- nur gepruefte Fassung, Verweis und Anhang gehoeren
zusammen, beim Senden festgeschrieben, alte Belege unveraendert. Offline (Google-Attrappe)."""
import email
import unittest
from unittest import mock

from orchestrator.core import agb_anhang
from orchestrator.core.vertraege import VertragStore
from orchestrator.tests.test_angebote import FIRMA, POS, ApiBasis

PAR = [{"titel": "§ 1 Geltung", "text": "Vertragspartner ist {Auftragnehmer}."},
       {"titel": "§ 2 Schluss", "text": "Gerichtsstand {Gerichtsstand}."}]
MAIL = {"an": "anna@brandx.de", "betreff": "B", "text": "T", "bestaetigt": True}
A1, A2 = "AGB_Hanserautisch_Stand_07-12-2026.pdf", "AGB_Hanserautisch_Stand_20-12-2026.pdf"


class TestAgb(ApiBasis):
    def setUp(self):
        super().setUp()
        self.bh = self.w.kunden_store.bh
        self.vs = VertragStore(self.bh)

    def _agb(self, datum="2026-12-07", geprueft=True):
        v = self.vs.version_anlegen("agb", titel="AGB", paragraphen=PAR)["version"]
        if geprueft:
            self.vs.status_setzen("agb", v, "geprueft", pruefer="CEO", datum=datum)
        return v

    def _senden(self, art, nr, **kw):
        r = self.c.post(f"/api/crm/{art}/{nr}/senden", json=MAIL | kw).json()
        self.assertTrue(r["ok"], r)
        return [a[0] for a in self.g.gesendet[-1]["anhaenge"]]

    def _vorschau(self, art, nr):
        return self.c.get(f"/api/crm/{art}/{nr}/versandvorschau").json()["agb"]

    def _blatt(self, art, nr):
        b = self.c.get(f"/api/crm/{art}/{nr}").json()["blatt"]
        return dict(b["infos"]).get("AGB"), [h for h in b["hinweise"] if "Geschäftsbedingungen" in h]

    def _pdf_satz(self, art, nr):
        """Was das PDF wirklich druckt: Hinweise (Standard) bzw. Fusszusatz (Hanserautisch)."""
        modul = "angebote" if art == "angebot" else "beauftragung"
        st = self.w._angebote() if art == "angebot" else self.w._auftraege()
        layout = (st.angebot(nr) if art == "angebot" else st.auftrag(nr))["layout"]
        ziel = "hanserautisch_pdf" if layout == "hanserautisch" else "beleg_pdf"
        with mock.patch(f"orchestrator.core.{modul}.{ziel}", return_value=b"%PDF") as m:
            st.pdf(nr, FIRMA)
        k = m.call_args.kwargs
        return k["fuss_zusatz"] if layout == "hanserautisch" else " ".join(k["hinweise"])

    def _auftrag(self, an):
        self.assertTrue(self.c.post(f"/api/crm/angebote/{an}/status", json={"status": "angenommen"}).json()["ok"])
        r = self.c.post(f"/api/crm/angebote/{an}/auftrag", json={}).json()
        self.assertTrue(r["ok"], r)
        return r["nummer"]

    def test_1_ohne_gepruefte_agb_nichts(self):
        self._agb(geprueft=False)
        nr = self._neu()
        self.assertIsNone(self._vorschau("angebote", nr))
        self.assertEqual(self._blatt("angebote", nr), (None, []))
        self.assertNotIn("Geschäftsbedingungen", self._pdf_satz("angebot", nr))
        self.assertEqual(self.c.get(f"/api/crm/agb/angebot/{nr}/pdf").status_code, 404)
        self.assertEqual(self._senden("angebote", nr), [f"Angebot_{nr}.pdf"])

    def test_2_verweis_in_beiden_layouts_und_anhang(self):
        self._agb()
        satz = "Es gelten unsere Allgemeinen Geschäftsbedingungen (Stand 07.12.2026), die diesem Angebot beiliegen."
        for layout in ("standard", "hanserautisch"):
            nr = self._neu(layout=layout)
            self.assertIn(satz, self._pdf_satz("angebot", nr))
            self.assertEqual(self._blatt("angebote", nr), ("Stand 07.12.2026 (Version 1)", [satz]))
            self.assertEqual(self._vorschau("angebote", nr)["name"], A1)
            self.assertEqual(self._vorschau("angebote", nr)["text"], "AGB (Stand 07.12.2026)")
            r = self.c.get(self._vorschau("angebote", nr)["url"])
            self.assertEqual((r.status_code, r.content[:4], r.headers["x-dateiname"]), (200, b"%PDF", A1))
            self.assertEqual(self._senden("angebote", nr), [f"Angebot_{nr}.pdf", A1])
        self.assertEqual(self.bh.pruefe_kette(), [])

    def test_3_fassung_bleibt_fest(self):
        self._agb()
        nr = self._neu()
        self._senden("angebote", nr)
        self._agb("2026-12-20")                                                       # neue AGB nach dem Versand
        self.assertEqual(self._senden("angebote", nr, erneut=True), [f"Angebot_{nr}.pdf", A1])
        self.assertEqual(self._blatt("angebote", nr)[0], "Stand 07.12.2026 (Version 1)")
        ab = self._auftrag(nr)
        self.assertIn("(Stand 07.12.2026), die dieser Auftragsbestätigung beiliegen.", self._pdf_satz("auftrag", ab))
        self.assertEqual(self._vorschau("auftraege", ab)["name"], A1)
        self.assertEqual(self._senden("auftraege", ab), [f"Auftragsbestaetigung_{ab}.pdf", A1])
        self.assertEqual(self._vorschau("angebote", self._neu())["name"], A2)         # neues Angebot: neue Fassung
        self.vs.status_setzen("agb", 1, "ausser_kraft")                               # alte Fassung bleibt abrufbar
        self.assertEqual(self._senden("angebote", self._nochmal(), erneut=True)[1], A2)
        self.assertEqual(self._senden("auftraege", ab)[1], A1)

    def _nochmal(self):
        nr = self._neu()
        self._senden("angebote", nr)
        return nr

    def test_4_alte_belege_unveraendert(self):
        nr = self._neu()
        self._senden("angebote", nr)                                                  # vor V4: ohne AGB
        self._agb()
        self.assertEqual(self._blatt("angebote", nr), (None, []))
        self.assertEqual(self._senden("angebote", nr, erneut=True), [f"Angebot_{nr}.pdf"])
        ab = self._auftrag(nr)                                                        # nichts nachschieben
        self.assertEqual(self._senden("auftraege", ab), [f"Auftragsbestaetigung_{ab}.pdf"])
        self.assertEqual(self._blatt("auftraege", ab), (None, []))

    def test_5_direkter_auftrag(self):
        def neu():
            return self.c.post("/api/crm/auftraege", json={"auftrag": {"firma": self.k, "titel": "Direkt", "positionen": POS}}).json()["nummer"]
        alt = neu()
        self._senden("auftraege", alt)                                                # vor V4 versendet
        v1 = self._agb()
        ab = neu()
        self.assertIn("dieser Auftragsbestätigung beiliegen.", self._pdf_satz("auftrag", ab))
        self.assertEqual(self._senden("auftraege", ab)[1:], [A1])
        self._agb("2026-12-20")
        self.assertEqual(self._senden("auftraege", ab)[1:], [A1])                     # festgeschrieben
        self.assertEqual(self._senden("auftraege", alt)[1:], [])
        self.assertEqual(self._blatt("auftraege", ab)[0], f"Stand 07.12.2026 (Version {v1})")

    def test_5b_gelieferter_auftrag_ohne_ab_bekommt_nichts_nachtraeglich(self):
        self._agb()
        neu = lambda: self.c.post("/api/crm/auftraege", json={"auftrag": {"firma": self.k, "titel": "Direkt", "positionen": POS}}).json()["nummer"]
        for ziel in ("erledigt", "storniert"):
            nr = neu()
            self.assertIsNotNone(self._blatt("auftraege", nr)[0])
            self.w._auftraege().status_setzen(nr, ziel, grund="x")
            self.assertEqual(self._blatt("auftraege", nr), (None, []))
            self.assertIsNone(self._vorschau("auftraege", nr))
        nr = neu()
        self._senden("auftraege", nr)                                                 # mit AB versendet: bleibt
        self.w._auftraege().status_setzen(nr, "erledigt")
        self.assertEqual(self._blatt("auftraege", nr)[0], "Stand 07.12.2026 (Version 1)")

    def test_6_neue_fassung_des_angebots_nimmt_geltende_agb(self):
        self._agb()
        nr = self._nochmal()
        self._agb("2026-12-20")
        self.w._angebote().entsperren(nr, "Preis geaendert")
        self.assertEqual(self._senden("angebote", nr)[1], A2)
        self.assertEqual(self._senden("angebote", nr, erneut=True)[1], A2)

    def test_7_eigenes_mailprogramm_und_gmail_entwurf(self):
        self._agb()
        nr = self._neu()
        def namen():
            r = self.c.post(f"/api/crm/mailentwurf/angebot/{nr}/eml", json={"an": "a@b.de", "betreff": "B", "text": "T"})
            return [p.get_filename() for p in email.message_from_bytes(r.content).walk() if p.get_content_type() == "application/pdf"]
        self.assertEqual(namen(), [f"Angebot_{nr}.pdf", A1])
        self.assertTrue(self.c.post(f"/api/crm/angebote/{nr}/mailentwurf", json={}).json()["ok"])
        self.assertEqual([a[0] for a in self.g.entwuerfe[-1]["anhaenge"]], [f"Angebot_{nr}.pdf", A1])
        self._agb("2026-12-20")                                                       # AGB wechseln zwischen Entwurf und Versand
        self.assertTrue(self.c.post(f"/api/crm/angebote/{nr}/versendet").json()["ok"])
        self.assertEqual(self._blatt("angebote", nr)[0], "Stand 07.12.2026 (Version 1)")   # das PDF im Entwurf zaehlt
        self.assertEqual(namen()[1], A1)
        nr = self._neu()                                                              # direkt „als versendet markiert“
        r = self.c.post(f"/api/crm/angebote/{nr}/versendet").json()
        self.assertTrue(any("AGB-PDF mitschicken" in h for h in r["hinweise"]), r)

    def test_8_fehlende_fassung_sendet_nicht(self):
        with self.assertRaises(ValueError):
            agb_anhang.anhang(self.vs, {"version": 9, "stand": "2026-12-07", "titel": "AGB"}, FIRMA)

    def test_9_platzhalter(self):
        self.assertEqual(agb_anhang.werte(FIRMA), {"Auftragnehmer": "Krüger Onlinehandel und Media c/o Hanserautisch",
                                                   "Gerichtsstand": "Tangstedt"})
        self._agb()
        agb = agb_anhang.aktuell(self.vs)
        with mock.patch.object(agb_anhang, "_fuellen", wraps=agb_anhang._fuellen) as f:
            agb_anhang.pdf(agb_anhang.fassung(self.vs, agb), agb, FIRMA)
        self.assertEqual(agb_anhang._fuellen(PAR[1]["text"], f.call_args.args[1]), "Gerichtsstand Tangstedt.")


if __name__ == "__main__":
    unittest.main()
