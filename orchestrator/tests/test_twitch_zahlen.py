"""SOCIAL_ZAHLEN_NETZ N7 (CEO-Go 2026-12-14): Twitch-Zahlen des Kanals „hanserautisch“ ohne Handarbeit sichern.
Erfundene Daten, keine echte Verbindung."""
import json
import os
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from orchestrator.core import meta_zahlen as mz
from orchestrator.core import social_luecken as sl
from orchestrator.core import social_tageslauf as st
from orchestrator.core import twitch_zahlen as tz

ROOT = Path(__file__).resolve().parents[2]
BOT = (ROOT / "orchestrator" / "channels" / "telegram" / "bot.py").read_text(encoding="utf-8")
SKRIPT = (ROOT / "deploy" / "twitch_oauth.py").read_text(encoding="utf-8")
H = date(2026, 12, 20)


class Abruf:
    """Attrappe fuer Helix: Kanal, Follower, Abos (optional ohne Affiliate), Bits, VODs, Clips, Streams."""

    def __init__(self, *, affiliate=True, live=None, kanal=True):
        self.affiliate, self.live, self.kanal, self.aufrufe = affiliate, live, kanal, []

    def get(self, pfad, p):
        self.aufrufe.append((pfad, dict(p)))
        if pfad == "users":
            return {"data": [{"id": "42", "login": "hanserautisch"}]} if self.kanal else {"data": []}
        if pfad == "channels/followers":
            return {"total": 812, "data": []}
        if pfad == "subscriptions":
            return {"total": 9, "points": 11, "data": []} if self.affiliate else {"error": {"message": "not affiliate", "code": 400}}
        if pfad == "bits/leaderboard":
            if not self.affiliate:
                return {"error": {"message": "not affiliate", "code": 400}}
            return {"data": [{"score": 300}, {"score": 50}]} if p["started_at"].startswith((H - timedelta(days=1)).isoformat()) else {"data": []}
        if pfad == "videos":
            return {"data": [{"id": "111", "type": "archive", "title": "Derby-Talk", "created_at": f"{(H - timedelta(days=2)).isoformat()}T18:00:00Z",
                              "view_count": 140, "duration": "2h3m4s", "url": "https://www.twitch.tv/videos/111",
                              "thumbnail_url": "https://static-cdn.jtvnw.net/x-%{width}x%{height}.jpg"}]}
        if pfad == "clips":
            return {"data": [{"id": "Clip1", "title": "Tor!", "created_at": f"{(H - timedelta(days=2)).isoformat()}T19:00:00Z",
                              "view_count": 77, "duration": 28.5, "url": "https://clips.twitch.tv/Clip1", "thumbnail_url": ""}]}
        if pfad == "streams":
            return {"data": [self.live] if self.live else []}
        return {"error": {"message": f"unbekannt {pfad}", "code": 404}}


def _meta():
    return mz.MetaZahlen(Path(tempfile.mkdtemp()) / "meta_zahlen" / "log.jsonl")


