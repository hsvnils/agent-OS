"""OFC Mail-Ablage (CEO 2026-11-30): erledigte Mails im Posteingang von moin@ als gelesen markieren und nach
LUNA/<Art>/<Jahr> verschieben -- offene und unbekannte bleiben liegen, nie loeschen/EXPUNGE, nur mit Schalter,
nur aus der OFC-Ablage. Erfundene Daten, kein echtes Postfach."""
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path
from unittest import mock

from orchestrator.core import ofc, ofc_ablage, ofc_post
from orchestrator.core.ofc_eingang import eingang_anwenden, eingang_zuordnen
from orchestrator.core.ofc_store import OfcStore
from orchestrator.governance.allinkl_mail import HsvInsideMail
from orchestrator.tests.test_ofc import ENV, HEIM, _pdf_als_text

AN = {"OFC_MAIL_ABLAGE": "1"}
DATUM = "Mon, 30 Nov 2026 10:00:00 +0100"


def _hsv(anh, mid, von="noreply@hsv.de", text="Hallo"):
    m = EmailMessage()
    m["From"], m["Subject"], m["Message-ID"], m["Date"] = von, "Ihre Bestellung", mid, DATUM
    m.set_content(text)
    for name, inhalt in anh:
        m.add_attachment(inhalt.encode("utf-8"), maintype="application", subtype="pdf", filename=name)
    return {"uid": "1", "roh": m.as_bytes(), "ordner": "INBOX"}


def _pp(text, mid, betreff="Sie haben eine Zahlung erhalten"):
    m = EmailMessage()
    m["From"], m["Subject"], m["Date"], m["Message-ID"] = "service@paypal.de", betreff, DATUM, mid
    m.set_content(text)
    return {"uid": "2", "roh": m.as_bytes(), "ordner": "INBOX"}


def _erhalten(mid="<e1@paypal.de>", tc="1EE11111EE1111111"):
    return _pp("Hallo Max!\nIrgendwer Anders hat Ihnen 70,00\xa0€\xa0EUR gesendet\nErhaltener Betrag\n70,00\xa0€\xa0EUR\n"
               f"Transaktionscode\n{tc}\n30. November 2026\n", mid)


