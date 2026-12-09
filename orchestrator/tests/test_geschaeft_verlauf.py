"""Chat-Verlauf im Geschaeftsbereich (CEO 2026-12-09): Mails der Firmenakte als Chat -- Richtung ueber eigene Adressen/Domain,
weitergeleitete Mails ab dem Original, Anhaenge ohne PDF-Ansicht/.eml, Filter je Ansprechpartner, aelteste zuerst."""
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path

from orchestrator.core import geschaeft_verlauf as gv

EIGENE = ["nils@hanserautisch.de", "luna@hanserautisch.de", "hanserautisch@gmail.com"]


class Bh:
    def __init__(self):
        self.dir = Path(tempfile.mkdtemp())


def _eml(von, an, betreff, text, datum):
    m = EmailMessage()
    m["From"], m["To"], m["Subject"], m["Date"] = von, an, betreff, datum
    m.set_content(text)
    return m.as_bytes()


def _doc(bh, did, roh, *, titel, datum, ap="", anh=()):
    (bh.dir / f"{did}.eml").write_bytes(roh)
    (bh.dir / f"{did}.pdf").write_bytes(b"%PDF")
    dateien = [{"pfad": f"{did}.pdf", "name": "Mail.pdf"}] + [{"pfad": n, "name": n} for n in anh] + [{"pfad": f"{did}.eml", "name": "Mail.eml"}]
    return {"id": did, "art": "mail", "titel": titel, "datum": datum, "mail_von": "", "dateien": dateien, "ansprechpartner": ap}


class TestVerlauf(unittest.TestCase):
    def setUp(self):
        self.bh = Bh()
        self.docs = [
            _doc(self.bh, "D-2", _eml("Nils <nils@hanserautisch.de>", "anna@marke.de", "Re: Angebot", "Moin Anna, anbei das Angebot.",
                                      "Tue, 2 Dec 2026 10:00:00 +0100"), titel="Angebot", datum="2026-12-02", ap="AP1", anh=["Angebot.pdf"]),
            _doc(self.bh, "D-1", _eml("Anna <anna@marke.de>", "nils@hanserautisch.de", "Angebot?", "Hallo Nils, schickst du ein Angebot?",
                                      "Mon, 1 Dec 2026 09:30:00 +0100"), titel="Angebot?", datum="2026-12-01", ap="AP1"),
            _doc(self.bh, "D-3", _eml("Bert <bert@marke.de>", "luna@hanserautisch.de", "Rechnung", "Rechnung erhalten, danke.",
                                      "Wed, 3 Dec 2026 08:00:00 +0100"), titel="Rechnung", datum="2026-12-03", ap="AP2"),
            {"id": "D-9", "art": "vertrag", "titel": "Vertrag", "datum": "2026-11-01", "dateien": []},
        ]

    def test_1_richtung_reihenfolge_text(self):
        v = gv.verlauf(self.bh, self.docs, EIGENE)
        self.assertEqual([n["id"] for n in v["nachrichten"]], ["D-1", "D-2", "D-3"])          # aelteste zuerst, kein Vertrag
        self.assertEqual([n["richtung"] for n in v["nachrichten"]], ["rein", "raus", "rein"])
        self.assertEqual((v["zahl"], v["rein"], v["raus"]), (3, 2, 1))
        self.assertIn("schickst du ein Angebot?", v["nachrichten"][0]["text"])
        self.assertEqual(v["nachrichten"][0]["datum"][:16], "2026-12-01T09:30")
        self.assertEqual(v["nachrichten"][1]["an"], ["anna@marke.de"])

    def test_2_anhaenge_ohne_pdf_und_eml(self):
        n = gv.verlauf(self.bh, self.docs, EIGENE)["nachrichten"][1]
        self.assertEqual(n["anhaenge"], [{"name": "Angebot.pdf", "url": "/api/crm/akte/D-2/datei?i=1"}])
        self.assertEqual(n["ansicht"], "/api/crm/akte/D-2/datei")

    def test_3_nur_ansprechpartner(self):
        self.assertEqual([n["id"] for n in gv.verlauf(self.bh, self.docs, EIGENE, ap="ap1")["nachrichten"]], ["D-1", "D-2"])

    def test_4_eigene_domain_aber_kein_freemail(self):
        self.assertTrue(gv._eigen("info@hanserautisch.de", EIGENE))
        self.assertTrue(gv._eigen("hanserautisch@gmail.com", EIGENE))
        self.assertFalse(gv._eigen("fremd@gmail.com", EIGENE))                                 # Freemail-Domain zaehlt nicht

    def test_5_weitergeleitet_ab_original(self):
        roh = _eml("nils@hanserautisch.de", "luna@hanserautisch.de", "WG: Kooperation",
                   "bitte ablegen\n\n---------- Forwarded message ---------\nVon: Carla <carla@brand.de>\nDate: Thu, 4 Dec 2026 12:00\n"
                   "Subject: Kooperation\nTo: <nils@hanserautisch.de>\n\nHallo, wollen wir zusammenarbeiten?",
                   "Thu, 4 Dec 2026 13:00:00 +0100")
        d = _doc(self.bh, "D-4", roh, titel="Kooperation", datum="2026-12-04")
        n = gv.verlauf(self.bh, [d], EIGENE)["nachrichten"][0]
        self.assertEqual((n["richtung"], n["von"]), ("rein", ["carla@brand.de"]))
        self.assertIn("wollen wir zusammenarbeiten?", n["text"])
        self.assertNotIn("bitte ablegen", n["text"])


class TestOberflaeche(unittest.TestCase):
    def test_chat_im_geschaeftsbereich(self):
        js = (Path(__file__).resolve().parents[1] / "channels" / "web" / "static" / "app-v2.js").read_text(encoding="utf-8")
        km = js.split("async function kmVerlauf(")[1].split("\n}\n")[0]
        self.assertIn("/mails/verlauf?ap=", km)
        self.assertIn('class="v2-nv-liste"', km)
        self.assertIn("if (mails.length) fkMailsChat(nr, box);", js)
        self.assertIn('<a href="${esc(n.ansicht)}" target="_blank" rel="noopener">📄 Original</a>', js)
        self.assertIn("function nvListe(ziel, daten, suche)", js)


if __name__ == "__main__":
    unittest.main()
