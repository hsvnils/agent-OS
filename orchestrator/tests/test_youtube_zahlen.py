"""SOCIAL_ZAHLEN_NETZ N6c (CEO-Freigabe N6b 2026-12-08): YouTube-Zahlen des eigenen Kanals jeden Tag sichern."""
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from orchestrator.core import meta_zahlen as mz
from orchestrator.core import social_luecken as sl
from orchestrator.core import social_tageslauf as st
from orchestrator.core import youtube_zahlen as yz
from orchestrator.core.reichweite import Reichweite

ROOT = Path(__file__).resolve().parents[2]
BOT = (ROOT / "orchestrator" / "channels" / "telegram" / "bot.py").read_text(encoding="utf-8")
SKRIPT = (ROOT / "deploy" / "youtube_oauth.py").read_text(encoding="utf-8")
H = date(2026, 12, 20)
START = date(2026, 11, 2)                                   # Kanalstart (Montag)


class Abruf:
    """Attrappe fuer YouTube Data + Analytics; Tageswerte bis `bis` (Verzug), ohne die Tage in `leer`."""

    def __init__(self, *, bis=H - timedelta(days=3), leer=(), geld=True, kanal=True):
        self.bis, self.leer, self.geld, self.kanal, self.berichte = bis, set(leer), geld, kanal, []

    def daten(self, res, p):
        if res == "channels":
            return {"items": [{"id": "UC1", "snippet": {"publishedAt": f"{START.isoformat()}T10:00:00Z"},
                               "statistics": {"subscriberCount": "1200", "viewCount": "50000", "videoCount": "2"},
                               "contentDetails": {"relatedPlaylists": {"uploads": "UU1"}}}]} if self.kanal else {"items": []}
        if res == "playlistItems":
            return {"items": [{"contentDetails": {"videoId": "V1"}}, {"contentDetails": {"videoId": "V2"}}]}
        if res == "videos":
            return {"items": [{"id": "V1", "statistics": {"viewCount": "900", "likeCount": "40", "commentCount": "5"},
                               "snippet": {"publishedAt": f"{(H - timedelta(days=5)).isoformat()}T18:00:00Z"},
                               "contentDetails": {"duration": "PT45S"}},
                              {"id": "V2", "statistics": {"viewCount": "3000", "likeCount": "100", "commentCount": "12"},
                               "snippet": {"publishedAt": f"{START.isoformat()}T18:00:00Z"},
                               "contentDetails": {"duration": "PT12M3S"}}]}
        return {"items": []}

    def bericht(self, p):
        self.berichte.append(dict(p))
        if p.get("dimensions") != "day":
            return {"columnHeaders": [{"name": "country"}, {"name": "views"}], "rows": [["DE", 800], ["AT", 50]]}
        if "estimatedRevenue" in p["metrics"] and not self.geld:
            return {"error": {"message": "Forbidden", "code": 403}}
        met = p["metrics"].split(",")
        ab, ende = date.fromisoformat(p["startDate"]), min(date.fromisoformat(p["endDate"]), self.bis)
        tage = [ab + timedelta(days=i) for i in range((ende - ab).days + 1) if (ab + timedelta(days=i)).isoformat() not in self.leer]
        return {"columnHeaders": [{"name": "day"}] + [{"name": m} for m in met],
                "rows": [[t.isoformat()] + [10 if m != "estimatedRevenue" else 1.25 for m in met] for t in tage]}


def _meta():
    return mz.MetaZahlen(Path(tempfile.mkdtemp()) / "log.jsonl")


def _rw():
    return Reichweite(Path(tempfile.mkdtemp()) / "log.jsonl")


