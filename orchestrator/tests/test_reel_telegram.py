"""Reel-Freigabe per Telegram (CEO 2026-12-03): neues Reel als Video mit „✅ Freigeben“/„❌ Ablehnen“; Freigeben
postet wie in LUNA-OS. Gegenproben: alte Reels, Doppelversand, schon entschiedene Reels, Posten ohne Freigabe."""
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from orchestrator.core import reel_posten, reel_telegram as rt
from orchestrator.core.reel_store import ReelStore


def setUpModule():                                   # Tests laufen zu jeder Uhrzeit: „jetzt“ = Mittag (Sendefenster ab 9 Uhr)
    global _UHR
    _UHR = mock.patch.object(rt, "_stunde", return_value=12)
    _UHR.start()


def tearDownModule():
    _UHR.stop()


def _store():
    d = Path(tempfile.mkdtemp())
    st = ReelStore(d / "log.jsonl")
    video = d / "r.mp4"
    video.write_bytes(b"mp4")
    return st, video


def _reel(st, video, **kw):
    return st.einreichen(datum="2026-12-04", thema="Torjubel", caption="#hsv #hanserautisch #Volksparkstadion #HSVFCB",
                         video=str(video), spiele=["HSV vs FCB - 28.11.26"], dauer_sek=42.7, **kw)


class TestSendefenster(unittest.TestCase):          # CEO 2026-12-14: Reels aus dem Nachtlauf erst ab 9 Uhr per Telegram
    def test_nachts_warten_ab_neun_senden(self):
        st, video = _store()
        rid = _reel(st, video)
        gesehen = []
        ok = lambda *a: gesehen.append(1) or {"ok": True, "result": {"message_id": 1}}
        heute = datetime.now().replace(minute=0, second=0, microsecond=0)
        self.assertEqual(rt.offene(st, heute.replace(hour=3)), [])
        self.assertEqual(rt.offene(st, heute.replace(hour=8, minute=59)), [])
        self.assertEqual([r["id"] for r in rt.offene(st, heute.replace(hour=9))], [rid])
        with mock.patch.object(rt, "_stunde", return_value=3):
            self.assertEqual(rt.anbieten(st, "T", "1", senden=ok), [])
        self.assertEqual(gesehen, [])
        self.assertEqual(rt.anbieten(st, "T", "1", senden=ok), [rid])                    # ab 9 Uhr (hier: Mittag)
        self.assertGreaterEqual(rt.FRISCH_STUNDEN, 9)                                    # 3-Uhr-Reel ist um 9 noch frisch

    def test_hinweis_nachts_ins_briefing(self):
        app = (Path(__file__).resolve().parents[1] / "channels" / "web" / "app.py").read_text(encoding="utf-8")
        teil = app.split('f"Neues Reel ({thema}, {datum}) wartet auf Freigabe')[1][:300]
        self.assertIn("nach_briefing=True", teil)


class TestAnbieten(unittest.TestCase):
    def test_neues_reel_einmal_mit_knoepfen(self):
        st, video = _store()
        rid = _reel(st, video)
        gesehen = []
        ok = lambda tok, chat, v, text, kb, dauer: gesehen.append((v, text, kb, dauer)) or {"ok": True, "result": {"message_id": 7}}
        self.assertEqual(rt.anbieten(st, "T", "1", senden=ok), [rid])
        v, text, kb, dauer = gesehen[0]
        self.assertEqual((v, dauer), (video, 42.7))
        self.assertIn("#hsv #hanserautisch #Volksparkstadion #HSVFCB", text)
        self.assertEqual([k["callback_data"] for k in kb["inline_keyboard"][0]], [f"rel:{rid}:ja", f"rel:{rid}:nein"])
        self.assertEqual(rt.anbieten(st, "T", "1", senden=ok), [])                     # nie doppelt
        self.assertEqual(len(gesehen), 1)

    def test_fehlschlag_wird_wiederholt_aber_begrenzt(self):
        st, video = _store()
        _reel(st, video)
        zaehler = []
        kaputt = lambda *a: zaehler.append(1) or {"ok": False, "description": "zu gross"}
        for _ in range(5):
            rt.anbieten(st, "T", "1", senden=kaputt)
        self.assertEqual(len(zaehler), rt.MAX_VERSUCHE)

    def test_alte_und_entschiedene_reels_nicht(self):
        st, video = _store()
        alt = _reel(st, video)
        neu = _reel(st, video)
        st.status_setzen(neu, "abgelehnt")
        spaeter = datetime.now() + timedelta(hours=rt.FRISCH_STUNDEN + 1)
        self.assertEqual(rt.offene(st, spaeter), [])                                    # zu alt
        self.assertEqual([r["id"] for r in rt.offene(st)], [alt])                       # abgelehnt fehlt
        video.unlink()
        self.assertEqual(rt.offene(st), [])                                             # ohne Datei nicht


