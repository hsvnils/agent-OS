"""OFC_PORTAL MP3: Mitgliedsantrag -- Pruefung (E9/E9a/E9c), Double-Opt-in ueber die Warteschlange, Grenzen, Anfrage im
Verzeichnis mit Satzungsfassung, Mails M1-M4, Aufnehmen/Ablehnen, Beitrag per Verwendungszweck (E9e). Erfundene Daten."""
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from orchestrator.core import ofc_antrag as oa
from orchestrator.core import ofc_beitraege as ob
from orchestrator.core import ofc_satzung as sz
from orchestrator.core import ofc_verzeichnis as ov
from orchestrator.core.ofc_store import OfcStore
from orchestrator.tests.test_angebote import ApiBasis
from orchestrator.tests.test_ofc_satzung import TEXT

ENV = {"OFC_PORTAL_AN": "1", "OFC_PORTAL_URL": "http://portal.test"}
JETZT = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


def formular(**k):
    d = {"anrede": "Frau", "vorname": "Erika", "nachname": "Beispiel", "email": "erika@example.org", "handy": "0170 1234567",
         "strasse": "Musterweg 1", "plz": "22889", "ort": "Musterstadt", "geburtstag": "1990-05-04", "mitgliedschaft": "gold",
         "foerder_betrag": "", "hsv_mitglied": "ja", "hsv_nr": "123", "anderer_fanclub": "", "kommentar": "Moin",
         "erz_name": "", "erz_email": "", "satzung_ok": "1", "datenschutz_ok": "1", "satzung_fassung": "F1"}
    return d | k


class FakePf:
    def __init__(self, ok=True):
        self.gesendet, self.ok = [], ok

    def verfuegbar(self):
        return True

    def mail_senden(self, an, betreff, text, **kw):
        self.gesendet.append((an, betreff, text, kw))
        return {"ok": self.ok}


