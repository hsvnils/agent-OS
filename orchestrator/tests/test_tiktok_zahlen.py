"""SOCIAL_ZAHLEN_NETZ N6e (CEO-Go 2026-12-14, Weg A): TikTok-Zahlen des privaten Kontos ohne Handarbeit sichern.
Erfundene Daten, keine echte Verbindung."""
import hashlib
import json
import os
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from orchestrator.core import meta_zahlen as mz
from orchestrator.core import social_luecken as sl
from orchestrator.core import social_tageslauf as st
from orchestrator.core import tiktok_zahlen as tk

ROOT = Path(__file__).resolve().parents[2]
BOT = (ROOT / "orchestrator" / "channels" / "telegram" / "bot.py").read_text(encoding="utf-8")
SKRIPT = (ROOT / "deploy" / "tiktok_oauth.py").read_text(encoding="utf-8")
H = date(2026, 12, 20)


def _video(i, aufrufe, tage_alt=3):
    from datetime import datetime, timezone
    ts = int(datetime(2026, 12, 20 - tage_alt, 18, 0, tzinfo=timezone.utc).timestamp())
    return {"id": f"7{i}", "title": f"Clip {i}", "create_time": ts, "view_count": aufrufe, "like_count": 10 * i,
            "comment_count": i, "share_count": 2, "duration": 30, "share_url": f"https://www.tiktok.com/@x/video/7{i}",
            "cover_image_url": "https://p16-sign.tiktokcdn-eu.com/c.jpg"}


class Abruf:
    """Attrappe: Profil + Videoliste in Seiten zu 2 Videos; `seite_fehler` -> zweite Seite schlaegt fehl."""

    def __init__(self, follower=5500, videos=None, seite_fehler=False, konto=True):
        self.follower, self.konto, self.seite_fehler = follower, konto, seite_fehler
        self.liste = videos if videos is not None else [_video(1, 1000), _video(2, 500), _video(3, 250, 10)]
        self.cursors = []

    def nutzer(self):
        if not self.konto:
            return {"error": {"message": "access_token_invalid", "code": 401}}
        return {"data": {"user": {"open_id": "o1", "display_name": "hanserautisch", "follower_count": self.follower,
                                  "following_count": 40, "likes_count": 90000, "video_count": len(self.liste)}}}

    def videos(self, cursor=None):
        self.cursors.append(cursor)
        start = 0 if cursor is None else int(cursor)
        if start and self.seite_fehler:
            return {"error": {"message": "rate_limit_exceeded", "code": 429}}
        teil = self.liste[start:start + 2]
        return {"data": {"videos": teil, "cursor": start + 2, "has_more": start + 2 < len(self.liste)}}


def _meta():
    return mz.MetaZahlen(Path(tempfile.mkdtemp()) / "meta_zahlen" / "log.jsonl")


class TestN6eLauf(unittest.TestCase):
    def test_1_stand_summen_und_videos(self):
        m = _meta()
        r = tk.tiktok_lauf(m, Abruf(), H)
        self.assertEqual(r["stand"], {"follower": 5500, "folgt": 40, "likes": 90000, "videos": 3, "aufrufe_gesamt": 1750,
                                      "video_likes_gesamt": 60, "kommentare_gesamt": 6, "shares_gesamt": 6})
        self.assertEqual(tk.lauf_ok(r), (True, ""))
        b = {e["id"]: e for e in m.letzte_ereignisse().values() if e.get("typ") == "beitrag" and e.get("plattform") == "tiktok"}
        self.assertEqual((b["71"]["werte"]["views"], b["71"]["werte"]["total_interactions"], b["71"]["datum"]), (1000, 13, "2026-12-17"))

    def test_2_tag_aus_zwei_staenden(self):
        m = _meta()
        tk.tiktok_lauf(m, Abruf(follower=5500), H - timedelta(days=1))
        a = Abruf(follower=5512)
        a.liste[0]["view_count"] = 1300
        r = tk.tiktok_lauf(m, a, H)
        self.assertEqual(r["tage_neu"], 1)
        self.assertEqual(m.tage("tiktok")[(H - timedelta(days=1)).isoformat()],
                         {"follower_neu": 12, "likes_neu": 0, "aufrufe": 300, "kommentare": 0, "shares": 0})
        self.assertEqual(tk.tiktok_lauf(m, a, H)["tage_neu"], 0)                          # nie doppelt

    def test_3_unvollstaendige_liste_keine_summen_nicht_erledigt(self):
        m = _meta()
        r = tk.tiktok_lauf(m, Abruf(seite_fehler=True), H)
        self.assertNotIn("aufrufe_gesamt", r["stand"])                                    # sonst falsche Tagesaufrufe
        self.assertEqual(tk.lauf_ok(r)[0], False)

    def test_4_konto_fehlt(self):
        r = tk.tiktok_lauf(_meta(), Abruf(konto=False), H)
        self.assertIn("konto", r["fehler"])
        self.assertFalse(tk.lauf_ok(r)[0])

    def test_5_alle_seiten(self):
        a = Abruf(videos=[_video(i, 10) for i in range(1, 6)])
        vids, f = tk.alle_videos(a)
        self.assertEqual((len(vids), f, a.cursors), (5, "", [None, 2, 4]))


    def test_6_datum_in_deutscher_zeit(self):
        from datetime import datetime, timezone
        v = _video(9, 1)
        v["create_time"] = int(datetime(2026, 12, 19, 23, 30, tzinfo=timezone.utc).timestamp())
        vids, _ = tk.alle_videos(Abruf(videos=[v]))
        self.assertEqual(vids[0]["datum"], "2026-12-20")


