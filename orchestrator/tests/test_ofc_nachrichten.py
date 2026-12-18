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


# -- N1: Mails von Mitgliedern speichern --------------------------------------------------------------------------------
import tempfile  # noqa: E402
from email.message import EmailMessage  # noqa: E402
from pathlib import Path  # noqa: E402

from orchestrator.core import ofc_nachrichten as on  # noqa: E402
from orchestrator.core.ofc_store import OfcStore  # noqa: E402


def _mail(von, an, mid, betreff="Frage", text="Moin, kurze Frage zum Beitrag.", html=None, anh=(), datum="Tue, 8 Dec 2026 09:00:00 +0000"):
    m = EmailMessage()
    m["From"], m["To"], m["Message-ID"], m["Subject"], m["Date"] = von, an, f"<{mid}>", betreff, datum
    m.set_content(text)
    if html:
        m.add_alternative(html, subtype="html")
    for name, daten, typ in anh:
        haupt, unter = typ.split("/")
        m.add_attachment(daten, maintype=haupt, subtype=unter, filename=name)
    return m.as_bytes()


class LeseImap:
    """Zwei Ordner; Mails werden erst nach dem Kopf-Abruf (mit UID) einzeln geladen."""
    def __init__(self, p, mails):
        self.p, self.mails = p, mails                     # {ordner: [roh, ...]}

    def login(self, *a):
        pass

    def list(self):
        return "OK", [b'(\\HasNoChildren) "/" INBOX', b'(\\HasNoChildren \\Sent) "/" Gesendet', b'(\\HasNoChildren) "/" Vereine']

    def select(self, ordner, readonly=False):
        self.p.append(("select", ordner, readonly))
        self.akt = "Vereine" if "Vereine" in ordner else ("Gesendet" if "Gesendet" in ordner else "INBOX")
        return "OK", [b"1"]

    def uid(self, befehl, *args):
        self.p.append((befehl,) + args)
        ms = self.mails.get(self.akt, [])
        if befehl == "SEARCH":
            return "OK", [b" ".join(str(n + 1).encode() for n in range(len(ms)))]
        if "HEADER.FIELDS" in args[1]:
            import email as _e
            out = []
            for n, roh in enumerate(ms):
                k = _e.message_from_bytes(roh)
                out.append((f"{n + 1} (UID {n + 1} BODY[HEADER.FIELDS]".encode(),
                            f"From: {k['From']}\r\nTo: {k['To']}\r\nMessage-ID: {k['Message-ID']}\r\n\r\n".encode()))
            return "OK", out
        return "OK", [(b"x", ms[int(args[0]) - 1])]

    def logout(self):
        pass


def _verzeichnis():
    st = OfcStore(Path(tempfile.mkdtemp()) / "fanclub")
    st.erfassen("ofc_verzeichnis", {"id": "P-a", "nummer": "0011", "email": "anna@example.org", "status": "mitglied"})
    st.erfassen("ofc_verzeichnis", {"id": "P-b", "nummer": "0012", "email": "bert@example.org", "paypal": "familie@example.org", "status": "archiv"})
    st.erfassen("ofc_verzeichnis", {"id": "P-c", "nummer": "0013", "email": "familie@example.org", "status": "mitglied"})
    return st


class TestLesen(unittest.TestCase):
    def test_1_inhalt_nur_von_mitgliedern_nie_doppelt(self):
        p = []
        mails = {"INBOX": [_mail("Anna <anna@example.org>", "nils@hsvinside.de", "a1"), _mail("x@werbung.de", "nils@hsvinside.de", "w1"),
                           _mail("bert@example.org", "nils@hsvinside.de", "b1")],
                 "Gesendet": [_mail("nils@hsvinside.de", "anna@example.org", "g1")],
                 "Vereine": [_mail("anna@example.org", "nils@hsvinside.de", "a2")]}
        pf = HsvInsideNilsMail(NILS, imap_fabrik=lambda: LeseImap(p, mails))
        r = pf.mails_von({"anna@example.org", "bert@example.org"}, bekannt={"<b1>"})
        self.assertEqual(sorted(x["message_id"] for x in r), ["<a1>", "<a2>"])               # b1 schon da, Werbung nie, Gesendet nicht
        voll = [x for x in p if x[0] == "FETCH" and x[2] == "(BODY.PEEK[])"]
        self.assertEqual(len(voll), 2)                                                     # Inhalt nur fuer a1 und a2
        self.assertTrue(all(x[2] is True for x in p if x[0] == "select"))
        self.assertNotIn("Gesendet", " ".join(str(x[1]) for x in p if x[0] == "select"))
        self.assertEqual(len(pf.mails_von({"anna@example.org"}, max_neu=1)), 1)              # Grenze je Aufruf