class TestN7Tageslauf(unittest.TestCase):
    def test_1_stand_inhalte_tageswerte(self):
        m = _meta()
        r = tz.twitch_lauf(m, Abruf(), H)
        self.assertEqual(r["stand"], {"follower": 812, "abonnenten": 9, "abo_punkte": 11, "vods": 1, "clips": 1})
        self.assertEqual(tz.lauf_ok(r), (True, ""))
        self.assertEqual(m.tage("twitch", "stand")[H.isoformat()]["follower"], 812)
        tage = m.tage("twitch")
        self.assertEqual(len(tage), tz.NACHLAUF_TAGE)
        self.assertEqual(tage[(H - timedelta(days=1)).isoformat()]["bits"], 350)
        b = {e["id"]: e for e in m.letzte_ereignisse().values() if e.get("typ") == "beitrag" and e.get("plattform") == "twitch"}
        self.assertEqual((b["v111"]["format"], b["v111"]["werte"]["views"], b["v111"]["werte"]["dauer_sek"]), ("VOD", 140, 7384))
        self.assertEqual((b["cClip1"]["format"], b["cClip1"]["werte"]["dauer_sek"]), ("CLIP", 28))

    def test_2_zweiter_lauf_schreibt_nichts_doppelt(self):
        m = _meta()
        tz.twitch_lauf(m, Abruf(), H)
        n = len(m._log())
        r = tz.twitch_lauf(m, Abruf(), H)
        self.assertEqual((r["tage_neu"], len(m._log())), (0, n))

    def test_3_ohne_affiliate_kein_abbruch(self):
        m = _meta()
        r = tz.twitch_lauf(m, Abruf(affiliate=False), H)
        self.assertEqual(set(r["fehler"]), {"abos", "bits"})
        self.assertTrue(tz.lauf_ok(r)[0])                                                  # Follower gesichert
        self.assertNotIn("bits", m.tage("twitch")[(H - timedelta(days=1)).isoformat()])
        self.assertIn('if k not in ("abos", "bits")', BOT)                                  # kein Alarm dafuer

    def test_4_kanal_fehlt(self):
        r = tz.twitch_lauf(_meta(), Abruf(kanal=False), H)
        self.assertFalse(tz.lauf_ok(r)[0])
        self.assertIn("kanal", r["fehler"])


    def test_5_ohne_follower_nicht_erledigt(self):
        class OhneFollower(Abruf):
            def get(self, pfad, p):
                return {"error": {"message": "kaputt", "code": 500}} if pfad == "channels/followers" else super().get(pfad, p)
        r = tz.twitch_lauf(_meta(), OhneFollower(), H)
        self.assertEqual(tz.lauf_ok(r), (False, "Follower nicht abrufbar (kaputt)"))


class TestN7Live(unittest.TestCase):
    def setUp(self):
        self.m, self.live = _meta(), Path(tempfile.mkdtemp()) / "twitch" / "live.jsonl"
        self.s = {"id": "S1", "type": "live", "viewer_count": 20, "started_at": "2026-12-19T19:00:00Z", "title": "Derby", "game_name": "Just Chatting"}

    def test_1_messen_und_abschliessen(self):
        t0 = datetime(2026, 12, 19, 19, 5, tzinfo=timezone.utc)
        for i, z in enumerate((20, 40, 30)):
            self.s["viewer_count"] = z
            r = tz.live_lauf(self.m, Abruf(live=self.s), self.live, jetzt=t0 + timedelta(minutes=55 * i), uid="42")
            self.assertTrue(r["live"])
        self.assertEqual(self.m.letzte("stream", "twitch"), {})                             # laeuft noch -> nichts abgeschlossen
        r = tz.live_lauf(self.m, Abruf(live=None), self.live, jetzt=t0 + timedelta(hours=2), uid="42")
        self.assertEqual((r["live"], r["neu"]), (False, 1))
        w = self.m.letzte("stream", "twitch")["S1"]
        self.assertEqual((w["spitze"], w["schnitt"], w["dauer_min"], w["stunden_geschaut"]), (40, 30.0, 115, 57.5))
        self.assertEqual(tz.live_lauf(self.m, Abruf(live=None), self.live, uid="42")["neu"], 0)   # nie doppelt
        tw, _ = tz.tageswerte(self.m, Abruf(), "42", date(2026, 12, 20), 1)
        self.assertEqual(tw["2026-12-19"] | {}, {"streams": 1, "stream_minuten": 115, "stunden_geschaut": 57.5,
                                                 "zuschauer_spitze": 40, "bits": 350})

    def test_2_tageslauf_traegt_vergessenen_abschluss_nach(self):
        tz.live_lauf(self.m, Abruf(live=self.s), self.live, jetzt=datetime(2026, 12, 19, 19, 30, tzinfo=timezone.utc), uid="42")
        tz.twitch_lauf(self.m, Abruf(live=None), H, live=self.live)                          # Bot war beim Ende aus
        self.assertIn("S1", self.m.letzte("stream", "twitch"))

    def test_3_berlin_datum(self):
        self.assertEqual(tz._berlin_datum("2026-12-19T23:30:00Z"), "2026-12-20")


class Http:
    def __init__(self, antworten):
        self.antworten, self.anfragen = list(antworten), []

    def __call__(self, methode, url, kopf, daten=None, timeout=30):
        self.anfragen.append((methode, url, kopf, daten))
        return self.antworten.pop(0)


