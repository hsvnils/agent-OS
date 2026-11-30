"""OFC_PORTAL MP1: Ticket uebertragen -- bezahlt bleibt bezahlt (Kasse/Zahlungen unveraendert), unbezahlt wird fuer die neue
Person offen (E7), Teilzahlung nur nach Rueckfrage, ohne Grund abgelehnt, alte Person sieht das Ticket nicht mehr,
Zurueck-Uebertragen moeglich, fruehere Ticketmails zaehlen fuer die neue Person nicht. Erfundene Daten."""
import unittest
from datetime import date

from orchestrator.core import ofc_versand
from orchestrator.core.ofc_eingang import bezahlt_stand
from orchestrator.core.ofc_store import inhaber_setzen, namen_setzen, tickets_je_mitglied
from orchestrator.core.ofc_uebertragen import plan, uebertragen, verlauf
from orchestrator.core.ofc_wallet import wallet_von_hand
from orchestrator.tests.test_angebote import ApiBasis
from orchestrator.tests.test_ofc_tv4 import _Basis
from orchestrator.tests.test_ofc_versand import MITGLIEDER, FakePf

T1, T2 = "262236181415-1", "262236181415-2"
SP = "HSV vs FCB"
M = MITGLIEDER + [{"nummer": "1007", "name": "Carla Neu", "vorname": "Carla", "email": "carla@example.org"}]
ENV = {"OFC_AUTO_TICKETVERSAND": "1"}


class _UB(_Basis):
    def wallets(self):
        for nr in (T1, T2):
            wallet_von_hand(self.st, nr, f"https://www.eventimsports.de/wallet/{nr}/x")

    def geld(self):
        st = self.st.stand()
        return {k: st[k] for k in ("eingaenge", "zahlungen", "kasse", "kasse_start")}


class TestBezahlt(_UB):
    def test_bleibt_bezahlt_kasse_unveraendert(self):
        self.eingang("11-1004", 2 * self.preis)
        self.assertTrue(bezahlt_stand(self.st.stand())["tickets"][T2]["bezahlt"])
        vorher = self.geld()
        r = uebertragen(self.st, T2, "1007", "kann nicht, Carla geht", M)
        self.assertTrue(r["ok"], r)
        self.assertIn("privat", r["folge"])
        st = self.st.stand()
        self.assertTrue(bezahlt_stand(st)["tickets"][T2]["bezahlt"])                   # bleibt bezahlt
        self.assertEqual(self.geld(), vorher)                                           # Kasse/Zahlungen unberuehrt
        t = st["tickets"][T2]
        self.assertEqual((t["mitglied"], t["name"]), ("1007", "Carla Neu"))
        self.assertIn("Carla Neu", t["datei"])                                          # Datei umbenannt (O2)
        self.assertTrue((self.saison / SP / t["datei"]).is_file())
        self.assertEqual([x["ticketnr"] for x in tickets_je_mitglied(self.st, "1004")["tickets"]], [T1])
        self.assertEqual([x["ticketnr"] for x in tickets_je_mitglied(self.st, "1007")["tickets"]], [T2])
        u = t["uebertragungen"][-1]
        self.assertEqual((u["von_nummer"], u["an_nummer"], u["bezahlt"], u["grund"]), ("1004", "1007", True, "kann nicht, Carla geht"))

    def test_ticketmail_an_neue_person_frueherer_versand_zaehlt_nicht(self):
        self.wallets()
        self.eingang("11-1004", 2 * self.preis)
        pf = FakePf()
        self.assertTrue(ofc_versand.tickets_senden(self.st, pf, SP, "1004", M)["ok"])
        self.assertEqual(ofc_versand.auto_lauf(self.st, pf, M, env=ENV)["gesendet"], 0)   # Gegenprobe: nie doppelt
        uebertragen(self.st, T2, "1007", "Carla uebernimmt", M)
        g = {x["nummer"]: x for x in ofc_versand.tickets_plan(self.st.stand(), SP, M)["gruppen"]}
        self.assertEqual((g["1004"]["status"], g["1007"]["status"]), ("gesendet", "bereit"))
        r = ofc_versand.auto_lauf(self.st, pf, M, env=ENV, heute=date.today())
        self.assertEqual(r["gesendet"], 1, r)
        self.assertEqual(pf.gesendet[-1][0], "carla@example.org")
        self.assertEqual(ofc_versand.auto_lauf(self.st, pf, M, env=ENV)["gesendet"], 0)   # danach nicht erneut