class TestN6cLauf(unittest.TestCase):
    def test_1_erster_lauf_holt_ganze_historie_und_alles(self):
        meta, rw, a = _meta(), _rw(), Abruf()
        res = yz.youtube_lauf(meta, rw, a, H)
        tage = meta.tage("youtube")
        self.assertEqual(min(tage), START.isoformat())                                      # ab Kanalstart
        self.assertEqual(max(tage), (H - timedelta(days=3)).isoformat())
        self.assertEqual(res["letzter_tag"], (H - timedelta(days=3)).isoformat())
        self.assertEqual(tage[START.isoformat()]["aufrufe"], 10)
        self.assertEqual(set(tage[START.isoformat()]), set(yz.TAG_METRIKEN.values()))
        self.assertEqual(meta.tage("youtube", "einnahmen")[START.isoformat()]["summe"], 1.25)
        self.assertEqual(meta.tage("youtube", "einnahmen")[START.isoformat()]["waehrung"], "EUR")
        self.assertEqual(meta.tage("youtube", "stand")[H.isoformat()], {"follower": 1200, "aufrufe_gesamt": 50000, "videos": 2})
        self.assertIn("laender", meta.tage("youtube", "demografie")[H.isoformat()])
        b = meta.letzte("beitrag", "youtube")
        self.assertEqual((b["V1"]["views"], b["V1"]["total_interactions"], b["V2"]["dauer_sek"]), (900, 45, 723))
        self.assertTrue(any(p.get("currency") == "EUR" for p in a.berichte))
        from googleapiclient.discovery import build                                         # Parameter gueltig (offline)
        an = build("youtubeAnalytics", "v2", developerKey="x", cache_discovery=False, static_discovery=True)
        for p in a.berichte:
            an.reports().query(**p)
        y = build("youtube", "v3", developerKey="x", cache_discovery=False, static_discovery=True)
        y.channels().list(part="snippet,statistics,contentDetails", mine=True)
        y.playlistItems().list(part="contentDetails", playlistId="UU1", maxResults=50, pageToken="x")
        y.videos().list(part="statistics,snippet,contentDetails", id="V1,V2")
        w = rw.wochen()["youtube"]
        self.assertEqual(w["2026-11-02"]["werte"]["aufrufe"], 70)                           # volle Woche, 7 x 10
        self.assertEqual(w["2026-11-02"]["werte"]["follower_neu"], 0)                       # 70 gewonnen - 70 verloren
        self.assertEqual(w["2026-11-02"]["quellen"]["aufrufe"], "api")

    def test_2_zweiter_lauf_nur_neues_kein_doppelter_tag(self):
        meta, rw = _meta(), _rw()
        yz.youtube_lauf(meta, rw, Abruf(), H)
        a = Abruf()
        res = yz.youtube_lauf(meta, rw, a, H)
        self.assertEqual((res["tage_neu"], res["einnahmen_neu"], res["wochen"]), (0, 0, 0))
        self.assertEqual(min(p["startDate"] for p in a.berichte if p.get("dimensions") == "day"),
                         (H - timedelta(days=yz.NACHLAUF_TAGE)).isoformat())                 # kein neuer Rueckblick
        roh = [json.loads(z) for z in meta.pfad.read_text().splitlines()]
        self.assertEqual(sum(1 for e in roh if e.get("typ") == "stand" and e.get("plattform") == "youtube"), 1)
        self.assertEqual(sum(1 for e in roh if e.get("typ") == "demografie" and e.get("plattform") == "youtube"), 1)
        yz.youtube_lauf(meta, rw, Abruf(), H + timedelta(days=1))                          # naechster Tag, Stand gleich
        self.assertEqual(sorted(meta.tage("youtube", "stand")), [H.isoformat(), (H + timedelta(days=1)).isoformat()])

    def test_3_einnahmen_fehler_bricht_nicht_ab(self):
        meta = _meta()
        res = yz.youtube_lauf(meta, _rw(), Abruf(geld=False), H)
        self.assertIn("einnahmen", res["fehler"])
        self.assertTrue(meta.tage("youtube"))
        self.assertEqual(meta.tage("youtube", "einnahmen"), {})
        self.assertEqual(yz.lauf_ok(res, H), (True, ""))

    def test_4_lauf_ok_mit_verzug(self):
        self.assertEqual(yz.lauf_ok({"letzter_tag": (H - timedelta(days=4)).isoformat(), "fehler": {}}, H), (True, ""))
        ok, f = yz.lauf_ok({"letzter_tag": (H - timedelta(days=5)).isoformat(), "fehler": {}}, H)
        self.assertFalse(ok)
        res = yz.youtube_lauf(_meta(), _rw(), Abruf(kanal=False), H)
        self.assertEqual(yz.lauf_ok(res, H)[0], False)
        self.assertIn("kanal", res["fehler"])

    def test_5_probe_schreibt_nichts(self):
        meta = _meta()
        yz.youtube_lauf(meta, _rw(), Abruf(), H, probe=True)
        self.assertFalse(meta.pfad.exists() and meta.pfad.read_text().strip())


