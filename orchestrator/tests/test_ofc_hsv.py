"""OFC_PORTAL MP9: HSV-OFC-Seite (regelbasiert), HSV-Mails (Bewerbung/Zusage/Absage), Uebersicht, To-do bei neuem Link,
taeglicher Lauf. Erfundene Seite und Mails (Aufbau wie die echte Seite am 2026-12-01, Links erfunden)."""
import tempfile
import unittest
from datetime import date, datetime
from email.message import EmailMessage
from pathlib import Path

from orchestrator.core import ofc_hsv as oh
from orchestrator.core.ofc_store import OfcStore

SEITE = """<html><body><div class="hsv-rte"><p>Bitte beachtet: first come, first serve.</p>
<p style="text-align: left;">12. Spieltag | Auswärtsspiel gegen den 1. FC Union Berlin | 04.12.-06.12.26* | <br><strong><span>Keine OFC-Bewerbungen möglich</span></strong></p>
<p style="text-align: left;">13. Spieltag | Heimspiel gegen den FC Schalke 04 | 11.12.-13.12.26* | <br><strong><span>Bewerbungsfrist abgelaufen</span></strong></p>
<p style="text-align: left;">15. Spieltag | Heimspiel gegen Bayer 04 Leverkusen | 30.12.-02.01.27* |<br><strong>Bewerbungsfrist abgelaufen</strong></p>
<p style="text-align: left;">22. Spieltag | Heimspiel gegen die TSG 1899 Hoffenheim | 19.02.-21.02.27* |<br><a href="https://umfrage.hsv.de/umfrage/1/test-a" target="_self"><strong>Zum Bewerbungsformular</strong></a> | <strong><span>Bewerbungsfrist: 15.12.2026 (23.59 Uhr)</span></strong></p>
<p style="text-align: left;">23. Spieltag | Auswärtsspiel gegen den VfB Stuttgart | 26.02.-28.02.27* |<br><a href="https://boese.example/x"><strong>Zum Bewerbungsformular</strong></a> | Bewerbungsfrist: 22.12.2026 (23.59 Uhr)</p>
</div></body></html>"""


def mail(betreff, text, von="ofc@hsv.de", datum="Mon, 01 Dec 2026 10:00:00 +0100", mid="<a@hsv.de>", pdf=False):
    m = EmailMessage()
    m["From"], m["Subject"], m["Date"], m["Message-ID"] = von, betreff, datum, mid
    m.set_content(text)
    if pdf:
        m.add_attachment(b"%PDF-", maintype="application", subtype="pdf", filename="262236181415-1.pdf")
    return {"roh": m.as_bytes()}


class FakeNetz:
    def __init__(self, html=SEITE, fehler=False):
        self.html, self.fehler, self.aufrufe = html, fehler, []

    def seite(self, url, **kw):
        self.aufrufe.append(url)
        if self.fehler:
            raise RuntimeError("nicht erreichbar")
        return self.html


class FakePf:
    def __init__(self, mails):
        self.mails = mails

    def verfuegbar(self):
        return True

    def posteingang(self, **kw):
        assert set(kw.get("nur")) <= {"hsv.de", "service.hsv.de"}
        return self.mails


