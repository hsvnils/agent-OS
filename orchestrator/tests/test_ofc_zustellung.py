"""Zustellfehler (CEO 2026-12-02): Fehlermeldungen des Mailservers regelbasiert lesen, nur dauerhafte Fehler, nur Adressen
aus dem Verzeichnis, Markierung faellt bei neuer Adresse oder „wieder zustellbar“ weg. Erfundene Mails."""
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path

from orchestrator.core import ofc_zustellung as oz
from orchestrator.core.ofc_store import OfcStore


def dsn(empfaenger, status="5.1.1", action="failed", mid="<b1@kasserver.com>"):
    roh = (f"From: MAILER-DAEMON@w0.kasserver.com\r\nTo: moin@hsvinside.de\r\nSubject: Mail delivery failed\r\n"
           f"Message-ID: {mid}\r\nDate: Wed, 02 Dec 2026 10:00:00 +0100\r\nMIME-Version: 1.0\r\n"
           "Content-Type: multipart/report; report-type=delivery-status; boundary=\"XX\"\r\n\r\n"
           "--XX\r\nContent-Type: text/plain\r\n\r\nThis is the mail system. Your message could not be delivered.\r\n"
           "--XX\r\nContent-Type: message/delivery-status\r\n\r\nReporting-MTA: dns; w0.kasserver.com\r\n\r\n"
           f"Final-Recipient: rfc822; {empfaenger}\r\nAction: {action}\r\nStatus: {status}\r\n\r\n--XX--\r\n")
    return {"roh": roh.encode()}


def text_bounce(empfaenger, mid="<b2@x>"):
    m = EmailMessage()
    m["From"], m["Subject"], m["Message-ID"], m["Date"] = "postmaster@gmx.net", "Undelivered", mid, "Wed, 02 Dec 2026 11:00:00 +0100"
    m.set_content(f"Delivery to {empfaenger} failed permanently: 550 5.2.2 mailbox full. Sent by moin@hsvinside.de")
    return {"roh": m.as_bytes()}


class TestZustellung(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.st = OfcStore(Path(self.tmp.name) / "fanclub")
        self.st.erfassen("ofc_verzeichnis", {"id": "P1", "status": "mitglied", "nummer": "0001", "vorname": "A", "email": "Alt@Example.org"})
        self.st.erfassen("ofc_verzeichnis", {"id": "P2", "status": "anfrage", "vorname": "B", "email": "voll@example.org"})

    def tearDown(self):
        self.tmp.cleanup()

    def test_lesen(self):
        self.assertEqual([(x["empfaenger"], x["code"], x["grund"]) for x in oz.lesen(dsn("alt@example.org")["roh"])],
                         [("alt@example.org", "5.1.1", "Adresse existiert nicht")])
        self.assertEqual(oz.lesen(dsn("alt@example.org", "4.4.1", "delayed")["roh"]), [])          # nur Verzoegerung
        t = oz.lesen(text_bounce("voll@example.org")["roh"])
        self.assertEqual([(x["empfaenger"], x["grund"]) for x in t], [("voll@example.org", "Postfach voll")])   # eigene Adresse raus

    def test_markierung_und_ruecksetzen(self):
        r = oz.anwenden(self.st, [dsn("alt@example.org"), text_bounce("voll@example.org"), dsn("fremd@example.org", mid="<b3@k>")])
        self.assertEqual(r["neu"], 2)                                                              # fremde Adresse ignoriert
        self.assertEqual(oz.anwenden(self.st, [dsn("alt@example.org")])["neu"], 0)                 # nicht doppelt
        ps = oz.markieren([dict(p) for p in self.st.stand()["verzeichnis"].values()], oz.stand(self.st))
        self.assertEqual({p["id"]: (p["zustellung"] or {}).get("grund") for p in ps},
                         {"P1": "Adresse existiert nicht", "P2": "Postfach voll"})
        self.st.erfassen("ofc_verzeichnis", {"id": "P1", "email": "neu@example.org"})              # neue Adresse
        self.assertTrue(oz.wieder_ok(self.st, "P2")["ok"])
        ps = oz.markieren([dict(p) for p in self.st.stand()["verzeichnis"].values()], oz.stand(self.st))
        self.assertEqual([p["zustellung"] for p in ps], [None, None])
        self.assertNotIn("could not be delivered", self.st.pfad.read_text(encoding="utf-8"))       # kein Mailtext gespeichert


if __name__ == "__main__":
    unittest.main()
