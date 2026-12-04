"""UNTERLAGEN U3 (CEO-Go 2026-12-04): Art/Richtung/Ausblenden je Datei korrigieren (letzte Korrektur je Feld gilt, nichts
wird geloescht) und Anhaenge alter Akten-Mails aus der gespeicherten `.eml` nachholen (Trockenlauf, idempotent, keine
eingebetteten Signaturbilder). Nachgebaute Daten."""
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path

from orchestrator.core.buchhaltung import Buchhaltung
from orchestrator.core.firmenakte import Firmenakte
from orchestrator.core.kunden import KundenStore
from orchestrator.core.suche import suchen
from orchestrator.core.unterlagen import korrekturen, korrigieren, nachhol_plan, nachholen, unterlagen
from orchestrator.tests.test_angebote import ApiBasis
from orchestrator.tests.test_beleg_art import ENTWURF, ZERTIFIKAT
from orchestrator.tests.test_eingangsbelege import _pdf

EIGENE = ["moin@hanserautisch.de"]


def _alte_mail():
    m = EmailMessage()
    m["From"], m["Subject"] = "Anna <info@muster-textil.example>", "Muster Strandtuch"
    m.set_content("Hallo, anbei die Muster.")
    m.add_alternative('<p>Hallo</p><img src="cid:logo">', subtype="html")
    m.get_payload()[1].add_related(b"\x89PNG" + b"0" * 500, maintype="image", subtype="png", cid="<logo>", filename="logo.png", disposition="inline")
    m.add_attachment(_pdf(ENTWURF), maintype="application", subtype="pdf", filename="Entwurf_1.pdf")
    m.add_attachment(_pdf(ZERTIFIKAT), maintype="application", subtype="pdf", filename="Zertifikat.pdf")
    return m.as_bytes()


class Basis(unittest.TestCase):
    def setUp(self):
        self.bh = Buchhaltung(Path(tempfile.mkdtemp()) / "buchhaltung")
        self.ks = KundenStore(self.bh)
        self.k = self.ks.firma_anlegen({"name": "Muster Textil GmbH", "rechnungsmail": "info@muster-textil.example"})["nummer"]
        self.akte = Firmenakte(self.bh, self.ks)
        roh = _alte_mail()                                  # Ablage wie vor dem 2026-12-03: nur Mail-PDF und .eml
        dateien = [self.akte._datei(_pdf("Mail Muster"), "Mail-Muster.pdf", 2026, "alt1", "test"),
                   self.akte._datei(roh, "Mail-Muster.eml", 2026, "alt1", "test")]
        self.bh.erfassen("akte_dokument", {"id": "D-alt1", "titel": "Muster Strandtuch", "art": "mail", "datum": "2026-10-01",
                                           "quelle": "mail", "mail_id": "alt1", "mail_von": "info@muster-textil.example",
                                           "dateien": dateien, "firma": self.k}, von="test")

    def liste(self):
        return unterlagen(self.akte.akte(self.k), basis=self.bh.dir, eigene=EIGENE, korr=korrekturen(self.bh.eintraege()))


