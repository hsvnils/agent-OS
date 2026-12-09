"""OFC_BEITRAGSLAUF B6 (CEO 2026-12-09): Benachrichtigung bei geaenderter Mitgliedschaft -- Wechsel aus dem Verlauf, Texte
je Richtung (Standard: kein Beitrag; Gold/Foerder: offener Beitrag mit Zweck), nur aktive Mitglieder mit Adresse, nie
doppelt ohne „erneut“, Protokoll ohne Text, Endpunkte nur CEO mit Bestaetigung. Kein echter Versand."""
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from orchestrator.core import ofc_mitgliedschaft_mail as mm
from orchestrator.core import ofc_verzeichnis as vz
from orchestrator.core.ofc_store import OfcStore
from orchestrator.tests.test_angebote import ApiBasis
from orchestrator.tests.test_ofc_beitragslauf import FakePf

H = date(2026, 12, 9)


def _store():
    st = OfcStore(Path(tempfile.mkdtemp()) / "fanclub")
    r = vz.speichern(st, "", {"nummer": "0011", "vorname": "Viola", "nachname": "Muster", "email": "viola@example.org",
                              "mitgliedschaft": "gold", "seit": "01.01.2020"})
    return st, r["id"]


def _daten(st):
    return vz.als_mitgliederliste(st.stand())


class TestWechsel(unittest.TestCase):
    def test_1_wechsel_aus_verlauf(self):
        st, pid = _store()
        self.assertEqual(mm.wechsel(st, pid), {})                                        # nur angelegt
        vz.speichern(st, pid, {"kommentar": "x"})
        self.assertEqual(mm.wechsel(st, pid), {})                                        # anderes Feld
        vz.speichern(st, pid, {"mitgliedschaft": "standard"})
        w = mm.wechsel(st, pid)
        self.assertEqual({k: w[k] for k in ("alt", "neu")}, {"alt": "gold", "neu": "standard"})
        st.erfassen("ofc_verzeichnis", {"id": pid, "mitgliedschaft": "standard"})          # z. B. Import mit gleichem Wert
        self.assertEqual(mm.wechsel(st, pid), w)                                          # derselbe Wechsel, nicht „keiner“

    def test_2_text_standard(self):
        st, pid = _store()
        vz.speichern(st, pid, {"mitgliedschaft": "standard"})
        v = mm.vorschau(st, pid, _daten(st), heute=H)
        self.assertEqual((v["ok"], v["betreff"], v["an"]), (True, "HSVInside: deine Mitgliedschaft ist jetzt Standard", "v…@example.org"))
        for teil in ("Moin Viola,", "ab sofort eine kostenfreie Standard-Mitgliedschaft (vorher Gold)", "kein Jahresbeitrag mehr",
                     "Mitgliedsnummer 0011", "wieder Gold-Mitglied werden", "Dein HSVInside-Vorstand"):
            self.assertIn(teil, v["text"])

    def test_3_text_gold_mit_beitrag(self):
        st, pid = _store()
        vz.speichern(st, pid, {"mitgliedschaft": "standard"})
        vz.speichern(st, pid, {"mitgliedschaft": "gold"})
        with mock.patch.dict("os.environ", {"OFC_BEITRAG_AB": "2027"}):
            v = mm.vorschau(st, pid, _daten(st), heute=H)
        self.assertEqual(v["betreff"], "HSVInside: deine Mitgliedschaft ist jetzt Gold")
        self.assertIn("ab sofort eine Gold-Mitgliedschaft (vorher Standard)", v["text"])
        self.assertIn("Dein Beitrag für 2027 beträgt 40,00 €. Bitte zahle ihn innerhalb von 14 Tagen per PayPal an moin@hsvinside.de "
                      "mit dem Verwendungszweck 2027-0011.", v["text"])
        from orchestrator.core import ofc_beitraege as ob
        ob.beitrag_setzen(st, "0011", 2027, "bezahlt")                                    # Gegenprobe: bezahlt -> kein Zahlungsabsatz
        with mock.patch.dict("os.environ", {"OFC_BEITRAG_AB": "2027"}):
            self.assertNotIn("Verwendungszweck", mm.vorschau(st, pid, _daten(st), heute=H)["text"])

    def test_4_beitragsjahr(self):
        self.assertEqual((mm.beitragsjahr(date(2026, 10, 31)), mm.beitragsjahr(date(2026, 11, 1))), (2026, 2027))


