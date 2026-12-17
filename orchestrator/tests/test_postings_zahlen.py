"""POSTINGS P1 + P2 (CEO-Go 2026-12-08): alle Kennzahlen je Beitrag, Text und Vorschaubild, Nachholen fuer bisherige Beitraege."""
import io
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from orchestrator.core import meta_zahlen as mz

ROOT = Path(__file__).resolve().parents[2]
BOT = (ROOT / "orchestrator" / "channels" / "telegram" / "bot.py").read_text(encoding="utf-8")
H = date(2026, 12, 8)


def _png(breite=800, hoehe=600) -> bytes:
    from PIL import Image
    aus = io.BytesIO()
    Image.new("RGB", (breite, hoehe), (200, 30, 60)).save(aus, "PNG")
    return aus.getvalue()


def _meta():
    return mz.MetaZahlen(Path(tempfile.mkdtemp()) / "log.jsonl")


class IG:
    """Attrappe Instagram: lehnt facebook_views ab (Code 100), Profil-Aktivitaet 2 (Link-Klicks)."""

    def __init__(self):
        self.abrufe = []

    def __call__(self, pfad, p):
        self.abrufe.append((pfad, dict(p)))
        if pfad == "IG/media":
            return {"data": [{"id": "F1", "timestamp": f"{H.isoformat()}T10:00:00+0000", "media_product_type": "FEED",
                              "media_type": "IMAGE", "permalink": "https://i/F1", "caption": "Hallo HSV",
                              "media_url": "https://scontent.cdninstagram.com/f1.jpg"},
                             {"id": "R1", "timestamp": f"{H.isoformat()}T11:00:00+0000", "media_product_type": "REELS",
                              "media_type": "VIDEO", "permalink": "https://i/R1", "caption": "",
                              "thumbnail_url": "https://scontent.cdninstagram.com/r1.jpg"}]}
        if pfad.endswith("/insights"):
            ms = p["metric"].split(",")
            if "facebook_views" in ms:
                return {"error": {"message": "(#100) not supported", "code": 100}}
            if p.get("breakdown") == "action_type":
                return {"data": [{"name": "profile_activity", "total_value": {"value": 2, "breakdowns": [{"results": [
                    {"dimension_values": ["BIO_LINK_CLICKED"], "value": 2}]}]}}]}
            return {"data": [{"name": m, "values": [{"value": 2 if m == "profile_activity" else 7}]} for m in ms]}
        if pfad in ("F1", "R1", "ALT1", "ALT2"):
            if pfad == "ALT2":
                return {"error": {"message": "(#100) Object does not exist", "code": 100}}
            return {"caption": f"Text {pfad}", "media_url": f"https://scontent.cdninstagram.com/{pfad}.jpg",
                    "media_product_type": "REELS" if pfad == "R1" else "FEED"}
        return {"data": []}