class TestN7Zugang(unittest.TestCase):
    def setUp(self):
        self.env = {"TWITCH_CLIENT_ID": "cid", "TWITCH_CLIENT_SECRET": "sec", "TWITCH_REFRESH_TOKEN": "r0"}
        self.zug = Path(tempfile.mkdtemp()) / "twitch" / "zugang.json"

    def test_1_erneuern_rotiert_und_speichert_geschuetzt(self):
        h = Http([(200, {"access_token": "a1", "refresh_token": "r1", "expires_in": 14000}), (200, {"data": [1]})])
        d = tz.TwitchAbruf(self.env, self.zug, http=h).get("users", {"login": "hanserautisch"})
        self.assertEqual(d, {"data": [1]})
        z = json.loads(self.zug.read_text())
        self.assertEqual((z["access"], z["refresh"]), ("a1", "r1"))
        self.assertEqual(oct(os.stat(self.zug).st_mode & 0o777), "0o600")
        self.assertIn(b"refresh_token=r0", h.anfragen[0][3])
        self.assertEqual(h.anfragen[1][2]["Authorization"], "Bearer a1")
        h2 = Http([(200, {"data": [2]})])                                                   # Token noch gueltig: kein Erneuern
        tz.TwitchAbruf(self.env, self.zug, http=h2).get("users", {})
        self.assertEqual(len(h2.anfragen), 1)

    def test_2_401_erneuert_einmal(self):
        self.zug.parent.mkdir(parents=True)
        self.zug.write_text(json.dumps({"access": "alt", "refresh": "r1", "ablauf": 9e12}))
        h = Http([(401, {"message": "invalid"}), (200, {"access_token": "a2", "refresh_token": "r2", "expires_in": 100}), (200, {"data": []})])
        self.assertEqual(tz.TwitchAbruf(self.env, self.zug, http=h).get("streams", {}), {"data": []})
        self.assertIn(b"refresh_token=r1", h.anfragen[1][3])                                  # aktueller, nicht der .env-Startwert

    def test_3_abgelehnt_gibt_fehler(self):
        h = Http([(400, {"message": "Invalid refresh token"})])
        d = tz.TwitchAbruf(self.env, self.zug, http=h).get("users", {})
        self.assertEqual(d["error"]["code"], 401)

    def test_4_nur_leserechte_und_skript(self):
        self.assertEqual(sorted(tz.SCOPES), ["bits:read", "channel:read:subscriptions", "moderator:read:followers"])
        self.assertFalse(tz.verfuegbar({"TWITCH_CLIENT_ID": "a", "TWITCH_CLIENT_SECRET": "b"}))
        self.assertTrue(tz.verfuegbar(self.env))
        self.assertIn('v.get("login") != KANAL', SKRIPT)
        self.assertIn("getpass.getpass", SKRIPT)
        self.assertIn("input=json.dumps(werte)", SKRIPT)                                    # Werte nur ueber stdin
        from deploy import twitch_oauth as to
        self.assertEqual(to.zeilen_setzen("A=1\nTWITCH_CLIENT_ID=alt\n", {"TWITCH_CLIENT_ID": "neu", "TWITCH_REFRESH_TOKEN": "t"}),
                         "A=1\nTWITCH_CLIENT_ID=neu\nTWITCH_REFRESH_TOKEN=t\n")


class TestN7Einbindung(unittest.TestCase):
    def test_1_tageslauf_luecken_bot(self):
        self.assertLess(st.TEILE.index("twitch"), st.TEILE.index("luecken"))
        self.assertIn(("stand", "twitch"), sl.REIHEN)
        self.assertIn(("tag", "twitch"), sl.NAMEN)
        auf = BOT.split("def _social_aufgaben(ctx, jetzt) -> dict:")[1].split("\ndef ")[0]
        self.assertIn('"twitch": twitch', auf)
        self.assertIn('return True, "nicht eingerichtet"', auf.split("def twitch():")[1].split("def ")[0])
        loop = BOT.split("def _start_social_loop(ctx) -> None:")[1].split("\ndef ")[0]
        self.assertLess(loop.index('st.neu_einrichten(status, jetzt.date().isoformat(), "twitch")'), loop.index("st.faellige_teile(status, jetzt)"))
        self.assertIn("_start_twitch_live_loop(ctx, secrets)", BOT)


if __name__ == "__main__":
    unittest.main()
