"""OFC_NACHRICHTEN N0 (CEO-Go 2026-12-09): Bestandsaufnahme nur als Zahlen -- alle Ordner mit Gesendet (ohne Papierkorb,
Spam, Entwuerfe), nur Kopfzeilen, nur lesend, keine Adressen/Namen in der Antwort; Endpunkt nur CEO."""
import unittest
from unittest import mock

from orchestrator.governance.allinkl_mail import HsvInsideMail
from orchestrator.tests.test_angebote import ApiBasis
from orchestrator.tests.test_ofc import ENV


def _kopf(von, an, mid, datum="Tue, 8 Dec 2026 09:00:00 +0000"):
    return f"From: {von}\r\nTo: {an}\r\nMessage-ID: <{mid}>\r\nDate: {datum}\r\n\r\n".encode()


class Imap:
    ORDNER = {
        "INBOX": [_kopf("Anna <anna@example.org>", "moin@hsvinside.de", "1"), _kopf("PayPal <service@paypal.de>", "moin@hsvinside.de", "2"),
                  _kopf("bert@example.org", "moin@hsvinside.de", "3", "Mon, 1 Jun 2025 10:00:00 +0000"),
                  _kopf("fremd@other.org", "moin@hsvinside.de, anna@example.org", "7")],          # fremde Mail, Mitglied nur in Kopie
        "Gesendet": [_kopf("HSVInside <moin@hsvinside.de>", "anna@example.org", "4"), _kopf("moin@hsvinside.de", "fremd@example.org", "5")],
        "Papierkorb": [_kopf("anna@example.org", "moin@hsvinside.de", "6")],
        "Ablage-alt": [_kopf("anna@example.org", "moin@hsvinside.de", "8")],                  # Papierkorb nur am Merkmal \\Trash
        "LUNA/PayPal/2026": [_kopf("Anna <anna@example.org>", "moin@hsvinside.de", "1")],      # gleiche Mail doppelt
    }

    def __init__(self, p):
        self.p, self.akt = p, None

    def login(self, *a):
        pass

    def list(self):
        return "OK", [b'(\\HasNoChildren) "/" INBOX', b'(\\HasNoChildren \\Sent) "/" Gesendet', b'(\\HasNoChildren \\Trash) "/" Papierkorb', b'(\\HasNoChildren \\Trash) "/" Ablage-alt',
                      b'(\\HasNoChildren) "/" "LUNA/PayPal/2026"']

    def select(self, ordner, readonly=False):
        self.p.append(("select", ordner, readonly))
        self.akt = next(k for k in self.ORDNER if ordner.strip('"').endswith(k.split("/")[-1]) or ordner == k)
        return "OK", [b"1"]

    def uid(self, befehl, *args):
        self.p.append((befehl,) + args)
        mails = self.ORDNER[self.akt]
        if befehl == "SEARCH":
            return "OK", [b" ".join(str(n + 1).encode() for n in range(len(mails)))]
        return "OK", [(b"x", m) for m in mails]

    def logout(self):
        pass


class TestZaehlung(unittest.TestCase):
    def test_nur_zahlen_nur_kopf(self):
        p = []
        pf = HsvInsideMail(ENV, imap_fabrik=lambda: Imap(p))
        z = pf.kopf_zaehlung({"anna@example.org", "bert@example.org", "carl@example.org"})
        self.assertEqual((z["rein"], z["raus"], z["personen_rein"], z["personen_raus"], z["personen"]), (2, 1, 2, 1, 2))
        self.assertEqual(z["jahre"], {"2026": 2, "2025": 1})
        self.assertEqual(z["mails_gesamt"], 6)                                             # Papierkorb nicht, Dublette einmal
        self.assertNotIn("Papierkorb", [x[1] for x in p if x[0] == "select"])
        self.assertTrue(all(x[2] is True for x in p if x[0] == "select"))                   # nur lesend
        abrufe = [x for x in p if x[0] == "FETCH"]
        self.assertTrue(abrufe and all("HEADER.FIELDS (FROM TO CC DATE MESSAGE-ID)" in x[2] for x in abrufe))   # nie Inhalt
        self.assertNotIn("example.org", repr(z))                                            # keine Adressen in der Antwort


class TestApi(ApiBasis):
    def test_nur_ceo(self):
        with mock.patch.object(self.w, "_ceo_user", return_value={"role": "team", "allowed_modules": ["finanzen"]}):
            self.assertEqual(self.c.get("/api/ofc/nachrichten/bestand").status_code, 403)


if __name__ == "__main__":
    unittest.main()