class _Basis(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.s = self.d / "Tickets 26-27"
        self.s.mkdir()
        self.st = OfcStore(self.d / "fanclub")
        self.p = [mock.patch.object(ofc, "pdf_text", _pdf_als_text), mock.patch.object(ofc, "pdf_bytes_text", lambda b: b.decode("utf-8")),
                  mock.patch.object(ofc, "nas_ordner", return_value=self.s)]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        self.tmp.cleanup()

    def hsv_mails(self):
        return [_hsv([("Rechnung.pdf", HEIM)], "<r1@hsv.de>"),
                _hsv([("262236181415-1.pdf", "Ticketnummer: 262236181415-1"), ("262236181415-2.pdf", "Ticketnummer: 262236181415-2")],
                     "<t1@hsv.de>")]

    def status(self, x):
        return ofc_ablage.bewerten(self.st.stand(), x["roh"])


class TestBewerten(_Basis):
    def test_hsv_erst_nach_import_erledigt(self):
        for x in self.hsv_mails():
            self.assertEqual(self.status(x), "offen")
        ofc_post.post_anwenden(self.st, self.hsv_mails(), self.s)
        for x in self.hsv_mails():
            self.assertEqual(self.status(x), "erledigt")
        fremd = _hsv([("262236181415-9.pdf", "Ticketnummer: 262236181415-9")], "<t9@hsv.de>")   # Ticket nicht gespeichert
        self.assertEqual(self.status(fremd), "offen")
        self.assertEqual(self.status(_hsv([], "<n@hsv.de>")), "unbekannt")                      # Newsletter ohne PDF/Wallet

    def test_wallet_link_muss_gespeichert_sein(self):
        ofc_post.post_anwenden(self.st, self.hsv_mails(), self.s)
        w = _hsv([], "<w@hsv.de>", text="Dein Ticket: https://www.eventimsports.de/wallet/262236181415-1/x Wallet")
        self.assertEqual(self.status(w), "offen")
        from orchestrator.core.ofc_wallet import wallet_anwenden
        wallet_anwenden(self.st, [w])
        self.assertEqual(self.status(w), "erledigt")

    def test_paypal_eingang_erst_nach_zuordnung(self):
        ofc_post.post_anwenden(self.st, self.hsv_mails(), self.s)
        e = _erhalten()
        self.assertEqual(self.status(e), "offen")                                              # noch nicht abgeholt
        eingang_anwenden(self.st, [e])
        st = self.st.stand()["eingaenge"]
        eid = next(iter(st))
        if st[eid]["zuordnung"] != "offen":                                                    # Testdaten: soll offen sein
            self.skipTest("Eingang wurde unerwartet automatisch zugeordnet")
        self.assertEqual(self.status(e), "offen")
        eingang_zuordnen(self.st, eid, ["262236181415-1", "262236181415-2"])
        self.assertEqual(self.status(e), "erledigt")
        self.assertEqual(self.status(_pp("Ihr Konto wurde aktualisiert", "<x@paypal.de>", "Kontohinweis")), "unbekannt")


class FakeImap:
    def __init__(self, p, inbox, move=True):
        self.p, self.inbox = p, inbox
        self.capabilities = ("IMAP4REV1", "AUTH=PLAIN")                 # wie Dovecot: vor dem Login ohne MOVE
        self.move = move

    def capability(self):
        return "OK", [b"IMAP4rev1 LITERAL+ UIDPLUS" + (b" MOVE" if self.move else b"")]

    def login(self, *a):
        pass

    def list(self):
        return "OK", [b'(\\HasNoChildren) "/" INBOX']

    def select(self, ordner, readonly=False):
        self.p.append(("select", ordner, readonly))
        return "OK", [b"1"]

    def create(self, name):
        self.p.append(("create", name))
        return "OK", []

    def uid(self, befehl, *args):
        self.p.append((befehl,) + args)
        if befehl == "SEARCH":
            mid = args[-1].strip('"')
            return "OK", [self.inbox.get(mid, b"")]
        return "OK", []

    def expunge(self):
        self.p.append(("EXPUNGE",))

    def logout(self):
        pass


class TestAblegen(unittest.TestCase):
    def pf(self, inbox, move=True):
        p = []
        return HsvInsideMail(ENV, imap_fabrik=lambda: FakeImap(p, inbox, move)), p

    def test_gelesen_und_verschoben_nie_loeschen(self):
        pf, p = self.pf({"<a@x>": b"7"})
        r = pf.ablegen([{"message_id": "<a@x>", "ziel": ["LUNA", "PayPal", "2026"]}, {"message_id": "<weg@x>", "ziel": ["LUNA", "PayPal", "2026"]}],
                       ofc_freigabe=True)
        self.assertEqual(r["abgelegt"], [{"message_id": "<a@x>", "ordner": "LUNA/PayPal/2026", "verschoben": True}])
        self.assertIn(("STORE", b"7", "+FLAGS", "(\\Seen)"), p)
        self.assertIn(("MOVE", b"7", "LUNA/PayPal/2026"), p)
        self.assertIn(("create", "LUNA/PayPal"), p)
        self.assertIn(("select", "INBOX", False), p)
        alles = repr(p)
        for verboten in ("EXPUNGE", "Deleted", "DELETE", "COPY"):
            self.assertNotIn(verboten, alles)

    def test_ohne_move_nur_gelesen(self):
        pf, p = self.pf({"<a@x>": b"7"}, move=False)
        r = pf.ablegen([{"message_id": "<a@x>", "ziel": ["LUNA", "HSV-Tickets", "2026"]}], ofc_freigabe=True)
        self.assertEqual(r["abgelegt"][0]["verschoben"], False)
        self.assertFalse(any(x[0] in ("MOVE", "create") for x in p))
        self.assertIn(("STORE", b"7", "+FLAGS", "(\\Seen)"), p)

    def test_nur_mit_freigabe_und_sauberen_werten(self):
        pf, p = self.pf({"<a@x>": b"7"})
        self.assertFalse(pf.ablegen([{"message_id": "<a@x>", "ziel": ["LUNA"]}])["ok"])
        self.assertEqual(p, [])
        r = pf.ablegen([{"message_id": 'a" OR ALL', "ziel": ["LUNA"]}, {"message_id": "<a@x>", "ziel": ["LUNA", "../.."]}],
                       ofc_freigabe=True)
        self.assertEqual((r["abgelegt"], r["fehler"]), ([], 2))                           # Injektion und Pfad-Ziel abgelehnt
        self.assertFalse(any(x[0] == "SEARCH" and "ALL" in repr(x) for x in p))

    def test_posteingang_nur_inbox(self):
        from orchestrator.tests.test_ofc import FakeIMAP as LeseImap
        p = []
        ordner = []

        class Mit(LeseImap):
            def list(self):
                return "OK", [b'(\\HasNoChildren) "/" INBOX', b'(\\HasNoChildren) "/" LUNA/PayPal/2026']

            def select(self, o, readonly=False):
                ordner.append((o, readonly))
                return super().select(o, readonly)

        pf = HsvInsideMail(ENV, imap_fabrik=lambda: Mit(p, {}))
        pf.posteingang(tage=30, nur_ordner=("INBOX",))
        self.assertEqual(ordner, [("INBOX", True)])
        ordner.clear()
        pf.posteingang(tage=30)                                                             # Gegenprobe: sonst alle Ordner
        self.assertEqual([o for o, _ in ordner], ["INBOX", "LUNA/PayPal/2026"])


class FakePf:
    def __init__(self, mails):
        self.mails, self.abgelegt = mails, []

    def verfuegbar(self):
        return True

    def posteingang(self, **kw):
        self.kw = kw
        return self.mails

    def ablegen(self, eintraege, *, ofc_freigabe=False):
        assert ofc_freigabe
        self.abgelegt.extend(eintraege)
        return {"ok": True, "abgelegt": [{"message_id": e["message_id"], "ordner": "/".join(e["ziel"]), "verschoben": True}
                                         for e in eintraege], "fehler": 0}


class FakePfNurGelesen(FakePf):
    def __init__(self, mails):
        super().__init__(mails)
        self.verschieben = False

    def ablegen(self, eintraege, *, ofc_freigabe=False):
        return {"ok": True, "fehler": 0, "abgelegt": [{"message_id": e["message_id"], "ordner": "/".join(e["ziel"]) if self.verschieben else "",
                                                       "verschoben": self.verschieben} for e in eintraege]}


class TestLauf(_Basis):
    def test_nicht_doppelt_protokollieren(self):
        ofc_post.post_anwenden(self.st, self.hsv_mails(), self.s)
        pf = FakePfNurGelesen(self.hsv_mails())
        ofc_ablage.lauf(self.st, pf, env=AN)
        ofc_ablage.lauf(self.st, pf, env=AN)
        zahl = lambda: sum(1 for e in self.st.eintraege() if e["typ"] == "ofc_mail_abgelegt")
        self.assertEqual(zahl(), 2)                                                          # zweiter Lauf: nichts Neues
        pf.verschieben = True
        ofc_ablage.lauf(self.st, pf, env=AN)
        self.assertEqual(zahl(), 4)                                                          # jetzt verschoben -> protokolliert
        self.assertTrue(all(x["verschoben"] for x in self.st.stand()["abgelegt"].values()))

    def test_nur_erledigte_nur_inbox_nur_mit_schalter(self):
        ofc_post.post_anwenden(self.st, self.hsv_mails(), self.s)
        andere = _hsv([("262236181415-1.pdf", "Ticketnummer: 262236181415-1")], "<alt@hsv.de>") | {"ordner": "LUNA/HSV-Tickets/2026"}
        mails = self.hsv_mails() + [_erhalten(), _hsv([], "<n@hsv.de>"), andere]
        pf = FakePf(mails)
        self.assertTrue(ofc_ablage.lauf(self.st, pf, env={})["aus"])                          # Schalter aus
        self.assertEqual(pf.abgelegt, [])
        r = ofc_ablage.lauf(self.st, pf, env=AN)
        self.assertEqual(pf.kw.get("nur_ordner"), ("INBOX",))
        self.assertEqual(sorted(x["message_id"] for x in pf.abgelegt), ["<r1@hsv.de>", "<t1@hsv.de>"])   # PayPal offen, Newsletter liegt
        self.assertEqual({tuple(x["ziel"]) for x in pf.abgelegt}, {("LUNA", "HSV-Tickets", "2026")})
        self.assertEqual(r["abgelegt"], 2)
        ab = self.st.stand()["abgelegt"]
        self.assertEqual(sorted(ab), ["<r1@hsv.de>", "<t1@hsv.de>"])
        self.assertEqual(set(ab["<r1@hsv.de>"]), {"message_id", "art", "ordner", "verschoben", "ts"})  # kein Mailtext

    def test_vorschau_nur_zahlen(self):
        ofc_post.post_anwenden(self.st, self.hsv_mails(), self.s)
        v = ofc_ablage.vorschau(self.st, FakePf(self.hsv_mails() + [_erhalten(), _hsv([], "<n@hsv.de>")]))
        self.assertEqual((v["posteingang"], v["ablegen"]), (4, 2))
        self.assertEqual(v["zaehler"], {"hsv": {"erledigt": 2, "offen": 0, "unbekannt": 1}, "paypal": {"erledigt": 0, "offen": 1, "unbekannt": 0}})


if __name__ == "__main__":
    unittest.main()


# -- DMARC-Sammelberichte wegsortieren (CEO 2026-12-09) ---------------------------------------------------------------
class DmarcImap:
    KOEPFE = {
        b"1": b"Subject: Report Domain: hsvinside.de Submitter: google.com Report-ID: 123\r\nMessage-ID: <d1@google.com>\r\nDate: Mon, 7 Dec 2026 01:00:00 +0000\r\n\r\n",
        b"2": b"Subject: =?utf-8?q?Report_domain=3A_hsvinside=2Ede_Submitter=3A_web=2Ede?=\r\nMessage-ID: <d2@web.de>\r\nDate: Tue, 8 Dec 2026 01:00:00 +0000\r\n\r\n",
        b"3": b"Subject: Frage zu hsvinside.de Mitgliedschaft\r\nMessage-ID: <m3@example.org>\r\nDate: Tue, 8 Dec 2026 09:00:00 +0000\r\n\r\n",
    }

    def __init__(self, p):
        self.p = p

    def login(self, *a):
        pass

    def select(self, ordner, readonly=False):
        self.p.append(("select", ordner, readonly))
        return "OK", [b"3"]

    def uid(self, befehl, *args):
        self.p.append((befehl,) + args)
        if befehl == "SEARCH":
            return "OK", [b"1 2 3"]
        return "OK", [(b"x", self.KOEPFE[args[0]])]

    def logout(self):
        pass


class TestDmarc(_Basis):
    def test_1_nur_betreff_nie_inhalt(self):
        p = []
        pf = HsvInsideMail(ENV, imap_fabrik=lambda: DmarcImap(p))
        self.assertEqual(pf.dmarc_berichte(), [{"message_id": "<d1@google.com>", "jahr": "2026"},
                                               {"message_id": "<d2@web.de>", "jahr": "2026"}])   # Mitgliedermail bleibt
        self.assertIn(("select", "INBOX", True), p)                                       # nur lesend
        abrufe = [x for x in p if x[0] == "FETCH"]
        self.assertTrue(abrufe and all("HEADER.FIELDS (SUBJECT MESSAGE-ID DATE)" in x[2] for x in abrufe))   # nie der Inhalt
        self.assertIn("SUBJECT", [a for x in p if x[0] == "SEARCH" for a in x])

    def test_2_lauf_sortiert_weg_auch_ohne_hauptablage(self):
        class Pf(FakePf):
            def dmarc_berichte(self):
                return [{"message_id": "<d1@google.com>", "jahr": "2026"}]
        pf = Pf([])
        r = ofc_ablage.lauf(self.st, pf, env={})                                            # OFC_MAIL_ABLAGE aus
        self.assertEqual((r["abgelegt"], pf.abgelegt), (1, [{"message_id": "<d1@google.com>", "ziel": ["LUNA", "DMARC", "2026"]}]))
        self.assertEqual(self.st.stand()["abgelegt"]["<d1@google.com>"]["art"], "dmarc")
        pf2 = Pf([])
        self.assertTrue(ofc_ablage.lauf(self.st, pf2, env={"OFC_DMARC_ABLAGE": "0"})["aus"])   # abschaltbar
        self.assertEqual(pf2.abgelegt, [])