class TestP1Instagram(unittest.TestCase):
    def test_1_alle_kennzahlen_je_format_und_text(self):
        r = mz.ig_beitraege("IG", "T", H, http=IG())
        b = {x["id"]: x for x in r["beitraege"]}
        f = b["F1"]["werte"]
        for k in ("views", "follows", "profile_visits", "profile_activity"):
            self.assertEqual(f[k], 2 if k == "profile_activity" else 7, k)
        self.assertEqual(f["profile_activity_BIO_LINK_CLICKED"], 2)                      # Aufteilung nach Art
        self.assertNotIn("facebook_views", f)                                             # abgelehnt -> fehlt nur sie
        self.assertEqual(b["R1"]["werte"]["reels_skip_rate"], 7)
        self.assertNotIn("follows", b["R1"]["werte"])                                     # Reels: Meta liefert das nicht
        self.assertEqual((b["F1"]["text"], b["F1"]["bild_url"]), ("Hallo HSV", "https://scontent.cdninstagram.com/f1.jpg"))
        self.assertEqual(b["R1"]["bild_url"], "https://scontent.cdninstagram.com/r1.jpg")
        self.assertEqual(r["fehler"], {})

    def test_2_alles_abgelehnt_bleibt_fehler(self):
        http = lambda pfad, p: {"error": {"message": "(#100) kaputt", "code": 100}}   # noqa: E731
        w, msg, code = mz._ig_werte("X", mz.IG_MEDIEN, "T", http)
        self.assertEqual((w, code), ({}, 100))
        self.assertTrue(msg)

    def test_2b_nicht_auf_facebook_geteilt(self):
        """BF-136: Meta lehnt wegen facebook_views die ganze Abfrage ab (Code -1 „Fatal“) -> alles andere trotzdem holen."""
        fatal = {"error": {"message": "Fatal", "code": -1, "error_subcode": 2207086, "is_transient": False,
                           "error_user_title": "Insights sind nicht verfügbar", "error_user_msg": "nicht crossgepostet"}}
        abrufe = []

        def http(pfad, p):
            abrufe.append(p["metric"])
            ms = p["metric"].split(",")
            return fatal if "facebook_views" in ms else {"data": [{"name": m, "values": [{"value": 0 if m == "profile_activity" else 5}]}
                                                                  for m in ms]}
        ohne_nav = tuple(m for m in mz.IG_STORY if m != "navigation")
        for liste in (mz.IG_MEDIEN, ohne_nav):
            abrufe.clear()
            w, msg, _ = mz._ig_werte("X", liste, "T", http)
            self.assertEqual((msg, set(w)), ("", set(liste) - {"facebook_views"}))
            self.assertEqual(len(abrufe), 2)                                              # ein Zusatzabruf, nicht je Kennzahl
        w, msg, code = mz._ig_werte("X", mz.IG_MEDIEN, "T", lambda pfad, p: fatal)         # alles abgelehnt -> Fehler mit Grund
        self.assertEqual((w, code), ({}, -1))
        self.assertIn("nicht crossgepostet", msg)

    def test_2c_story_lauf_ohne_facebook(self):
        def http(pfad, p):
            if pfad == "IG/stories":
                return {"data": [{"id": "S1", "media_type": "IMAGE", "timestamp": f"{H.isoformat()}T07:00:00+0000"}]}
            ms = p["metric"].split(",")
            if "facebook_views" in ms:
                return {"error": {"message": "Fatal", "code": -1}}
            return {"data": [{"name": m, "values": [{"value": 5 if m != "profile_activity" else 0}]} for m in ms]}
        meta = _meta()
        r = mz.stories_lauf(meta, "IG", "T", http=http)
        self.assertEqual((r["neu"], r["fehler"]), (1, {}))
        self.assertEqual(meta.letzte("story")["S1"]["views"], 5)

    def test_3_kennzahl_listen(self):
        self.assertTrue({"follows", "profile_visits", "profile_activity", "facebook_views"} <= set(mz.IG_MEDIEN))
        self.assertIn("reels_skip_rate", mz.IG_REELS)
        self.assertNotIn("follows", mz.IG_REELS)
        self.assertEqual(mz.IG_STORY[-1], "navigation")
        self.assertTrue({"profile_activity", "facebook_views"} <= set(mz.IG_STORY))


class FB:
    def __init__(self, ablehnen=("post_activity_by_action_type_unique",)):
        self.ablehnen, self.abrufe = set(ablehnen), []

    def __call__(self, pfad, p):
        self.abrufe.append((pfad, dict(p)))
        if pfad.endswith("/video_insights"):
            return {"data": [{"name": "post_video_followers", "period": "lifetime", "values": [{"value": 4}]},
                             {"name": "post_video_view_time", "period": "lifetime", "values": [{"value": 900}]}]}
        if pfad.endswith("/insights"):
            ms = p["metric"].split(",")
            if self.ablehnen & set(ms):
                return {"error": {"message": "(#100) The value must be a valid insights metric", "code": 100}}
            return {"data": [{"name": m, "values": [{"value": {"link clicks": 3} if m == "post_clicks_by_type" else 5}]} for m in ms]}
        if pfad == "P/video_reels":
            return {"data": [{"id": "V1", "created_time": f"{H.isoformat()}T09:00:00+0000", "post_id": "P_9",
                              "description": "Reel-Text", "picture": "https://scontent.fbcdn.net/v1.jpg", "length": 31.5}]}
        if pfad == "P/posts":
            return {"data": [{"id": "P_1", "created_time": f"{H.isoformat()}T08:00:00+0000", "status_type": "added_photos",
                              "permalink_url": "https://f/1", "message": "Foto-Text", "full_picture": "https://scontent.fbcdn.net/p1.jpg"},
                             {"id": "P_2", "created_time": f"{H.isoformat()}T07:00:00+0000", "status_type": "added_video",
                              "permalink_url": "https://f/2", "message": "Video"}]}
        return {"data": []}


