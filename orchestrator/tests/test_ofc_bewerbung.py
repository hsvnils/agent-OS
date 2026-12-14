"""OFC_PORTAL MP8 (Mitglieder verbinden) und MP7 (Kartenbewerbung): Verbinden nur mit Annahme, kein Ausforschen, Grenzen
(E22), Bewerbung nur fuer Berechtigte (E19), 1 Karte je Person, Frist (E20), Vergabe durch den CEO (E21), Mails nur mit
freigegebenen Texten und je Besteller eine (E25), Mails je Person gegliedert. Erfundene Daten."""
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

from orchestrator.core import ofc_antrag as oa
from orchestrator.core import ofc_bereich as obr
from orchestrator.core import ofc_bewerbung as ob
from orchestrator.core import ofc_hsv as oh
from orchestrator.core.ofc_store import OfcStore, bestellt_ueber
from orchestrator.tests.test_ofc_hsv import SEITE

JETZT = datetime(2026, 12, 1, 12, 0)


class FakePf:
    def __init__(self):
        self.gesendet = []

    def verfuegbar(self):
        return True

    def mail_senden(self, an, betreff, text, **kw):
        self.gesendet.append((an, betreff, text))
        return {"ok": True}


class _B(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.st = OfcStore(Path(self.tmp.name) / "fanclub")
        self.pf = FakePf()
        v = lambda pid, nr, vn, art, hsv="123456", **k: self.st.erfassen("ofc_verzeichnis", {
            "id": pid, "status": "mitglied", "nummer": nr, "vorname": vn, "nachname": "Test", "email": f"{vn.lower()}@example.org",
            "mitgliedschaft": art, "hsv_nr": hsv} | k)
        v("P1", "0001", "Gordon", "gold")
        v("P2", "0002", "Ute", "gold")
        v("P3", "0003", "Erika", "standard")
        v("P4", "0004", "Max", "gold", hsv="")
        v("P5", "0005", "Fia", "foerder")
        v("P6", "0006", "Sam", "gold")
        v("P7", "0007", "Tim", "gold")
        v("P8", "0008", "Lea", "gold")
        oh.angebote_anwenden(self.st, oh.seite_lesen(SEITE), heute=date(2026, 12, 1))

    def tearDown(self):
        self.tmp.cleanup()

    def verbinde(self, a, b):
        r = ob.verbinden(self.st, a, b, JETZT)
        if r.get("vid"):
            ob.verbindung_aktion(self.st, b, r["vid"], "annehmen")
        return r


class TestVerbinden(_B):
    def test_annahme_noetig(self):
        r = ob.verbinden(self.st, "0001", "2", JETZT)                                       # Nummer ohne fuehrende Nullen
        self.assertEqual(r["grund"], "angefragt")
        b = ob.stand(self.st)
        self.assertEqual(ob.verbunden_mit(b, "0001"), [])                                   # erst nach Annahme
        self.assertEqual(ob.verbindungen_fuer(self.st.stand(), b, "0002")["eingehend"][0]["name"], "Gordon Test")
        self.assertEqual(ob.verbindungen_fuer(self.st.stand(), b, "0001")["ausgehend"], [{"vid": r["vid"], "nr": "0002"}])
        self.assertFalse(ob.verbindung_aktion(self.st, "0001", r["vid"], "annehmen")["ok"])   # nur die angefragte Person
        self.assertEqual(ob.verbindung_aktion(self.st, "0002", r["vid"], "annehmen")["grund"], "aktiv")
        self.assertEqual(ob.verbunden_mit(ob.stand(self.st), "0001"), ["0002"])
        self.assertEqual(bestellt_ueber(self.st.stand() | {"verbindungen_aktiv": ob.aktive(ob.stand(self.st))}), {"0002": "0001"})
        self.assertEqual(ob.verbindung_aktion(self.st, "0002", r["vid"], "loesen")["grund"], "geloest")
        self.assertEqual(ob.verbunden_mit(ob.stand(self.st), "0001"), [])

    def test_kein_ausforschen_und_grenzen(self):
        for ziel in ("9999", "0003", "0001", "x y"):                                        # unbekannt, Standard, selbst, Unsinn
            r = ob.verbinden(self.st, "0001", ziel, JETZT)
            self.assertEqual((r["ok"], r["grund"], "vid" in r), (True, "angefragt", False), ziel)
        self.assertEqual(ob.verbinden(self.st, "0003", "0001", JETZT)["grund"], "nicht_berechtigt")
        for z in ("0002", "0005", "0006"):
            self.verbinde("0001", z)
        self.assertEqual(ob.verbinden(self.st, "0001", "0007", JETZT)["grund"], "voll")    # hoechstens 3
        self.assertNotIn("vid", ob.verbinden(self.st, "0007", "0002", JETZT))               # Ute hat schon einen Besteller
        self.assertEqual(ob.verbinden(self.st, "0002", "0007", JETZT)["grund"], "selbst_verbunden")
        st = OfcStore(Path(self.tmp.name) / "zwei")
        for i in range(10):
            st.erfassen("ofc_verzeichnis", {"id": f"Q{i}", "status": "mitglied", "nummer": f"10{i}", "vorname": "A",
                                            "email": "a@example.org", "mitgliedschaft": "gold"})
        jetzt = datetime.now()                                                              # Protokoll nutzt die echte Zeit
        for i in range(1, 6):
            ob.verbinden(st, "100", f"10{i}", jetzt)
        self.assertEqual(ob.verbinden(st, "100", "106", jetzt)["grund"], "grenze")          # 5 Anfragen je Tag

    def test_bf116_tagesgrenze_in_deutscher_zeit(self):
        """Anfragen um 00:30 deutscher Zeit (23:30 UTC des Vortags) zaehlen zum neuen Tag -- vorher falscher Tag."""
        from unittest import mock
        from zoneinfo import ZoneInfo
        from orchestrator.core import ofc_store as os_mod
        berlin = ZoneInfo("Europe/Berlin")
        jetzt = datetime(2026, 12, 2, 0, 30, tzinfo=berlin)

        class Uhr(datetime):
            @classmethod
            def now(cls, tz=None):
                return jetzt.astimezone(tz) if tz else jetzt.replace(tzinfo=None)
        st = OfcStore(Path(self.tmp.name) / "bf116")
        for i in range(10):
            st.erfassen("ofc_verzeichnis", {"id": f"Q{i}", "status": "mitglied", "nummer": f"20{i}", "vorname": "A",
                                            "email": "a@example.org", "mitgliedschaft": "gold"})
        with mock.patch.object(os_mod, "datetime", Uhr):
            for i in range(1, 6):
                ob.verbinden(st, "200", f"20{i}", jetzt)
            self.assertEqual(ob.verbinden(st, "200", "206", jetzt)["grund"], "grenze")   # 5 Anfragen am 02.12.
        self.assertEqual(ob._berlin_tag("2026-12-01T23:30:00+00:00"), "2026-12-02")
        self.assertEqual(ob._berlin_tag("2026-12-01T22:59:00+00:00"), "2026-12-01")

    def test_mails_nur_mit_freigabe(self):
        r = ob.verbinden(self.st, "0001", "0002", JETZT)
        v = ob.stand(self.st)["verbindungen"][r["vid"]]
        self.assertFalse(ob.verbindung_mail(self.st, self.pf, v, "anfrage"))
        self.st.erfassen("ofc_einstellung", {"texte_mp78": True})
        self.assertTrue(ob.verbindung_mail(self.st, self.pf, v, "anfrage"))
        self.assertEqual(self.pf.gesendet[-1][0], "ute@example.org")
        self.assertIn("Gordon Test (Mitgliedsnummer 0001)", self.pf.gesendet[-1][2])


class TestBewerben(_B):
    def test_spieltage_und_frist(self):
        sp = {x["kennung"]: x for x in ob.spieltage(self.st, JETZT)}
        self.assertEqual((sp["22"]["offen"], sp["22"]["frist"]), (True, "2026-12-13"))      # HSV-Frist 15.12. minus 2
        self.assertFalse(sp["13"]["offen"])
        self.assertFalse({x["kennung"]: x for x in ob.spieltage(self.st, datetime(2026, 12, 14, 9))}["22"]["offen"])
        ob.spiel_setzen(self.st, "22", offen=False)
        self.assertFalse({x["kennung"]: x for x in ob.spieltage(self.st, JETZT)}["22"]["offen"])
        ob.spiel_setzen(self.st, "13", offen=True, frist="2026-12-05")
        self.assertTrue({x["kennung"]: x for x in ob.spieltage(self.st, JETZT)}["13"]["offen"])

    def test_fuer_sich_und_verbundene(self):
        self.verbinde("0001", "0002")
        r = ob.bewerben(self.st, "0001", "22", ["0001", "0002"], JETZT, beitraege={})
        self.assertEqual((r["ok"], r["anzahl"]), (True, 2))
        r = ob.bewerben(self.st, "0002", "22", ["0002"], JETZT, beitraege={})
        self.assertIn("schon angemeldet", r["fehler"]["_"])                                 # 1 Karte je Person
        bf = ob.bewerbungen_fuer(self.st.stand(), ob.stand(self.st), "0002")["22"]
        self.assertEqual([(x["mitglied"], x["besteller_name"]) for x in bf], [("0002", "Gordon Test")])
        self.assertTrue(ob.zurueckziehen(self.st, "0002", "22", "0002", JETZT)["ok"])       # Ute selbst
        self.assertFalse(ob.zurueckziehen(self.st, "0006", "22", "0001", JETZT)["ok"])      # Fremde nicht
        self.assertTrue(ob.bewerben(self.st, "0002", "22", ["0002"], JETZT, beitraege={})["ok"])   # wieder moeglich

    def test_gegenproben_berechtigung(self):
        f = lambda nr, fuer, **k: ob.bewerben(self.st, nr, "22", fuer, k.pop("jetzt", JETZT), beitraege=k.pop("b", {}))
        self.assertIn("Gold- und Fördermitglieder", f("0003", ["0003"])["fehler"]["_"])
        self.assertIn("HSV-Mitgliedsnummer fehlt", f("0004", ["0004"])["fehler"]["_"])
        self.assertIn("nur für dich", f("0001", ["0002"])["fehler"]["_"].lower())          # nicht verbunden
        self.assertIn("Beitrag 2026 ist noch offen", f("0006", ["0006"], b={2026: {"0006": {"status": "offen"}}})["fehler"]["_"])
        self.assertEqual(f("0006", ["0006"], jetzt=datetime(2026, 12, 14, 9))["grund"], "zu")
        self.assertEqual(ob.bewerben(self.st, "0006", "13", ["0006"], JETZT, beitraege={})["grund"], "zu")
        self.assertEqual(ob.stand(self.st)["bewerbungen"], {})

    def test_vergabe_liste_und_mails(self):
        self.verbinde("0001", "0002")
        ob.bewerben(self.st, "0001", "22", ["0001", "0002"], JETZT, beitraege={})
        ob.bewerben(self.st, "0006", "22", ["0006"], JETZT, beitraege={})
        l = ob.liste(self.st, "22")
        self.assertEqual([x["mitglied"] for x in l["bewerbungen"]], ["0001", "0002", "0006"])
        self.assertIn(b"Ute Test;123456;0002;Gordon Test;beworben", ob.csv_liste(self.st, "22"))
        ids = {x["mitglied"]: x["id"] for x in l["bewerbungen"]}
        self.assertEqual(ob.vergeben(self.st, "22", {ids["0001"]: "zugeteilt", ids["0002"]: "zugeteilt", ids["0006"]: "abgesagt",
                                                     "13|0001": "zugeteilt", ids["0001"] + "x": "zugeteilt"})["geaendert"], 3)
        self.assertFalse(ob.vergabe_mails(self.st, self.pf, "22", "22. Spieltag")["ok"])   # Texte nicht frei
        self.assertEqual(self.pf.gesendet, [])
        self.st.erfassen("ofc_einstellung", {"texte_mp78": True})
        self.assertEqual(ob.vergabe_mails(self.st, self.pf, "22", "22. Spieltag")["gesendet"], 2)   # Gordon (2 Personen), Sam
        an = {m[0]: m[2] for m in self.pf.gesendet}
        self.assertIn("- Gordon Test\n- Ute Test", an["gordon@example.org"])
        self.assertIn("Leider keine Karte", an["sam@example.org"])
        self.assertEqual(ob.vergabe_mails(self.st, self.pf, "22", "22. Spieltag")["gesendet"], 0)   # nicht doppelt


class TestLautSpiel(_B):
    """CEO 2026-12-02: Zuteilung aus den Namen am Spiel ablesen -- nur Vorschlag, gespeichert erst per „Vergabe speichern“."""
    def _bewerbungen(self):
        self.verbinde("0001", "0002")
        ob.bewerben(self.st, "0001", "22", ["0001", "0002"], JETZT, beitraege={})
        ob.bewerben(self.st, "0006", "22", ["0006"], JETZT, beitraege={})

    def _vorschlag(self):
        return {x["mitglied"]: x["laut_spiel"] for x in ob.liste(self.st, "22")["bewerbungen"]}

    def test_ohne_tickets_kein_vorschlag(self):
        self._bewerbungen()
        self.assertEqual(set(self._vorschlag().values()), {""})                      # kein Spiel angelegt
        self.st.erfassen("ofc_spiel", {"id": "S22", "spieltag": "2027-02-20"})       # Spiel da, aber noch ohne Tickets
        l = ob.liste(self.st, "22")
        self.assertEqual((l["spiel"]["spiele"], l["spiel"]["tickets"]), (1, 0))
        self.assertEqual(set(self._vorschlag().values()), {""})                      # niemand bekommt vorschnell eine Absage

    def test_tickets_am_spiel_ergeben_vorschlag(self):
        self._bewerbungen()
        self.st.erfassen("ofc_spiel", {"id": "S22", "spieltag": "2027-02-20"})
        self.st.erfassen("ofc_spiel", {"id": "S13", "spieltag": "2026-12-06"})       # anderes Spiel zaehlt nicht
        for nr, sid, mitglied in (("T1", "S22", "1"), ("T2", "S22", "0001"), ("T3", "S22", "0007"), ("T4", "S13", "0006")):
            self.st.erfassen("ofc_ticket", {"ticketnr": nr, "spiel": sid})
            self.st.erfassen("ofc_mitglied", {"ticketnr": nr, "nummer": mitglied})
        self.st.erfassen("ofc_inhaber", {"ticketnr": "T2", "begleit": True, "inhaber": "P2"})   # Begleitkarte fuer Ute (Personen-ID)
        self.assertEqual(self._vorschlag(), {"0001": "zugeteilt", "0002": "zugeteilt", "0006": "abgesagt"})
        l = ob.liste(self.st, "22")
        self.assertEqual((l["spiel"]["tickets"], l["spiel"]["ohne_bewerbung"]), (3, ["Tim Test"]))
        self.assertEqual({x["status"] for x in l["bewerbungen"]}, {"beworben"})     # nur Vorschlag, nichts gespeichert

    def test_gegenprobe_begleitkarte_zaehlt_nicht_fuer_besteller(self):
        self._bewerbungen()
        self.st.erfassen("ofc_spiel", {"id": "S22", "spieltag": "2027-02-20"})
        self.st.erfassen("ofc_ticket", {"ticketnr": "T2", "spiel": "S22"})
        self.st.erfassen("ofc_mitglied", {"ticketnr": "T2", "nummer": "0001"})
        self.st.erfassen("ofc_inhaber", {"ticketnr": "T2", "begleit": True, "inhaber": "0002"})
        self.assertEqual(self._vorschlag(), {"0001": "abgesagt", "0002": "zugeteilt", "0006": "abgesagt"})

    def test_nummern_gleich_mit_und_ohne_nullen(self):
        self.assertEqual(ob._nr("0004"), ob._nr(" 4 "))
        self.assertNotEqual(ob._nr("0004"), ob._nr("0040"))


class TestPortalUndAuszug(_B):
    def test_auszug_und_auftrag(self):
        o = Path(self.tmp.name) / "portal"
        (o / "auszug").mkdir(parents=True)
        sid = "a" * 64
        (o / "auszug" / "sitzungen.json").write_text(json.dumps({sid: {"nrs": ["0001"], "ablauf": "2099-01-01T00:00:00+00:00"}}))
        env = {"OFC_PORTAL_AN": "1", "OFC_PORTAL_URL": "http://portal.test"}
        e = o / "queue" / "eingang"
        e.mkdir(parents=True)
        for i, job in enumerate(({"art": "verbinden", "ziel": "0002"}, {"art": "bewerben", "kennung": "22", "fuer": ["0001"]},
                                 {"art": "bewerben", "kennung": "22", "fuer": ["0002"]})):
            (e / f"{i}-a.json").write_text(json.dumps(job | {"id": f"{i}-a", "sitzung": sid, "nr": "0001"}))
        oa.lauf(self.st, self.pf, o, env=env, jetzt=JETZT)
        erg = {i: json.loads((o / "queue" / "ergebnis" / f"{i}-a.json").read_text()) for i in range(3)}
        self.assertEqual([erg[i]["grund"] for i in range(3)], ["angefragt", "beworben", "fehler"])   # Ute erst nach Annahme
        m = json.loads((o / "auszug" / "m" / "0001.json").read_text())
        self.assertEqual([s["kennung"] for s in m["karten"]["spiele"]], ["22"])                # nur offene/eigene Spieltage
        self.assertEqual(m["karten"]["bewerbungen"]["22"][0]["status"], "beworben")
        self.assertEqual(m["karten"]["verbunden"]["ausgehend"][0]["nr"], "0002")
        self.assertEqual(m["karten"]["berechtigt"], {"0001": []})
        u = json.loads((o / "auszug" / "m" / "0002.json").read_text())
        self.assertEqual(u["karten"]["verbunden"]["eingehend"][0]["nr"], "0001")
        self.assertNotIn("Gordon", json.dumps(json.loads((o / "auszug" / "m" / "0006.json").read_text())))   # keine Fremddaten
        (e / "9-a.json").write_text(json.dumps({"id": "9-a", "art": "bewerben", "kennung": "22", "fuer": ["0001"],
                                                "sitzung": "b" * 64, "nr": "0001"}))
        oa.lauf(self.st, self.pf, o, env=env, jetzt=JETZT)
        self.assertEqual(json.loads((o / "queue" / "ergebnis" / "9-a.json").read_text())["grund"], "sitzung")


class TestMailJePerson(unittest.TestCase):
    def test_gegliedert_besteller_zuerst(self):
        from orchestrator.core.ofc_versand import text
        g = {"vorname": "Gordon", "name": "Gordon Test", "betrag_cent": 10000, "verwendungszweck": "22-0001",
             "tickets": [{"platz": "Block 28B, Reihe 1, Sitz 2", "name": "Ute Test", "preis_cent": 5000},
                         {"platz": "Block 28B, Reihe 1, Sitz 1", "name": "Gordon Test", "preis_cent": 5000}]}
        _, t = text({"spiel": "HSV – TSG", "spieltag": "2027-02-20"}, g)
        self.assertLess(t.index("Für Gordon Test:"), t.index("Für Ute Test:"))
        self.assertIn("Verwendungszweck: 22-0001", t)
        _, t = text({"spiel": "HSV – TSG"}, g | {"tickets": g["tickets"][1:]})
        self.assertNotIn("Für ", t)                                                         # eine Person: wie bisher


if __name__ == "__main__":
    unittest.main()