class Nachholen(Basis):
    def test_trockenlauf_dann_ablegen_ohne_signaturbild_idempotent(self):
        self.assertEqual([x["name"] for x in self.liste()["erhalten"]], [])
        plan = nachhol_plan(self.bh)
        self.assertEqual([(p["id"], p["firma"], p["neu"]) for p in plan], [("D-alt1", self.k, ["Entwurf_1.pdf", "Zertifikat.pdf"])])
        self.assertEqual(len(plan[0]["sha256"]), 2)
        self.assertEqual(len([e for e in self.bh.eintraege() if e["typ"] == "akte_anhaenge"]), 0)     # Trockenlauf schreibt nichts
        self.assertEqual(nachholen(self.akte), [{"id": "D-alt1", "firma": self.k, "abgelegt": ["Entwurf_1.pdf", "Zertifikat.pdf"]}])
        self.assertEqual(sorted((x["name"], x["art"]) for x in self.liste()["erhalten"]),
                         [("Entwurf_1.pdf", "entwurf"), ("Zertifikat.pdf", "zertifikat")])
        self.assertEqual(nachhol_plan(self.bh), [])
        self.assertEqual(nachholen(self.akte), [])                                                   # zweiter Lauf: nichts

    def test_gleiche_datei_aus_zwei_mails_nur_einmal(self):
        roh = _alte_mail()
        dateien = [self.akte._datei(_pdf("Mail 2"), "Mail-Muster2.pdf", 2026, "alt2", "test"),
                   self.akte._datei(roh + b"\n", "Mail-Muster2.eml", 2026, "alt2", "test")]
        self.bh.erfassen("akte_dokument", {"id": "D-alt2", "titel": "WG: Muster Strandtuch", "art": "mail", "datum": "2026-10-05",
                                           "quelle": "mail", "mail_id": "alt2", "mail_von": "info@muster-textil.example",
                                           "dateien": dateien, "firma": self.k}, von="test")
        plan = nachhol_plan(self.bh)
        self.assertEqual([(p["id"], p["neu"]) for p in plan], [("D-alt2", ["Entwurf_1.pdf", "Zertifikat.pdf"])])  # neueste Mail
        nachholen(self.akte)
        self.assertEqual(sorted(x["name"] for x in self.liste()["erhalten"]), ["Entwurf_1.pdf", "Zertifikat.pdf"])


class Korrektur(Basis):
    def setUp(self):
        super().setUp()
        nachholen(self.akte)
        self.ent = next(x for x in self.liste()["erhalten"] if x["name"] == "Entwurf_1.pdf")

    def test_art_richtung_und_letzte_gilt(self):
        korrigieren(self.bh, "D-alt1", self.ent["i"], art="angebot", von="test")
        korrigieren(self.bh, "D-alt1", self.ent["i"], richtung="gesendet", von="test")
        l = self.liste()
        x = next(y for y in l["gesendet"] if y["name"] == "Entwurf_1.pdf")
        self.assertEqual((x["art"], x["korrigiert"]), ("angebot", True))                       # Art bleibt, Richtung neu
        korrigieren(self.bh, "D-alt1", self.ent["i"], art="vertrag", von="test")
        self.assertEqual(next(y for y in self.liste()["gesendet"] if y["name"] == "Entwurf_1.pdf")["art"], "vertrag")

    def test_ausblenden_und_einblenden_auch_in_der_suche(self):
        korrigieren(self.bh, "D-alt1", self.ent["i"], ausgeblendet=True, von="test")
        l = self.liste()
        self.assertEqual([x["name"] for x in l["ausgeblendet"]], ["Entwurf_1.pdf"])
        self.assertNotIn("Entwurf_1.pdf", [x["name"] for x in l["erhalten"]])
        g = {x["id"]: x for x in suchen(self.bh, self.ks, "Entwurf_1")["gruppen"]}
        self.assertNotIn("unterlagen", g)
        korrigieren(self.bh, "D-alt1", self.ent["i"], ausgeblendet=False, von="test")
        self.assertIn("Entwurf_1.pdf", [x["name"] for x in self.liste()["erhalten"]])

    def test_ungueltig(self):
        with self.assertRaises(ValueError):
            korrigieren(self.bh, "D-alt1", self.ent["i"], art="offen")
        with self.assertRaises(ValueError):
            korrigieren(self.bh, "D-alt1", 0, art="angebot")                                    # Mail-PDF ist keine Unterlage
        with self.assertRaises(ValueError):
            korrigieren(self.bh, "D-alt1", self.ent["i"])
        with self.assertRaises(KeyError):
            korrigieren(self.bh, "D-gibtsnicht", 1, art="angebot")


class Api(ApiBasis):
    def test_endpunkte(self):
        self.assertEqual(self.c.get("/api/crm/akte/nachholen").json(), {"plan": [], "mails": 0, "dateien": 0})
        self.assertFalse(self.c.post("/api/crm/akte/nachholen", json={}).json()["ok"])
        self.assertTrue(self.c.post("/api/crm/akte/nachholen", json={"bestaetigt": True}).json()["ok"])
        self.assertEqual(self.c.post("/api/crm/akte/D-gibtsnicht/unterlage", json={"i": 1, "art": "angebot"}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