class TestP1Facebook(unittest.TestCase):
    def test_1_neue_kennzahlen_text_bild_robust(self):
        r = mz.fb_beitraege("P", "T", H, http=FB())
        b = {x["id"]: x for x in r["beitraege"]}
        self.assertEqual(b["P_1"]["werte"]["post_clicks_by_type_link_clicks"], 3)          # Leerzeichen -> _
        self.assertNotIn("post_activity_by_action_type_unique", b["P_1"]["werte"])     # abgelehnt -> nur sie fehlt
        self.assertEqual(b["P_1"]["werte"]["post_media_view"], 5)
        self.assertNotIn("post_video_views", b["P_1"]["werte"])                          # Foto: keine Videowerte
        self.assertEqual(b["P_2"]["werte"]["post_video_views"], 5)                       # Video: mit Videowerten
        self.assertEqual((b["P_1"]["text"], b["P_1"]["bild_url"]), ("Foto-Text", "https://scontent.fbcdn.net/p1.jpg"))
        v = b["V1"]["werte"]
        self.assertEqual((v["post_video_followers"], v["post_video_view_time"], v["laenge_sek"]), (4, 900, 31.5))
        self.assertEqual(b["V1"]["text"], "Reel-Text")
        self.assertIn("message,full_picture", mz.FB_POST_FELDER)
        self.assertIn("description,picture,length", mz.FB_REEL_FELDER)
        self.assertEqual(r["fehler"], {})


class TestP2Inhalte(unittest.TestCase):
    def test_1_text_einmal_bild_einmal_klein(self):
        meta, geladen = _meta(), []
        laden = lambda url: (geladen.append(url), _png())[1]   # noqa: E731
        b = [{"id": "F1", "text": "Hallo", "bild_url": "https://scontent.cdninstagram.com/f1.jpg"}]
        self.assertEqual(mz.inhalte_sichern(meta, "instagram", b, laden=laden), {"texte": 1, "bilder": 1})
        self.assertEqual(mz.inhalte_sichern(meta, "instagram", b, laden=laden), {"texte": 0, "bilder": 0})   # nichts doppelt
        self.assertEqual(len(geladen), 1)
        from PIL import Image
        im = Image.open(meta.bild_pfad("instagram", "F1"))
        self.assertLessEqual(max(im.size), mz.BILD_KANTE)
        self.assertLess(meta.bild_pfad("instagram", "F1").stat().st_size, 50_000)
        mz.inhalte_sichern(meta, "instagram", [{"id": "F1", "text": "Hallo!"}], laden=laden)  # Text geaendert
        self.assertEqual(meta.texte()["instagram|F1"]["text"], "Hallo!")
        self.assertEqual(len(meta.texte_pfad.read_text().splitlines()), 2)

    def test_2_bild_nur_von_meta_und_youtube(self):
        with mock.patch("urllib.request.urlopen") as uo:
            self.assertIsNone(mz._bild_laden("https://boese.example.com/x.jpg"))
            self.assertIsNone(mz._bild_laden("http://scontent.cdninstagram.com/x.jpg"))   # nur https
            self.assertIsNone(mz._bild_laden("https://cdninstagram.com.boese.de/x.jpg"))
            uo.assert_not_called()
            uo.return_value.__enter__.return_value.read.return_value = b"bild"
            self.assertEqual(mz._bild_laden("https://scontent-fra.cdninstagram.com/x.jpg"), b"bild")
            self.assertEqual(mz._bild_laden("https://i.ytimg.com/vi/x/mqdefault.jpg"), b"bild")

    def test_3_kein_bild_ohne_gueltige_daten(self):
        meta = _meta()
        mz.inhalte_sichern(meta, "facebook", [{"id": "P_1", "bild_url": "https://scontent.fbcdn.net/x"}], laden=lambda u: b"kein bild")
        self.assertFalse(meta.bild_pfad("facebook", "P_1").exists())

    def test_4_laeufe_sichern_inhalte(self):
        meta = _meta()
        with mock.patch.object(mz, "_bild_laden", return_value=_png()):
            mz.instagram_lauf(meta, mock.Mock(wochen=lambda: {}), "IG", "T", H, http=IG(), tage=1, wochen=0)
            mz.facebook_lauf(meta, mock.Mock(wochen=lambda: {}), "P", "T", H, tage=1, http=FB(), einnahmen=False)
        t = meta.texte()
        self.assertEqual((t["instagram|F1"]["text"], t["facebook|P_1"]["text"], t["facebook|V1"]["text"]),
                         ("Hallo HSV", "Foto-Text", "Reel-Text"))
        self.assertTrue(meta.bild_pfad("instagram", "R1").exists())
        self.assertTrue(meta.bild_pfad("facebook", "V1").exists())