class TestN6cNetz(unittest.TestCase):
    def test_1_luecke_wird_ueber_youtube_nachgeholt_nie_als_verloren(self):
        meta, rw = _meta(), _rw()
        alt = (H - timedelta(days=sl.PRUEF_TAGE)).isoformat()                              # letzter Tag im Fenster
        yz.youtube_lauf(meta, rw, Abruf(leer={(H - timedelta(days=10)).isoformat(), alt}), H)
        l = sl.luecken(meta, H)
        self.assertEqual(l[("tag", "youtube")], [alt, (H - timedelta(days=10)).isoformat()])
        aufrufe = []
        yt = lambda n: (aufrufe.append(n), yz.youtube_lauf(meta, rw, Abruf(), H, tage=n))[1]   # noqa: E731
        res = sl.nachtragen(meta, rw, H, youtube=yt)
        self.assertEqual(aufrufe, [sl.PRUEF_TAGE + 1])
        self.assertEqual(res["nachgetragen"].get("youtube/tag"), 2)
        self.assertNotIn(("tag", "youtube"), sl.luecken(meta, H))
        # Gegenprobe Rand: liefert YouTube den Tag nicht, bleibt er offen -- nie „verloren“
        meta2 = _meta()
        yz.youtube_lauf(meta2, _rw(), Abruf(leer={alt}), H)
        res2 = sl.nachtragen(meta2, _rw(), H, youtube=lambda n: yz.youtube_lauf(meta2, _rw(), Abruf(leer={alt}), H, tage=n))
        self.assertEqual([f for f in res2["fehlt_neu"] if f["reihe"].startswith("youtube/")], [])
        self.assertEqual(res2["offen"].get("youtube/tag"), [alt])

    def test_2_verzug_ist_keine_luecke(self):
        meta = _meta()
        yz.youtube_lauf(meta, _rw(), Abruf(), H)                                            # Daten bis H-3
        self.assertNotIn(("tag", "youtube"), sl.luecken(meta, H))
        a = sl.abdeckung(meta, H)
        r = next(x for x in a["reihen"] if x["id"] == "youtube/tag")
        self.assertEqual(r["zellen"][-3:], ["morgen"] * 3)                                 # H-2, H-1, heute: kommt noch
        self.assertEqual(r["zellen"][-4], "ok")                                            # H-3 schon geliefert
        self.assertEqual(r["gesichert"], r["erwartet"])

    def test_3_ohne_youtube_daten_keine_reihe(self):
        a = sl.abdeckung(_meta(), H)
        self.assertFalse([x for x in a["reihen"] if x["id"].startswith("youtube/")])
        self.assertFalse([r for r in sl.luecken(_meta(), H) if r[1] == "youtube"])

    def test_4_neu_einrichten_nach_zustimmung(self):
        s = st.Tagesstatus(Path(tempfile.mkdtemp()) / "t.json")
        jetzt = __import__("datetime").datetime(2026, 12, 8, 9, 0)
        s.ergebnis("2026-12-08", "youtube", True, st.NICHT_EINGERICHTET, jetzt)
        self.assertEqual(s.teil("2026-12-08", "youtube")["hinweis"], st.NICHT_EINGERICHTET)
        self.assertTrue(st.neu_einrichten(s, "2026-12-08", "youtube"))
        self.assertIn("youtube", st.faellige_teile(s, jetzt))                              # laeuft sofort erneut
        s.ergebnis("2026-12-08", "youtube", True, "", jetzt)                               # echter Erfolg: bleibt
        self.assertFalse(st.neu_einrichten(s, "2026-12-08", "youtube"))
        self.assertNotIn("hinweis", s.teil("2026-12-08", "youtube"))

    def test_5_bot_verdrahtung(self):
        auf = BOT.split("def _social_aufgaben(ctx, jetzt) -> dict:")[1].split("\ndef _start_social_loop")[0]
        self.assertIn('"youtube": youtube', auf)
        self.assertIn('return True, "nicht eingerichtet"', auf)
        self.assertEqual(st.NICHT_EINGERICHTET, "nicht eingerichtet")
        self.assertIn("_yz.lauf_ok(yr, jetzt.date())", auf)
        self.assertIn('if k != "einnahmen"', auf)                                         # nicht monetarisiert: kein Alarm
        self.assertIn("youtube=(lambda n: youtube_abruf(tage=n)) if _yz.verfuegbar(env) else None", auf)
        loop = BOT.split("def _start_social_loop(ctx) -> None:")[1].split("\ndef ")[0]
        self.assertLess(loop.index('st.neu_einrichten(status, jetzt.date().isoformat(), "youtube")'),
                        loop.index("st.faellige_teile(status, jetzt)"))
        self.assertIn("youtube", st.TEILE)
        self.assertLess(st.TEILE.index("youtube"), st.TEILE.index("luecken"))


