"""NILS_MAIL_ABGLEICH (CEO-Go 2026-12-02, Weg A): Posteingang + Gesendet von nils@ -> Firmenakte, nur Geschaeftsmails.
Private und unbekannte Mails werden nie heruntergeladen (nur Kopfzeilen From/To/Cc), alles nur lesend; jede Mail nur einmal,
von LUNA gesendete Mails nicht doppelt; Trockenlauf legt nichts ab; abschaltbar."""
import unittest
from email.message import EmailMessage

from orchestrator.core.mail_antworten import schluessel
from orchestrator.core.nils_abgleich import abgleich, lauf, partner_pruefer
from orchestrator.governance.allinkl_mail import NilsMail
from orchestrator.tests.test_allinkl_mail import ENV
from orchestrator.tests.test_angebote import _stores

NILS = {"NILS_MAIL_USER": "nils@hanserautisch.de", "NILS_MAIL_PASSWORT": "nils-pruefwert-123",
        "NILS_GESENDET_ORDNER": "Gesendet"}
EIGENE = ["luna@hanserautisch.de", "hanserautisch@gmail.com", "hsvnils@icloud.com"]


def _mail(von, an, betreff, mid, text="Inhalt"):
    m = EmailMessage()
    m["From"], m["To"], m["Subject"], m["Message-ID"] = von, an, betreff, mid
    m["Date"] = "Wed, 02 Dec 2026 10:00:00 +0100"
    m.set_content(text)
    return m.as_bytes()


ORDNER = {
    "INBOX": {"1": _mail("Anna Muster <anna@brandx.de>", "nils@hanserautisch.de", "Kooperation", "<m1@brandx.de>"),
              "2": _mail("freund@gmail.com", "nils@hanserautisch.de", "Grillen am Samstag", "<m2@gmail.com>", "PRIVAT"),
              "3": _mail("info@unbekannt.de", "nils@hanserautisch.de", "Newsletter", "<m3@unbekannt.de>", "PRIVAT"),
              "4": _mail("buchhaltung@brandx.de", "nils@hanserautisch.de", "Rueckfrage", "<m4@brandx.de>"),
              "8": _mail("luna@hanserautisch.de", "nils@hanserautisch.de", "Intern", "<m8@hanserautisch.de>", "PRIVAT")},
    "Gesendet": {"5": _mail("nils@hanserautisch.de", "rechnung@brandx.de", "Angebot folgt", "<m5@hanserautisch.de>"),
                 "6": _mail("nils@hanserautisch.de", "mama@web.de", "Weihnachten", "<m6@hanserautisch.de>", "PRIVAT"),
                 "7": _mail("nils@hanserautisch.de", "anna@brandx.de", "Von LUNA", "<luna-" + "a" * 24 + "@hanserautisch.de>")},
}


class FakeIMAP:
    def __init__(self, p):
        self.p, self.ordner = p, None

    def login(self, user, pw):
        self.p.append(("login", user))

    def select(self, ordner, readonly=False):
        self.p.append(("select", ordner, readonly))
        self.ordner = ordner
        return ("OK", [b"1"]) if ordner in ORDNER else ("NO", [b""])

    def uid(self, befehl, *args):
        self.p.append(("uid", befehl, self.ordner) + tuple(a.decode() if isinstance(a, bytes) else a for a in args))
        mails = ORDNER[self.ordner]
        if befehl == "SEARCH":
            return "OK", [" ".join(mails).encode()]
        uid = args[0].decode() if isinstance(args[0], bytes) else args[0]
        roh = mails[uid]
        if "HEADER.FIELDS" in args[1]:
            kopf = b"".join(z for z in roh.split(b"\n\n", 1)[0].splitlines(keepends=True)
                            if z.split(b":", 1)[0].lower() in (b"from", b"to", b"cc"))
            return "OK", [(b"x", kopf)]
        return "OK", [(b"x", roh)]

    def logout(self):
        pass


def _postfach(p, env=None):
    return NilsMail(ENV | NILS | (env or {}), imap_fabrik=lambda: FakeIMAP(p))