class _A(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.st = OfcStore(self.d / "fanclub")
        sz.importieren(self.st, sz.aus_text(TEXT))                    # F1 gueltig
        self.o = self.d / "portal"
        self.pf = FakePf()

    def tearDown(self):
        self.tmp.cleanup()

    def auftrag(self, daten, jid="1-a"):
        e = self.o / "queue" / "eingang"
        e.mkdir(parents=True, exist_ok=True)
        (e / f"{jid}.json").write_text(json.dumps(daten | {"id": jid}), encoding="utf-8")

    def lauf(self, jetzt=JETZT):
        return oa.lauf(self.st, self.pf, self.o, env=ENV, jetzt=jetzt)

    def token(self):
        return self.pf.gesendet[-1][2].split("?t=")[1].split()[0]


class TestPruefen(unittest.TestCase):
    def test_pflichtfelder_und_regeln(self):
        h = date(2026, 11, 30)
        f, fe = oa.pruefen(formular(), h, "F1")
        self.assertEqual(fe, {})
        self.assertEqual((f["geburtstag"], f["minderjaehrig"]), ("04.05.1990", False))
        self.assertIn("handy", oa.pruefen(formular(handy="12"), h, "F1")[1])
        self.assertIn("satzung_ok", oa.pruefen(formular(satzung_ok=""), h, "F1")[1])
        self.assertIn("satzung_fassung", oa.pruefen(formular(), h, "F2")[1])            # andere Fassung -> neu laden
        self.assertIn("foerder_betrag", oa.pruefen(formular(mitgliedschaft="foerder", foerder_betrag="40,00"), h, "F1")[1])
        f, fe = oa.pruefen(formular(mitgliedschaft="foerder", foerder_betrag="60"), h, "F1")
        self.assertEqual((fe, f["foerder_betrag"]), ({}, "60,00 €"))
        self.assertIn("hsv_mitglied", oa.pruefen(formular(hsv_mitglied="vielleicht"), h, "F1")[1])

    def test_minderjaehrig_braucht_erziehungsberechtigte(self):
        h = date(2026, 11, 30)
        fe = oa.pruefen(formular(geburtstag="2012-01-01"), h, "F1")[1]
        self.assertEqual(set(fe), {"erz_name", "erz_email", "erz_ok"})
        f, fe = oa.pruefen(formular(geburtstag="2012-01-01", erz_name="Max Beispiel", erz_email="max@example.org", erz_ok="1"), h, "F1")
        self.assertEqual((fe, f["minderjaehrig"]), ({}, True))

    def test_erster_beitrag_anteilig(self):
        self.assertEqual(oa.beitrag_erstes_jahr("gold", "", date(2026, 11, 30)), (667, 2))
        self.assertEqual(oa.beitrag_erstes_jahr("gold", "", date(2026, 1, 15)), (4000, 12))
        self.assertEqual(oa.beitrag_erstes_jahr("foerder", "60,00 €", date(2026, 11, 30)), (1000, 2))
        self.assertEqual(oa.beitrag_erstes_jahr("standard", "", date(2026, 11, 30))[0], 0)


class TestAblauf(_A):
    def test_double_opt_in(self):
        self.auftrag({"art": "antrag", "daten": formular()})
        self.assertEqual(self.lauf()["zaehler"], {"m1": 1})
        self.assertEqual(ov.uebersicht(self.st.stand())["anfragen"], 0)                     # vor Bestaetigung nichts im Verzeichnis
        an, betreff, text, _ = self.pf.gesendet[0]
        self.assertEqual(an, "erika@example.org")
        self.assertIn("http://portal.test/bestaetigen?t=", text)
        tok = self.token()
        self.assertNotIn(tok, json.dumps(oa._offen(self.o)))                               # Token nur gehasht gespeichert
        self.assertTrue((self.o / "auszug" / "satzung.pdf").is_file())                     # Auszug fuer das Portal
        self.auftrag({"art": "bestaetigung", "token": tok}, "2-b")
        self.lauf()
        erg = json.loads((self.o / "queue" / "ergebnis" / "2-b.json").read_text())
        self.assertTrue(erg["ok"], erg)
        p = next(x for x in ov.eintraege(self.st.stand()) if x.get("quelle") == "formular")
        self.assertEqual((p["status"], p["adresse"], p["hsv_mitglied"], p["satzung_fassung"][:2]),
                         ("anfrage", "Musterweg 1, 22889 Musterstadt", "ja", "F1"))
        m2 = self.pf.gesendet[-1]
        self.assertIn("Fassung vom 10.03.2025", m2[2])
        self.assertTrue(m2[3]["anhaenge"][0][0].endswith(".pdf"))                          # Satzung als PDF
        self.assertEqual(oa.offene_formular_anfragen(self.st.stand()), 1)
        self.assertFalse(list((self.o / "queue" / "eingang").glob("*.json")))              # abgearbeitet ...
        self.assertEqual(len(list((self.o / "queue" / "erledigt").glob("*.json"))), 2)      # ... aber nie geloescht

    def test_link_einmal_abgelaufen_falsch(self):
        self.auftrag({"art": "antrag", "daten": formular()})
        self.lauf()
        tok = self.token()
        self.auftrag({"art": "bestaetigung", "token": "x" * 43}, "2-x")
        self.lauf()
        self.assertEqual(json.loads((self.o / "queue" / "ergebnis" / "2-x.json").read_text())["grund"], "ungueltig")
        self.auftrag({"art": "bestaetigung", "token": tok}, "3-alt")
        self.lauf(JETZT + timedelta(hours=25))
        self.assertEqual(json.loads((self.o / "queue" / "ergebnis" / "3-alt.json").read_text())["grund"], "abgelaufen")
        self.assertEqual(ov.uebersicht(self.st.stand())["anfragen"], 0)
        self.assertEqual(oa._offen(self.o)[0]["status"], "abgelaufen")                     # bleibt erhalten

    def test_doppelt_bestaetigt_legt_nur_eine_anfrage_an(self):
        self.auftrag({"art": "antrag", "daten": formular()})
        self.lauf()
        tok = self.token()
        for j in ("2-a", "2-b"):
            self.auftrag({"art": "bestaetigung", "token": tok}, j)
            self.lauf()
        self.assertEqual(ov.uebersicht(self.st.stand())["anfragen"], 1)

    def test_grenzen_und_ungueltige(self):
        for i in range(3):
            self.auftrag({"art": "antrag", "daten": formular()}, f"1-{i}")
        self.assertEqual(self.lauf()["zaehler"], {"m1": 2, "grenze_adresse": 1})          # B6: hoechstens 2 je Adresse/Tag
        self.auftrag({"art": "antrag", "daten": formular(email="kaputt")}, "9-x")
        self.assertEqual(self.lauf()["zaehler"], {"ungueltig": 1})
        self.assertEqual(len(self.pf.gesendet), 2)

    def test_loeschen_nach_30_tagen_nur_unbestaetigte(self):
        import os
        self.auftrag({"art": "antrag", "daten": formular()}, "1-a")
        self.auftrag({"art": "antrag", "daten": formular(email="zwei@example.org")}, "1-b")
        self.lauf()
        tok = self.token()                                                                  # zweiter Antrag wird bestaetigt
        self.auftrag({"art": "bestaetigung", "token": tok}, "2-b")
        self.lauf()
        alt = (JETZT - timedelta(days=31)).timestamp()
        for f in (self.o / "queue").rglob("*.json"):
            os.utime(f, (alt, alt))
        self.assertEqual(oa.aufraeumen(self.o, JETZT + timedelta(days=29)), {"antraege": 0, "warteschlange": 4})   # 3 Auftraege + 1 Ergebnis
        self.assertEqual(len(oa._offen(self.o)), 2)                                        # Gegenprobe: nach 29 Tagen bleiben Antraege
        r = oa.aufraeumen(self.o, JETZT + timedelta(days=31))
        self.assertEqual(r["antraege"], 1)
        rest = oa._offen(self.o)
        self.assertEqual([a["status"] for a in rest], ["bestaetigt"])                     # bestaetigte bleiben
        self.assertEqual(ov.uebersicht(self.st.stand())["anfragen"], 1)                     # Verzeichnis unberuehrt

    def test_aus_ohne_schalter(self):
        self.auftrag({"art": "antrag", "daten": formular()})
        self.assertTrue(oa.lauf(self.st, self.pf, self.o, env={}, jetzt=JETZT)["aus"])
        self.assertEqual(self.pf.gesendet, [])

    def test_gleiche_mail_wird_markiert(self):
        r = ov.speichern(self.st, "", {"vorname": "Erika", "nachname": "Beispiel", "email": "Erika@example.org", "nummer": "1001"})
        self.assertTrue(r["ok"])
        pid = oa.anfrage_anlegen(self.st, oa.pruefen(formular(), date(2026, 11, 30), "F1")[0], "F1")
        self.assertIn("Nr. 1001", self.st.stand()["verzeichnis"][pid]["antrag_hinweis"])


class TestAufnahme(_A):
    def _anfrage(self, **k):
        return oa.anfrage_anlegen(self.st, oa.pruefen(formular(**k), date(2026, 11, 30), "F1")[0], "F1 (Ausgabestand 2025-03-10)")

    def test_willkommen_mit_anteiligem_beitrag(self):
        pid = self._anfrage()
        self.assertTrue(ov.aufnehmen(self.st, pid, nummer="1042")["ok"])
        r = oa.willkommen_senden(self.st, self.pf, pid, None)
        self.assertTrue(r["ok"], r)
        an, betreff, text, kw = self.pf.gesendet[-1]
        self.assertIn("1042", betreff)
        jahr = date.today().year
        self.assertIn(f"Verwendungszweck: {jahr}-1042", text)
        self.assertNotIn("Dauerauftrag", text)
        self.assertIn("immer genau den Verwendungszweck", text)
        self.assertTrue(kw["anhaenge"])

    def test_standard_ohne_zahlungsteil(self):
        pid = self._anfrage(mitgliedschaft="standard")
        ov.aufnehmen(self.st, pid, nummer="1043")
        oa.willkommen_senden(self.st, self.pf, pid, None)
        self.assertNotIn("Verwendungszweck:", self.pf.gesendet[-1][2])

    def test_ablehnen_bleibt_erhalten(self):
        pid = self._anfrage()
        self.assertFalse(oa.ablehnung_senden(self.st, self.pf, pid)["ok"])                # erst ablehnen
        self.assertTrue(ov.ablehnen(self.st, pid)["ok"])
        self.assertFalse(ov.ablehnen(self.st, pid)["ok"])
        self.assertEqual(self.st.stand()["verzeichnis"][pid]["status"], "abgelehnt")
        self.assertTrue(oa.ablehnung_senden(self.st, self.pf, pid)["ok"])
        self.assertIn("§ 4 Abs. 2", self.pf.gesendet[-1][2])
        self.assertFalse(oa.willkommen_senden(self.st, self.pf, pid, None)["ok"])


class TestBeitragZweck(unittest.TestCase):
    MS = [{"nummer": "1001", "name": "Anna Muster"}, {"nummer": "0007", "name": "Bert Ohne"}]

    def test_zweck_jahr_nummer(self):
        offen = {"1001|2027": 4000, "0007|2027": 4000}
        r = ob.zweck_beitrag({"mitteilung": "2027-1001", "betrag_cent": 4000}, self.MS, offen)
        self.assertEqual(r["auto"][0]["nummer"], "1001")
        r = ob.zweck_beitrag({"mitteilung": "Beitrag 2027 - 7", "betrag_cent": 4000}, self.MS, offen)
        self.assertIsNone(r)                                                              # nur 3-5 Ziffern
        r = ob.zweck_beitrag({"mitteilung": "2027-0007", "betrag_cent": 4000}, self.MS, offen)
        self.assertEqual(r["auto"][0]["nummer"], "0007")
        r = ob.zweck_beitrag({"mitteilung": "2027-1001", "betrag_cent": 2000}, self.MS, offen)
        self.assertIsNone(r["auto"])                                                      # Betrag passt nicht -> nur Vorschlag
        self.assertIsNone(ob.zweck_beitrag({"mitteilung": "2026-11-30 Danke", "betrag_cent": 4000}, self.MS, offen))
        self.assertIsNone(ob.zweck_beitrag({"mitteilung": "2028-1001", "betrag_cent": 4000}, self.MS, offen))   # kein offener Beitrag


class TestApi(ApiBasis):
    def test_aufnehmen_mit_mail_und_ablehnen(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            st = OfcStore(Path(tmp) / "fanclub")
            sz.importieren(st, sz.aus_text(TEXT))
            pf = FakePf()
            a = oa.anfrage_anlegen(st, oa.pruefen(formular(), date(2026, 11, 30), "F1")[0], "F1")
            b = oa.anfrage_anlegen(st, oa.pruefen(formular(email="b@example.org"), date(2026, 11, 30), "F1")[0], "F1")
            with mock.patch.object(self.w, "_ofc_store", return_value=st), mock.patch.object(self.w, "_ofc_postfach", return_value=pf), \
                    mock.patch.object(self.w, "_ofc_satzung_ordner", return_value=Path(tmp) / "satzung"):
                v = self.c.get(f"/api/ofc/verzeichnis/{a}/willkommen?nummer=1050").json()
                self.assertIn("1050", v["betreff"])
                self.assertEqual(pf.gesendet, [])                                         # Vorschau sendet nichts
                r = self.c.post(f"/api/ofc/verzeichnis/{a}/aufnehmen", json={"bestaetigt": True, "nummer": "1050", "mail": True}).json()
                self.assertTrue(r["ok"] and r["mail"], r)
                r = self.c.post(f"/api/ofc/verzeichnis/{b}/ablehnen", json={"bestaetigt": True}).json()
                self.assertTrue(r["ok"], r)
                self.assertEqual(len(pf.gesendet), 1)                                     # Ablehnung ohne Mail-Haken: keine Mail
                d = self.c.get("/api/ofc/verzeichnis").json()
                self.assertEqual((d["anfragen"], d["abgelehnt"]), (0, 1))


if __name__ == "__main__":
    unittest.main()