class TestN6cZugang(unittest.TestCase):
    def test_1_nur_drei_leserechte(self):
        self.assertEqual(len(yz.SCOPES), 3)
        self.assertTrue(all(s.endswith(".readonly") for s in yz.SCOPES))
        self.assertEqual(yz.TOKEN_SCHLUESSEL, "YOUTUBE_OAUTH_REFRESH_TOKEN")              # eigener Schluessel
        self.assertNotEqual(yz.TOKEN_SCHLUESSEL, "GOOGLE_OAUTH_REFRESH_TOKEN")
        self.assertFalse(yz.verfuegbar({"GOOGLE_OAUTH_CLIENT_ID": "a", "GOOGLE_OAUTH_CLIENT_SECRET": "b"}))
        self.assertTrue(yz.verfuegbar({"GOOGLE_OAUTH_CLIENT_ID": "a", "GOOGLE_OAUTH_CLIENT_SECRET": "b",
                                       yz.TOKEN_SCHLUESSEL: "c"}))

    def test_2_skript_prueft_kanal_und_rechte_und_zeigt_keinen_token(self):
        self.assertIn('KANAL = "UCnVtM0CzbXtyh2YLzChHeMw"', SKRIPT)
        self.assertIn('if a.kanal and kanal.get("id") != a.kanal:', SKRIPT)
        self.assertIn("fehlend = [s for s in SCOPES if s not in (creds.scopes or [])]", SKRIPT)
        for zeile in SKRIPT.splitlines():
            if "print(" in zeile:
                self.assertNotIn("refresh_token", zeile)
                self.assertNotIn("tok", zeile.replace("TOKEN_SCHLUESSEL", ""))
        self.assertLess(SKRIPT.index("Test: Analytics-Bericht ok"), SKRIPT.index("env_setzen(creds.refresh_token)"))

    def test_3_env_eintrag_ersetzt_genau_eine_zeile(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("youtube_oauth", ROOT / "deploy" / "youtube_oauth.py")
        modul = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modul)
        p = Path(tempfile.mkdtemp()) / ".env"
        p.write_text("A=1\nGOOGLE_OAUTH_REFRESH_TOKEN=g\n")
        modul.env_setzen("neu1", p)
        modul.env_setzen("neu2", p)
        z = p.read_text().splitlines()
        self.assertEqual(z, ["A=1", "GOOGLE_OAUTH_REFRESH_TOKEN=g", "YOUTUBE_OAUTH_REFRESH_TOKEN=neu2"])