class Http:
    def __init__(self, antworten):
        self.antworten, self.anfragen = list(antworten), []

    def __call__(self, methode, url, kopf, daten=None, timeout=30):
        self.anfragen.append((methode, url, kopf, daten))
        return self.antworten.pop(0)


class TestN6eZugang(unittest.TestCase):
    def setUp(self):
        self.env = {"TIKTOK_CLIENT_KEY": "k", "TIKTOK_CLIENT_SECRET": "s", "TIKTOK_REFRESH_TOKEN": "r0"}
        self.zug = Path(tempfile.mkdtemp()) / "tiktok" / "zugang.json"

    def test_1_rotation_gespeichert_geschuetzt(self):
        h = Http([(200, {"access_token": "a1", "refresh_token": "r1", "expires_in": 86400, "refresh_expires_in": 31536000}),
                  (200, {"data": {"user": {}}, "error": {"code": "ok", "message": ""}})])
        d = tk.TikTokAbruf(self.env, self.zug, http=h).nutzer()
        self.assertEqual(d, {"data": {"user": {}}})                                         # error.code "ok" = Erfolg
        self.assertEqual(tk._fehler(d), "")
        z = json.loads(self.zug.read_text())
        self.assertEqual((z["access"], z["refresh"]), ("a1", "r1"))
        self.assertEqual(oct(os.stat(self.zug).st_mode & 0o777), "0o600")
        self.assertIn(b"refresh_token=r0", h.anfragen[0][3])
        self.assertTrue(h.anfragen[1][1].startswith("https://open.tiktokapis.com/v2/user/info/?fields="))

    def test_2_401_mit_aktuellem_token_erneuern(self):
        self.zug.parent.mkdir(parents=True)
        self.zug.write_text(json.dumps({"access": "alt", "refresh": "r5", "ablauf": 9e12}))
        h = Http([(401, {"error": {"code": "access_token_invalid"}}), (200, {"access_token": "a2", "refresh_token": "r6"}),
                  (200, {"data": {"videos": []}, "error": {"code": "ok"}})])
        d = tk.TikTokAbruf(self.env, self.zug, http=h).videos()
        self.assertEqual(d["data"], {"videos": []})
        self.assertIn(b"refresh_token=r5", h.anfragen[1][3])
        self.assertEqual(h.anfragen[2][0], "POST")
        self.assertEqual(json.loads(h.anfragen[2][3]), {"max_count": 20})
        self.assertEqual(json.loads(self.zug.read_text())["refresh"], "r6")

    def test_3_api_fehler_im_koerper(self):
        self.zug.parent.mkdir(parents=True)
        self.zug.write_text(json.dumps({"access": "a", "refresh": "r", "ablauf": 9e12}))
        h = Http([(200, {"error": {"code": "scope_not_authorized", "message": "scope"}})])
        self.assertEqual(tk.TikTokAbruf(self.env, self.zug, http=h).nutzer()["error"]["message"], "scope")

    def test_4_nur_leserechte_und_pkce_hex(self):
        self.assertEqual(sorted(tk.SCOPES), ["user.info.basic", "user.info.stats", "video.list"])
        self.assertFalse(tk.verfuegbar({"TIKTOK_CLIENT_KEY": "a", "TIKTOK_CLIENT_SECRET": "b"}))
        from deploy import tiktok_oauth as to
        v, c = to.pkce()
        self.assertTrue(43 <= len(v) <= 128)
        self.assertEqual(c, hashlib.sha256(v.encode()).hexdigest())                         # TikTok Desktop: hex, nicht base64url
        self.assertIn('"code_challenge_method": "S256"', SKRIPT)
        self.assertIn("getpass.getpass", SKRIPT)
        self.assertIn("input=json.dumps(werte)", SKRIPT)


class TestN6eEinbindung(unittest.TestCase):
    def test_1_tageslauf_luecken_bot(self):
        self.assertLess(st.TEILE.index("tiktok"), st.TEILE.index("luecken"))
        self.assertIn(("stand", "tiktok"), sl.REIHEN)
        auf = BOT.split("def _social_aufgaben(ctx, jetzt) -> dict:")[1].split("\ndef ")[0]
        self.assertIn('"tiktok": tiktok', auf)
        self.assertIn('return True, "nicht eingerichtet"', auf.split("def tiktok():")[1].split("def ")[0])
        loop = BOT.split("def _start_social_loop(ctx) -> None:")[1].split("\ndef ")[0]
        self.assertLess(loop.index('st.neu_einrichten(status, jetzt.date().isoformat(), "tiktok")'), loop.index("st.faellige_teile(status, jetzt)"))
        self.assertIn("tiktokcdn-eu.com", mz.BILD_HOSTS)


if __name__ == "__main__":
    unittest.main()
