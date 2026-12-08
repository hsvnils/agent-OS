"""POSTINGS P3 (CEO-Go 2026-12-08, Beispiele abgenommen): Unterpunkt „Postings“ -- jeder Beitrag mit Herkunft und Zahlen."""
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from orchestrator.core import meta_zahlen as mz
from orchestrator.core import social_postings as sp
from orchestrator.tests.test_angebote import ApiBasis

ROOT = Path(__file__).resolve().parents[2]
STATIC = ROOT / "orchestrator" / "channels" / "web" / "static"
JS = (STATIC / "app-v2.js").read_text(encoding="utf-8")
CSS = (STATIC / "style-v2.css").read_text(encoding="utf-8")
H = date(2026, 12, 8)


def _meta():
    meta = mz.MetaZahlen(Path(tempfile.mkdtemp()) / "log.jsonl")
    meta.eintragen([
        {"typ": "beitrag", "plattform": "instagram", "id": "IG1", "format": "FEED", "datum": "2026-12-07", "zeit": "2026-12-07T10:00",
         "werte": {"views": 1000, "reach": 800, "total_interactions": 50, "likes": 40, "comments": 5, "shares": 3, "saved": 2,
                   "follows": 4}, "er_follower": 0.1, "link": "https://i/IG1"},
        {"typ": "beitrag", "plattform": "instagram", "id": "IGR", "format": "REELS", "datum": "2026-12-06", "zeit": "2026-12-06T10:00",
         "werte": {"views": 5000, "reach": 3000, "total_interactions": 90, "ig_reels_avg_watch_time": 4500}},
        {"typ": "beitrag", "plattform": "facebook", "id": "V1", "format": "REEL", "datum": "2026-12-05", "zeit": "2026-12-05T10:00",
         "werte": {"fb_reels_total_plays": 700, "post_total_media_view_unique": 600, "post_video_followers": 2,
                   "post_activity_by_action_type_like": 10, "post_activity_by_action_type_share": 1, "post_video_avg_time_watched": 6200}},
        {"typ": "beitrag", "plattform": "facebook", "id": "P_1", "format": "added_photos", "datum": "2026-12-04",
         "werte": {"post_media_view": 300, "post_activity_by_action_type_like": 7}},
        {"typ": "beitrag", "plattform": "youtube", "id": "Y1", "format": "KURZ", "datum": "2026-12-03",
         "werte": {"views": 90, "likes": 3, "comments": 1, "total_interactions": 4, "follows": 3, "unfollows": 1, "dauer_sek_schnitt": 21}},
        {"typ": "beitrag", "plattform": "instagram", "id": "ALT", "format": "FEED", "datum": "2025-01-01", "werte": {"views": 99999}},
        {"typ": "story", "plattform": "instagram", "id": "S1", "format": "IMAGE", "datum": "2026-12-08", "werte": {"views": 200, "reach": 150}},
        {"typ": "story", "plattform": "instagram", "id": "S2", "format": "VIDEO", "datum": "2026-12-08", "werte": {"views": 100}},
    ])
    meta.texte_eintragen([{"plattform": "instagram", "id": "IG1", "text": "Die Statistik zum Auswaertssieg"},
                          {"plattform": "facebook", "id": "V1", "text": "#hsv Reel"}])
    p = meta.bild_pfad("instagram", "IG1")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"\xff\xd8bild")
    return meta