class TestNilsAbgleich(unittest.TestCase):
    def setUp(self):
        self.bh, self.ks, _, self.k, self.ap = _stores()
        self.p = []

    def _voll_geladen(self):
        return sorted((x[2], x[3]) for x in self.p if x[:2] == ("uid", "FETCH") and x[4] == "(BODY.PEEK[])")

    def test_1_private_mails_nie_geladen(self):
        ist = partner_pruefer([self.ks.firma(self.k)], EIGENE + ["nils@hanserautisch.de"])
        out = _postfach(self.p).geschaeftsmails(tage=14, ist_partner=ist)
        self.assertEqual(self._voll_geladen(), [("Gesendet", "5"), ("Gesendet", "7"), ("INBOX", "1"), ("INBOX", "4")])
        self.assertFalse(any(b"PRIVAT" in x["roh"] for x in out))
        self.assertEqual({x["richtung"] for x in out}, {"ein", "aus"})
        self.assertIn(("select", "INBOX", True), self.p)
        self.assertIn(("select", "Gesendet", True), self.p)
        self.assertFalse(any(x[1] in ("STORE", "COPY", "MOVE", "EXPUNGE") for x in self.p if x[0] == "uid"))
        self.assertEqual(self.p[0], ("login", "nils@hanserautisch.de"))

    def test_2_ablage_in_akte_einmalig(self):
        r = abgleich(self.bh, self.ks, _postfach(self.p), eigene=EIGENE)
        self.assertEqual(r["tage"], 30)                                                         # Erstlauf
        self.assertEqual(sorted((x["richtung"], x["betreff"], x["ablage"], x["firma"]) for x in r["neu"]),
                         [("aus", "Angebot folgt", "akte", self.k), ("ein", "Kooperation", "akte", self.k),
                          ("ein", "Rueckfrage", "akte", self.k)])
        docs = [e["daten"] for e in self.bh.eintraege() if e["typ"] == "akte_dokument"]
        self.assertEqual(len(docs), 3)
        self.assertEqual({d["firma"] for d in docs}, {self.k})
        anna = next(d for d in docs if d["titel"] == "Kooperation")
        self.assertEqual(anna.get("ansprechpartner"), self.ap)                                  # Verlauf am Ansprechpartner
        r2 = abgleich(self.bh, self.ks, _postfach(self.p), eigene=EIGENE)
        self.assertEqual((r2["tage"], r2["neu"]), (14, []))                                     # nichts doppelt

    def test_3_trockenlauf_legt_nichts_ab(self):
        r = abgleich(self.bh, self.ks, _postfach(self.p), eigene=EIGENE, trocken=True)
        self.assertEqual(len(r["neu"]), 3)
        self.assertTrue(all(x["ablage"] == "trocken" for x in r["neu"]))
        self.assertFalse(any(e["typ"] in ("akte_dokument", "akte_mail_offen") for e in self.bh.eintraege()))

    def test_4_k5_antwort_nicht_doppelt(self):
        self.bh.erfassen("mail_antwort", {"id": schluessel("<m1@brandx.de>", b""), "nummer": self.k}, von="test")
        r = abgleich(self.bh, self.ks, _postfach(self.p), eigene=EIGENE)
        self.assertNotIn("Kooperation", [x["betreff"] for x in r["neu"]])
        self.assertEqual(len(r["neu"]), 2)

    def test_5_eigene_und_schalter(self):
        ist = partner_pruefer([self.ks.firma(self.k)], EIGENE)
        self.assertTrue(ist("Anna@BrandX.de"))
        self.assertFalse(ist("luna@hanserautisch.de"))
        self.assertFalse(ist("kollege@hanserautisch.de"))                                       # eigene Domain
        self.assertFalse(ist("freund@gmail.com"))
        r = lauf(self.bh, self.ks, _postfach(self.p), eigene=EIGENE, env={"NILS_MAIL_ABGLEICH": "0"})
        self.assertFalse(r["ok"])
        self.assertEqual(self.p, [])                                                            # abgeschaltet: kein Login
        self.assertTrue(lauf(self.bh, self.ks, _postfach(self.p), eigene=EIGENE, env={})["ok"])

    def test_6_bf106_mail_ohne_cc_in_die_akte(self):
        """BF-106: ohne Cc und Reply-To lieferte `getaddresses` (Python 3.12, strenger Modus) nur ('', '')."""
        from orchestrator.core.firmenakte import Firmenakte
        r = Firmenakte(self.bh, self.ks).mail_aufnehmen(ORDNER["INBOX"]["1"], "x1", eigene=EIGENE, weitergeleitet=False)
        self.assertEqual(r["firma"], self.k)


if __name__ == "__main__":
    unittest.main()