class TestSenden(unittest.TestCase):
    def test_1_einmal_je_aenderung(self):
        st, pid = _store()
        pf = FakePf()
        vz.speichern(st, pid, {"mitgliedschaft": "standard"})
        r = mm.senden(st, pf, pid, _daten(st), heute=H)
        self.assertTrue(r["ok"], r)
        self.assertEqual((pf.gesendet[-1][0], pf.gesendet[-1][3]["ofc_freigabe"]), ("viola@example.org", True))
        self.assertFalse(mm.senden(st, pf, pid, _daten(st), heute=H)["ok"])                 # nie doppelt
        self.assertTrue(mm.senden(st, pf, pid, _daten(st), erneut=True, heute=H)["ok"])
        vz.speichern(st, pid, {"mitgliedschaft": "gold"})                                   # neue Aenderung -> wieder erlaubt
        self.assertTrue(mm.senden(st, pf, pid, _daten(st), heute=H)["ok"])
        self.assertEqual(len(pf.gesendet), 3)
        log = (st.dir / "log.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("kostenfreie Standard-Mitgliedschaft", log)                      # Protokoll ohne Text
        self.assertNotIn("viola@example.org\", \"test", log)

    def test_2_gesperrt(self):
        st, pid = _store()
        pf = FakePf()
        vz.speichern(st, pid, {"mitgliedschaft": "standard", "email": ""})
        self.assertIn("Keine E-Mail-Adresse", mm.senden(st, pf, pid, _daten(st), heute=H)["hinweis"])
        vz.speichern(st, pid, {"email": "viola@example.org"})
        vz.kuendigen(st, pid)
        self.assertIn("nur an aktive mitglieder", mm.senden(st, pf, pid, _daten(st), heute=H)["hinweis"].lower())
        self.assertEqual(pf.gesendet, [])

    def test_3_limit(self):
        st, pid = _store()
        vz.speichern(st, pid, {"mitgliedschaft": "standard"})
        for i in range(mm.LIMIT_STUNDE):
            st.erfassen("ofc_mail", {"id": f"T{i}", "art": "tickets", "status": "gesendet"})
        self.assertIn("Höchstens", mm.senden(st, FakePf(), pid, _daten(st), heute=H)["hinweis"])


class TestApi(ApiBasis):
    def test_vorschau_senden_nur_ceo(self):
        st, pid = _store()
        pf = FakePf()
        vz.speichern(st, pid, {"mitgliedschaft": "standard"})
        with mock.patch.object(self.w, "_ofc_store", return_value=st), mock.patch.object(self.w, "_ofc_postfach", return_value=pf), \
                mock.patch.object(self.w, "_ofc_mitglieder_daten", return_value=_daten(st)):
            v = self.c.get(f"/api/ofc/verzeichnis/{pid}/mitgliedschaft_mail").json()
            self.assertEqual((v["ok"], v["neu"]), (True, "standard"))
            self.assertFalse(self.c.post(f"/api/ofc/verzeichnis/{pid}/mitgliedschaft_mail", json={}).json()["ok"])
            self.assertEqual(pf.gesendet, [])
            self.assertTrue(self.c.post(f"/api/ofc/verzeichnis/{pid}/mitgliedschaft_mail", json={"bestaetigt": True}).json()["ok"])
            with mock.patch.object(self.w, "_ceo_user", return_value={"role": "team", "allowed_modules": ["finanzen"]}):
                self.assertEqual(self.c.get(f"/api/ofc/verzeichnis/{pid}/mitgliedschaft_mail").status_code, 403)
                self.assertEqual(self.c.post(f"/api/ofc/verzeichnis/{pid}/mitgliedschaft_mail", json={"bestaetigt": True}).status_code, 403)

    def test_oberflaeche_vorschau_nach_speichern(self):
        js = (Path(__file__).resolve().parents[1] / "channels" / "web" / "static" / "app-v2.js").read_text(encoding="utf-8")
        speichern = js.split("async function ofcVSpeichern(")[1].split("\nfunction ")[0]
        self.assertIn('(r.geaendert || []).includes("mitgliedschaft")) return ofcVMitgliedschaftMail(r.id)', speichern)
        self.assertIn('data-act="ofc-v-mm-nein">Nicht senden</button>', js)


if __name__ == "__main__":
    unittest.main()


class TestBeitragBeimWechsel(unittest.TestCase):
    """CEO 2026-12-09: „Bei Aenderung der Mitgliedschaft musst du den Beitrag dementsprechend korrigieren.“"""
    def test_1_automatisch_angepasst(self):
        st, pid = _store()
        vz.speichern(st, pid, {"beitrag": "40,00 €"})
        r = vz.speichern(st, pid, {"mitgliedschaft": "standard", "beitrag": "40,00 €"})   # Dialog schickt alle Felder mit
        self.assertEqual(r["geaendert"], ["beitrag", "mitgliedschaft"])
        self.assertEqual(st.stand()["verzeichnis"][pid]["beitrag"], "")
        vz.speichern(st, pid, {"mitgliedschaft": "gold", "beitrag": ""})
        self.assertEqual(st.stand()["verzeichnis"][pid]["beitrag"], "40,00 €")
        vz.speichern(st, pid, {"mitgliedschaft": "foerder", "foerder_betrag": "60,00 €", "beitrag": "40,00 €"})
        self.assertEqual(st.stand()["verzeichnis"][pid]["beitrag"], "60,00 €")

    def test_2_eigener_betrag_bleibt(self):
        st, pid = _store()
        vz.speichern(st, pid, {"beitrag": "40,00 €"})
        vz.speichern(st, pid, {"mitgliedschaft": "standard", "beitrag": "5,00 €"})          # CEO aendert selbst mit
        self.assertEqual(st.stand()["verzeichnis"][pid]["beitrag"], "5,00 €")
        vz.speichern(st, pid, {"kommentar": "x", "beitrag": "5,00 €"})                      # ohne Wechsel: nichts anfassen
        self.assertEqual(st.stand()["verzeichnis"][pid]["beitrag"], "5,00 €")

    def test_3_beitragsliste_ohne_hinweis(self):
        from orchestrator.core import ofc_beitraege as ob
        st, pid = _store()
        vz.speichern(st, pid, {"beitrag": "40,00 €"})
        vz.speichern(st, pid, {"mitgliedschaft": "standard", "beitrag": "40,00 €"})
        m = ob.beitraege(_daten(st), 2027)["mitglieder"][0]
        self.assertEqual((m["soll_cent"], m["hinweise"]), (0, []))                          # kein „Kostenfrei, aber 40 €“


class TestNaechsteZahlungBeimWechsel(unittest.TestCase):
    """CEO 2026-12-09: „Auch das Feld ‚naechste Zahlung‘ musst du bitte anpassen, wenn ich eine Mitgliedschaft aendere.“"""
    def test_1_automatisch(self):
        st, pid = _store()
        vz.speichern(st, pid, {"naechste_zahlung": "2027"})
        with mock.patch("orchestrator.core.ofc_mitgliedschaft_mail.date") as d:
            d.today.return_value = date(2026, 12, 9)
            vz.speichern(st, pid, {"mitgliedschaft": "standard", "naechste_zahlung": "2027"})   # Dialog schickt alles mit
            self.assertEqual(st.stand()["verzeichnis"][pid]["naechste_zahlung"], "")
            vz.speichern(st, pid, {"mitgliedschaft": "gold", "naechste_zahlung": ""})
            self.assertEqual(st.stand()["verzeichnis"][pid]["naechste_zahlung"], "2027")       # ab November das Folgejahr
        self.assertEqual(vz.naechste_zahlung_fuer("foerder", date(2026, 6, 1)), "2026")

    def test_2_eigener_wert_bleibt(self):
        st, pid = _store()
        vz.speichern(st, pid, {"mitgliedschaft": "standard", "naechste_zahlung": "01.03.2027"})   # CEO aendert selbst mit
        self.assertEqual(st.stand()["verzeichnis"][pid]["naechste_zahlung"], "01.03.2027")
        vz.speichern(st, pid, {"kommentar": "x", "naechste_zahlung": "01.03.2027"})            # ohne Wechsel: nichts
        self.assertEqual(st.stand()["verzeichnis"][pid]["naechste_zahlung"], "01.03.2027")
