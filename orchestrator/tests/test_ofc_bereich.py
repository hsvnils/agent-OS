"""OFC_PORTAL MP2: Mitgliederbereich (LUNA-Seite) -- Anmelde-Link (einmalig, 15 min, Grenzen, keine Mail an Unbekannte),
Sitzung nur als Hash, Auszug nur mit eigenen bezahlten Tickets (E2/E15), Zahlungen (E12), Gekuendigte (E13), WhatsApp (E17).
Erfundene Daten."""
import hashlib
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from orchestrator.core import ofc_antrag as oa
from orchestrator.core import ofc_bereich as ob
from orchestrator.core.ofc_store import OfcStore

JETZT = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
ENV = {"OFC_PORTAL_AN": "1", "OFC_PORTAL_URL": "http://portal.test"}
WA1, WA2 = "https://chat.whatsapp.com/AAAAAAAAAAAAAAAAAAAAAA", "https://chat.whatsapp.com/BBBBBBBBBBBBBBBBBBBBBB"


class FakePf:
    def __init__(self):
        self.gesendet = []

    def verfuegbar(self):
        return True

    def mail_senden(self, an, betreff, text, **kw):
        self.gesendet.append((an, betreff, text))
        return {"ok": True}


def h(t):
    return hashlib.sha256(t.encode()).hexdigest()


