"""OFC_BEITRAGSLAUF B1/B2: Beitragsliste mit Verwendungszweck „Jahr-Nummer“ und Aufforderungs-Status; Zahlungsaufforderung
nur Gold/Foerder mit Adresse (Vorstand/unklar = Rueckfrage, Gekuendigte gesperrt), freigegebener Wortlaut ohne KI, erst
Testmail an moin@, Start nur mit passender Zahl, nie doppelt, Limit je Stunde mit Fortsetzung im 15-Minuten-Lauf,
Anhalten, Fehlversuche begrenzt, Protokoll ohne Mailtext; Endpunkte nur CEO und nur mit Bestaetigung. Kein echter Versand."""
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from orchestrator.core import ofc_beitraege as ob
from orchestrator.core import ofc_beitragslauf as bl
from orchestrator.core import ofc_versand
from orchestrator.core.ofc_store import OfcStore
from orchestrator.tests.test_angebote import ApiBasis

J = 2027
H = date(2026, 12, 9)
JETZT = datetime.now(timezone.utc)                                     # Protokoll-Zeitstempel sind echt


def _p(nr, vor, art, email="", beitrag=""):
    return {"nummer": nr, "name": f"{vor} Muster", "vorname": vor, "mitgliedschaft": art, "seit": "01.01.2020",
            "beitrag": beitrag, "naechste_zahlung": "", "email": email, "hinweise": [], "gekuendigt_am": ""}


DATEN = {"ok": True, "mitglieder": [
    _p("0001", "Anna", "Gold", "anna@example.org"),
    _p("0002", "Bert", "Gold", "bert@example.org"),
    _p("0003", "Cora", "Gold"),                                           # ohne Adresse
    _p("0004", "Dirk", "Standard", "dirk@example.org"),                   # kostenfrei
    _p("0005", "Emil", "Förder", "emil@example.org", beitrag="60,00 €"),
    _p("0006", "Fina", "Vorstand", "fina@example.org", beitrag="40,00 €"),
    _p("0007", "Gero", "Gold", "gero@example.org"),                       # gekuendigt (Archiv)
]}


class FakePf:
    def __init__(self, ok=True):
        self.gesendet, self.ok = [], ok

    def verfuegbar(self):
        return True

    def mail_senden(self, an, betreff, text, **kw):
        self.gesendet.append((an, betreff, text, kw))
        return {"ok": True, "message_id": f"<{len(self.gesendet)}@hsvinside.de>"} if self.ok else {"ok": False, "hinweis": "SMTP weg"}


def _store():
    st = OfcStore(Path(tempfile.mkdtemp()) / "fanclub")
    st.erfassen("ofc_verzeichnis", {"id": "P-g", "nummer": "0007", "status": "archiv"})
    return st


def _liste(store):
    s = store.stand()
    return {m["nummer"]: m for m in bl.ergaenzen(s, ob.jahr_stand(s, DATEN, J, H), DATEN)["mitglieder"]}


class TestListe(unittest.TestCase):
    def test_1_zweck_und_status(self):
        d = _liste(_store())
        self.assertEqual(d["0001"]["zweck"], "2027-0001")
        self.assertEqual(bl.zweck(2027, "12"), "2027-0012")
        self.assertEqual(d["0004"]["zweck"], "")                                       # kostenfrei: kein Zweck
        a = {k: (m["aufforderung"], m["aufforderung_hinweis"][:12]) for k, m in d.items()}
        self.assertEqual(a["0001"][0], "bereit")
        self.assertEqual(a["0005"][0], "bereit")                                       # Foerder gehoert dazu
        self.assertEqual(a["0003"], ("gesperrt", "Keine E-Mail"))
        self.assertEqual(a["0004"][0], "")
        self.assertEqual(a["0006"], ("rueckfrage", "Vorstand – n"))                    # E-B2 offen
        self.assertEqual(a["0007"], ("gesperrt", "Mitglied gek"))                      # Archiv: nie anschreiben
        self.assertEqual(d["0001"]["adresse_maskiert"], "a…@example.org")

    def test_2_bezahlt_faellt_raus(self):
        st = _store()
        ob.beitrag_setzen(st, "0002", J, "bezahlt")
        self.assertEqual(_liste(st)["0002"]["aufforderung"], "")
        ob.beitrag_setzen(st, "0002", J, "offen")                                        # Gegenprobe
        self.assertEqual(_liste(st)["0002"]["aufforderung"], "bereit")