class TestOffen(_UB):
    def test_unbezahlt_wird_fuer_neue_person_offen(self):
        uebertragen(self.st, T2, "1007", "Carla uebernimmt", M)
        g = {x["nummer"]: x for x in ofc_versand.plan(self.st.stand(), SP, M)["gruppen"]}
        self.assertEqual([x["ticketnr"] for x in g["1004"]["tickets"]], [T1])
        self.assertEqual(([x["ticketnr"] for x in g["1007"]["tickets"]], g["1007"]["betrag_cent"]), ([T2], self.preis))
        self.assertEqual(g["1007"]["verwendungszweck"], "11-1007")

    def test_teilzahlung_nur_nach_rueckfrage(self):
        self.st.erfassen("ofc_eingang", {"id": "e-t", "name": "Anna Muster", "betrag_cent": self.preis // 2, "datum": "2026-11-20",
                                         "zuordnung": "manuell", "tickets": [T2], "art": "ticket"})
        n = len(self.st.eintraege())
        r = uebertragen(self.st, T2, "1007", "Carla uebernimmt", M)
        self.assertEqual((r["ok"], r.get("rueckfrage")), (False, "teilzahlung"))
        self.assertEqual(len(self.st.eintraege()), n)                                    # nichts geschrieben
        self.assertTrue(uebertragen(self.st, T2, "1007", "Carla uebernimmt", M, teil_ok=True)["ok"])
        g = {x["nummer"]: x for x in ofc_versand.plan(self.st.stand(), SP, M)["gruppen"]}
        self.assertEqual(g["1007"]["betrag_cent"], self.preis - self.preis // 2)         # nur noch der Rest


class TestRegeln(_UB):
    def test_ablehnungen_schreiben_nichts(self):
        n = len(self.st.eintraege())
        for an, grund in (("1007", ""), ("1007", "ab"), ("1004", "gleich"), ("9999", "unbekannt"), ("", "leer")):
            self.assertFalse(uebertragen(self.st, T2, an, grund, M)["ok"], (an, grund))
        self.assertEqual(len(self.st.eintraege()), n)
        self.assertFalse(plan(self.st, T2, "1007", None)["ok"])                          # Mitgliederliste nicht lesbar

    def test_zurueck_uebertragen(self):
        uebertragen(self.st, T2, "1007", "Carla uebernimmt", M)
        r = uebertragen(self.st, T2, "1004", "falsche Person, zurueck", M)
        self.assertTrue(r["ok"], r)
        t = self.st.stand()["tickets"][T2]
        self.assertEqual((t["mitglied"], t["name"], len(t["uebertragungen"])), ("1004", "Anna Muster", 2))
        self.assertEqual([u["an_nummer"] for u in verlauf(self.st.stand(), SP)], ["1004", "1007"])   # neueste oben

    def test_name_rueckgaengig_nach_uebertragung_gesperrt(self):
        from orchestrator.core.ofc_store import rueckgaengig
        uebertragen(self.st, T2, "1007", "Carla uebernimmt", M)
        self.assertFalse(rueckgaengig(self.st, T2)["ok"])                               # sonst Name alt, Person neu
        self.assertEqual(self.st.stand()["tickets"][T2]["name"], "Carla Neu")
        namen_setzen(self.st, T2, "Carla Neu-Mann", self.saison)                        # Gegenprobe: spaetere Namensaenderung
        self.assertTrue(rueckgaengig(self.st, T2)["ok"])

    def test_begleitkarte_wird_aufgehoben(self):
        namen_setzen(self.st, T2, "Bea Beispiel", self.saison)
        inhaber_setzen(self.st, T2, True)
        uebertragen(self.st, T2, "1007", "Carla uebernimmt", M)
        t = self.st.stand()["tickets"][T2]
        self.assertEqual((t["begleit"], t["mitglied"], t["name"]), (False, "1007", "Carla Neu"))

    def test_gegenprobe_ohne_uebertragung_unveraendert(self):
        g = ofc_versand.plan(self.st.stand(), SP, M)["gruppen"]
        self.assertEqual([(x["nummer"], len(x["tickets"])) for x in g], [("1004", 2)])
        self.assertNotIn("uebertragungen", self.st.stand()["tickets"][T2])


class TestApi(ApiBasis):
    def test_uebertragen_ueber_api(self):
        import tempfile
        from pathlib import Path
        from unittest import mock

        from orchestrator.core import ofc
        from orchestrator.core.ofc_store import OfcStore, import_anwenden, mitglied_setzen
        from orchestrator.tests.test_ofc import _pdf_als_text
        from orchestrator.tests.test_ofc_store import _saison
        with tempfile.TemporaryDirectory() as tmp:
            saison = _saison(Path(tmp))
            st = OfcStore(Path(tmp) / "fanclub")
            with mock.patch.object(ofc, "pdf_text", _pdf_als_text), mock.patch.object(ofc, "nas_ordner", return_value=saison):
                import_anwenden(st, saison)
                mitglied_setzen(st, T1, "1004")
                with mock.patch.object(self.w, "_ofc_store", return_value=st), \
                        mock.patch.object(self.w, "_ofc_mitglieder_daten", return_value={"ok": True, "mitglieder": M}):
                    v = self.c.get(f"/api/ofc/ticket/{T1}/uebertragen/vorschau?an=1007").json()
                    self.assertTrue(v["ok"], v)
                    self.assertEqual((v["an_name"], v["bezahlt"]), ("Carla Neu", False))
                    self.assertEqual(st.stand()["tickets"][T1]["mitglied"], "1004")      # Vorschau aendert nichts
                    url = f"/api/ofc/ticket/{T1}/uebertragen"
                    self.assertFalse(self.c.post(url, json={"an": "1007", "grund": "Carla geht"}).json()["ok"])   # ohne Bestaetigung
                    r = self.c.post(url, json={"bestaetigt": True, "an": "1007", "grund": "Carla geht"}).json()
                    self.assertTrue(r["ok"], r)
                    d = self.c.get(f"/api/ofc/spiel/{st.stand()['tickets'][T1]['spiel']}").json()
                    self.assertEqual([(u["ticketnr"], u["an_nummer"]) for u in d["uebertragungen"]], [(T1, "1007")])


if __name__ == "__main__":
    unittest.main()