APP_JS = (ROOT / "orchestrator" / "channels" / "web" / "static" / "app-v2.js").read_text(encoding="utf-8")
CSS = (ROOT / "orchestrator" / "channels" / "web" / "static" / "style-v2.css").read_text(encoding="utf-8")


class TestUebersichtMitYouTube(unittest.TestCase):
    """CEO 2026-12-08: YouTube in der Social-Media-Uebersicht mitrechnen (Abonnenten zaehlen wie Follower)."""

    def _meta(self):
        meta, rw = _meta(), _rw()
        yz.youtube_lauf(meta, rw, Abruf(), H)                                               # Tage bis H-3, je 10
        meta.schreiben({(H - timedelta(days=i)).isoformat(): {"aufrufe": 100, "interaktionen": 5, "follows": 2, "unfollows": 1,
                                                                "follower": 900} for i in range(1, 15)}, "facebook")
        return meta, rw

    def test_1_follower_und_woche_mit_eigenem_fenster(self):
        meta, rw = self._meta()
        d = mz.dashboard(meta, H)
        self.assertEqual(d["follower"]["youtube"], 1200)
        y = d["woche"]["youtube"]
        self.assertEqual(y["bis"], (H - timedelta(days=3)).isoformat())                    # Verzug: eigenes Fenster
        self.assertEqual((y["tage"], y["aufrufe"], y["aufrufe_vorher"]), (7, 70, 70))      # 7 volle Tage, nicht 4
        self.assertEqual(y["interaktionen"], 7 * 30)                                       # Likes + Kommentare + Shares
        self.assertEqual(y["follower_netto"], 0)
        self.assertEqual(d["woche"]["facebook"]["bis"], (H - timedelta(days=1)).isoformat())
        self.assertIn("youtube", d["reihe"][0])

    def test_2_abonnenten_verlauf_rueckgerechnet(self):
        meta = _meta()
        meta.schreiben({(H - timedelta(days=i)).isoformat(): {"follows": 3, "unfollows": 1} for i in range(4, 10)}, "youtube")
        meta.eintragen([{"typ": "stand", "plattform": "youtube", "datum": H.isoformat(), "werte": {"follower": 500}}])
        v = mz.youtube_follower_verlauf(meta, (H - timedelta(days=90)).isoformat())
        self.assertEqual(v[H.isoformat()], 500)
        self.assertEqual(v[(H - timedelta(days=4)).isoformat()], 500)                     # Ende des letzten Tages
        self.assertEqual(v[(H - timedelta(days=9)).isoformat()], 500 - 5 * 2)              # je Tag netto +2 zurueck
        a = mz.dashboard_ausbau(meta, H, rw=_rw())
        self.assertEqual(a["wachstum"]["youtube"], v)
        self.assertIn("youtube", a["wachstum"]["netto_je_woche"][0])

    def test_3_oberflaeche(self):
        sm = APP_JS.split("function smDashboard(")[1].split("\nfunction ")[0]
        self.assertIn("plus(d.follower.facebook, d.follower.instagram, yfol,", sm)
        self.assertIn('!["facebook", "instagram", "youtube"].includes(p.id)', sm)          # nicht doppelt zaehlen
        self.assertIn("plus(fb.aufrufe, ig.aufrufe, yt.aufrufe)", sm)
        self.assertIn("yt.bis", sm)
        self.assertIn('["youtube", "YouTube", "var(--v2-ak-3)"]', APP_JS.split("function smKurve(")[1].split("\nfunction ")[0])
        self.assertIn('youtube: "var(--v2-ak-3)"', APP_JS)
        self.assertIn("--v2-ak-3: #0e7490;", CSS)
        self.assertIn("--v2-ak-3: #5eead4;", CSS)
        self.assertIn(".v2-mz-drei {", CSS)


if __name__ == "__main__":
    unittest.main()