class TestText(unittest.TestCase):
    def test_wortlaut_freigegeben(self):
        m = _liste(_store())["0005"]
        betreff, t = bl.text(m | {"vorname": "Emil"}, J)
        self.assertEqual(betreff, "HSVInside: Mitgliedsbeitrag 2027 – fällig zum 01.01.2027")
        self.assertTrue(t.startswith("Moin Emil,\n\ndein Jahresbeitrag für deine Förder-Mitgliedschaft bei HSVInside beträgt für 2027 60,00 €."))
        for teil in ("spätestens am 14.01.2027", "• per PayPal an moin@hsvinside.de", "• Betrag: 60,00 €",
                     "• Verwendungszweck: 2027-0005", "von Förder auf die kostenfreie Standard-Mitgliedschaft wechseln, antworte bitte bis zum 14.01.2027",
                     "Ohne Rückmeldung und ohne Zahlung bis zum 14.01.2027 kündigen wir deine Mitgliedschaft zum 15.01.2027 (§ 7 (2) unserer Satzung).",
                     "Rechnung im steuerlichen Sinn",
                     "Dein HSVInside-Vorstand"):
            self.assertIn(teil, t)
        self.assertNotIn("{", t)
        self.assertNotIn("herabgestuft", t)                                             # CEO 2026-12-08: Kuendigung statt Herabstufung