class TestSpeichern(unittest.TestCase):
    def setUp(self):
        self.st = _verzeichnis()
        self.ns = on.NachrichtenStore(Path(tempfile.mkdtemp()))
        self.idx = on.adressen_index(self.st.stand())

    def test_1_zuordnung_inkl_paypal_und_familie(self):
        self.assertEqual(self.idx["familie@example.org"], [{"pid": "P-b", "nummer": "0012"}, {"pid": "P-c", "nummer": "0013"}])
        n = on.speichern(self.ns, _mail("familie@example.org", "nils@hsvinside.de", "f1"), "nils", "rein", self.idx)
        self.assertEqual({p["nummer"] for p in n["personen"]}, {"0012", "0013"})            # Archiv zaehlt mit (E-N2)
        self.assertIsNone(on.speichern(self.ns, _mail("x@werbung.de", "nils@hsvinside.de", "w1"), "nils", "rein", self.idx))
        self.assertIsNone(on.speichern(self.ns, _mail("familie@example.org", "moin@hsvinside.de", "f1"), "moin", "rein", self.idx))  # nie doppelt
        self.assertEqual(len(self.ns.alle()), 1)

    def test_2_text_betreff_html(self):
        n = on.speichern(self.ns, _mail("anna@example.org", "moin@hsvinside.de", "h1", betreff="Kündigung?", text="siehe HTML",
                                        html="<p>Moin,<br>ich möchte <b>Standard</b> werden.</p><style>x{}</style>"), "moin", "rein", self.idx)
        self.assertEqual(n["betreff"], "Kündigung?")
        self.assertIn("ich möchte Standard werden.", n["text"])
        self.assertNotIn("<b>", n["text"])
        self.assertEqual((n["postfach"], n["richtung"], n["datum"]), ("moin", "rein", "2026-12-08T09:00:00+00:00"))

    def test_3_anhaenge(self):
        gross = b"x" * (on.MAX_ANHANG + 1)
        n = on.speichern(self.ns, _mail("anna@example.org", "nils@hsvinside.de", "z1", anh=[
            ("Ticket.pdf", b"%PDF-1.4 inhalt", "application/pdf"), ("../../boese.pdf", b"%PDF", "application/pdf"),
            ("riesig.pdf", gross, "application/pdf"), ("programm.exe", b"MZ", "application/octet-stream")]), "nils", "rein", self.idx)
        a = {x["name"]: x for x in n["anhaenge"]}
        self.assertEqual(a["Ticket.pdf"]["datei"], "Ticket.pdf")
        self.assertEqual((self.ns.dir / "anhaenge" / n["id"] / "Ticket.pdf").read_bytes(), b"%PDF-1.4 inhalt")
        self.assertEqual(a["riesig.pdf"]["datei"], "")                                      # zu gross: nur Name/Groesse
        self.assertEqual(a["programm.exe"]["datei"], "")                                    # Typ nicht erlaubt
        boese = self.ns.anhang_pfad(n["id"], "../../boese.pdf")
        self.assertEqual(boese.parent, self.ns.dir / "anhaenge" / n["id"])                  # kein Pfad-Ausbruch
        self.assertEqual(on.stand(self.ns)["anhaenge_gespeichert"], 2)

    def test_4_lauf_beide_postfaecher_und_schalter(self):
        class Pf:
            def __init__(self, mails): self.mails, self.kw = mails, None
            def verfuegbar(self): return True
            def mails_von(self, adressen, **kw):
                self.kw = kw | {"adressen": adressen}
                return [m for m in self.mails if m["message_id"] not in kw["bekannt"]]
        moin = Pf([{"roh": _mail("anna@example.org", "moin@hsvinside.de", "m1"), "message_id": "<m1>"}])
        nils = Pf([{"roh": _mail("anna@example.org", "nils@hsvinside.de", "n1"), "message_id": "<n1>"},
                   {"roh": _mail("anna@example.org", "moin@hsvinside.de, nils@hsvinside.de", "m1"), "message_id": "<m1>"}])   # CC an beide
        self.assertEqual(on.lauf(self.ns, {"moin": moin, "nils": nils}, self.st.stand(), env={}),
                         {"moin": 1, "moin_raus": 0, "nils": 1, "nils_raus": 0})
        self.assertEqual(moin.kw["adressen"], {"anna@example.org", "bert@example.org", "familie@example.org"})
        self.assertEqual(on.lauf(self.ns, {"moin": moin, "nils": nils}, self.st.stand(), env={}),
                         {"moin": 0, "moin_raus": 0, "nils": 0, "nils_raus": 0})
        self.assertEqual(on.lauf(self.ns, {"moin": moin}, self.st.stand(), env={"OFC_NACHRICHTEN": "0"}), {"aus": True})
        s = on.stand(self.ns)
        self.assertEqual((s["gesamt"], s["je_postfach"], s["personen"]), (2, {"moin|rein": 1, "nils|rein": 1}, 1))