class TestP1Nachholen(unittest.TestCase):
    def _mit_alten(self):
        meta = _meta()
        meta.eintragen([{"typ": "beitrag", "plattform": "instagram", "id": i, "format": "FEED", "datum": d, "stand_am": d,
                         "werte": {"views": 100}, "er_follower": 1.5, "link": f"https://i/{i}"}
                        for i, d in (("ALT1", "2025-01-02"), ("ALT2", "2024-05-01"))])
        return meta

    def test_1_je_lauf_begrenzt_neueste_zuerst_bis_alle_fertig(self):
        meta = self._mit_alten()
        with mock.patch.object(mz, "_bild_laden", return_value=_png()):
            r1 = mz.anreichern(meta, instagram=("IG", "T"), http=IG(), je_lauf=1, heute=H)
            self.assertEqual(r1["instagram"], {"geholt": 1, "offen": 1, "neu": 1})
            self.assertTrue(meta.texte()["instagram|ALT1"]["angereichert"])              # neuester zuerst
            r2 = mz.anreichern(meta, instagram=("IG", "T"), http=IG(), je_lauf=1, heute=H)
            self.assertEqual(r2["instagram"]["offen"], 0)
            self.assertTrue(meta.texte()["instagram|ALT2"]["angereichert"])              # geloescht -> erledigt
            r3 = mz.anreichern(meta, instagram=("IG", "T"), http=IG(), je_lauf=5, heute=H)
            self.assertEqual(r3["instagram"]["geholt"], 0)
        e = meta.letzte_ereignisse()["instagram|beitrag|ALT1"]
        self.assertEqual((e["werte"]["views"], e["werte"]["follows"], e["er_follower"]), (7, 7, 1.5))   # ER bleibt alt
        self.assertEqual(meta.texte()["instagram|ALT1"]["text"], "Text ALT1")
        self.assertTrue(meta.bild_pfad("instagram", "ALT1").exists())

    def test_2_facebook_ueber_listen(self):
        meta = _meta()
        meta.eintragen([{"typ": "beitrag", "plattform": "facebook", "id": i, "format": f, "datum": "2026-11-01",
                         "stand_am": "2026-11-01", "werte": {"post_media_view": 1}}
                        for i, f in (("P_1", "added_photos"), ("V1", "REEL"), ("P_WEG", "added_photos"))])
        with mock.patch.object(mz, "_bild_laden", return_value=_png()):
            r = mz.anreichern(meta, seite=("P", "T"), http=FB(ablehnen=()), heute=H)
        self.assertEqual(r["facebook"]["geholt"], 3)
        t = meta.texte()
        self.assertEqual((t["facebook|P_1"]["text"], t["facebook|V1"]["text"]), ("Foto-Text", "Reel-Text"))
        self.assertTrue(t["facebook|P_WEG"]["angereichert"])                              # nicht mehr in den Listen
        self.assertEqual(meta.letzte_ereignisse()["facebook|beitrag|V1"]["werte"]["post_video_followers"], 4)
        self.assertEqual(mz.anreichern(meta, seite=("P", "T"), http=FB(), heute=H), {})   # alles erledigt: keine Listen

    def test_3_bot_holt_jede_nacht_nach(self):
        auf = BOT.split("def _social_aufgaben(ctx, jetzt) -> dict:")[1].split("\ndef _start_social_loop")[0]
        self.assertIn("_mz.anreichern(meta(), seite=_mz.seite_aus_env(env), instagram=_mz.instagram_aus_env(env))", auf)