class TestKennzahlen(unittest.TestCase):
    def test_1_je_kanal_gleiche_namen(self):
        meta = _meta()
        d = {x["id"]: x for x in sp.liste(meta, tage=None, heute=H)["eintraege"]}
        self.assertEqual((d["IG1"]["aufrufe"], d["IG1"]["reichweite"], d["IG1"]["follower_neu"], d["IG1"]["er"]), (1000, 800, 4, 0.1))
        self.assertIsNone(d["IGR"]["follower_neu"])                                          # Reels: Meta liefert das nicht
        self.assertEqual(d["IGR"]["wiedergabe_s"], 4.5)
        self.assertEqual((d["V1"]["aufrufe"], d["V1"]["reichweite"], d["V1"]["follower_neu"], d["V1"]["wiedergabe_s"]), (700, 600, 2, 6.2))
        self.assertEqual((d["P_1"]["aufrufe"], d["P_1"]["follower_neu"]), (300, None))       # Fotos: keine Follower je Beitrag
        self.assertEqual((d["Y1"]["follower_neu"], d["Y1"]["follower_netto"], d["Y1"]["reichweite"]), (3, 2, None))
        self.assertEqual((d["S1"]["art"], d["S1"]["format_name"]), ("story", "Story"))
        self.assertEqual((d["S2"]["art"], d["S2"]["format_name"]), ("story", "Story"))      # Video-Story ist kein „Video“
        self.assertEqual((d["V1"]["art"], d["Y1"]["art"], d["P_1"]["art"], d["IG1"]["art"]), ("reel", "reel", "bild", "bild"))

    def test_2_text_bild_link(self):
        d = {x["id"]: x for x in sp.liste(_meta(), tage=None, heute=H)["eintraege"]}
        self.assertEqual(d["IG1"]["text"], "Die Statistik zum Auswaertssieg")
        self.assertEqual(d["IG1"]["bild"], "/api/reichweite/bild/instagram/IG1")
        self.assertEqual(d["IGR"]["bild"], "")                                               # noch kein Bild gesichert
        self.assertEqual(d["IG1"]["link"], "https://i/IG1")


class TestFilterSortierung(unittest.TestCase):
    def test_1_zeitraum_kanal_art_suche(self):
        meta = _meta()
        self.assertEqual(sp.liste(meta, tage=30, heute=H)["gesamt"], 7)                      # ALT (2025) faellt weg
        self.assertEqual(sp.liste(meta, tage=None, heute=H)["gesamt"], 8)
        self.assertEqual({x["id"] for x in sp.liste(meta, plattform="facebook", heute=H)["eintraege"]}, {"V1", "P_1"})
        self.assertEqual({x["id"] for x in sp.liste(meta, art="reel", heute=H)["eintraege"]}, {"IGR", "V1", "Y1"})
        self.assertEqual([x["id"] for x in sp.liste(meta, suche="statistik", heute=H)["eintraege"]], ["IG1"])

    def test_2_sortierung_und_seiten(self):
        meta = _meta()
        self.assertEqual([x["id"] for x in sp.liste(meta, heute=H)["eintraege"]][2], "IG1")             # neueste zuerst (Stories vom 8.12.)
        auf = [x["id"] for x in sp.liste(meta, sort="aufrufe", heute=H)["eintraege"]]
        self.assertEqual(auf[:2], ["IGR", "IG1"])
        fol = [x["id"] for x in sp.liste(meta, sort="follower_neu", heute=H)["eintraege"]]
        self.assertEqual(fol[:3], ["IG1", "Y1", "V1"])                                       # ohne Wert („–“) hinten
        self.assertEqual(sp.liste(meta, sort="unsinn", heute=H)["sort"], "datum")
        s = sp.liste(meta, heute=H, je_seite=2, seite=1)
        self.assertEqual((s["gesamt"], len(s["eintraege"])), (7, 2))
        self.assertEqual(sp.liste(meta, heute=H)["summen"]["follower_neu"], 4 + 2 + 3)


class TestApi(ApiBasis):
    def test_1_liste_und_bild(self):
        meta = _meta()
        with mock.patch.object(self.w, "_meta_zahlen", return_value=meta):
            d = self.c.get("/api/reichweite/postings?plattform=instagram&tage=alle&sort=aufrufe").json()
            self.assertEqual([x["id"] for x in d["eintraege"]][:2], ["ALT", "IGR"])
            r = self.c.get("/api/reichweite/bild/instagram/IG1")
            self.assertEqual((r.status_code, r.headers["content-type"]), (200, "image/jpeg"))
            self.assertEqual(self.c.get("/api/reichweite/bild/instagram/IGR").status_code, 404)    # kein Bild
            self.assertEqual(self.c.get("/api/reichweite/bild/fremd/IG1").status_code, 404)
            self.assertEqual(self.c.get("/api/reichweite/bild/instagram/..%2F..%2Flog").status_code, 404)  # kein Pfad-Ausbruch
        self.assertEqual(meta.bild_pfad("instagram", "../../log").parent, meta.bilder / "instagram")