class TestN1Api(ApiBasis):
    def test_stand_und_abholen_nur_ceo(self):
        self.assertFalse(self.c.post("/api/ofc/nachrichten/abholen", json={}).json()["ok"])
        with mock.patch.object(self.w, "_ceo_user", return_value={"role": "team", "allowed_modules": ["finanzen"]}):
            self.assertEqual(self.c.get("/api/ofc/nachrichten/stand").status_code, 403)
            self.assertEqual(self.c.post("/api/ofc/nachrichten/abholen", json={"bestaetigt": True}).status_code, 403)

    def test_lauf_haengt_am_15_minuten_takt(self):
        import inspect
        self.assertIn("_ofc_nachrichten_lauf", inspect.getsource(self.w._ofc_post_starten))



# -- N2: gesendete Mails (Ordner „Gesendet“) -----------------------------------------------------------------------------
class TestGesendet(unittest.TestCase):
    def test_1_nur_gesendet_nur_eigene_an_mitglieder(self):
        p = []
        mails = {"INBOX": [_mail("anna@example.org", "nils@hsvinside.de", "a1")],
                 "Gesendet": [_mail("Nils <nils@hsvinside.de>", "Anna <anna@example.org>", "g1"),
                              _mail("nils@hsvinside.de", "fremd@other.org", "g2"),                    # nicht an Mitglied
                              _mail("anna@example.org", "anna@example.org", "g3"),                     # nicht von uns
                              _mail("nils@hsvinside.de", "bert@example.org", "g4")],                   # schon gespeichert
                 "Vereine": [_mail("nils@hsvinside.de", "anna@example.org", "v1")]}                    # kein Gesendet-Ordner
        pf = HsvInsideNilsMail(NILS, imap_fabrik=lambda: LeseImap(p, mails))
        r = pf.mails_an({"anna@example.org", "bert@example.org"}, bekannt={"<g4>"})
        self.assertEqual([x["message_id"] for x in r], ["<g1>"])
        self.assertEqual([x[1] for x in p if x[0] == "select"], ["Gesendet"])                     # nur Gesendet
        self.assertTrue(all(x[2] is True for x in p if x[0] == "select"))
        self.assertEqual(len([x for x in p if x[0] == "FETCH" and x[2] == "(BODY.PEEK[])"]), 1)    # Inhalt nur fuer g1

    def test_2_speichern_raus_ueber_empfaenger(self):
        st = _verzeichnis()
        ns = on.NachrichtenStore(Path(tempfile.mkdtemp()))
        idx = on.adressen_index(st.stand())
        n = on.speichern(ns, _mail("nils@hsvinside.de", "familie@example.org", "r1", betreff="Deine Karten"), "nils", "raus", idx)
        self.assertEqual((n["richtung"], {p["nummer"] for p in n["personen"]}), ("raus", {"0012", "0013"}))
        self.assertIsNone(on.speichern(ns, _mail("nils@hsvinside.de", "fremd@other.org", "r2"), "nils", "raus", idx))

    def test_3_lauf_rein_und_raus_ohne_doppel(self):
        st = _verzeichnis()
        ns = on.NachrichtenStore(Path(tempfile.mkdtemp()))

        class Pf:
            def verfuegbar(self): return True
            def mails_von(self, adressen, **kw):
                return [{"roh": _mail("anna@example.org", "moin@hsvinside.de", "x1"), "message_id": "<x1>"}]
            def mails_an(self, adressen, **kw):
                self.bekannt = set(kw["bekannt"])                                            # Kopie zum Zeitpunkt des Aufrufs
                return [{"roh": _mail("moin@hsvinside.de", "anna@example.org", "y1"), "message_id": "<y1>"}]
        pf = Pf()
        self.assertEqual(on.lauf(ns, {"moin": pf}, st.stand(), env={}), {"moin": 1, "moin_raus": 1})
        self.assertIn("<x1>", pf.bekannt)                                                         # Eingang zaehlt als bekannt
        self.assertEqual(on.stand(ns)["je_postfach"], {"moin|rein": 1, "moin|raus": 1})