class TestP1YouTube(unittest.TestCase):
    def test_1_je_video_analytics_text_bild(self):
        from orchestrator.core import youtube_zahlen as yz
        from orchestrator.tests.test_youtube_zahlen import Abruf, _rw

        class A(Abruf):
            def bericht(self, p):
                if p.get("dimensions") == "video":
                    self.berichte.append(dict(p))
                    met = p["metrics"].split(",")
                    return {"columnHeaders": [{"name": "video"}] + [{"name": m} for m in met],
                            "rows": [["V1"] + [3 if m == "subscribersGained" else 1 for m in met]]}
                return super().bericht(p)

            def daten(self, res, p):
                d = super().daten(res, p)
                if res == "videos":
                    for v in d["items"]:
                        v["snippet"].update({"title": f"Titel {v['id']}", "description": "Beschreibung",
                                             "thumbnails": {"medium": {"url": f"https://i.ytimg.com/vi/{v['id']}/mq.jpg"}}})
                return d
        meta = _meta()
        with mock.patch.object(mz, "_bild_laden", return_value=_png()):
            yz.youtube_lauf(meta, _rw(), A(), date(2026, 12, 20))
        b = meta.letzte("beitrag", "youtube")
        self.assertEqual((b["V1"]["follows"], b["V1"]["minuten"], b["V1"]["views"]), (3, 1, 900))   # Abonnenten je Video
        self.assertNotIn("follows", b["V2"])                                               # keine Analytics-Zeile
        self.assertEqual(meta.texte()["youtube|V1"]["text"], "Titel V1\nBeschreibung")
        self.assertTrue(meta.bild_pfad("youtube", "V2").exists())


if __name__ == "__main__":
    unittest.main()


