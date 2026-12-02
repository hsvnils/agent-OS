"""OFC_PORTAL MP10 (E28/E29) und E18: Loeschfristen nur nach Bestaetigung, persoenliche Felder im ganzen Protokoll
unkenntlich, Nummer/Kasse bleiben; Antragskopien; Info-Mail an alle nur nach Freigabe, 20 je Stunde, je Adresse einmal.
Erfundene Daten."""
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from orchestrator.core import ofc_antrag as oa
from orchestrator.core import ofc_bereich as obr
from orchestrator.core import ofc_loeschung as ol
from orchestrator.core.ofc_store import OfcStore
from orchestrator.core.ofc_verzeichnis import als_mitgliederliste


class FakePf:
    def __init__(self):
        self.gesendet = []

    def verfuegbar(self):
        return True

    def mail_senden(self, an, betreff, text, **kw):
        self.gesendet.append((an, betreff, text))
        return {"ok": True}


class _L(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.st = OfcStore(Path(self.tmp.name) / "fanclub")
        self.portal = Path(self.tmp.name) / "portal"
        v = lambda pid, **k: self.st.erfassen("ofc_verzeichnis", {"id": pid, "vorname": "Vor" + pid, "nachname": "Nach" + pid,
                                                                  "email": f"{pid.lower()}@example.org", "handy": "0170 99" + pid[-1],
                                                                  "adresse": "Weg 1, 22889 Ort", "geburtstag": "1990-01-01"} | k)
        v("P1", status="abgelehnt", abgelehnt_am="2026-09-01")
        v("P2", status="archiv", nummer="0002", gekuendigt_am="2025-06-30", mitgliedschaft="gold")
        v("P3", status="archiv", nummer="0003", gekuendigt_am="2026-06-30")
        v("P4", status="mitglied", nummer="0004", mitgliedschaft="gold")
        self.st.erfassen("ofc_verzeichnis", {"id": "P2", "handy": "0171 222", "kommentar": "Umzug nach Bremen"})
        self.st.erfassen("ofc_beitrag", {"nummer": "0002", "jahr": 2025, "status": "bezahlt"})

    def tearDown(self):
        self.tmp.cleanup()


class TestLoeschfristen(_L):
    def test_faellig(self):
        x = {e["id"]: e for e in ol.faellig(self.st.stand(), date(2027, 1, 1))}
        self.assertEqual((x["P1"]["faellig_ab"], x["P2"]["faellig_ab"]), ("2026-12-01", "2027-01-01"))
        self.assertIn("3 Monate", x["P1"]["grund"])

    def test_grenzen_genau(self):
        f = lambda d: sorted(x["id"] for x in ol.faellig(self.st.stand(), d))
        self.assertEqual(f(date(2026, 11, 30)), [])                                      # P1 erst ab 01.12., P2 ab 01.01.2027
        self.assertEqual(f(date(2026, 12, 1)), ["P1"])
        self.assertEqual(f(date(2027, 1, 1)), ["P1", "P2"])
        self.assertEqual(f(date(2027, 12, 31)), ["P1", "P2"])                            # P3 (Ende 2026) erst ab 2028
        self.assertEqual(f(date(2028, 1, 1)), ["P1", "P2", "P3"])

    def test_loeschen_macht_unkenntlich(self):
        (self.portal / "offen").mkdir(parents=True)
        (self.portal / "offen" / "A-1.json").write_text(json.dumps({"id": "A-1", "email_cf": "p2@example.org", "status": "bestaetigt"}))
        (self.portal / "offen" / "A-2.json").write_text(json.dumps({"id": "A-2", "email_cf": "p4@example.org", "status": "bestaetigt"}))
        v = ol.vorschau(self.st, "P2", portal=self.portal, heute=date(2027, 1, 2))
        self.assertEqual((v["ereignisse"], v["antrag_kopien"]), (2, 1))
        self.assertIn("kommentar", v["felder"])
        r = ol.loeschen(self.st, "P2", portal=self.portal, heute=date(2027, 1, 2), von="ceo")
        self.assertTrue(r["ok"])
        roh = self.st.pfad.read_text(encoding="utf-8")
        for x in ("NachP2", "p2@example.org", "0171 222", "Bremen", "VorP2"):
            self.assertNotIn(x, roh)
        self.assertIn("NachP4", roh)                                                     # andere unberuehrt
        p = self.st.stand()["verzeichnis"]["P2"]
        self.assertEqual((p["nummer"], p["status"], p["mitgliedschaft"], p["vorname"], p["geloescht_am"]),
                         ("0002", "archiv", "gold", "(gelöscht)", "2027-01-02"))
        self.assertIn("0002|2025", self.st.stand()["beitrag_status"])                   # Kasse/Beitraege bleiben
        self.assertTrue(als_mitgliederliste(self.st.stand())["ok"])
        self.assertEqual(sorted(f.name for f in (self.portal / "offen").glob("*.json")), ["A-2.json"])
        self.assertEqual([x["id"] for x in ol.faellig(self.st.stand(), date(2027, 1, 2))], ["P1"])

    def test_gegenproben(self):
        self.assertFalse(ol.loeschen(self.st, "P4", heute=date(2030, 1, 1))["ok"])       # aktives Mitglied nie
        self.assertFalse(ol.loeschen(self.st, "P3", heute=date(2027, 6, 1))["ok"])       # noch nicht faellig
        self.assertIn("NachP3", self.st.pfad.read_text(encoding="utf-8"))


class TestAntragskopien(unittest.TestCase):
    def test_bestaetigte_kopie_nach_30_tagen(self):
        with tempfile.TemporaryDirectory() as d:
            o = Path(d)
            (o / "offen").mkdir()
            jetzt = datetime(2026, 12, 1, tzinfo=timezone.utc)
            for aid, best in (("A-alt", jetzt - timedelta(days=31)), ("A-neu", jetzt - timedelta(days=5))):
                (o / "offen" / f"{aid}.json").write_text(json.dumps({"id": aid, "status": "bestaetigt", "erstellt": "2026-01-01",
                                                                     "bestaetigt": best.isoformat()}))
            n = oa.aufraeumen(o, jetzt)
            self.assertEqual(n.get("kopien"), 1)
            self.assertEqual([f.name for f in (o / "offen").glob("*.json")], ["A-neu.json"])


class TestE18(_L):
    def setUp(self):
        super().setUp()
        for i in range(25):
            self.st.erfassen("ofc_verzeichnis", {"id": f"Q{i}", "status": "mitglied", "nummer": f"1{i:03d}", "vorname": f"M{i}",
                                                 "email": f"m{i}@example.org", "mitgliedschaft": "standard"})
        self.st.erfassen("ofc_verzeichnis", {"id": "P5", "status": "mitglied", "nummer": "0005", "vorname": "Ute",
                                             "email": "P4@example.org", "mitgliedschaft": "standard"})
        self.st.erfassen("ofc_einstellung", {"wa_gruppe": "https://chat.whatsapp.com/AAAAAAAAAAAA",
                                             "wa_tickets": "https://chat.whatsapp.com/BBBBBBBBBBBB"})
        self.pf = FakePf()

    def test_nur_nach_freigabe_und_start(self):
        j = datetime.now(timezone.utc)                                                    # Protokoll nutzt die echte Zeit
        self.assertEqual(obr.e18_lauf(self.st, self.pf, j)["gesendet"], 0)
        self.st.erfassen("ofc_einstellung", {"e18_versand": "an"})
        self.assertEqual(obr.e18_lauf(self.st, self.pf, j)["gesendet"], 0)               # Text nicht frei
        self.st.erfassen("ofc_einstellung", {"texte_e18": True})
        self.assertEqual(obr.e18_lauf(self.st, self.pf, j)["gesendet"], 20)              # 20 je Stunde
        self.assertEqual(obr.e18_lauf(self.st, self.pf, j + timedelta(minutes=5))["gesendet"], 0)
        self.assertEqual(obr.e18_lauf(self.st, self.pf, j + timedelta(hours=2))["gesendet"], 6)   # 26 Adressen
        self.assertEqual(len({a for a, _b, _t in self.pf.gesendet}), 26)                 # jede Adresse einmal
        self.assertEqual((self.st.stand()["einstellungen"]["e18_versand"]), "fertig")
        gemeinsam = next(t for a, _b, t in self.pf.gesendet if a == "p4@example.org")
        self.assertIn("Moin VorP4 und Ute", gemeinsam)                                   # P4 (Gold) + Ute: eine Mail
        self.assertIn("BBBBBBBBBBBB", gemeinsam)                                         # Ticketgruppe wegen Gold
        standard = next(t for a, _b, t in self.pf.gesendet if a == "m1@example.org")
        self.assertNotIn("BBBBBBBBBBBB", standard)
        self.assertNotIn(("p2@example.org"), {a for a, _b, _t in self.pf.gesendet})     # Gekuendigte nicht


class TestAnfragenUndWunsch(_L):
    def setUp(self):
        super().setUp()
        self.st.erfassen("ofc_verzeichnis", {"id": "A1", "status": "anfrage", "vorname": "Ida", "nachname": "Frage",
                                             "email": "ida@example.org", "handy": "0170 5", "anfrage_am": "2025-05-01",
                                             "mitgliedschaft": "gold"})
        self.st.erfassen("ofc_verzeichnis", {"id": "A2", "status": "anfrage", "vorname": "Max", "nachname": "Doppelt",
                                             "email": "p4@example.org"})                       # Adresse eines Mitglieds

    def test_anfrage_mail_mit_angaben(self):
        alle = obr.e18_empfaenger(self.st.stand(), date(2026, 12, 2))
        a = [x for x in alle if x["art"] == "anfrage"]
        self.assertEqual([x["an"] for x in a], ["ida@example.org"])                       # A2 steckt in der Mitglieder-Mail
        betreff, text = obr.m14(self.st.stand(), a[0])
        self.assertIn("Anfrage", betreff)
        for x in ("Name: Ida Frage", "Handy: 0170 5", "Gewünschte Mitgliedschaft: Gold", "Bitte löschen", "mitglieder.hsvinside.de",
                  "nie eine Anfrage gestellt"):
            self.assertIn(x, text)
        m = next(x for x in alle if x["art"] == "mitglied" and x["an"] == "p4@example.org")
        self.assertIn("gar nicht mehr Mitglied", obr.m14(self.st.stand(), m)[1])                # Hinweis fuer Gekuendigte

    def test_faq_in_der_info_mail(self):
        """CEO 2026-12-02: FAQ zu Karten/Mitbestellen nur fuer Gold/Foerder; Aufnahme neuer Mitglieder fuer alle."""
        gold = obr.m14({}, {"art": "mitglied", "vornamen": ["Max"], "tickets": True})[1]
        standard = obr.m14({}, {"art": "mitglied", "vornamen": ["Eva"], "tickets": False})[1]
        for x in ("Wie bewerbe ich mich auf Karten?", "innerhalb von 7 Tagen", "Mitbestellen", "HSVInside-Mitgliedsnummer",
                  "genau eine Karte", "Mitglied werden"):
            self.assertIn(x, gold)
        self.assertIn("neue Mitglieder auf", standard)
        self.assertNotIn("Wie bewerbe ich mich auf Karten?", standard)

    def test_loeschen_auf_wunsch(self):
        self.assertFalse(ol.vorschau(self.st, "A1")["ok"])                                  # ohne Wunsch nicht faellig
        self.assertFalse(ol.vorschau(self.st, "P4", auf_wunsch=True)["ok"])                 # aktives Mitglied nie
        r = ol.loeschen(self.st, "A1", auf_wunsch=True, von="ceo")
        self.assertTrue(r["ok"])
        p = self.st.stand()["verzeichnis"]["A1"]
        self.assertEqual((p["status"], p["vorname"], p.get("email")), ("abgelehnt", "(gelöscht)", ""))
        self.assertNotIn("ida@example.org", self.st.pfad.read_text(encoding="utf-8"))
        self.assertEqual([x for x in obr.e18_empfaenger(self.st.stand(), date(2026, 12, 2)) if x["art"] == "anfrage"], [])

    def test_ausgetreten_archivieren_dann_loeschen(self):
        """CEO 2026-12-02: vor der Info-Mail Ausgetretene aus der Liste archivieren bzw. loeschen."""
        from orchestrator.core import ofc_verzeichnis as vz
        heute = date(2026, 12, 2)
        an = lambda: {n for x in obr.e18_empfaenger(self.st.stand(), heute) for n in x["nrs"]}
        self.assertIn("0004", an())
        self.assertTrue(vz.kuendigen(self.st, "P4", datum="2025-12-31", von="ceo")["ok"])
        self.assertNotIn("0004", an())                                                    # archiviert: keine Info-Mail
        v = ol.vorschau(self.st, "P4", auf_wunsch=True, heute=heute)
        self.assertTrue(v["ok"])
        self.assertIn("vorzeitig", v["grund"])
        self.assertTrue(ol.loeschen(self.st, "P4", auf_wunsch=True, heute=heute, von="ceo")["ok"])
        p = self.st.stand()["verzeichnis"]["P4"]
        self.assertEqual((p["status"], p["nummer"], p["vorname"]), ("archiv", "0004", "(gelöscht)"))   # Nummer bleibt


if __name__ == "__main__":
    unittest.main()