# -- N3: Anzeige am Mitglied ----------------------------------------------------------------------------------------------
from datetime import datetime as _dt, timedelta as _td, timezone as _tz  # noqa: E402


class TestAnzeige(unittest.TestCase):
    def setUp(self):
        self.st = _verzeichnis()
        self.ns = on.NachrichtenStore(Path(tempfile.mkdtemp()))
        self.idx = on.adressen_index(self.st.stand())
        heute = _dt.now(_tz.utc).strftime("%a, %d %b %Y 09:00:00 +0000")
        alt = "Mon, 1 Jun 2025 10:00:00 +0000"

        def mail(von, an, mid, datum, **kw):
            return _mail(von, an, mid, datum=datum, **kw)
        on.speichern(self.ns, mail("anna@example.org", "moin@hsvinside.de", "jetzt", heute,                # neueste zuerst gespeichert
                                   anh=[("Ticket.pdf", b"%PDF-1", "application/pdf")]), "moin", "rein", self.idx)
        on.speichern(self.ns, mail("anna@example.org", "nils@hsvinside.de", "alt", alt), "nils", "rein", self.idx)
        on.speichern(self.ns, mail("nils@hsvinside.de", "anna@example.org", "ant", alt.replace("10:00", "11:00"), betreff="Re: Frage"),
                     "nils", "raus", self.idx)

    def test_1_verlauf_aelteste_zuerst_neu_nur_frisch(self):
        v = on.person(self.ns, "P-a")
        self.assertEqual([n["richtung"] for n in v["nachrichten"]], ["rein", "raus", "rein"])
        self.assertEqual((v["zahl"], v["rein"], v["raus"], v["neu"]), (3, 2, 1, 1))            # alte Mail zaehlt nicht als neu
        self.assertTrue(v["nachrichten"][-1]["neu"])
        self.assertTrue(v["nachrichten"][-1]["anhaenge"][0]["url"].startswith("/api/ofc/nachrichten/anhang/"))
        self.assertEqual(on.uebersicht(self.ns)["P-a"]["neu"], 1)

    def test_2_gesehen(self):
        on.gesehen(self.ns, "P-a", jetzt=_dt.now(_tz.utc) + _td(seconds=5))
        self.assertEqual((on.person(self.ns, "P-a")["neu"], on.uebersicht(self.ns)["P-a"]["neu"]), (0, 0))
        with mock.patch.object(on, "datetime") as d:                                         # spaeter erfasst -> wieder neu
            d.now.return_value = _dt.now(_tz.utc) + _td(minutes=5)
            on.speichern(self.ns, _mail("anna@example.org", "moin@hsvinside.de", "spaeter",
                                        datum=_dt.now(_tz.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")), "moin", "rein", self.idx)
        self.assertEqual(on.person(self.ns, "P-a")["neu"], 1)

    def test_3_anhang_ohne_ausbruch(self):
        nid = on.person(self.ns, "P-a")["nachrichten"][-1]["id"]
        self.assertEqual(on.anhang(self.ns, nid, "Ticket.pdf").read_bytes(), b"%PDF-1")
        for bad in (("../../log.jsonl", nid), ("Ticket.pdf", "../x"), ("Ticket.pdf", "zz" * 8), ("gibtsnicht.pdf", nid),
                    ("Ticket.pdf", "x" + nid)):                                                     # ungueltige Kennung
            self.assertIsNone(on.anhang(self.ns, bad[1], bad[0]), bad)
        draussen = Path(tempfile.mkdtemp()) / "geheim.pdf"
        draussen.write_bytes(b"geheim")
        (self.ns.dir / "anhaenge" / nid / "link.pdf").symlink_to(draussen)                       # Verknuepfung nach aussen
        self.assertIsNone(on.anhang(self.ns, nid, "link.pdf"))

    def test_4_glocke(self):
        from datetime import date
        from orchestrator.core.handlungsbedarf import zusammenstellen
        p = [x for x in zusammenstellen([], heute=date.today(), ofc_mails=3)["punkte"] if x["id"] == "ofc-mails"][0]
        self.assertEqual((p["titel"], p["act"]), ("3 neue Mails von Mitgliedern", "go:ofc:nachrichten"))
        self.assertFalse([x for x in zusammenstellen([], heute=date.today())["punkte"] if x["id"] == "ofc-mails"])
        p = [x for x in zusammenstellen([], heute=date.today(), ofc_mails=1, ofc_mails_bis="2026-12-18T09:00:00+00:00")["punkte"]
             if x["id"] == "ofc-mails"][0]
        self.assertEqual(p["erledigen"], {"pfad": "/api/ofc/nachrichten/gesehen?bis=2026-12-18T09%3A00%3A00%2B00%3A00", "label": "✓ Gelesen"})


class TestGelesen(unittest.TestCase):
    """CEO 2026-12-18: beantwortete Mails sind nicht mehr „neu“; gelesen je Person oder alle auf einmal."""
    def setUp(self):
        self.st = _verzeichnis()
        self.ns = on.NachrichtenStore(Path(tempfile.mkdtemp()))
        self.idx = on.adressen_index(self.st.stand())
        self.t = _dt.now(_tz.utc) - _td(hours=5)

    def _m(self, von, an, mid, std, betreff, richtung, auf=""):
        roh = _mail(von, an, mid, datum=(self.t + _td(hours=std)).strftime("%a, %d %b %Y %H:%M:%S +0000"), betreff=betreff)
        if auf:
            roh = b"In-Reply-To: <" + auf.encode() + b">\r\n" + roh
        self.assertIsNotNone(on.speichern(self.ns, roh, "moin", richtung, self.idx))

    def _neu(self, pid="P-a"):
        u = on.uebersicht(self.ns).get(pid, {}).get("neu", 0)
        self.assertEqual(on.person(self.ns, pid)["neu"], u)                                  # Liste und Verlauf gleich
        return u

    def test_1_antwort_zaehlt_als_gelesen(self):
        a, w = "anna@example.org", "moin@hsvinside.de"
        self._m(a, w, "f1", 0, "AW: HSVInside: Mitgliedsbeitrag 2027", "rein")
        self._m(w, a, "auto", 1, "HSVInside: Mitgliedsbeitrag 2027", "raus")                 # automatische Mail ist keine Antwort
        self._m(w, a, "wl", 1, "WG: HSVInside: Mitgliedsbeitrag 2027", "raus")               # Weiterleitung auch nicht
        self._m(w, a, "and", 1, "Re: Ganz anderes Thema", "raus")
        self.assertEqual(self._neu(), 1)
        self._m(w, a, "frueh", -1, "Re: HSVInside: Mitgliedsbeitrag 2027", "raus")           # Antwort aelter als die Mail
        self.assertEqual(self._neu(), 1)
        self._m(w, a, "antw", 2, "Re: AW: HSVInside:  Mitgliedsbeitrag 2027", "raus")
        self.assertEqual(self._neu(), 0)
        self._m(a, w, "f2", 3, "AW: HSVInside: Mitgliedsbeitrag 2027", "rein")               # Rueckfrage nach der Antwort
        self.assertEqual(self._neu(), 1)
        self._m(w, a, "auf", 4, "Neuer Betreff", "raus", auf="f2")                           # Bezug ueber In-Reply-To
        self.assertEqual(self._neu(), 0)

    def test_2_antwort_gilt_nur_fuer_die_person(self):
        self._m("anna@example.org", "moin@hsvinside.de", "g1", 0, "Frage", "rein")
        self._m("familie@example.org", "moin@hsvinside.de", "g2", 0, "Frage", "rein")
        stand = lambda u: (u["P-a"]["neu"], sum(x["neu"] for k, x in u.items() if k != "P-a"))
        self.assertEqual(stand(on.uebersicht(self.ns)), (1, 2))                                           # Familie = 2 Personen
        self._m("moin@hsvinside.de", "familie@example.org", "g3", 1, "Re: Frage", "raus")
        self.assertEqual(stand(on.uebersicht(self.ns)), (1, 0))

    def test_3_alle_gelesen_nur_bis_zum_stand(self):
        self._m("anna@example.org", "moin@hsvinside.de", "h1", 0, "Frage", "rein")
        self._m("familie@example.org", "moin@hsvinside.de", "h2", 0, "Frage", "rein")
        vorher = (_dt.now(_tz.utc) - _td(minutes=5)).isoformat(timespec="seconds")
        on.alle_gesehen(self.ns, bis=vorher)                                                 # Anzeige aelter als die Mails
        self.assertEqual(sum(x["neu"] for x in on.uebersicht(self.ns).values()), 3)
        spaeter = _dt.now(_tz.utc) + _td(seconds=5)
        r = on.alle_gesehen(self.ns, bis=spaeter.isoformat().replace("+", " "), jetzt=spaeter)
        self.assertEqual((r["personen"], sum(x["neu"] for x in on.uebersicht(self.ns).values())), (3, 0))
        self.assertEqual(on.alle_gesehen(self.ns)["personen"], 0)
        leer = on.NachrichtenStore(Path(tempfile.mkdtemp()))
        on.alle_gesehen(leer)
        self.assertFalse(leer.dir.exists())                                                  # nichts neu -> nichts schreiben
        self.assertEqual(on._bis("2999-01-01T00:00:00+00:00", spaeter), on._bis("", spaeter))     # nie in der Zukunft
        self.assertEqual(on._bis("quatsch", spaeter), on._bis("", spaeter))


class TestN3Api(ApiBasis):
    def test_nur_ceo_und_404(self):
        self.assertEqual(self.c.get("/api/ofc/nachrichten/anhang/0123456789abcdef/x.pdf").status_code, 404)
        with mock.patch.object(self.w, "_ceo_user", return_value={"role": "team", "allowed_modules": ["finanzen"]}):
            self.assertEqual(self.c.get("/api/ofc/nachrichten/person/P-a").status_code, 403)
            self.assertEqual(self.c.get("/api/ofc/nachrichten/anhang/0123456789abcdef/x.pdf").status_code, 403)
            self.assertEqual(self.c.post("/api/ofc/nachrichten/person/P-a/gesehen", json={}).status_code, 403)
            self.assertEqual(self.c.post("/api/ofc/nachrichten/gesehen", json={}).status_code, 403)
        self.assertTrue(self.c.post("/api/ofc/nachrichten/gesehen?bis=2026-01-01T00%3A00%3A00%2B00%3A00", json={}).json()["ok"])

    def test_oberflaeche(self):
        js = (Path(__file__).resolve().parents[1] / "channels" / "web" / "static" / "app-v2.js").read_text(encoding="utf-8")
        person = js.split("async function ofcVPerson(pid) {")[1].split("\nasync function ofcPersonNachrichten(")[0]
        self.assertIn('<div id="ofc-person-nv">', person)
        self.assertIn("ofcPersonNachrichten(pid);", person)
        self.assertIn('data-act="ofc-nv"', js)
        for knopf in ("ofc-nv-gelesen", "ofc-nv-alle"):
            self.assertIn(f'data-act="{knopf}"', js)
            self.assertIn(f'case "{knopf}":', js)
        self.assertIn('class="v2-nv-mail ${n.richtung === "raus" ? "raus" : "rein"}', js)
        self.assertIn('${esc(n.text || "")}', js)                                                # Mailtext immer maskiert
        self.assertIn('if (SUBTAB.ofc === "nachrichten")', js)