# --- P4: alle Konto-, Seiten- und Beitragszahlen (CEO 2026-12-08) -----------------------------------------------------
class TestP4Alles(unittest.TestCase):
    def test_1_listen_je_inhalt(self):
        self.assertIn("reposts", mz.IG_MEDIEN)
        self.assertIn("reposts", mz.IG_REELS)
        self.assertTrue({"reposts", "link_clicks"} <= set(mz.IG_STORY))
        self.assertEqual(mz.IG_STORY[-1], "navigation")
        for m in ("post_video_views_sound_on", "post_video_views_15s", "post_video_view_time_by_age_bucket_and_gender",
                  "post_video_view_time_by_country_id", "post_video_retention_graph_autoplayed"):
            self.assertIn(m, mz.FB_VIDEO)
        self.assertFalse([m for m in mz.FB_VIDEO if "ad_break" in m])                   # nur mit Monetarisierungsrecht

    def test_2_aufteilungen_als_felder(self):
        self.assertEqual(mz._flach("post_video_view_time_by_country_id", {"Germany (DE)": 5, "Czech Republic (CZ)": 1}),
                         {"post_video_view_time_by_country_id_germany_de": 5, "post_video_view_time_by_country_id_czech_republic_cz": 1})
        self.assertEqual(mz._flach("post_video_view_time_by_age_bucket_and_gender", {"M.25-34": 9}),
                         {"post_video_view_time_by_age_bucket_and_gender_m.25_34": 9})
        self.assertEqual(mz._flach("post_video_retention_graph_autoplayed", {"1": 0.5, "0": 1.0}), {"retention_auto": [1.0, 0.5]})
        self.assertEqual(mz._flach("post_video_retention_graph_clicked_to_play", {"0": 1.0}), {"retention_klick": [1.0]})

    def test_3_aufrufe_je_beitrag_nach_herkunft(self):
        def http(pfad, p):
            bd = p.get("breakdown")
            return {"data": [{"values": [{"value": 70, bd: "1"}, {"value": 30, bd: "0"}]}]}
        self.assertEqual(mz._fb_herkunft("P_1", "T", http), {"post_media_view_follower": 70, "post_media_view_nichtfollower": 30,
                                                            "post_media_view_werbung": 70, "post_media_view_organisch": 30})

    def test_3b_herkunft_landet_am_beitrag(self):
        def http(pfad, p):
            bd = p.get("breakdown")
            if bd:
                return {"data": [{"values": [{"value": 8, bd: "1"}, {"value": 2, bd: "0"}]}]}
            if pfad.endswith("/video_insights"):
                return {"data": []}
            return {"data": [{"name": m, "values": [{"value": 1}]} for m in p["metric"].split(",")]}
        b, _, _ = mz._fb_post({"id": "P_1", "status_type": "added_photos"}, H.isoformat(), "T", http)
        self.assertEqual((b["werte"]["post_media_view_follower"], b["werte"]["post_media_view_organisch"]), (8, 2))
        r, _, _ = mz._fb_reel({"id": "V1", "post_id": "9"}, H.isoformat(), "P", "T", http)
        self.assertEqual(r["werte"]["post_media_view_nichtfollower"], 2)

    def test_4_seite_alle_tageswerte_und_follower_nach_land(self):
        tag = H - timedelta(days=1)
        ende = f"{H.isoformat()}T08:00:00+0000"

        def http(pfad, p):
            m = p.get("metric")
            if m in mz.SEITE_STAND:
                return {"data": [{"values": [{"value": {"DE": 900, "AT": 20}, "end_time": ende}]}]}
            if m == "page_actions_post_reactions_total":
                return {"data": [{"values": [{"value": {"like": 79, "love": 7}, "end_time": ende}]}]}
            if p.get("breakdown") == "is_from_ads":
                return {"data": [{"values": [{"value": 5, "end_time": ende, "is_from_ads": "1"}, {"value": 95, "end_time": ende, "is_from_ads": "0"}]}]}
            if m in mz.SEITE_TAG or p.get("period") == "day":
                return {"data": [{"values": [{"value": 3, "end_time": ende}]}]}
            return {"data": []}
        d = mz.abrufen("P", "T", H, tage=2, http=http)
        w = d["tage"][tag.isoformat()]
        self.assertEqual((w["reaktionen_like"], w["reaktionen_love"], w["aktionen"], w["video_30s"]), (79, 7, 3, 3))
        self.assertEqual((w["aufrufe_werbung"], w["aufrufe_organisch"]), (5, 95))
        self.assertEqual(d["stand"], {"country": {"DE": 900, "AT": 20}, "city": {"DE": 900, "AT": 20}})
        meta = _meta()
        with mock.patch.object(mz, "abrufen", return_value=d):
            mz.facebook_lauf(meta, mock.Mock(wochen=lambda: {}), "P", "T", H, beitraege=False, einnahmen=False)
            mz.facebook_lauf(meta, mock.Mock(wochen=lambda: {}), "P", "T", H, beitraege=False, einnahmen=False)
        self.assertEqual(meta.tage("facebook", "demografie"), {H.isoformat(): d["stand"]})
        roh = [json.loads(z) for z in meta.pfad.read_text().splitlines()]
        self.assertEqual(sum(1 for e in roh if e.get("typ") == "demografie"), 1)                # einmal je Tag

    def test_5_instagram_konto_zielgruppe_und_profil_klicks(self):
        self.assertTrue({"reposts", "website_clicks"} <= set(mz.IG_KONTO))
        gruppen = {bd: ms for bd, ms, _ in mz._IG_AUFTEILUNG}
        self.assertTrue({"reach", "likes", "comments", "saves", "shares"} <= set(gruppen["media_product_type"]))
        self.assertIn("profile_links_taps", gruppen["contact_button_type"])
        abfragen = []

        def http(pfad, p):
            abfragen.append(dict(p))
            if p.get("metric") in ("engaged_audience_demographics", "reached_audience_demographics"):
                return {"data": [{"total_value": {"breakdowns": [{"results": [{"dimension_values": ["DE"], "value": 5}]}]}}]}
            if p.get("metric") == "follower_count":
                return {"data": [{"values": [{"value": 12, "end_time": f"{H.isoformat()}T08:00:00+0000"}]}]}
            if pfad == "IG":
                return {"followers_count": 1}
            if pfad == "IG/insights" and p.get("metric_type") == "total_value" and "breakdown" not in p:
                return {"data": [{"name": m, "total_value": {"value": 1}} for m in p["metric"].split(",")]}
            return {"data": []}
        d = mz.ig_abrufen("IG", "T", H, tage=1, wochen=0, http=http)
        for k in ("interagiert_monat_country", "erreicht_woche_age", "erreicht_monat_city"):
            self.assertEqual(d["demografie"][k], {"DE": 5}, k)
        self.assertEqual(d["tage"][(H - timedelta(days=1)).isoformat()]["neue_follower_meta"], 12)
        self.assertEqual(len([a for a in abfragen if a.get("metric", "").endswith("_audience_demographics")]), 2 * 2 * 4)