class TestOberflaeche(unittest.TestCase):
    def test_1_unterpunkt_unter_social_media(self):
        self.assertIn('{ id: "postings", icon: "🧾", label: "Postings", app: "trends" }', JS)
        self.assertIn('teile: ["contentplan", "reichweite", "postings", "crm"', JS)
        self.assertIn("RENDER.postings = renderPostings;", JS)
        self.assertIn('case "po-sort": PO.sort = val;', JS)
        self.assertIn('data-act="mz-beitrag"', JS.split("async function renderPostings(")[1].split("\nRENDER.postings")[0])

    def test_2_karten_ohne_freiflaechen(self):
        # CEO 2026-12-08: „ohne die ganzen Freiflaechen“ -- Karten im Raster statt Tabelle, kompakte Filterleiste
        import re
        ohne = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
        self.assertIn(".v2-po-karten { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));", ohne)
        self.assertIn(".v2-po-zahlen { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr));", ohne)
        self.assertIn(".v2-po-rest input { flex: 1 1 0; width: 0; }", ohne)                    # Suche fuellt die Zeile, kein Ueberstand
        self.assertIn(".v2-po-karten { grid-template-columns: 1fr; }", ohne)                    # iPhone: eine Spalte
        self.assertLess(CSS.index(".v2-po-karten {"), CSS.index("GLAS G1 (CEO"))                # fuer beide Stile
        self.assertNotIn("GLAS G1", ohne)
        po = JS.split("async function renderPostings(")[1].split("\nRENDER.postings")[0]
        self.assertIn('<div class="v2-po-karten">', po)
        self.assertIn('id="po-sort"', po)
        self.assertNotIn('tile("Filter"', po)                                                 # keine grosse Filter-Kachel mehr
        self.assertNotIn("v2-po-zeile", JS)

    def test_3_kopfkacheln_symmetrisch(self):
        sm = JS.split("function smDashboard(")[1].split("\nfunction ")[0]
        self.assertEqual(sm.count("kanalTile(\""), 5)                                        # alle fuenf gleich aufgebaut
        self.assertIn('const KAN = [["instagram", "Instagram"], ["facebook", "Facebook"], ["youtube", "YouTube"]];', sm)
        self.assertIn('kanalTile("Engagement-Rate", pz(er.gesamt)', sm)
        self.assertNotIn("Follower & Engagement", JS)
        self.assertIn(".v2-sm-kopf .v2-sm-fuss { margin-top: auto; }", CSS)                    # Fusszeilen auf einer Linie
        self.assertIn('<div class="v2-kz-reihe v2-sm-kopf" data-n="5" style="--kz-n:5">', sm)

    def test_4_engagement_mit_youtube(self):
        meta = _meta()
        meta.eintragen([{"typ": "stand", "plattform": "youtube", "datum": "2026-12-08", "werte": {"follower": 100}}])
        e = mz.engagement_rate({("youtube", "Y1"): {"datum": "2026-12-03", "werte": {"total_interactions": 4}},
                                ("instagram", "I"): {"datum": "2026-12-03", "werte": {"total_interactions": 50}}},
                               {"youtube": 100, "instagram": 1000}, H)
        self.assertEqual((e["youtube"]["rate"], e["instagram"]["rate"]), (4.0, 5.0))
        self.assertEqual(e["gesamt"], round(54 / 1100 * 100, 2))                              # YouTube zaehlt in die Gesamt-ER


if __name__ == "__main__":
    unittest.main()