class _B(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.st = OfcStore(self.d / "fanclub")
        self.o = self.d / "portal"
        self.saison = self.d / "saison"
        (self.saison / "Spiel1").mkdir(parents=True)
        self.pf = FakePf()
        v = lambda pid, **k: self.st.erfassen("ofc_verzeichnis", {"id": pid, "status": "mitglied"} | k)
        v("P1", nummer="0001", vorname="Gordon", nachname="Test", email="familie@example.org", mitgliedschaft="gold")
        v("P2", nummer="0002", vorname="Ute", nachname="Test", email="Familie@example.org", mitgliedschaft="gold")
        v("P3", nummer="0003", vorname="Erika", nachname="Beispiel", email="erika@example.org", mitgliedschaft="standard")
        v("P4", nummer="0004", vorname="Alt", nachname="Weg", email="alt@example.org", status="archiv", gekuendigt_am="2026-11-01")
        v("P5", nummer="", vorname="Anna", nachname="Frage", email="anfrage@example.org", status="anfrage")
        self.st.erfassen("ofc_spiel", {"id": "S1", "pfad": "Spiel1", "spiel": "HSV – Testclub", "spieltag": "2026-12-11"})
        self.st.erfassen("ofc_spiel", {"id": "S0", "pfad": "Spiel1", "spiel": "HSV – Altclub", "spieltag": "2026-10-01"})
        for nr, sp, mg, datei in (("T1", "S1", "0001", "T1.pdf"), ("T2", "S1", "0001", "T2.pdf"), ("T3", "S1", "0003", "T3.pdf"),
                                  ("T4", "S1", "0003", "T4.pdf"), ("T0", "S0", "0001", "T0.pdf")):
            (self.saison / "Spiel1" / datei).write_bytes(b"%PDF-" + nr.encode())
            self.st.erfassen("ofc_ticket", {"ticketnr": nr, "spiel": sp, "rechnungsnr": "R1", "pos": nr, "preis_cent": 5000,
                                            "datei": datei, "name": "x", "block": "28B", "reihe": "3", "sitz": nr[-1]})
            self.st.erfassen("ofc_mitglied", {"ticketnr": nr, "nummer": mg})
        self.st.erfassen("ofc_inhaber", {"ticketnr": "T2", "begleit": True, "inhaber": "0002"})   # Begleitkarte fuer Ute
        for nr in ("T1", "T2", "T3", "T0"):                                                        # T4 bleibt unbezahlt
            self.st.erfassen("ofc_bezahlt", {"ticketnr": nr, "bezahlt": True, "art": "bar", "datum": "2026-11-20"})
        self.st.erfassen("ofc_ticket", {"ticketnr": "T1", "wallet": ""})
        self.st.erfassen("ofc_wallet", {"ticketnr": "T1", "url": "https://wallet.example/t1", "quelle": "mail"})

    def tearDown(self):
        self.tmp.cleanup()

    def auszug(self, jetzt=JETZT):
        return ob.auszug_mitglieder(self.st, self.o, saison=self.saison, jetzt=jetzt)

    def m(self, nr):
        p = self.o / "auszug" / "m" / f"{nr}.json"
        return json.loads(p.read_text()) if p.is_file() else None

    def link(self, email="familie@example.org", jetzt=JETZT):
        z = ob.link_anfordern(self.st, self.pf, self.o, email, jetzt, "http://portal.test")
        tok = self.pf.gesendet[-1][2].split("login?t=")[1].split()[0] if z == "link" else ""
        return z, tok


class TestAuszug(_B):
    def test_nur_eigene_bezahlte_tickets(self):
        self.auszug()
        g, u, e = self.m("0001"), self.m("0002"), self.m("0003")
        self.assertEqual([t["pdf"] != "" for t in g["tickets"]], [True, True])          # T1 + Begleitkarte T2, mit PDF
        self.assertEqual(g["tickets"][0]["wallet"], "https://wallet.example/t1")
        self.assertEqual(len(g["verlauf"]), 1)                                          # T0 vergangen
        self.assertEqual(g["verlauf"][0]["pdf"], "")                                    # ... ohne Download
        self.assertEqual([(t["rolle"], t["pdf"], t["besteller"]) for t in u["tickets"]], [("info", "", "Gordon Test")])  # E15
        self.assertEqual(len(e["tickets"]), 1)                                          # T4 unbezahlt -> fehlt (E2)
        ids = {t["pdf"] for x in (g, e) for t in x["tickets"] if t["pdf"]}
        self.assertEqual({f.stem for f in (self.o / "auszug" / "t").glob("*.pdf")}, ids)
        self.assertNotIn("Gordon", json.dumps(e))                                       # keine Fremddaten
        self.assertEqual(g["zahlungen"][0]["karten"], 2)                                # E12
        self.assertEqual(g["zahlungen"][0]["zahlart"], "Bar")

    def test_gegenprobe_uebertragung_entfernt_kopie(self):
        self.auszug()
        alt = {t["pdf"] for t in self.m("0003")["tickets"]}
        self.st.erfassen("ofc_mitglied", {"ticketnr": "T3", "nummer": "0001"})
        self.auszug()
        self.assertEqual(self.m("0003")["tickets"], [])
        self.assertFalse(any((self.o / "auszug" / "t" / f"{x}.pdf").exists() for x in alt))
        self.assertTrue((self.saison / "Spiel1" / "T3.pdf").is_file())                 # Original bleibt

    def test_gekuendigte_und_anfragen(self):
        self.auszug()
        self.assertIsNone(self.m("0004"))                                               # Ende vorbei (E13)
        self.assertEqual(len(list((self.o / "auszug" / "m").glob("*.json"))), 3)
        self.st.erfassen("ofc_verzeichnis", {"id": "P4", "gekuendigt_am": "2026-12-31"})
        self.auszug()
        self.assertEqual(self.m("0004")["ende"], "2026-12-31")                          # bis zum Ende

    def test_whatsapp(self):
        self.assertFalse(ob.whatsapp_setzen(self.st, "https://evil.example/x", "")["ok"])
        self.assertTrue(ob.whatsapp_setzen(self.st, WA1, WA2)["ok"])
        self.auszug()
        self.assertEqual([x["url"] for x in self.m("0001")["whatsapp"]], [WA1, WA2])
        self.assertEqual([x["url"] for x in self.m("0003")["whatsapp"]], [WA1])         # Standard: nur Gruppe
        self.assertTrue(self.m("0001")["gold_hinweis"])
        self.assertEqual(self.m("0003")["gold_hinweis"], "")
        p = self.st.stand()["verzeichnis"]["P1"]
        _, text = oa.m3(p, "0001", date(2026, 12, 1), ob.whatsapp(self.st.stand(), "gold"))
        self.assertIn(WA1, text)
        self.assertIn(WA2, text)
        self.assertIn("Stehplätze", text)
        _, text = oa.m3({"vorname": "E", "mitgliedschaft": "standard"}, "0003", date(2026, 12, 1),
                        ob.whatsapp(self.st.stand(), "standard"))
        self.assertNotIn(WA2, text)
        self.assertNotIn("Stehplätze", text)


class TestAnmeldung(_B):
    def test_link_und_sitzung(self):
        z, tok = self.link("FAMILIE@example.org")
        self.assertEqual(z, "link")
        an, betreff, text = self.pf.gesendet[-1]
        self.assertEqual(betreff, "HSVInside: Dein Anmelde-Link")
        self.assertIn("Moin Gordon und Ute", text)
        self.assertNotIn(tok, (self.o / "login" / "links.json").read_text())            # nur Hash gespeichert
        sid = "S" * 43
        r = ob.link_einloesen(self.st, self.o, tok, h(sid), JETZT + timedelta(minutes=5), saison=self.saison)
        self.assertTrue(r["ok"])
        s = json.loads((self.o / "auszug" / "sitzungen.json").read_text())
        self.assertEqual(s[h(sid)]["nrs"], ["0001", "0002"])
        self.assertNotIn(sid, json.dumps(s))
        self.assertEqual(ob.link_einloesen(self.st, self.o, tok, h("T" * 43), JETZT, saison=self.saison)["grund"], "benutzt")
        self.assertEqual(ob.abmelden(self.o, h(sid)), "abgemeldet")
        self.assertEqual(ob.sitzungen(self.o), {})

    def test_gegenproben(self):
        self.assertEqual(self.link("fremd@example.org")[0], "unbekannt")
        self.assertEqual(self.link("anfrage@example.org")[0], "unbekannt")
        self.assertEqual(self.link("alt@example.org")[0], "unbekannt")                  # Gekuendigt, Ende vorbei
        self.assertEqual(self.pf.gesendet, [])
        _, tok = self.link("erika@example.org")
        r = ob.link_einloesen(self.st, self.o, tok, h("S" * 43), JETZT + timedelta(minutes=16))
        self.assertEqual(r["grund"], "abgelaufen")
        self.assertEqual(ob.link_einloesen(self.st, self.o, "falsch" * 8, h("S" * 43), JETZT)["grund"], "ungueltig")
        self.assertEqual(ob.link_einloesen(self.st, self.o, tok, "kein-hash", JETZT)["grund"], "ungueltig")
        for _ in range(2):
            self.link("erika@example.org")
        self.assertEqual(self.link("erika@example.org")[0], "grenze_adresse")           # 3 je Stunde
        self.assertEqual(self.link("erika@example.org", JETZT + timedelta(hours=2))[0], "link")

    def test_sitzung_faellt_bei_kuendigung_weg(self):
        _, tok = self.link("erika@example.org")
        ob.link_einloesen(self.st, self.o, tok, h("S" * 43), JETZT, saison=self.saison)
        self.assertEqual(len(ob.sitzungen(self.o)), 1)
        self.st.erfassen("ofc_verzeichnis", {"id": "P3", "status": "archiv", "gekuendigt_am": "2026-12-01"})
        self.auszug()
        self.assertEqual(ob.sitzungen(self.o), {})
        self.assertIsNone(self.m("0003"))

    def test_ueber_die_warteschlange(self):
        e = self.o / "queue" / "eingang"
        e.mkdir(parents=True)
        (e / "1-a.json").write_text(json.dumps({"id": "1-a", "art": "login", "email": "erika@example.org"}))
        r = oa.lauf(self.st, self.pf, self.o, env=ENV, jetzt=JETZT, saison=self.saison)
        self.assertEqual(r["zaehler"], {"link": 1})
        tok = self.pf.gesendet[-1][2].split("login?t=")[1].split()[0]
        (e / "2-b.json").write_text(json.dumps({"id": "2-b", "art": "login_einloesen", "token": tok, "sitzung": h("S" * 43)}))
        oa.lauf(self.st, self.pf, self.o, env=ENV, jetzt=JETZT, saison=self.saison)
        self.assertEqual(json.loads((self.o / "queue" / "ergebnis" / "2-b.json").read_text())["grund"], "angemeldet")
        self.assertTrue((self.o / "auszug" / "m" / "0003.json").is_file())


class _MitSitzung(_B):
    SID = h("S" * 43)

    def setUp(self):
        super().setUp()
        a = self.o / "auszug"
        a.mkdir(parents=True)
        (a / "sitzungen.json").write_text(json.dumps({self.SID: {"nrs": ["0003"], "ablauf": "2099-01-01T00:00:00+00:00"}}))

    def p(self, pid="P3"):
        return self.st.stand()["verzeichnis"][pid]


GUT = {"handy": "0171 7654321", "strasse": "Neuer Weg 5", "plz": "22889", "ort": "Tangstedt", "hsv_mitglied": "ja", "hsv_nr": "12345"}


class TestDaten(_MitSitzung):
    def test_aendern_mit_verlauf(self):
        r = ob.daten_aendern(self.st, self.o, {"sitzung": self.SID, "nr": "0003", "felder": GUT}, JETZT, saison=self.saison)
        self.assertEqual(r["grund"], "gespeichert")
        self.assertEqual((self.p()["adresse"], self.p()["handy"]), ("Neuer Weg 5, 22889 Tangstedt", "0171 7654321"))
        self.assertTrue(any(e.get("von") == "portal:0003" for e in self.st.eintraege()))
        self.assertEqual(self.m("0003")["strasse"], "Neuer Weg 5")
        self.assertEqual(ob.daten_aendern(self.st, self.o, {"sitzung": self.SID, "nr": "0003", "felder": GUT}, JETZT)["grund"],
                         "unveraendert")

    def test_gegenproben(self):
        vorher = len(self.st.eintraege())
        self.assertEqual(ob.daten_aendern(self.st, self.o, {"sitzung": self.SID, "nr": "0001", "felder": GUT}, JETZT)["grund"],
                         "sitzung")                                                     # fremde Nummer
        self.assertEqual(ob.daten_aendern(self.st, self.o, {"sitzung": h("x"), "nr": "0003", "felder": GUT}, JETZT)["grund"],
                         "sitzung")
        r = ob.daten_aendern(self.st, self.o, {"sitzung": self.SID, "nr": "0003", "felder": GUT | {"plz": "x", "hsv_mitglied": ""}},
                             JETZT)
        self.assertEqual(set(r["fehler"]), {"plz", "hsv_mitglied"})
        self.assertEqual(len(self.st.eintraege()), vorher)
        self.assertNotIn("email", ob.daten_aendern.__code__.co_consts)                  # E-Mail nur ueber MP4-Link


class TestMailwechsel(_MitSitzung):
    def wechsel(self, neu="neu@example.org", jetzt=JETZT):
        r = ob.mail_aendern(self.st, self.pf, self.o, {"sitzung": self.SID, "nr": "0003", "email": neu}, jetzt, "http://portal.test")
        tok = self.pf.gesendet[-2][2].split("mail-bestaetigen?t=")[1].split()[0] if r.get("ok") else ""
        return r, tok

    def test_erst_nach_klick(self):
        r, tok = self.wechsel()
        self.assertEqual(r["grund"], "gesendet")
        (an6, b6, _), (an7, b7, t7) = self.pf.gesendet[-2:]
        self.assertEqual((an6, an7), ("neu@example.org", "erika@example.org"))
        self.assertIn("neue E-Mail-Adresse", b6)
        self.assertNotIn("neu@example.org", t7)                                         # nur maskiert an die alte
        self.assertEqual(self.p()["email"], "erika@example.org")                        # noch nicht uebernommen
        self.assertTrue(ob.mail_bestaetigen(self.st, self.o, tok, JETZT + timedelta(hours=1), saison=self.saison)["ok"])
        self.assertEqual(self.p()["email"], "neu@example.org")
        self.assertEqual(ob.mail_bestaetigen(self.st, self.o, tok, JETZT)["grund"], "schon")

    def test_gegenproben(self):
        _, tok = self.wechsel()
        self.assertEqual(ob.mail_bestaetigen(self.st, self.o, tok, JETZT + timedelta(hours=25))["grund"], "abgelaufen")
        _, tok = self.wechsel("zwei@example.org")
        w = ob.mailwechsel_offen(self.o, JETZT)
        self.assertEqual(len(w), 1)                                                     # neuer Wunsch ersetzt den alten
        self.assertTrue(ob.mailwechsel_sperren(self.o, w[0]["hash"], JETZT)["ok"])
        self.assertFalse(ob.mail_bestaetigen(self.st, self.o, tok, JETZT)["ok"])
        self.assertEqual(self.p()["email"], "erika@example.org")
        self.assertEqual(self.wechsel("drei@example.org")[0]["grund"], "gesendet")
        self.assertEqual(self.wechsel("vier@example.org")[0]["grund"], "grenze")        # 3 je Tag
        self.assertEqual(ob.mail_aendern(self.st, self.pf, self.o, {"sitzung": self.SID, "nr": "0003", "email": "Erika@example.org"},
                                         JETZT + timedelta(days=2), "http://portal.test")["grund"], "fehler")


class TestKuendigung(_MitSitzung):
    def test_anfrage_und_bestaetigung(self):
        r = ob.kuendigung_anfragen(self.st, self.pf, self.o, {"sitzung": self.SID, "nr": "0003", "nachricht": "Umzug"}, JETZT,
                                   saison=self.saison)
        self.assertEqual(r["grund"], "angefragt")
        self.assertEqual(self.p()["status"], "mitglied")                                # erst Anfrage (E5)
        self.assertIn("Kündigung ist eingegangen", self.pf.gesendet[-1][1])
        self.assertEqual(self.m("0003")["kuendigung_angefragt"], "2026-12-01")
        self.assertEqual([k["nummer"] for k in ob.kuendigungen_offen(self.st.stand())], ["0003"])
        v = ob.kuendigung_vorschau(self.st, "P3", date(2026, 12, 1))
        self.assertEqual((v["karten_frei"], v["bezahlt_kommend"]), (1, True))
        self.assertIn("bleiben gültig", v["text"])
        self.assertIn("gehen an den Fanclub zurück", v["text"])
        r = ob.kuendigung_bestaetigen(self.st, self.pf, "P3", heute=date(2026, 12, 1))
        self.assertTrue(r["ok"] and r["mail"])
        st = self.st.stand()
        self.assertEqual((st["verzeichnis"]["P3"]["status"], st["verzeichnis"]["P3"]["gekuendigt_am"]), ("archiv", "2026-12-01"))
        self.assertEqual((st["tickets"]["T4"].get("mitglied"), st["tickets"]["T3"].get("mitglied")), ("", "0003"))   # E10a
        self.assertEqual(ob.kuendigungen_offen(st), [])
        self.auszug()
        self.assertIsNone(self.m("0003"))                                               # Ende heute -> gesperrt (E13)

    def test_gegenproben(self):
        self.assertFalse(ob.kuendigung_vorschau(self.st, "P3")["ok"])                   # ohne Anfrage nichts
        self.assertFalse(ob.kuendigung_bestaetigen(self.st, self.pf, "P3")["ok"])
        self.assertEqual(self.p()["status"], "mitglied")
        self.assertEqual(ob.kuendigung_anfragen(self.st, self.pf, self.o, {"sitzung": self.SID, "nr": "0001"}, JETZT)["grund"],
                         "sitzung")
        ob.kuendigung_anfragen(self.st, self.pf, self.o, {"sitzung": self.SID, "nr": "0003"}, JETZT)
        self.assertFalse(ob.kuendigung_ablehnen(self.st, "P3", "")["ok"])
        self.assertTrue(ob.kuendigung_ablehnen(self.st, "P3", "Rueckfrage telefonisch")["ok"])
        self.assertEqual((self.p()["status"], self.p()["kuendigung_angefragt"]), ("mitglied", ""))


if __name__ == "__main__":
    unittest.main()