class TestVersand(unittest.TestCase):
    def setUp(self):
        self.st, self.pf = _store(), FakePf()

    def test_1_erst_testmail_dann_start_mit_passender_zahl(self):
        r = bl.starten(self.st, self.pf, DATEN, J, 3, jetzt=JETZT)
        self.assertIn("Testmail", r["hinweis"])
        self.assertEqual(self.pf.gesendet, [])
        t = bl.testmail(self.st, self.pf, DATEN, J, jetzt=JETZT)
        self.assertTrue(t["ok"], t)
        self.assertEqual(self.pf.gesendet[-1][0], "moin@hsvinside.de")
        self.assertTrue(self.pf.gesendet[-1][1].startswith("[TEST] "))
        self.assertFalse(bl.starten(self.st, self.pf, DATEN, J, 4, jetzt=JETZT)["ok"])   # Zahl passt nicht
        r = bl.starten(self.st, self.pf, DATEN, J, 3, jetzt=JETZT)                       # 0001, 0002, 0005
        self.assertEqual((r["ok"], r["vorgemerkt"], r["gesendet"], r.get("fertig")), (True, 3, 3, True))
        self.assertEqual(sorted(x[0] for x in self.pf.gesendet[1:]), ["anna@example.org", "bert@example.org", "emil@example.org"])
        self.assertEqual([x[3]["ofc_freigabe"] for x in self.pf.gesendet], [True] * 4)
        d = _liste(self.st)
        self.assertEqual(d["0001"]["aufforderung"], "gesendet")
        self.assertTrue(d["0001"]["aufgefordert_am"])
        self.assertFalse(bl.starten(self.st, self.pf, DATEN, J, 0, jetzt=JETZT)["ok"])   # niemand mehr bereit
        log = (self.st.dir / "log.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("Jahresbeitrag", log)                                         # Protokoll ohne Mailtext
        self.assertNotIn("anna@example.org", log)

    def test_2_nie_doppelt_einzeln_nur_mit_erneut(self):
        bl.testmail(self.st, self.pf, DATEN, J, jetzt=JETZT)
        bl.starten(self.st, self.pf, DATEN, J, 3, jetzt=JETZT)
        n = len(self.pf.gesendet)
        self.assertFalse(bl.einzeln(self.st, self.pf, DATEN, J, "0001", jetzt=JETZT)["ok"])
        self.assertEqual(len(self.pf.gesendet), n)
        self.assertTrue(bl.einzeln(self.st, self.pf, DATEN, J, "0001", erneut=True, jetzt=JETZT)["ok"])
        self.assertFalse(bl.einzeln(self.st, self.pf, DATEN, J, "0003", jetzt=JETZT)["ok"])   # gesperrt (keine Adresse)
        self.assertFalse(bl.einzeln(self.st, self.pf, DATEN, J, "0007", jetzt=JETZT)["ok"])   # gekuendigt
        self.assertTrue(bl.einzeln(self.st, self.pf, DATEN, J, "0006", jetzt=JETZT)["ok"])    # Vorstand: einzeln erlaubt
        self.assertEqual(self.pf.gesendet[-1][0], "fina@example.org")

    def test_3_limit_je_stunde_rest_im_lauf(self):
        with mock.patch.object(bl, "LIMIT_STUNDE", 2):
            bl.testmail(self.st, self.pf, DATEN, J, jetzt=JETZT)                         # zaehlt mit
            r = bl.starten(self.st, self.pf, DATEN, J, 3, jetzt=JETZT)
            self.assertEqual((r["gesendet"], r["offen"]), (1, 2))
            self.assertEqual(bl.lauf_alle(self.st, self.pf, DATEN, jetzt=JETZT)[f"aufforderung|{J}"]["gesendet"], 0)
            spaeter = JETZT + timedelta(minutes=90)
            self.assertEqual(bl.lauf_alle(self.st, self.pf, DATEN, jetzt=spaeter)[f"aufforderung|{J}"]["gesendet"], 2)
        self.assertEqual(self.st.stand()["beitrag_laeufe"][f"aufforderung|{J}"]["aktion"], "fertig")
        self.assertEqual(bl.lauf_alle(self.st, self.pf, DATEN, jetzt=spaeter), {})        # fertig -> nichts mehr

    def test_4_anhalten(self):
        with mock.patch.object(bl, "LIMIT_STUNDE", 2):
            bl.testmail(self.st, self.pf, DATEN, J, jetzt=JETZT)
            bl.starten(self.st, self.pf, DATEN, J, 3, jetzt=JETZT)
        self.assertTrue(bl.anhalten(self.st, J)["ok"])
        n = len(self.pf.gesendet)
        self.assertEqual(bl.lauf_alle(self.st, self.pf, DATEN, jetzt=JETZT + timedelta(hours=3)), {})
        self.assertEqual(len(self.pf.gesendet), n)
        offen = [k for k, m in _liste(self.st).items() if m["aufforderung"] == "bereit"]
        self.assertEqual(len(offen), 2)                                                # wieder „bereit“, nicht verloren
        self.assertFalse(bl.anhalten(self.st, J)["ok"])

    def test_5_bezahlt_waehrend_des_laufs(self):
        with mock.patch.object(bl, "LIMIT_STUNDE", 2):
            bl.testmail(self.st, self.pf, DATEN, J, jetzt=JETZT)
            bl.starten(self.st, self.pf, DATEN, J, 3, jetzt=JETZT)
            wartet = [k for k, m in _liste(self.st).items() if m["aufforderung"] == "wartet"]
            for k in wartet:
                ob.beitrag_setzen(self.st, k, J, "bezahlt")
            n = len(self.pf.gesendet)
            r = bl.lauf_alle(self.st, self.pf, DATEN, jetzt=JETZT + timedelta(hours=2))
        self.assertEqual((r[f"aufforderung|{J}"]["gesendet"], len(self.pf.gesendet)), (0, n))

    def test_6_fehlversuche_begrenzt(self):
        bl.testmail(self.st, self.pf, DATEN, J, jetzt=JETZT)
        kaputt = FakePf(ok=False)
        r = bl.starten(self.st, kaputt, DATEN, J, 3, jetzt=JETZT)
        self.assertEqual((r["gesendet"], r["fehler"], r.get("fertig")), (0, 6, True))  # je Mitglied hoechstens 2 Versuche
        self.assertEqual({m["aufforderung"] for m in _liste(self.st).values() if m["nummer"] in ("0001", "0002", "0005")}, {"fehler"})
        self.assertTrue(bl.einzeln(self.st, self.pf, DATEN, J, "0001", jetzt=JETZT)["ok"])   # danach einzeln moeglich

    def test_7_liste_nicht_lesbar(self):
        bl.testmail(self.st, self.pf, DATEN, J, jetzt=JETZT)
        with mock.patch.object(bl, "LIMIT_STUNDE", 1):
            bl.starten(self.st, self.pf, DATEN, J, 3, jetzt=JETZT)
        r = bl.lauf_alle(self.st, self.pf, None, jetzt=JETZT + timedelta(hours=3))
        self.assertEqual(r[f"aufforderung|{J}"]["gesendet"], 0)
        self.assertEqual(self.st.stand()["beitrag_laeufe"][f"aufforderung|{J}"]["aktion"], "start")   # nicht faelschlich fertig

    def test_8_limit_gemeinsam_mit_ticketmails(self):
        for i in range(ofc_versand.LIMIT_STUNDE):
            self.st.erfassen("ofc_mail", {"id": f"T{i}", "art": "tickets", "status": "gesendet"})
        self.assertIn("Höchstens", bl.testmail(self.st, self.pf, DATEN, J)["hinweis"])
        self.assertEqual(self.pf.gesendet, [])


class TestApi(ApiBasis):
    def test_nur_ceo_und_bestaetigung(self):
        st, pf = _store(), FakePf()
        with mock.patch.object(self.w, "_ofc_store", return_value=st), mock.patch.object(self.w, "_ofc_postfach", return_value=pf), \
                mock.patch.object(self.w, "_ofc_mitglieder_daten", return_value=DATEN):
            v = self.c.get("/api/ofc/beitraege/aufforderung?jahr=2027").json()
            self.assertTrue(v["ok"], v)
            self.assertIn("Verwendungszweck: 2027-0001", v["text"])
            self.assertEqual(v["uebersicht"]["bereit"], 3)
            self.assertEqual({x["nummer"] for x in v["nicht_im_lauf"]}, {"0003", "0006", "0007"})
            self.assertFalse(self.c.post("/api/ofc/beitraege/aufforderung/test", json={"jahr": J}).json()["ok"])
            self.assertEqual(pf.gesendet, [])
            self.assertTrue(self.c.post("/api/ofc/beitraege/aufforderung/test", json={"jahr": J, "bestaetigt": True}).json()["ok"])
            r = self.c.post("/api/ofc/beitraege/aufforderung/start", json={"jahr": J, "bestaetigt": True, "anzahl": 3}).json()
            self.assertEqual((r["ok"], r["gesendet"]), (True, 3))
            liste = self.c.get("/api/ofc/beitraege?jahr=2027").json()
            m = next(x for x in liste["mitglieder"] if x["nummer"] == "0001")
            self.assertEqual((m["zweck"], m["aufforderung"]), ("2027-0001", "gesendet"))
            self.assertEqual(liste["aufforderung"]["lauf"]["aktion"], "fertig")
            self.assertEqual(self.c.post("/api/ofc/beitraege/aufforderung/quatsch", json={"jahr": J, "bestaetigt": True}).status_code, 404)
            with mock.patch.object(self.w, "_ceo_user", return_value={"role": "team", "allowed_modules": ["finanzen"]}):
                self.assertEqual(self.c.get("/api/ofc/beitraege/aufforderung?jahr=2027").status_code, 403)
                self.assertEqual(self.c.post("/api/ofc/beitraege/aufforderung/start", json={"bestaetigt": True}).status_code, 403)

    def test_lauf_haengt_am_15_minuten_takt(self):
        import inspect
        self.assertIn("_ofc_beitrag_lauf", inspect.getsource(self.w._ofc_post_starten))



if __name__ == "__main__":
    unittest.main()


# -- B4: Erinnerung am 08.01. automatisch -------------------------------------------------------------------------------
from zoneinfo import ZoneInfo  # noqa: E402

BER = ZoneInfo("Europe/Berlin")


def _t(tag, stunde, minute=0):
    return datetime(2027, 1, tag, stunde, minute, tzinfo=BER)


class TestErinnerung(unittest.TestCase):
    def setUp(self):
        self.st, self.pf, self.meldungen = _store(), FakePf(), []
        ob.beitrag_setzen(self.st, "0002", J, "bezahlt")                                # Bert hat bezahlt

    def _lauf(self, jetzt):
        return bl.lauf_alle(self.st, self.pf, DATEN, jetzt=jetzt, melden=self.meldungen.append)

    def test_1_text(self):
        m = _liste(self.st)["0001"]
        betreff, t = bl.erinnerung_text(m | {"vorname": "Anna"}, J)
        self.assertEqual(betreff, "Erinnerung: Mitgliedsbeitrag 2027 – bitte bis 14.01. zahlen")
        for teil in ("Moin Anna,", "Mitgliedsbeitrag 2027 (40,00 €) noch nicht erhalten", "bis spätestens 14.01.2027 per PayPal an moin@hsvinside.de",
                     "Verwendungszweck 2027-0001", "kostenfreie Standard-Mitgliedschaft wechseln, antworte bitte bis zum 14.01.2027",
                     "kündigen wir deine Mitgliedschaft zum 15.01.2027 (§ 7 (2) unserer Satzung)", "vielleicht ohne Verwendungszweck",
                     "Dein HSVInside-Vorstand"):
            self.assertIn(teil, t)

    def test_2_trockenlauf_07_und_start_08(self):
        self.assertEqual(self._lauf(_t(7, 17, 59)), {})
        self.assertEqual(self.meldungen, [])
        self._lauf(_t(7, 18, 5))
        self.assertEqual(len(self.meldungen), 1)
        self.assertIn("Morgen ab 10 Uhr Beitrags-Erinnerung 2027 an 2 Mitglieder (Nr. 0001, 0005)", self.meldungen[0])
        self._lauf(_t(7, 22))
        self.assertEqual(len(self.meldungen), 1)                                       # nur einmal
        self.assertEqual(self.pf.gesendet, [])                                         # Trockenlauf sendet nichts
        self._lauf(_t(8, 9, 50))
        self.assertEqual(self.pf.gesendet, [])                                         # vor 10 Uhr nichts
        self._lauf(_t(8, 10, 5))
        self.assertEqual(sorted(x[0] for x in self.pf.gesendet), ["anna@example.org", "emil@example.org"])   # nicht Bert (bezahlt)
        self.assertTrue(all(x[1].startswith("Erinnerung: Mitgliedsbeitrag 2027") for x in self.pf.gesendet))
        self.assertIn("Beitrags-Erinnerung 2027 fertig: 2 Mitglieder erinnert", self.meldungen[-1])
        d = _liste(self.st)
        self.assertEqual((d["0001"]["erinnerung"], d["0001"]["aufforderung"]), ("gesendet", "bereit"))   # getrennte Laeufe
        n = len(self.pf.gesendet)
        self._lauf(_t(9, 11))
        self.assertEqual(len(self.pf.gesendet), n)                                     # nie doppelt

    def test_3_notbremse(self):
        bl.automatik_setzen(self.st, J, False)
        self._lauf(_t(7, 19))
        self.assertIn("Automatik ist AUS", self.meldungen[0])
        self._lauf(_t(8, 12))
        self.assertEqual(self.pf.gesendet, [])
        self.assertFalse(_liste(self.st) and bl.ergaenzen(self.st.stand(), ob.jahr_stand(self.st.stand(), DATEN, J), DATEN)["erinnerung"]["automatik"])
        bl.automatik_setzen(self.st, J, True)                                          # Gegenprobe: wieder an -> sendet
        self._lauf(_t(8, 12, 15))
        self.assertEqual(len(self.pf.gesendet), 2)

    def test_4_anhalten_startet_nicht_neu(self):
        with mock.patch.object(bl, "LIMIT_STUNDE", 1), \
                mock.patch.object(bl, "_letzte_stunde", lambda st, jetzt: len(self.pf.gesendet)):   # Protokollzeit ist echt
            self._lauf(_t(8, 10, 1))
        self.assertEqual(len(self.pf.gesendet), 1)
        self.assertTrue(bl.anhalten(self.st, J, art="erinnerung")["ok"])
        self._lauf(_t(8, 12))
        self._lauf(_t(9, 12))
        self.assertEqual(len(self.pf.gesendet), 1)

    def test_5_zeitfenster(self):
        self._lauf(_t(14, 10, 30))                                                     # Frist-Tag: zu spaet
        self._lauf(datetime(2027, 2, 8, 10, 30, tzinfo=BER))
        self.assertEqual(self.pf.gesendet, [])
        self._lauf(_t(10, 8))                                                          # verpasst (z. B. Ausfall) -> 10.01. reicht
        self.assertEqual(len(self.pf.gesendet), 2)

    def test_6_niemand_offen(self):
        for nr in ("0001", "0005"):
            ob.beitrag_setzen(self.st, nr, J, "bezahlt")
        self._lauf(_t(8, 10, 30))
        self.assertEqual(self.pf.gesendet, [])
        self.assertIn("niemand mehr offen", self.meldungen[-1])


class TestErinnerungApi(ApiBasis):
    def test_vorschau_testmail_notbremse(self):
        st, pf = _store(), FakePf()
        with mock.patch.object(self.w, "_ofc_store", return_value=st), mock.patch.object(self.w, "_ofc_postfach", return_value=pf), \
                mock.patch.object(self.w, "_ofc_mitglieder_daten", return_value=DATEN):
            v = self.c.get("/api/ofc/beitraege/aufforderung?jahr=2027&art=erinnerung").json()
            self.assertEqual((v["ok"], v["art"]), (True, "erinnerung"))
            self.assertTrue(v["betreff"].startswith("Erinnerung: Mitgliedsbeitrag 2027"))
            self.assertFalse(self.c.get("/api/ofc/beitraege/aufforderung?jahr=2027&art=quatsch").json()["ok"])
            r = self.c.post("/api/ofc/beitraege/aufforderung/test", json={"jahr": J, "bestaetigt": True, "art": "erinnerung"}).json()
            self.assertTrue(r["ok"], r)
            self.assertTrue(pf.gesendet[-1][1].startswith("[TEST] Erinnerung"))
            r = self.c.post("/api/ofc/beitraege/aufforderung/start", json={"jahr": J, "bestaetigt": True, "art": "erinnerung", "anzahl": 3}).json()
            self.assertIn("automatisch am 08.01.", r["hinweis"])
            self.assertFalse(self.c.post("/api/ofc/beitraege/aufforderung/automatik", json={"jahr": J, "an": False}).json()["ok"])
            self.assertTrue(self.c.post("/api/ofc/beitraege/aufforderung/automatik", json={"jahr": J, "an": False, "bestaetigt": True}).json()["ok"])
            self.assertFalse(self.c.get("/api/ofc/beitraege?jahr=2027").json()["erinnerung"]["automatik"])

    def test_melden_an_telegram_outbox(self):
        import inspect
        self.assertIn("notifications.enqueue(text", inspect.getsource(self.w._ofc_beitrag_lauf))
