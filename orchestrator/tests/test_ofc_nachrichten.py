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


# -- N0b: zweites Postfach nils@hsvinside.de ---------------------------------------------------------------------------
from orchestrator.governance.allinkl_mail import HsvInsideNilsMail  # noqa: E402

NILS = {"HSVINSIDE_IMAP_HOST": "w0.kasserver.com", "HSVINSIDE_NILS_MAIL_USER": "nils@hsvinside.de", "HSVINSIDE_NILS_MAIL_PASSWORT": "x" * 12,
        "HSVINSIDE_MAIL_USER": "moin@hsvinside.de", "HSVINSIDE_MAIL_PASSWORT": "y" * 12}


class TestNils(unittest.TestCase):
    def test_1_eigener_zugang_und_fehlend(self):
        pf = HsvInsideNilsMail(NILS, imap_fabrik=lambda: Imap([]))
        self.assertEqual((pf.user, pf.verfuegbar()), ("nils@hsvinside.de", True))
        ohne = HsvInsideNilsMail({"HSVINSIDE_IMAP_HOST": "w0.kasserver.com", "HSVINSIDE_MAIL_USER": "moin@hsvinside.de",
                                  "HSVINSIDE_MAIL_PASSWORT": "y" * 12})
        self.assertEqual((ohne.verfuegbar(), ohne.fehlend()), (False, ["HSVINSIDE_NILS_MAIL_USER", "HSVINSIDE_NILS_MAIL_PASSWORT"]))   # nie moin@ benutzen
        self.assertFalse(HsvInsideNilsMail(NILS | {"OFC_NACHRICHTEN_NILS": "0"}).verfuegbar())                   # abschaltbar

    def test_2_nie_senden_nie_verschieben(self):
        p = []
        pf = HsvInsideNilsMail(NILS, imap_fabrik=lambda: Imap(p))
        r = pf.mail_senden("a@example.org", "B", "T", bestaetigt=True, ofc_freigabe=True)
        self.assertEqual((r["ok"], r["hinweis"]), (False, "Aus nils@hsvinside.de sendet LUNA nie."))
        self.assertFalse(pf._mailversand_an)                                                 # zweite Sperre
        self.assertFalse(pf.ablegen([{"message_id": "<a@x>", "ziel": ["LUNA", "X", "2026"]}], ofc_freigabe=True)["ok"])
        self.assertEqual((pf.posteingang(), pf.dmarc_berichte(), pf.rueckmeldungen()), ([], [], []))
        self.assertEqual(p, [])                                                              # nichts am Server getan

    def test_3_zaehlen_geht(self):
        z = HsvInsideNilsMail(NILS, imap_fabrik=lambda: Imap([])).kopf_zaehlung({"anna@example.org"})
        self.assertEqual((z["ok"], z["rein"], z["raus"]), (True, 1, 1))


class TestNilsApi(ApiBasis):
    def test_pruefen_und_bestand(self):
        with mock.patch.object(self.w, "_google_secrets", return_value={"HSVINSIDE_IMAP_HOST": "w0.kasserver.com"}):
            r = self.c.get("/api/ofc/nachrichten/pruefen?postfach=nils").json()
            self.assertEqual((r["ok"], r["fehlend"]), (False, ["HSVINSIDE_NILS_MAIL_USER", "HSVINSIDE_NILS_MAIL_PASSWORT"]))
            b = self.c.get("/api/ofc/nachrichten/bestand?postfach=nils").json()
            self.assertFalse(b["ok"])
            self.assertIn("nils@hsvinside.de ist nicht eingerichtet", b["hinweis"])
        with mock.patch.object(self.w, "_ceo_user", return_value={"role": "team", "allowed_modules": ["finanzen"]}):
            self.assertEqual(self.c.get("/api/ofc/nachrichten/pruefen?postfach=nils").status_code, 403)