class _H(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.st = OfcStore(Path(self.tmp.name) / "fanclub")
        self.todos = []

    def tearDown(self):
        self.tmp.cleanup()

    def aufgabe(self, titel, faellig, notiz):
        self.todos.append((titel, faellig, notiz))


class TestSeite(_H):
    def test_lesen(self):
        e = {x["kennung"]: x for x in oh.seite_lesen(SEITE)}
        self.assertEqual(sorted(e, key=int), ["12", "13", "15", "22", "23"])
        self.assertEqual((e["12"]["status"], e["12"]["heim"], e["12"]["gegner"]), ("keine", False, "1. FC Union Berlin"))
        self.assertEqual((e["13"]["status"], e["13"]["von"], e["13"]["bis"]), ("abgelaufen", "2026-12-11", "2026-12-13"))
        self.assertEqual((e["15"]["von"], e["15"]["bis"]), ("2026-12-30", "2027-01-02"))          # ueber den Jahreswechsel
        self.assertEqual((e["22"]["status"], e["22"]["link"], e["22"]["frist"], e["22"]["gegner"]),
                         ("offen", "https://umfrage.hsv.de/umfrage/1/test-a", "2026-12-15T23:59", "TSG 1899 Hoffenheim"))
        self.assertEqual((e["23"]["status"], e["23"]["link"]), ("unbekannt", ""))                # fremder Link nie uebernommen

    def test_neuer_link_gibt_todo_einmal(self):
        n = oh.angebote_anwenden(self.st, oh.seite_lesen(SEITE), heute=date(2026, 12, 1), aufgabe=self.aufgabe)
        self.assertEqual((n["neu"], n["todo"]), (5, 1))
        titel, faellig, notiz = self.todos[0]
        self.assertIn("22. Spieltag (Heimspiel gegen TSG 1899 Hoffenheim)", titel)
        self.assertEqual(faellig, "2026-12-14")
        self.assertIn("https://umfrage.hsv.de/umfrage/1/test-a", notiz)
        n = oh.angebote_anwenden(self.st, oh.seite_lesen(SEITE), heute=date(2026, 12, 2), aufgabe=self.aufgabe)
        self.assertEqual((n["neu"], n["geaendert"], n["todo"]), (0, 0, 0))                      # Gegenprobe: nichts doppelt
        neu = SEITE.replace("Keine OFC-Bewerbungen möglich", "Bewerbungsfrist abgelaufen")
        self.assertEqual(oh.angebote_anwenden(self.st, oh.seite_lesen(neu), heute=date(2026, 12, 2))["geaendert"], 1)


class TestMails(_H):
    BEW = mail("OFC-Kartenbewerbung 22. Spieltag", "Vielen Dank, deine Bewerbung ist eingegangen.\nAnzahl Tickets: 14\nFanclub HSVInside")
    ZUS = mail("Zusage OFC-Vorverkaufsrecht", "Moin, euer Fanclub erhält für das Heimspiel am 20.02.2027 ein Vorverkaufsrecht über "
               "12 Tickets. Ihr könnt ab dem 05.01.2027 bis zum 08.01.2027 buchen.", mid="<b@hsv.de>")
    ABS = mail("Info OFC 23. Spieltag", "Leider können wir eurem Fanclub keine Tickets zuteilen.", mid="<c@hsv.de>")
    TICKET = mail("Deine Tickets", "Fanclub OFC Tickets", pdf=True, mid="<d@hsv.de>")
    NEWS = mail("Newsletter", "Neues aus dem Volkspark", von="news@news.hsv.de", mid="<e@news.hsv.de>")
    FREMD = mail("OFC Bewerbung", "Bewerbung eingegangen 22. Spieltag", von="x@boese.example", mid="<f@x>")

    def test_erkennen(self):
        b, z, a = (oh.mail_lesen(x["roh"]) for x in (self.BEW, self.ZUS, self.ABS))
        self.assertEqual((b["art"], b["kennung"], b["anzahl"]), ("bewerbung", "22", 14))
        self.assertEqual((z["art"], z["kennung"], z["anzahl"], z["bestell_ab"], z["bestell_bis"]),
                         ("zusage", "22", 12, "2027-01-05", "2027-01-08"))                     # Spieltag ueber das Datum
        self.assertEqual((a["art"], a["kennung"]), ("absage", "23"))
        self.assertIsNone(oh.mail_lesen(self.TICKET["roh"]))                                   # Ticketmail macht O3
        self.assertIsNone(oh.mail_lesen(self.NEWS["roh"]))
        self.assertIsNone(oh.mail_lesen(self.FREMD["roh"]))

    def test_uebersicht_und_hand(self):
        oh.angebote_anwenden(self.st, oh.seite_lesen(SEITE), heute=date(2026, 12, 1))
        u = {x["kennung"]: x for x in oh.uebersicht(self.st, date(2026, 12, 1))["spieltage"]}
        self.assertTrue(u["22"]["offen"])
        self.assertEqual(oh.offene_bewerbungen(self.st, date(2026, 12, 1)), 1)
        self.assertEqual(oh.offene_bewerbungen(self.st, date(2026, 12, 16)), 0)                # Frist vorbei
        self.assertEqual(oh.mails_anwenden(self.st, [self.BEW, self.ZUS, self.ABS, self.TICKET])["neu"], 3)
        self.assertEqual(oh.mails_anwenden(self.st, [self.BEW])["neu"], 0)                     # nicht doppelt
        u = {x["kennung"]: x for x in oh.uebersicht(self.st, date(2027, 1, 6))["spieltage"]}
        self.assertEqual((u["22"]["angefragt"]["anzahl"], u["22"]["zugesagt"]["anzahl"]), (14, 12))
        self.assertEqual(u["22"]["schritt"], "Zusage – jetzt im Bestellfenster bestellen")
        self.assertEqual(u["23"]["schritt"], "Absage vom HSV")
        self.assertFalse(oh.hand_setzen(self.st, "99", {"angefragt": 2})["ok"])
        self.assertFalse(oh.hand_setzen(self.st, "13", {"angefragt": "x"})["ok"])
        self.assertTrue(oh.hand_setzen(self.st, "13", {"angefragt": 8})["ok"])
        u = {x["kennung"]: x for x in oh.uebersicht(self.st, date(2026, 12, 1))["spieltage"]}
        self.assertEqual((u["13"]["angefragt"]["anzahl"], u["13"]["angefragt"]["quelle"]), (8, "hand"))
        oh.hand_setzen(self.st, "13", {"angefragt": 0})
        self.assertIsNone(oh.uebersicht(self.st, date(2026, 12, 1))["spieltage"][1]["angefragt"])


class TestEchteMuster(_H):
    """Live 2026-12-01: Betreffzeilen wie im Postfach moin@ (Inhalt erfunden)."""
    def m(self, betreff, text="Moin, euer Fanclub HSVInside. Anzahl Tickets: 6", datum="Mon, 09 Nov 2026 10:00:00 +0100", mid="<x@hsv.de>"):
        return oh.mail_lesen(mail(betreff, text, datum=datum, mid=mid)["roh"])

    def test_ticketanfrage_ist_bewerbung_mit_spieltag(self):
        x = self.m("Eure OFC-Ticketanfrage | HSV - TSG 1899 Hoffenheim",
                   "Vielen Dank für eure Anfrage. Euer Vorverkaufsrecht prüfen wir. Anzahl Tickets: 6")
        self.assertEqual((x["art"], x["kennung"], x["anzahl"]), ("bewerbung", "22", 6))
        self.assertEqual(self.m("Eure OFC-Ticketanfrage | VfB Stuttgart - HSV")["kennung"], "23")
        self.assertEqual(self.m("Eure OFC-Ticketanfrage | HSV - Eintracht Frankfurt")["kennung"], "25")
        self.assertEqual(self.m("Eure OFC-Ticketanfrage | HSV - Eintracht Frankfurt (DFB-Pokal)")["kennung"], "P2")

    def test_zusage_und_paarung(self):
        self.assertEqual((self.m("Zusage OFC-Ticketbestellung FC Bayern", datum="Mon, 28 Sep 2026 10:00:00 +0200")["kennung"]), "11")
        x = self.m("HSV - BVB am 23.01.27 um 18:30 Uhr", "Euer Fanclub erhält ein Vorverkaufsrecht, buchen ab dem 05.01.2027.")
        self.assertEqual((x["art"], x["kennung"], x["bestell_ab"]), ("zusage", "18", "2027-01-05"))

    def test_gegenproben_vorsaison_und_umfrage(self):
        self.assertIsNone(self.m("Eure OFC-Ticketanfrage | HSV - 1. FC Köln", datum="Wed, 07 Jan 2026 10:00:00 +0100"))
        self.assertIsNone(self.m("Deine Meinung zur HSV-Mitgliedschaft", "Fanclub-Umfrage"))
        self.assertEqual(oh.kennung_aus_paarung("Eure OFC-Ticketanfrage | Werder Bremen - Hamburg"), "")

    def test_bessere_erkennung_ueberschreibt(self):
        alt = mail("Eure OFC-Ticketanfrage | HSV - TSG 1899 Hoffenheim", "Fanclub Anzahl Tickets: 6", mid="<z@hsv.de>",
                   datum="Mon, 09 Nov 2026 10:00:00 +0100")
        self.st.erfassen("ofc_hsv_mail", {"message_id": "<z@hsv.de>", "art": "zusage", "kennung": "3", "anzahl": 0,
                                          "bestell_ab": "", "bestell_bis": "", "datum": "2026-11-09"})
        self.assertEqual(oh.mails_anwenden(self.st, [alt])["neu"], 1)
        m = oh.stand_lesen(self.st)["mails"]["<z@hsv.de>"]
        self.assertEqual((m["art"], m["kennung"]), ("bewerbung", "22"))
        self.st.erfassen("ofc_hsv_mail", {"message_id": "<u@hsv.de>", "art": "zusage", "kennung": "9", "datum": "2026-10-06"})
        um = mail("Deine Meinung zur HSV-Mitgliedschaft", "Fanclub", mid="<u@hsv.de>")
        oh.mails_anwenden(self.st, [um])
        self.assertEqual(oh.stand_lesen(self.st)["mails"]["<u@hsv.de>"]["art"], "")             # neutralisiert, nicht geloescht
        u = {x["kennung"]: x for x in oh.uebersicht(self.st, date(2026, 12, 1))["spieltage"]}
        self.assertNotIn("9", u)


class TestLauf(_H):
    def test_taeglich_und_fehler(self):
        netz = FakeNetz()
        self.assertFalse(oh.faellig(self.st, datetime(2026, 12, 1, 6, 30)))
        self.assertTrue(oh.faellig(self.st, datetime(2026, 12, 1, 7, 5)))
        r = oh.lauf(self.st, FakePf([TestMails.BEW]), netz=netz, aufgabe=self.aufgabe, jetzt=datetime(2026, 12, 1, 7, 5))
        self.assertEqual((r["ok"], r["seite"], r["todo"], r["mails_neu"]), (True, 5, 0, 1))   # 22 schon angefragt -> kein To-do
        self.assertEqual(netz.aufrufe, [oh.SEITE])
        r = oh.lauf(OfcStore(Path(self.tmp.name) / "zwei"), FakePf([]), netz=FakeNetz(), aufgabe=self.aufgabe,
                    jetzt=datetime(2026, 12, 1, 7, 5))
        self.assertEqual(r["todo"], 1)                                                         # Gegenprobe ohne Mail
        self.assertFalse(oh.faellig(self.st, datetime(2026, 12, 1, 20, 0)))                    # heute schon
        r = oh.lauf(self.st, None, netz=FakeNetz(fehler=True), jetzt=datetime(2026, 12, 2, 7, 5))
        self.assertEqual((r["ok"], r["seite_fehler"]), (False, "RuntimeError"))
        self.assertEqual(len(oh.stand_lesen(self.st)["angebote"]), 5)                          # alter Stand bleibt


if __name__ == "__main__":
    unittest.main()