class TestKnopf(unittest.TestCase):
    def test_freigeben_und_ablehnen(self):
        st, video = _store()
        a, b = _reel(st, video), _reel(st, video)
        text, posten = rt.knopf(st, a, "ja")
        self.assertTrue(posten)
        self.assertEqual(st.holen(a)["status"], "freigegeben")
        text, posten = rt.knopf(st, b, "nein")
        self.assertFalse(posten)
        self.assertEqual(st.holen(b)["status"], "abgelehnt")
        text, posten = rt.knopf(st, a, "nein")                                          # schon entschieden
        self.assertFalse(posten)
        self.assertIn("Schon entschieden", text)
        self.assertEqual(st.holen(a)["status"], "freigegeben")
        self.assertEqual(rt.knopf(st, "gibtsnicht", "ja")[1], False)

    def test_posten_nur_nach_freigabe(self):
        st, video = _store()
        rid = _reel(st, video)
        with mock.patch("orchestrator.governance.facebook_reels.poste_reel") as fb:
            r = reel_posten.posten(st, rid, {})
        self.assertFalse(r["ok"])
        fb.assert_not_called()
        self.assertEqual(st.holen(rid)["status"], "wartet")
        st.status_setzen(rid, "freigegeben")

        class Mgr:
            def page_info(self, **k):
                return "page", "tok"

        with mock.patch("orchestrator.governance.instagram_token.InstagramTokenManager.from_env", return_value=Mgr()), \
                mock.patch("orchestrator.governance.facebook_reels.poste_reel",
                           return_value={"ok": True, "video_id": "v1"}) as fb:
            self.assertTrue(reel_posten.posten(st, rid, {})["ok"])
        fb.assert_called_once_with("page", "tok", str(video), "#hsv #hanserautisch #Volksparkstadion #HSVFCB")
        self.assertEqual((st.holen(rid)["status"], st.holen(rid)["fb_video_id"]), ("gepostet", "v1"))


class TestBotVerdrahtung(unittest.TestCase):
    def test_bot_bietet_an_und_wertet_knopf_aus(self):
        quelle = Path("orchestrator/channels/telegram/bot.py").read_text(encoding="utf-8")
        self.assertIn("_reels_anbieten(token, allowed)", quelle)
        self.assertIn('data.startswith("rel:")', quelle)
        self.assertIn("_reel_posten_im_hintergrund(", quelle)

    def test_video_felder(self):
        import json
        f = rt.video_felder(rt.knoepfe("abc"), 42.7)
        self.assertEqual((f["width"], f["height"], f["duration"]), ("1080", "1920", "43"))
        self.assertEqual(json.loads(f["reply_markup"])["inline_keyboard"][0][0]["callback_data"], "rel:abc:ja")

    def test_send_document_kann_video(self):
        """Gleiche Schnittstelle wie bisher (Netz-Wache): Video geht ueber `_send_document` mit sendVideo."""
        from orchestrator.channels.telegram import bot
        gesehen = {}

        class Antwort:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b'{"ok": true}'

        def urlopen(req, timeout):
            gesehen.update(url=req.full_url, body=req.data, timeout=timeout)
            return Antwort()

        with mock.patch.object(bot.urllib.request, "urlopen", urlopen):
            r = bot._send_document("T", "1", "r.mp4", b"MP4DATA", "Text", methode="sendVideo", feldname="video",
                                   content_type="video/mp4", extra=rt.video_felder(rt.knoepfe("abc")), timeout=180)
        self.assertTrue(r["ok"])
        self.assertTrue(gesehen["url"].endswith("/sendVideo"))
        self.assertIn(b'name="video"; filename="r.mp4"', gesehen["body"])
        self.assertIn(b"rel:abc:nein", gesehen["body"])
        self.assertEqual(gesehen["timeout"], 180)


if __name__ == "__main__":
    unittest.main()
