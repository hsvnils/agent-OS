"""META_ZAHLEN MZ1: Facebook-Seite automatisch. Meta-Antworten sind nachgebaut (keine echten Daten).

Gegenproben: Trockenlauf schreibt nichts; Zuschauer werden nie aus Tageswerten addiert; unvollstaendige Woche und der
heutige Tag werden nicht uebernommen; ein Metrik-Fehler stoppt die anderen nicht und wird gemeldet; zweiter Lauf ohne
Aenderung schreibt nichts; Schalter META_ZAHLEN=0."""
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from orchestrator.core import meta_zahlen as mz
from orchestrator.core.reichweite import Reichweite
from orchestrator.core.team_auth import modul_fuer_pfad
from orchestrator.tests.test_angebote import ApiBasis

HEUTE = date(2026, 12, 5)                       # Samstag; letzte volle Woche Mo 23.11. - So 29.11.


class _TestTag(date):                               # BF-131: „heute“ im Modul meta_zahlen = HEUTE
    @classmethod
    def today(cls):
        return HEUTE


def _ende(tag: date) -> str:                    # Wert fuer `tag` -> Meta stempelt das Ende (naechster Tag, 0 Uhr Pazifik)
    return (tag + timedelta(days=1)).isoformat() + "T08:00:00+0000"


class FakeMeta:
    """Tageswert je Metrik = fester Wert je Tag; Wochenwert = eigener Wert (bewusst NICHT die Summe der Tage)."""

    def __init__(self, kaputt: str = "", tag_basis: int = 100):
        self.kaputt, self.tag_basis, self.aufrufe = kaputt, tag_basis, []

    def __call__(self, pfad, p):
        self.aufrufe.append((pfad, dict(p)))
        if pfad == "P/video_reels":                     # MZ2: Reels (R1 neu, R2 zu alt, R3 Endstand 29 Tage)
            return {"data": [{"id": "R1", "created_time": "2026-12-03T18:00:00+0000", "post_id": "P_9001"},
                             {"id": "R2", "created_time": "2026-11-20T18:00:00+0000"},
                             {"id": "R3", "created_time": "2026-11-06T18:00:00+0000"}]}
        if pfad == "P/posts":                           # Reel R1 steht auch als Video-Beitrag P_9001 (eigene Nummer) da
            return {"data": [{"id": "P_B1", "created_time": "2026-12-04T09:00:00+0000", "status_type": "added_photos"},
                             {"id": "P_9001", "created_time": "2026-12-03T18:00:00+0000", "status_type": "added_video"},
                             {"id": "P_B2", "created_time": "2026-10-01T09:00:00+0000", "status_type": "added_photos"}]}
        if pfad.endswith("/video_insights"):
            if self.kaputt == "video_insights":
                return {"error": {"message": "(#100) nicht verfuegbar", "code": 100}}
            return {"data": [{"name": "fb_reels_total_plays", "period": "lifetime", "values": [{"value": self.tag_basis * 7}]},
                             {"name": "post_video_avg_time_watched", "period": "lifetime", "values": [{"value": 4592}]},
                             {"name": "post_video_likes_by_reaction_type", "period": "lifetime", "values": [{"value": {"REACTION_LIKE": 12}}]},
                             {"name": "post_video_retention_graph", "period": "lifetime", "values": [{"value": {"1": 0.9, "0": 1.0, "10": 0.2, "2": 0.5}}]},
                             {"name": "blue_reels_play_count", "period": "day", "values": [{"value": 1}]}]}
        if pfad.startswith("P_") and pfad.endswith("/insights"):
            return {"data": [{"name": "post_media_view", "values": [{"value": self.tag_basis * 3}]},
                             {"name": "post_activity_by_action_type", "values": [{"value": {"share": 5, "like": 120}}]}]}
        if p.get("metric") == "monetization_approximate_earnings":     # MZ4: je Tag zwei Quellen (USD)
            if self.kaputt == "einnahmen":
                return {"error": {"message": "(#100) nicht verfuegbar", "code": 100}}
            ab, bis = date.fromisoformat(p["since"]), date.fromisoformat(p["until"])
            werte, tag = [], ab
            while tag <= bis:                           # wie Meta: auch der angebrochene Tag kommt mit
                werte += [{"value": 1.25, "end_time": _ende(tag), "monetization_tool": "content_monetization"},
                          {"value": 0.5, "end_time": _ende(tag), "monetization_tool": "stars"}]
                tag += timedelta(days=1)
            return {"data": [{"name": "content_monetization_earnings", "values": werte}]}
        if p["metric"] == self.kaputt:
            return {"error": {"message": "(#100) The value must be a valid insights metric", "code": 100}}
        ab, bis = date.fromisoformat(p["since"]), date.fromisoformat(p["until"])
        werte, tag = [], ab
        while tag <= bis:                       # wie Meta: auch der angebrochene Tag bis `until` kommt mit
            if p["metric"] == "page_follows":
                w = 26000 + (tag - date(2026, 11, 1)).days
            elif p["period"] == "day":
                w = self.tag_basis
            elif p["period"] == "week":
                w = 555                         # Meta-Wochenwert (verschiedene Personen) != 7 x Tageswert
            else:
                w = 2222
            werte.append({"value": w, "end_time": _ende(tag)})
            tag += timedelta(days=1)
        return {"data": [{"name": p["metric"], "period": p["period"], "values": werte}]}


def _stores():
    d = Path(tempfile.mkdtemp())
    return mz.MetaZahlen(d / "meta_zahlen" / "log.jsonl"), Reichweite(d / "reichweite" / "log.jsonl")


class TestAbruf(unittest.TestCase):
    def test_1_datum_aus_end_time(self):
        self.assertEqual(mz._tag_aus_ende("2026-12-04T08:00:00+0000"), "2026-12-03")

    def test_2_tage_und_wochen(self):
        d = mz.abrufen("P", "T", HEUTE, tage=16, http=FakeMeta())
        self.assertEqual(max(d["tage"]), "2026-12-04")                       # heute (unvollstaendig) fehlt
        self.assertEqual(min(d["tage"]), "2026-11-19")
        self.assertEqual(list(d["wochen"]), ["2026-11-16", "2026-11-23"])    # laufende Woche 30.11. fehlt
        w = mz.wochenwerte(d)["2026-11-23"]
        self.assertEqual(w["reichweite"], 555)                               # Metas Wochenwert, nicht 7 x 100
        self.assertEqual(w["follower"], 26000 + 28)                          # Stand Sonntag 29.11.
        self.assertEqual(w["follower_neu"], 0)                               # 555 neue - 555 entfolgt
        self.assertEqual(w["reichweite_28t"], 2222)
        self.assertEqual(set(w), {"follower", "follower_neu", "reichweite", "aufrufe", "interaktionen", "profilbesuche",
                                  "reichweite_28t"})

    def test_3_lange_zeitraeume_in_stuecken(self):
        http = FakeMeta()
        d = mz.abrufen("P", "T", HEUTE, tage=200, http=http)
        self.assertTrue(all((date.fromisoformat(p["until"]) - date.fromisoformat(p["since"])).days <= 90 for _, p in http.aufrufe))
        self.assertEqual(len(d["tage"]), 200)

    def test_4_fehler_einer_metrik(self):
        d = mz.abrufen("P", "T", HEUTE, tage=16, http=FakeMeta(kaputt="page_total_media_view_unique"))
        self.assertIn("page_total_media_view_unique", d["fehler"])
        w = mz.wochenwerte(d)["2026-11-23"]
        self.assertNotIn("reichweite", w)                                    # fehlt statt 0
        self.assertEqual(w["aufrufe"], 555)                                  # andere Metriken laufen weiter


class TestLauf(unittest.TestCase):
    def test_1_probe_schreibt_nichts(self):
        meta, rw = _stores()
        r = mz.facebook_lauf(meta, rw, "P", "T", HEUTE, probe=True, http=FakeMeta())
        self.assertEqual((r["tage_neu"], len(r["wochen"])), (16, 2))
        self.assertEqual((meta.tage(), rw.wochen()["facebook"]), ({}, {}))

    def test_2_schreiben_und_wiederholen(self):
        meta, rw = _stores()
        mz.facebook_lauf(meta, rw, "P", "T", HEUTE, http=FakeMeta())
        self.assertEqual(len(meta.tage()), 16)
        woche = rw.wochen()["facebook"]["2026-11-23"]
        self.assertEqual((woche["werte"]["reichweite"], woche["quellen"]["reichweite"]), (555, "api"))
        zeilen = meta.pfad.read_text().count("\n")
        r = mz.facebook_lauf(meta, rw, "P", "T", HEUTE, http=FakeMeta())    # nichts geaendert -> nichts geschrieben
        self.assertEqual((r["tage_neu"], r["wochen"]), (0, []))
        self.assertEqual(meta.pfad.read_text().count("\n"), zeilen)
        r = mz.facebook_lauf(meta, rw, "P", "T", HEUTE, http=FakeMeta(tag_basis=101))   # Meta korrigiert Tage
        self.assertEqual(r["tage_neu"], 16)
        self.assertEqual(meta.tage()["2026-12-04"]["aufrufe"], 101)

    def test_3_hand_wert_wird_durch_api_ersetzt(self):
        meta, rw = _stores()
        rw.erfassen("facebook", "2026-11-23", {"reichweite": 999}, quelle="csv")
        r = mz.facebook_lauf(meta, rw, "P", "T", HEUTE, probe=True, http=FakeMeta())
        w = next(x for x in r["wochen"] if x["woche"] == "2026-11-23")
        self.assertEqual(w["alt"], {"reichweite": 999})

    def test_5_beitraege_und_reels(self):
        d = mz.fb_beitraege("P", "T", HEUTE, http=FakeMeta())
        self.assertEqual(sorted((b["id"], b["format"]) for b in d["beitraege"]),
                         [("P_B1", "added_photos"), ("R1", "REEL"), ("R3", "REEL")])          # R1 nur einmal, alte nicht
        r1 = next(b for b in d["beitraege"] if b["id"] == "R1")["werte"]
        self.assertEqual((r1["fb_reels_total_plays"], r1["post_video_likes_by_reaction_type_reaction_like"]), (700, 12))
        self.assertEqual(r1["retention"], [1.0, 0.9, 0.5, 0.2])                                     # Sekunden in Reihenfolge
        self.assertNotIn("blue_reels_play_count", r1)                                          # nur Lebenszeit-Werte
        self.assertEqual(r1["post_activity_by_action_type_share"], 5)                         # Shares vom Reel-Beitrag
        b1 = next(b for b in d["beitraege"] if b["id"] == "P_B1")["werte"]
        self.assertEqual((b1["post_media_view"], b1["post_activity_by_action_type_share"]), (300, 5))
        d = mz.fb_beitraege("P", "T", HEUTE, http=FakeMeta(kaputt="video_insights"))
        self.assertIn("reel_R1", d["fehler"])
        self.assertIn("P_B1", [b["id"] for b in d["beitraege"]])                              # Beitraege laufen weiter

    def test_6_beitraege_im_lauf(self):
        meta, rw = _stores()
        r = mz.facebook_lauf(meta, rw, "P", "T", HEUTE, probe=True, http=FakeMeta())
        self.assertEqual((r["beitraege_neu"], meta._ereignisse()), (3, []))
        mz.facebook_lauf(meta, rw, "P", "T", HEUTE, http=FakeMeta())
        self.assertEqual(meta.letzte("beitrag", "facebook")["R1"]["fb_reels_total_plays"], 700)
        self.assertEqual(mz.facebook_lauf(meta, rw, "P", "T", HEUTE, http=FakeMeta())["beitraege_neu"], 0)
        self.assertEqual(mz.facebook_lauf(meta, rw, "P", "T", HEUTE, http=FakeMeta(tag_basis=101))["beitraege_neu"], 3)
        self.assertEqual(meta.letzte("beitrag", "instagram"), {})

    def test_7_einnahmen(self):
        ein, f = mz.einnahmen_abrufen("P", "T", HEUTE, tage=10, http=FakeMeta())
        self.assertEqual((f, max(ein), len(ein)), ({}, "2026-12-04", 10))                       # heute fehlt
        self.assertEqual(ein["2026-12-04"], {"content_monetization": 1.25, "stars": 0.5, "summe": 1.75})
        lang, _ = mz.einnahmen_abrufen("P", "T", HEUTE, tage=200, http=FakeMeta())             # mehrere Stuecke
        self.assertEqual((len(lang), {x["summe"] for x in lang.values()}), (200, {1.75}))       # Grenztage nicht doppelt
        self.assertIn("monetization_approximate_earnings", mz.einnahmen_abrufen("P", "T", HEUTE, http=FakeMeta(kaputt="einnahmen"))[1])
        meta, rw = _stores()
        r = mz.facebook_lauf(meta, rw, "P", "T", HEUTE, tage=40, probe=True, http=FakeMeta())
        self.assertEqual((r["einnahmen_neu"], meta.tage("facebook", "einnahmen")), (40, {}))       # Probe schreibt nichts
        mz.facebook_lauf(meta, rw, "P", "T", HEUTE, tage=40, http=FakeMeta())
        self.assertEqual(mz.facebook_lauf(meta, rw, "P", "T", HEUTE, tage=40, http=FakeMeta())["einnahmen_neu"], 0)
        self.assertNotIn("summe", meta.tage("facebook"))                                       # getrennt von Seitenwerten

        class Kurse:                                    # 1 EUR = 1,25 USD, am 01.12. kein Kurs
            def kurs(self, w, tag):
                return None if tag == "2026-12-01" else (tag, 1.25)
        mon = {m["monat"]: m for m in mz.einnahmen_monate(meta, 2026, Kurse())}
        self.assertEqual((mon["2026-11"]["usd_cent"], mon["2026-11"]["eur_cent"], mon["2026-11"]["tage"]), (5250, 4200, 30))
        self.assertEqual(mon["2026-11"]["quellen"], {"content_monetization": 3750, "stars": 1500})
        self.assertEqual((mon["2026-12"]["eur_cent"], mon["2026-12"]["kurs_fehlt"]), (None, 1))   # lieber leer als falsch
        self.assertEqual(mz.einnahmen_monate(meta, 2025, Kurse()), [])
        ab = mz.abgleich([{"monat": "2026-11", "fremd_cent": 5000}, {"monat": "2026-09", "fremd_cent": 99}],
                         list(mon.values()))
        self.assertEqual(ab, [{"monat": "2026-11", "ausgezahlt_usd_cent": 5000, "geschaetzt_usd_cent": 5250,
                               "abweichung_usd_cent": -250, "abweichung_prozent": -4.8}])

    def test_4_schalter(self):
        self.assertTrue(mz.aktiv({}))
        self.assertFalse(mz.aktiv({"META_ZAHLEN": "0"}))


# ---------------------------------------------------------------- MZ3 Instagram
class FakeIG:
    """Nachgebautes Instagram-Konto: Wochen-Reichweite bewusst kleiner als die Summe der Tage (Personen einmal gezaehlt)."""

    def __init__(self, kaputt: str = "", limit_bei: str = "", basis: int = 100):
        self.kaputt, self.limit_bei, self.basis, self.aufrufe = kaputt, limit_bei, basis, []

    def __call__(self, pfad, p):
        self.aufrufe.append((pfad, dict(p)))
        metrik = p.get("metric", "")
        if self.limit_bei and (self.limit_bei == pfad or self.limit_bei in metrik.split(",")):
            return {"error": {"message": "(#4) Application request limit reached", "code": 4}}
        if self.kaputt and self.kaputt in metrik.split(","):   # wie Meta: eine kaputte Metrik -> ganzer Abruf scheitert
            return {"error": {"message": "(#100) metric not available", "code": 100}}
        if pfad == "IG/insights" and "," in metrik:     # Sammelabruf (seit 2026-12-06): je Metrik eine Reihe
            reihen = []
            for m in metrik.split(","):
                reihen += self(pfad, {**p, "metric": m})["data"]
                self.aufrufe.pop()                      # zaehlt als EIN Abruf
            return {"data": reihen}
        if pfad == "IG":
            return {"followers_count": 60075, "follows_count": 743, "media_count": 2626}
        if pfad == "IG/media":
            return {"data": [{"id": "M1", "timestamp": "2026-12-04T10:00:00+0000", "media_product_type": "REELS"},
                             {"id": "M2", "timestamp": "2026-11-20T10:00:00+0000", "media_product_type": "FEED"},
                             {"id": "M3", "timestamp": "2026-11-06T10:00:00+0000", "media_product_type": "FEED"},
                             {"id": "M4", "timestamp": "2026-10-01T10:00:00+0000", "media_product_type": "FEED"}]}
        if pfad == "IG/stories":
            return {"data": [{"id": "S1", "timestamp": "2026-12-05T01:00:00+0000", "media_type": "VIDEO"}]}
        if pfad.endswith("/insights") and pfad != "IG/insights":
            if metrik == "navigation":
                return {"data": [{"name": "navigation", "total_value": {"value": 30, "breakdowns": [{"results": [
                    {"dimension_values": ["tap_forward"], "value": 20}, {"dimension_values": ["tap_exit"], "value": 10}]}]}}]}
            return {"data": [{"name": m, "values": [{"value": self.basis}]} for m in metrik.split(",")]}
        if metrik in ("follower_demographics", "engaged_audience_demographics", "reached_audience_demographics"):   # P4
            return {"data": [{"total_value": {"breakdowns": [{"results": [{"dimension_values": ["M"], "value": 7},
                                                                         {"dimension_values": ["F"], "value": 3}]}]}}]}
        tage = (p["until"] - p["since"]) // 86400
        if metrik == "follows_and_unfollows":
            return {"data": [{"total_value": {"breakdowns": [{"results": [
                {"dimension_values": ["FOLLOWER"], "value": 10 * tage}, {"dimension_values": ["NON_FOLLOWER"], "value": 3 * tage}]}]}}]}
        wert = self.basis * tage - (20 if metrik == "reach" and tage > 1 else 0)
        return {"data": [{"name": metrik, "total_value": {"value": wert}}]}


class AlleSeiten(FakeIG):
    """Konto mit zwei Seiten Beitraegen; A4 ist von 2016 (vor dem Business-Konto) -> Meta liefert keine Zahlen."""

    def __call__(self, pfad, p):
        if pfad == "IG/media":
            self.aufrufe.append((pfad, dict(p)))
            if p.get("after") != "S2":
                return {"data": [{"id": "A1", "timestamp": "2026-12-01T10:00:00+0000", "media_product_type": "REELS"},
                                 {"id": "A2", "timestamp": "2023-12-09T10:00:00+0000", "media_product_type": "FEED"}],
                        "paging": {"cursors": {"after": "S2"}, "next": "https://graph/next"}}
            return {"data": [{"id": "A3", "timestamp": "2023-05-01T10:00:00+0000", "media_product_type": "FEED"},
                             {"id": "A4", "timestamp": "2016-02-09T10:00:00+0000", "media_product_type": "FEED"}],
                    "paging": {"cursors": {"after": "S3"}}}
        if pfad == "A4/insights":
            self.aufrufe.append((pfad, dict(p)))
            return {"error": {"message": "Invalid parameter", "code": 100}}
        return super().__call__(pfad, p)


class TestRueckblick2(unittest.TestCase):           # CEO 2026-12-06: weiter zurueck und schneller
    def test_1_parallel_gleich_seriell(self):
        a = mz.ig_abrufen("IG", "T", HEUTE, tage=40, wochen=5, http=FakeIG())
        http = FakeIG()
        b = mz.ig_abrufen("IG", "T", HEUTE, tage=40, wochen=5, http=http, parallel=6)
        self.assertEqual((len(b["tage"]), len(b["wochen"])), (40, 5))
        self.assertEqual((a["tage"], a["wochen"]), (b["tage"], b["wochen"]))
        self.assertEqual(list(b["tage"]), sorted(b["tage"]))
        konto = [p for pf, p in http.aufrufe if pf == "IG/insights" and "since" in p]
        self.assertEqual(len(konto), (40 + 5 + 1) * 5 + 1)                   # 5 Sammelabrufe je Zeitraum (P4: + Profil-Klicks nach Art) + 1x neue Follower lt. Meta

    def test_2_alte_nullen_fallen_weg(self):
        class Null(FakeIG):
            def __call__(self, pfad, p):
                d = super().__call__(pfad, p)
                if pfad == "IG/insights" and "since" in p:
                    for r in d.get("data") or []:
                        if r.get("name") == "views":
                            r["total_value"]["value"] = 0
                return d
        d = mz.ig_abrufen("IG", "T", HEUTE, tage=40, http=Null())
        alt, jung = (HEUTE - timedelta(days=35)).isoformat(), (HEUTE - timedelta(days=2)).isoformat()
        self.assertNotIn("aufrufe", d["tage"][alt])                         # zu alt: 0 heisst „nicht geliefert“
        self.assertEqual(d["tage"][jung]["aufrufe"], 0)                     # jung: echte 0 bleibt
        self.assertEqual(d["tage"][alt]["reichweite"], 100)

    def test_3_grenze_stoppt_auch_parallel(self):
        http = FakeIG(limit_bei="views")
        mz.ig_abrufen("IG", "T", HEUTE, tage=3, http=http)
        self.assertEqual([pf for pf, _ in http.aufrufe], ["IG", "IG/insights"])   # Grenze im Sammelabruf -> sofort Schluss
        http = FakeIG(limit_bei="views")
        d = mz.ig_abrufen("IG", "T", HEUTE, tage=200, http=http, parallel=6)
        self.assertTrue(d["abgebrochen"])
        self.assertLess(len(http.aufrufe), 30)
        mz.AUSLASTUNG["prozent"] = 80                                       # Auslastungsbremse
        try:
            http = FakeIG()
            d = mz.ig_abrufen("IG", "T", HEUTE, tage=200, http=http, parallel=6)
            self.assertTrue(d["abgebrochen"])
            self.assertEqual(d["tage"], {})
        finally:
            mz.AUSLASTUNG["prozent"] = 0

    def test_4_zwei_jahre(self):
        self.assertEqual((mz.MAX_TAGE, mz.IG_MAX_TAGE), (730, 730))
        ein, f = mz.einnahmen_abrufen("P", "T", HEUTE, tage=700, http=FakeMeta())
        self.assertEqual((len(ein), f), (700, {}))
        t = mz.ig_abrufen("IG", "T", HEUTE, tage=900, http=FakeIG(), parallel=6)["tage"]      # gedeckelt auf 730
        self.assertEqual((min(t), max(t)), ((HEUTE - timedelta(days=730)).isoformat(), (HEUTE - timedelta(days=1)).isoformat()))

    def test_5_alle_beitraege(self):
        http = AlleSeiten()
        r = mz.ig_alle_beitraege("IG", "T", bekannt={"A3"}, http=http, parallel=4)
        self.assertEqual((r["gesamt"], r["ohne_zahlen"], r["abgebrochen"]), (4, 1, False))
        self.assertEqual(sorted(b["id"] for b in r["beitraege"]), ["A1", "A2"])     # A3 schon gesichert, A4 ohne Zahlen
        self.assertEqual(r["fehler"], {})
        self.assertIn("ig_reels_avg_watch_time", [b for b in r["beitraege"] if b["id"] == "A1"][0]["werte"])
        self.assertNotIn(("A3/insights"), [pf for pf, _ in http.aufrufe])
        r = mz.ig_alle_beitraege("IG", "T", bekannt=set(), http=AlleSeiten(), max_abrufe=2)
        self.assertEqual((len(r["beitraege"]) + r["ohne_zahlen"], r["begrenzt"]), (2, True))
        r = mz.ig_alle_beitraege("IG", "T", bekannt=set(), http=FakeIG(limit_bei="IG/media"))
        self.assertTrue(r["abgebrochen"])


class TestAussetzer(unittest.TestCase):              # Rueckblick 2: Metas voruebergehende Fehler einmal wiederholen
    def test_1_wiederholung(self):
        antworten = [{"error": {"message": "An unexpected error has occurred. Please retry your request later.",
                                "code": 2, "is_transient": True}}, {"data": [1]}]
        with mock.patch.object(mz, "_http_einmal", side_effect=antworten) as m, mock.patch.object(mz.time, "sleep") as sl:
            self.assertEqual(mz._http("P/insights", {"metric": "x"}), {"data": [1]})
        self.assertEqual((m.call_count, sl.call_count), (2, 1))
        dauer = [{"error": {"message": "x", "code": 2}}] * 5
        with mock.patch.object(mz, "_http_einmal", side_effect=dauer) as m, mock.patch.object(mz.time, "sleep"):
            self.assertIn("error", mz._http("P", {}))
        self.assertEqual(m.call_count, 3)                                   # hoechstens 2 Wiederholungen
        echt = [{"error": {"message": "(#100) Invalid parameter", "code": 100}}, {"data": []}]
        with mock.patch.object(mz, "_http_einmal", side_effect=echt) as m, mock.patch.object(mz.time, "sleep"):
            self.assertIn("error", mz._http("P", {}))
        self.assertEqual(m.call_count, 1)                                   # echte Fehler nicht wiederholen
        grenze = [{"error": {"message": "(#4) Application request limit reached", "code": 4}}, {"data": []}]
        with mock.patch.object(mz, "_http_einmal", side_effect=grenze) as m, mock.patch.object(mz.time, "sleep"):
            mz._http("P", {})
        self.assertEqual(m.call_count, 1)                                   # Grenze nie wiederholen


class TestFbAlle(unittest.TestCase):                 # CEO 2026-12-06: alte Facebook-Beitraege
    def test_1_alle(self):
        class Null(FakeMeta):
            def __call__(self, pfad, p):
                d = super().__call__(pfad, p)
                if pfad == "P_B2/insights":             # alter Beitrag: Meta zaehlt Aufrufe noch nicht -> 0
                    d = {"data": [{"name": "post_media_view", "values": [{"value": 0}]},
                                  {"name": "post_activity_by_action_type", "values": [{"value": {"like": 4}}]}]}
                return d
        http = Null()
        r = mz.fb_alle_beitraege("P", "T", bekannt={"R3"}, http=http, parallel=4)
        self.assertEqual((r["gesamt"], r["ohne_zahlen"], r["abgebrochen"], r["fehler"]), (5, 0, False, {}))
        self.assertEqual(sorted(b["id"] for b in r["beitraege"]), ["P_B1", "P_B2", "R1", "R2"])   # P_9001 = Reel R1
        b2 = [b for b in r["beitraege"] if b["id"] == "P_B2"][0]
        self.assertNotIn("post_media_view", b2["werte"])                     # 0 = nicht geliefert
        self.assertEqual(b2["werte"]["post_activity_by_action_type_like"], 4)
        self.assertIn("fb_reels_total_plays", [b for b in r["beitraege"] if b["id"] == "R1"][0]["werte"])
        self.assertNotIn("R3/video_insights", [pf for pf, _ in http.aufrufe])
        r = mz.fb_alle_beitraege("P", "T", bekannt=set(), http=FakeMeta(kaputt="video_insights"))
        self.assertEqual((r["ohne_zahlen"], len(r["beitraege"])), (3, 2))   # Reels ohne Zahlen, Beitraege da
        r = mz.fb_alle_beitraege("P", "T", bekannt=set(), http=FakeMeta(), max_abrufe=2)
        self.assertEqual((len(r["beitraege"]), r["begrenzt"]), (2, True))

    def test_2_grenze_stoppt(self):
        class Grenze(FakeMeta):
            def __call__(self, pfad, p):
                if pfad.endswith("/video_insights"):
                    self.aufrufe.append((pfad, dict(p)))
                    return {"error": {"message": "(#4) Application request limit reached", "code": 4}}
                return super().__call__(pfad, p)
        http = Grenze()
        r = mz.fb_alle_beitraege("P", "T", bekannt=set(), http=http)
        self.assertTrue(r["abgebrochen"])
        self.assertEqual(len([pf for pf, _ in http.aufrufe if "insights" in pf]), 1)    # sofort Schluss

    def test_3_alte_liste_komplett(self):
        class Seiten(FakeMeta):
            def __call__(self, pfad, p):
                if pfad == "P/posts":
                    self.aufrufe.append((pfad, dict(p)))
                    if p.get("after") != "N":
                        return {"data": [{"id": "P_A", "created_time": "2021-01-01T09:00:00+0000"}],
                                "paging": {"cursors": {"after": "N"}}}
                    return {"data": [{"id": "P_Z", "created_time": "2014-02-26T09:00:00+0000"}]}
                if pfad == "P/video_reels":
                    self.aufrufe.append((pfad, dict(p)))
                    if p.get("after") != "R":
                        return {"data": [{"id": "RA", "created_time": "2024-01-01T09:00:00+0000"}],
                                "paging": {"cursors": {"after": "R"}}}
                    return {"data": [{"id": "RZ", "created_time": "2022-08-27T09:00:00+0000"}]}
                return super().__call__(pfad, p)
        r = mz.fb_alle_beitraege("P", "T", bekannt=set(), http=Seiten())
        ids = [b["id"] for b in r["beitraege"]]
        self.assertIn("P_Z", ids)                                            # bis 2014 durchgeblaettert
        self.assertIn("RZ", ids)                                             # Reels ebenso


class TestNegativ(unittest.TestCase):               # Rueckblick 2026-12-06: Meta liefert fuer alte Wochen negative Werte
    def test_1_wochen_ohne_negative(self):
        ig = mz.ig_wochenwerte({"wochen": {"2025-01-06": {"interaktionen": -3, "reichweite": 500, "follows": 2, "unfollows": 9}}})
        self.assertEqual(ig["2025-01-06"], {"reichweite": 500, "follower_neu": -7})      # Saldo darf negativ sein
        fb = mz.wochenwerte({"wochen": {"2025-01-06": {"interaktionen": -1, "aufrufe": 9, "follows": 1, "unfollows": 4}}})
        self.assertEqual(fb["2025-01-06"], {"aufrufe": 9, "follower_neu": -3})
        meta, rw = _stores()
        rw.erfassen("instagram", "2025-01-06", ig["2025-01-06"], quelle="api")             # Speicher nimmt es an


class TestInstagram(unittest.TestCase):
    def test_1_tagesgrenze_pazifik(self):
        self.assertEqual(mz._pt_grenze(date(2026, 12, 4)), 1796371200)          # 04.12.2026 08:00 UTC (Winterzeit)
        self.assertEqual(mz._pt_grenze(date(2026, 7, 4)) % 86400, 7 * 3600)     # Sommerzeit 07:00 UTC

    def test_2_abruf(self):
        d = mz.ig_abrufen("IG", "T", HEUTE, http=FakeIG())
        self.assertEqual(list(d["tage"]), ["2026-12-02", "2026-12-03", "2026-12-04"])      # heute fehlt
        self.assertEqual(sorted(d["wochen"]), ["2026-11-16", "2026-11-23"])
        self.assertEqual(d["tage"]["2026-12-04"]["reichweite"], 100)
        w = mz.ig_wochenwerte(d)["2026-11-23"]
        self.assertEqual(w["reichweite"], 680)                                   # Metas Wochenwert, nicht 7 x 100
        self.assertEqual(w["follower_neu"], 70 - 21)
        self.assertEqual(d["stand"], {"follower": 60075, "folgt": 743, "beitraege": 2626})
        self.assertEqual(d["demografie"]["gender"], {"M": 7, "F": 3})
        self.assertEqual([b["id"] for b in d["beitraege"]], ["M1", "M3"])        # neu (8 Tage) + Endstand 28-30 Tage
        self.assertIn("ig_reels_avg_watch_time", d["beitraege"][0]["werte"])     # Reel mit Wiedergabezeit
        self.assertNotIn("ig_reels_avg_watch_time", d["beitraege"][1]["werte"])

    def test_3_fehler_und_grenze(self):
        d = mz.ig_abrufen("IG", "T", HEUTE, http=FakeIG(kaputt="saves"))
        self.assertIn("saves", d["fehler"])
        self.assertNotIn("saves", d["tage"]["2026-12-04"])                       # fehlt statt 0
        self.assertIn("aufrufe", d["tage"]["2026-12-04"])
        http = FakeIG(limit_bei="views")
        d = mz.ig_abrufen("IG", "T", HEUTE, http=http)
        self.assertTrue(d["abgebrochen"])
        self.assertLess(len(http.aufrufe), 5)                                    # hoert sofort auf

    def test_4_lauf_probe_und_wiederholung(self):
        meta, rw = _stores()
        r = mz.instagram_lauf(meta, rw, "IG", "T", HEUTE, probe=True, http=FakeIG())
        self.assertEqual((r["tage_neu"], r["neu"]["beitrag"], len(r["wochen"])), (3, 2, 2))
        self.assertEqual((meta._ereignisse(), rw.wochen()["instagram"]), ([], {}))   # Probe schreibt nichts
        mz.instagram_lauf(meta, rw, "IG", "T", HEUTE, http=FakeIG())
        self.assertEqual(rw.wochen()["instagram"]["2026-11-23"]["werte"]["reichweite"], 680)
        self.assertEqual(meta.letzte("beitrag")["M1"]["views"], 100)
        zeilen = len(meta._ereignisse())
        r = mz.instagram_lauf(meta, rw, "IG", "T", HEUTE, http=FakeIG())
        self.assertEqual((r["tage_neu"], sum(r["neu"].values()), r["wochen"]), (0, 0, []))
        self.assertEqual(len(meta._ereignisse()), zeilen)                        # nichts doppelt
        r = mz.instagram_lauf(meta, rw, "IG", "T", HEUTE, http=FakeIG(basis=101))
        self.assertEqual(r["neu"]["beitrag"], 2)                                 # neue Zahlen -> neuer Eintrag
        self.assertEqual(meta.letzte("beitrag")["M1"]["views"], 101)
        self.assertEqual(meta.tage("facebook"), {})                              # Plattformen getrennt

    def test_5_stories(self):
        meta, _ = _stores()
        self.assertEqual(mz.stories_lauf(meta, "IG", "T", probe=True, http=FakeIG())["neu"], 1)
        self.assertEqual(meta._ereignisse(), [])
        r = mz.stories_lauf(meta, "IG", "T", http=FakeIG())
        s = meta.letzte("story")["S1"]
        self.assertEqual((r["neu"], s["views"], s["navigation_tap_exit"]), (1, 100, 10))
        self.assertEqual(mz.stories_lauf(meta, "IG", "T", http=FakeIG())["neu"], 0)
        self.assertEqual(mz.stories_lauf(meta, "IG", "T", http=FakeIG(basis=150))["neu"], 1)
        self.assertIn("stories", mz.stories_lauf(meta, "IG", "T", http=FakeIG(limit_bei="IG/stories"))["fehler"])


class TestMZ5(unittest.TestCase):
    def test_1_waechter_einmal_melden(self):
        w = mz.Waechter(Path(tempfile.mkdtemp()) / "w.json")
        gesendet = []
        notify = lambda text, **kw: gesendet.append((text, kw.get("quelle")))
        self.assertEqual(w.pruefen("facebook", {"page_media_view": "(#100) weg"}, notify), [])      # 1. Mal: still
        self.assertEqual(len(w.pruefen("facebook", {"page_media_view": "(#100) weg"}, notify)), 1)  # 2. Mal: Meldung
        self.assertEqual(w.pruefen("facebook", {"page_media_view": "(#100) weg"}, notify), [])      # kein Dauerfeuer
        self.assertEqual(w.pruefen("instagram", {}, notify), [])                                   # andere Quelle unberuehrt
        self.assertIn("facebook:page_media_view", w.stand())
        ok = w.pruefen("facebook", {}, notify)                                                     # wieder da -> Entwarnung
        self.assertEqual(len(ok), 1)
        self.assertIn("wieder", ok[0])
        self.assertEqual((w.stand(), len(gesendet), gesendet[0][1]), ({}, 2, "meta_zahlen"))

    def test_2_waechter_fasst_einzelne_beitraege_zusammen(self):
        w = mz.Waechter(Path(tempfile.mkdtemp()) / "w.json")
        w.pruefen("instagram", {"beitrag_1": "x", "beitrag_2": "y", "story_9": "z"})
        m = w.pruefen("instagram", {"beitrag_3": "x"})
        self.assertEqual(len(m), 1)                                                                # eine Meldung fuer alle Beitraege
        self.assertIn("beitraege", m[0])
        self.assertEqual(sorted(w.stand()), ["instagram:beitraege"])                               # Story-Fehler war einmalig

    def test_3_instagram_woche_mit_follower_und_profilbesuchen(self):
        meta, rw = _stores()
        meta.eintragen([{"typ": "stand", "plattform": "instagram", "datum": "2026-11-30", "werte": {"follower": 60000}}])
        r = mz.instagram_lauf(meta, rw, "IG", "T", HEUTE, http=FakeIG())
        w = {x["woche"]: x["werte"] for x in r["wochen"]}
        self.assertEqual(w["2026-11-23"]["follower"], 60000)                                       # Stand am Montag danach
        self.assertNotIn("follower", w["2026-11-16"])                                              # kein Stand -> keine Zahl
        self.assertEqual(w["2026-11-23"]["profilbesuche"], 700)

    def test_4_uebersicht(self):
        meta, rw = _stores()
        mz.facebook_lauf(meta, rw, "P", "T", HEUTE, tage=40, http=FakeMeta())
        mz.instagram_lauf(meta, rw, "IG", "T", HEUTE, http=FakeIG())
        mz.stories_lauf(meta, "IG", "T", http=FakeIG())
        meta.eintragen([{"typ": "beitrag", "plattform": "facebook", "id": "ALT", "datum": "2026-10-01",   # zu alt
                         "werte": {"post_media_view": 99999}},
                        {"typ": "beitrag", "plattform": "facebook", "id": "NEU", "datum": "2026-12-04",   # zuletzt, aber vorn
                         "werte": {"post_media_view": 5000}}])
        u = mz.uebersicht(meta, HEUTE)
        self.assertEqual(len(u["facebook"]["tage"]), 28)                                           # nur letzte 28 Tage
        self.assertEqual([b["id"] for b in u["facebook"]["top"]], ["NEU", "R1", "R3", "P_B1"])     # nach Aufrufen, nur 30 Tage
        self.assertEqual(u["facebook"]["top"][1]["aufrufe"], 700)
        self.assertEqual((u["facebook"]["einnahmen_30t_usd_cent"], u["facebook"]["einnahmen_tage"]), (5250, 30))
        self.assertEqual(u["instagram"]["zielgruppe"]["geschlecht"][0], {"name": "M", "anzahl": 7, "prozent": 70.0})
        self.assertEqual(u["instagram"]["stories_7t"], {"anzahl": 1, "aufrufe": 100, "reichweite": 100})
        self.assertEqual(u["instagram"]["stand"]["follower"], 60075)
        self.assertEqual(u["fehler"], [])


class TestMZ6(unittest.TestCase):
    def test_1_link_schluessel(self):
        f = mz.link_schluessel
        self.assertEqual(f("https://www.instagram.com/reel/DgkYceEowqB/?igsh=abc"), ("ig", "DgkYceEowqB"))
        self.assertEqual(f("https://instagram.com/hanserautisch/p/DgktKhboKHL/"), ("ig", "DgktKhboKHL"))
        self.assertEqual(f("https://www.instagram.com/stories/hanserautisch/4045568162529405566"), ("igs", "4045568162529405566"))
        self.assertEqual(f("https://www.facebook.com/reel/2075902799738513/"), ("fbv", "2075902799738513"))
        self.assertEqual(f("https://www.facebook.com/watch/?v=123456"), ("fbv", "123456"))
        self.assertEqual(f("https://www.facebook.com/hanserautisch/videos/987654/"), ("fbv", "987654"))
        self.assertEqual(f("https://www.facebook.com/1589372529892585/posts/1589104046586100"), ("fbp", "1589104046586100"))
        self.assertEqual(f("https://www.facebook.com/permalink.php?story_fbid=555&id=1"), ("fbp", "555"))
        self.assertIsNone(f("https://www.tiktok.com/@x/video/1"))
        self.assertIsNone(f(""))

    def _meta(self):
        meta, _ = _stores()
        ig = lambda stand, views: {"typ": "beitrag", "plattform": "instagram", "id": "17", "format": "REELS", "datum": "2026-11-20",
                                   "stand_am": stand, "link": "https://www.instagram.com/reel/ABC123/",
                                   "werte": {"views": views, "reach": views // 2, "likes": 10, "comments": 2, "shares": 3,
                                             "saved": 4, "ig_reels_avg_watch_time": 4600}}
        meta.eintragen([ig("2026-11-21", 1000), ig("2026-11-27", 5000), ig("2026-11-28", 5500), ig("2026-12-18", 9000),
                        {"typ": "beitrag", "plattform": "facebook", "id": "999", "format": "REEL", "datum": "2026-11-20",
                         "stand_am": "2026-11-27", "beitrag_id": "1_777",
                         "werte": {"fb_reels_total_plays": 700, "post_media_view": 650, "post_total_media_view_unique": 400,
                                   "post_activity_by_action_type_share": 5, "post_video_avg_time_watched": 4592}},
                        {"typ": "beitrag", "plattform": "facebook", "id": "1_888", "format": "added_photos", "datum": "2026-11-20",
                         "stand_am": "2026-11-27", "werte": {"post_media_view": 300, "post_activity_by_action_type_like": 20}},
                        {"typ": "story", "plattform": "instagram", "id": "S9", "datum": "2026-11-20", "stand_am": "2026-11-20",
                         "link": "https://www.instagram.com/stories/hanserautisch/4045", "werte": {"views": 50, "reach": 40}},
                        {"typ": "story", "plattform": "instagram", "id": "S9", "datum": "2026-11-20", "stand_am": "2026-11-21",
                         "link": "https://www.instagram.com/stories/hanserautisch/4045",
                         "werte": {"views": 80, "reach": 60, "navigation_tap_forward": 30}}])
        return meta

    def test_2_vorschlag_messpunkte(self):
        meta = self._meta()
        v = mz.posting_vorschlag(meta, "https://www.instagram.com/reel/ABC123/", "reel", "2026-11-20")
        self.assertEqual((v["stand_am"], v["werte"]["aufrufe"]), ("2026-11-27", 5000))      # Tag 7, nicht Tag 8
        self.assertEqual(v["werte"]["wiedergabe_s"], 5)
        self.assertEqual(set(v["werte"]), {"aufrufe", "reichweite", "likes", "kommentare", "geteilt", "gespeichert", "wiedergabe_s"})
        v30 = mz.posting_vorschlag(meta, "https://www.instagram.com/reel/ABC123/", "reel", "2026-11-20", 30)
        self.assertEqual((v30["stand_am"], v30["werte"]["aufrufe"]), ("2026-12-18", 9000))
        self.assertIsNone(mz.posting_vorschlag(meta, "https://www.instagram.com/reel/ABC123/", "reel", "2026-11-25", 30))
        spaet = mz.posting_vorschlag(meta, "https://www.instagram.com/reel/ABC123/", "reel", "2026-11-10")   # erst danach gesichert
        self.assertEqual(spaet["stand_am"], "2026-11-21")
        self.assertIsNone(mz.posting_vorschlag(meta, "https://www.instagram.com/reel/ANDERS/", "reel", "2026-11-20"))
        self.assertIsNone(mz.posting_vorschlag(meta, "", "reel", "2026-11-20"))

    def test_3_facebook_und_story(self):
        meta = self._meta()
        r = mz.posting_vorschlag(meta, "https://www.facebook.com/reel/999/", "reel", "2026-11-20")
        self.assertEqual((r["werte"]["aufrufe"], r["werte"]["reichweite"], r["werte"]["geteilt"]), (700, 400, 5))
        self.assertEqual(mz.posting_vorschlag(meta, "https://www.facebook.com/1/posts/777", "reel", "2026-11-20")["werte"]["aufrufe"],
                         700)                                                                 # Reel ueber seinen Beitrag
        b = mz.posting_vorschlag(meta, "https://www.facebook.com/1/posts/888", "feed", "2026-11-20")
        self.assertEqual(b["werte"], {"impressionen": 300, "likes": 20})
        meta.eintragen([{"typ": "beitrag", "plattform": "instagram", "id": "18", "format": "FEED", "datum": "2026-11-20",
                         "stand_am": "2026-11-27", "link": "https://www.instagram.com/p/FEED1/", "werte": {"views": 900, "reach": 600}}])
        self.assertEqual(mz.posting_vorschlag(meta, "https://www.instagram.com/p/FEED1/", "feed", "2026-11-20")["werte"],
                         {"impressionen": 900, "reichweite": 600})                          # Bild-Post: Kontakt = Impressionen
        s = mz.posting_vorschlag(meta, "https://www.instagram.com/stories/hanserautisch/4045", "story", "2026-11-20")
        self.assertEqual(s["werte"], {"aufrufe": 80, "reichweite": 60, "weiter": 30})        # letzter Stand der Story

    def test_4_links_werden_gesichert(self):
        meta, rw = _stores()
        http = FakeIG()
        alt = http.__call__

        def mit_link(pfad, p):
            d = alt(pfad, p)
            if pfad in ("IG/media", "IG/stories") and "permalink" in p.get("fields", ""):
                for x in d["data"]:
                    x["permalink"] = f"https://www.instagram.com/p/{x['id']}/"
            return d
        mz.instagram_lauf(meta, rw, "IG", "T", HEUTE, http=FakeIG())                     # Altbestand ohne Link
        mz.stories_lauf(meta, "IG", "T", http=FakeIG())
        self.assertFalse(any(x.get("link") for x in meta._ereignisse()))
        mz.instagram_lauf(meta, rw, "IG", "T", HEUTE, http=mit_link)                      # gleiche Zahlen, Link kommt nach
        mz.stories_lauf(meta, "IG", "T", http=mit_link)
        e = {x["id"]: x for x in meta._ereignisse() if x["typ"] in ("beitrag", "story")}
        self.assertEqual((e["M1"]["link"], e["S1"]["link"]), ("https://www.instagram.com/p/M1/", "https://www.instagram.com/p/S1/"))
        zeilen = len(meta._ereignisse())
        mz.instagram_lauf(meta, rw, "IG", "T", HEUTE, http=mit_link)                      # danach nichts doppelt
        mz.stories_lauf(meta, "IG", "T", http=mit_link)
        self.assertEqual(len(meta._ereignisse()), zeilen)
        mz.facebook_lauf(meta, rw, "P", "T", HEUTE, http=FakeMeta())
        r1 = next(x for x in meta._ereignisse() if x.get("id") == "R1")
        self.assertEqual(r1["link"], "https://www.facebook.com/reel/R1/")

    def test_5_telegram_meta_knopf(self):
        from orchestrator.channels.telegram import bot
        from orchestrator.tests.test_postings import HEUTE as PH, _auftrag
        bh, ab, nr, ps = _auftrag()
        pid = f"{nr}-P1-1"
        datum = (PH - timedelta(days=7)).isoformat()
        ps.veroeffentlichen(pid, datum=datum, link="https://www.instagram.com/reel/ABC123/")
        root = Path(tempfile.mkdtemp())
        meta = mz.MetaZahlen(root / "meta_zahlen" / "log.jsonl")
        meta.eintragen([{"typ": "beitrag", "plattform": "instagram", "id": "17", "format": "REELS", "datum": datum,
                         "stand_am": PH.isoformat(), "link": "https://www.instagram.com/reel/ABC123/", "werte": {"views": 4321}}])
        gesendet = []
        with mock.patch.object(bot, "_postings", return_value=ps), mock.patch.object(bot, "ROOT", root), \
                mock.patch.object(bot, "_api", side_effect=lambda t, m, p, **k: gesendet.append(p) or {"ok": True}):
            self.assertEqual(bot._kennzahlen_erinnern("T", "1", heute=PH), 1)
            kb = json.loads(gesendet[0]["reply_markup"])["inline_keyboard"]
            self.assertEqual(kb[0][0]["callback_data"], f"pkm:{pid}")
            self.assertIn("4.321", gesendet[0]["text"])
            self.assertIsNone(ps.get(pid).get("kennzahlen"))                                  # erst nach Knopf
            self.assertIn("✅", bot._po_knopf("1", f"pkm:{pid}"))
        x = ps.get(pid)
        self.assertEqual((x["kennzahlen"], x["kennzahlen_quelle"]), ({"aufrufe": 4321}, "meta"))


class TestMZ7(unittest.TestCase):
    def test_1_dashboard(self):
        meta, _ = _stores()
        tag = lambda d, a, i, f=0, u=0: {d: {"aufrufe": a, "interaktionen": i, "follows": f, "unfollows": u}}
        fb = {}
        for n in range(1, 15):                          # 21.11. - 04.12.; letzte 7 Tage je 200, die 7 davor je 100
            d = (HEUTE - timedelta(days=n)).isoformat()
            fb |= tag(d, 200 if n <= 7 else 100, 10, f=3, u=1)
        fb[(HEUTE - timedelta(days=1)).isoformat()]["follower"] = 26335
        meta.schreiben(fb, "facebook")
        meta.schreiben(tag((HEUTE - timedelta(days=2)).isoformat(), 5000, 300, f=20, u=5), "instagram")
        meta.eintragen([{"typ": "stand", "plattform": "instagram", "datum": HEUTE.isoformat(), "werte": {"follower": 60075}},
                        {"typ": "beitrag", "plattform": "instagram", "id": "A", "datum": "2026-12-03", "werte": {"views": 9000},
                         "link": "https://www.instagram.com/reel/A/"},
                        {"typ": "beitrag", "plattform": "facebook", "id": "B", "datum": "2026-12-04",          # gestern: zaehlt nicht
                         "werte": {"post_media_view": 500, "post_activity_by_action_type_like": 1000}},
                        {"typ": "beitrag", "plattform": "facebook", "id": "C", "datum": "2026-11-20", "werte": {"post_media_view": 99999}}])
        meta.schreiben({"2026-12-01": {"summe": 1.5}, "2026-12-02": {"summe": 1.0}, "2026-11-30": {"summe": 3.0}}, "facebook",
                       typ="einnahmen")
        d = mz.dashboard(meta, HEUTE)
        w = d["woche"]
        self.assertEqual((w["facebook"]["aufrufe"], w["facebook"]["aufrufe_vorher"], w["facebook"]["follower_netto"]), (1400, 700, 14))
        self.assertEqual((w["instagram"]["aufrufe"], w["instagram"]["aufrufe_vorher"], w["instagram"]["tage"]), (5000, None, 1))
        self.assertEqual(len(d["reihe"]), 28)
        self.assertEqual(d["reihe"][-1]["datum"], (HEUTE - timedelta(days=1)).isoformat())        # heute nie dabei
        self.assertEqual(d["follower"], {"facebook": 26335, "instagram": 60075, "youtube": None})
        self.assertEqual((d["bester"]["plattform"], d["bester"]["aufrufe"]), ("instagram", 9000))  # C ist aelter als 7 Tage
        self.assertEqual((d["einnahmen"]["monat"], d["einnahmen"]["usd_cent"], d["einnahmen"]["tage"], d["einnahmen"]["vormonat_usd_cent"]),
                         ("2026-12", 250, 2, 300))
        # Engagement: nur Beitraege 2-30 Tage alt; B (04.12., FB) ist zu jung, A (IG, ohne Interaktionen) zaehlt nicht, C (20.11.) zaehlt
        meta.eintragen([{"typ": "beitrag", "plattform": "instagram", "id": "I1", "datum": "2026-11-25", "werte": {"total_interactions": 600}},
                        {"typ": "beitrag", "plattform": "instagram", "id": "I2", "datum": "2026-11-26", "werte": {"total_interactions": 1200}},
                        {"typ": "beitrag", "plattform": "instagram", "id": "I3", "datum": "2026-10-01", "werte": {"total_interactions": 99999}},
                        {"typ": "beitrag", "plattform": "facebook", "id": "C", "datum": "2026-11-20",
                         "werte": {"post_media_view": 99999, "post_activity_by_action_type_like": 40,
                                   "post_activity_by_action_type_comment": 5, "post_activity_by_action_type_share": 8}}])
        e = mz.dashboard(meta, HEUTE)["engagement"]
        self.assertEqual(e["instagram"], {"rate": round(900 / 60075 * 100, 2), "beitraege": 2})          # Ø 900 / 60.075
        self.assertEqual(e["facebook"], {"rate": round(53 / 26335 * 100, 2), "beitraege": 1})
        self.assertEqual(e["gesamt"], round((1800 + 53) / (2 * 60075 + 26335) * 100, 2))

    def test_2_leer(self):
        meta, _ = _stores()
        d = mz.dashboard(meta, HEUTE)
        self.assertEqual((d["bester"], d["follower"], d["woche"]["facebook"]["aufrufe"]), (None, {"facebook": None, "instagram": None, "youtube": None}, None))
        self.assertEqual(d["engagement"], {})


class TestMZ8(unittest.TestCase):
    def test_1_raten(self):
        self.assertEqual(mz.raten({"total_interactions": 500, "reach": 4000}, "instagram", 50000),
                         {"interaktionen": 500, "er_follower": 1.0, "er_reichweite": 12.5})
        self.assertEqual(mz.raten({"post_activity_by_action_type_like": 40, "post_activity_by_action_type_share": 10,
                                   "post_total_media_view_unique": 1000}, "facebook", 25000),
                         {"interaktionen": 50, "er_follower": 0.2, "er_reichweite": 5.0})
        self.assertEqual(mz.raten({"views": 100}, "instagram", 1000), {})                         # ohne Interaktionen keine Rate
        self.assertEqual(mz.raten({"total_interactions": 5}, "instagram", None), {"interaktionen": 5})   # ohne Follower nur die Zahl

    def test_2_raten_an_inhalten(self):
        meta, rw = _stores()
        mz.instagram_lauf(meta, rw, "IG", "T", HEUTE, http=FakeIG())          # Stand 60.075 Follower, Beitraege je 100
        mz.stories_lauf(meta, "IG", "T", http=FakeIG())
        mz.facebook_lauf(meta, rw, "P", "T", HEUTE, http=FakeMeta())
        e = {x["id"]: x for x in meta._ereignisse() if x["typ"] in ("beitrag", "story")}
        self.assertEqual((e["M1"]["er_follower"], e["M1"]["er_reichweite"]), (round(100 / 60075 * 100, 3), 100.0))
        self.assertIn("er_follower", e["S1"])                                                    # Story ebenso
        self.assertEqual(e["P_B1"]["interaktionen"], 125)                                        # FB: 120 Likes + 5 Shares
        self.assertIn("er_follower", e["P_B1"])
        u = mz.uebersicht(meta, HEUTE)
        self.assertIn("er_follower", u["instagram"]["top"][0])
        self.assertIsNotNone(u["stories_er_reichweite"])

    def test_3_tageswert_in_der_historie(self):
        meta, _ = _stores()
        meta.eintragen([{"typ": "stand", "plattform": "instagram", "datum": "2026-12-04", "werte": {"follower": 1000}},
                        {"typ": "beitrag", "plattform": "instagram", "id": "I1", "datum": "2026-11-25", "werte": {"total_interactions": 30}}])
        w = mz.engagement_sichern(meta, HEUTE, probe=True)
        self.assertEqual((w, meta.tage("alle", "engagement")), ({"gesamt": 3.0, "instagram": 3.0, "instagram_beitraege": 1}, {}))
        mz.engagement_sichern(meta, HEUTE)
        mz.engagement_sichern(meta, HEUTE)                                                       # gleicher Tag, gleicher Wert
        self.assertEqual(len([x for x in meta._ereignisse() if x["typ"] == "engagement"]), 1)
        meta.eintragen([{"typ": "beitrag", "plattform": "instagram", "id": "I1", "datum": "2026-11-25", "werte": {"total_interactions": 50}}])
        mz.engagement_sichern(meta, HEUTE)                                                       # Wert geaendert -> neuer Eintrag
        mz.engagement_sichern(meta, HEUTE + timedelta(days=1))
        v = mz.uebersicht(meta, HEUTE + timedelta(days=1))["engagement_verlauf"]
        self.assertEqual([(x["datum"], x["gesamt"]) for x in v], [(HEUTE.isoformat(), 5.0), ((HEUTE + timedelta(days=1)).isoformat(), 5.0)])
        self.assertEqual(mz.engagement_sichern(mz.MetaZahlen(Path(tempfile.mkdtemp()) / "x.jsonl"), HEUTE), {})   # leer: nichts


class TestMZ10(unittest.TestCase):
    def test_1_abstaende(self):
        self.assertEqual([mz.pruef_abstand_stunden(h) for h in (0, 23.9, 24, 47, 48, 7 * 24 - 1, 7 * 24, 30 * 24, 31 * 24,
                                                                90 * 24, 91 * 24)],
                         [1, 1, 2, 2, 6, 6, 24, 24, 168, 168, 720])   # N2: bis 30 Tage taeglich
        from datetime import datetime as DT
        plan = mz.Pruefplan(Path(tempfile.mkdtemp()) / "p.json")
        jung = "2026-12-05T08:00:00+0000"                                                         # erste 24 h: stuendlich
        plan.ergebnis("instagram", "J", jung, DT(2026, 12, 5, 10, 0), geaendert=True)
        self.assertFalse(plan.faellig("instagram", "J", jung, DT(2026, 12, 5, 10, 30)))
        self.assertTrue(plan.faellig("instagram", "J", jung, DT(2026, 12, 5, 10, 50)))           # Viertelstunde Spiel
        plan.ergebnis("instagram", "J", jung, DT(2026, 12, 6, 9, 0), geaendert=True)              # 25 h alt: alle 2 h
        self.assertFalse(plan.faellig("instagram", "J", jung, DT(2026, 12, 6, 10, 0)))
        self.assertTrue(plan.faellig("instagram", "J", jung, DT(2026, 12, 6, 11, 0)))
        plan.ergebnis("instagram", "J", jung, DT(2026, 12, 8, 9, 0), geaendert=True)              # 3 Tage: alle 6 h
        self.assertFalse(plan.faellig("instagram", "J", jung, DT(2026, 12, 8, 14, 0)))
        self.assertTrue(plan.faellig("instagram", "J", jung, DT(2026, 12, 8, 15, 0)))
        plan = mz.Pruefplan(Path(tempfile.mkdtemp()) / "p.json")
        self.assertTrue(plan.faellig("instagram", "A", "2026-11-01", HEUTE))                     # unbekannt -> pruefen
        plan.ergebnis("instagram", "A", "2026-11-01", HEUTE, geaendert=True)                     # 34 Tage alt: Abstand 7
        self.assertFalse(plan.faellig("instagram", "A", "2026-11-01", HEUTE + timedelta(days=6)))
        self.assertTrue(plan.faellig("instagram", "A", "2026-11-01", HEUTE + timedelta(days=7)))

    def test_2_fertig_wenn_nichts_neues(self):
        plan = mz.Pruefplan(Path(tempfile.mkdtemp()) / "p.json")
        for i in range(3):                                                                       # junger Beitrag: nie fertig
            plan.ergebnis("facebook", "J", "2026-12-01", HEUTE + timedelta(days=i), geaendert=False)
        self.assertNotIn("J", plan.fertig("facebook"))
        for i in range(2):
            plan.ergebnis("facebook", "X", "2026-10-01", HEUTE + timedelta(days=7 * i), geaendert=False)
        plan.ergebnis("facebook", "X", "2026-10-01", HEUTE + timedelta(days=14), geaendert=True)  # Aenderung: zaehlt neu
        plan.ergebnis("facebook", "X", "2026-10-01", HEUTE + timedelta(days=21), geaendert=False)
        self.assertNotIn("X", plan.fertig("facebook"))
        plan.ergebnis("facebook", "X", "2026-10-01", HEUTE + timedelta(days=28), geaendert=False)
        plan.ergebnis("facebook", "X", "2026-10-01", HEUTE + timedelta(days=35), geaendert=False)
        self.assertIn("X", plan.fertig("facebook"))
        self.assertFalse(plan.faellig("facebook", "X", "2026-10-01", HEUTE + timedelta(days=400)))       # fertig bleibt fertig
        for i in range(3):
            plan.ergebnis("facebook", "W", "2026-11-30", HEUTE + timedelta(days=i), fehler=True)
        self.assertEqual(plan.st["facebook:W"]["grund"], "keine Daten mehr")
        plan.speichern()
        self.assertEqual(mz.Pruefplan(plan.pfad).zusammenfassung(), {"facebook": {"aktiv": 1, "fertig": 2}})

    def test_3_alte_beitraege_werden_weiter_geholt(self):
        meta, rw = _stores()
        meta.eintragen([{"typ": "beitrag", "plattform": "instagram", "id": "ALT", "format": "FEED", "datum": "2026-09-01",
                         "werte": {"views": 1}},                                                # nicht mehr in der Medienliste
                        {"typ": "beitrag", "plattform": "instagram", "id": "FERTIG", "format": "FEED", "datum": "2026-08-01",
                         "werte": {"views": 1}}])
        plan = mz.Pruefplan(Path(tempfile.mkdtemp()) / "p.json")
        plan.st["instagram:FERTIG"] = {"fertig": "2026-11-01"}
        http = FakeIG()
        mz.instagram_lauf(meta, rw, "IG", "T", HEUTE, http=http, plan=plan)
        geholt = {pfad.split("/")[0] for pfad, p in http.aufrufe if pfad.endswith("/insights") and pfad != "IG/insights"}
        self.assertEqual(geholt, {"M1", "M2", "M3", "M4", "ALT"})                               # alles Offene, FERTIG nicht
        self.assertEqual(meta.letzte("beitrag")["ALT"]["views"], 100)
        self.assertTrue(mz.Pruefplan(plan.pfad).st["instagram:ALT"]["geprueft"].startswith(HEUTE.isoformat()))
        http2 = FakeIG()
        mz.instagram_lauf(meta, rw, "IG", "T", HEUTE + timedelta(days=1), http=http2, plan=mz.Pruefplan(plan.pfad))
        geholt2 = {pfad.split("/")[0] for pfad, p in http2.aufrufe if pfad.endswith("/insights") and pfad != "IG/insights"}
        self.assertEqual(geholt2, {"M1", "M2"})        # N2: bis 30 Tage taeglich (M2 vom 20.11.), aeltere nicht

    def test_4_obergrenze_und_fehler(self):
        meta, rw = _stores()
        plan = mz.Pruefplan(Path(tempfile.mkdtemp()) / "p.json")
        with mock.patch.object(mz, "MAX_ABRUFE", 2):
            r = mz.instagram_lauf(meta, rw, "IG", "T", HEUTE, http=FakeIG(), plan=plan)
        self.assertTrue(r["begrenzt"])
        self.assertEqual(r["beitraege_geprueft"], 2)
        r = mz.facebook_lauf(meta, rw, "P", "T", HEUTE, http=FakeMeta(kaputt="video_insights"), plan=plan)
        self.assertEqual(mz.Pruefplan(plan.pfad).st["facebook:R1"]["fehler"], 1)
        self.assertNotIn("facebook:P_B1", {k for k, v in mz.Pruefplan(plan.pfad).st.items() if v.get("fehler")})

    def test_5_historie_je_beitrag(self):
        meta, rw = _stores()
        for i, basis in enumerate((100, 100, 150, 220)):                                         # 4 Abrufe an 4 Tagen
            mz.instagram_lauf(meta, rw, "IG", "T", HEUTE + timedelta(days=i), http=FakeIG(basis=basis))
        v = mz.beitrag_verlauf(meta, "instagram", "M1")
        # SOCIAL_ZAHLEN_NETZ N2: junger Beitrag -> ein Stand je Tag, auch der unveraenderte zweite Tag
        self.assertEqual([s["werte"]["views"] for s in v["staende"]], [100, 100, 150, 220])      # nichts ueberschrieben
        self.assertEqual([s["stand_am"] for s in v["staende"]], [(HEUTE + timedelta(days=i)).isoformat() for i in range(4)])
        mz.instagram_lauf(meta, rw, "IG", "T", HEUTE + timedelta(days=3), http=FakeIG(basis=220))   # gleicher Tag erneut
        self.assertEqual(len(mz.beitrag_verlauf(meta, "instagram", "M1")["staende"]), 4)        # kein zweiter Tagesstand
        self.assertEqual(mz.beitrag_verlauf(meta, "instagram", "GIBTSNICHT"), {})


class TestMZ11(unittest.TestCase):
    def tearDown(self):
        mz.AUSLASTUNG["prozent"] = 0

    def test_1_speicher_monatsdateien_und_index(self):
        meta, _ = _stores()
        meta.eintragen([{"typ": "beitrag", "plattform": "instagram", "id": "ALT", "datum": "2026-11-01", "werte": {"views": 1}}])
        roh = meta.pfad.read_text() if meta.pfad.exists() else ""
        self.assertNotIn('"beitrag"', roh)                                                    # nicht mehr im Log
        monat = list(meta.ordner.glob("*.jsonl"))
        self.assertEqual(len(monat), 1)
        meta.schreiben({"2026-12-01": {"aufrufe": 5}}, "instagram")                            # Tageswerte bleiben im Log
        self.assertIn('"tag"', meta.pfad.read_text())
        meta.eintragen([{"typ": "beitrag", "plattform": "instagram", "id": "ALT", "datum": "2026-11-01", "werte": {"views": 2}}])
        self.assertEqual(meta.letzte("beitrag")["ALT"], {"views": 2})
        meta.index.unlink()                                                                    # Index weg -> neu aufgebaut
        self.assertEqual(meta.letzte("beitrag")["ALT"], {"views": 2})
        self.assertTrue(meta.index.exists())
        with meta.pfad.open("a") as f:                                                         # Altbestand aus der Zeit vor MZ11
            f.write(json.dumps({"ts": "2026-12-01T10:00:00", "typ": "beitrag", "plattform": "instagram", "id": "VOR",
                                "datum": "2026-11-30", "werte": {"views": 7}}) + "\n")
        meta.index.unlink()
        self.assertEqual(meta.letzte("beitrag")["VOR"], {"views": 7})
        self.assertEqual([s["werte"]["views"] for s in meta.staende("instagram", "ALT")], [1, 2])   # nichts ueberschrieben

    def test_2_stundenlauf(self):
        from datetime import datetime as DT
        meta, rw = _stores()
        plan = mz.Pruefplan(Path(tempfile.mkdtemp()) / "p.json")

        class Zweiseitig(FakeIG):                       # Medienliste mit zweiter Seite: stuendlich nur die erste
            def __call__(self, pfad, p):
                if pfad == "IG/media":
                    self.aufrufe.append((pfad, dict(p)))
                    if "after" in p:
                        return {"data": [{"id": "M4", "timestamp": "2026-10-01T10:00:00+0000", "media_product_type": "FEED"}]}
                    return {"data": [{"id": "M1", "timestamp": "2026-12-04T10:00:00+0000", "media_product_type": "REELS"},
                                     {"id": "M2", "timestamp": "2026-11-20T10:00:00+0000", "media_product_type": "FEED"},
                                     {"id": "M3", "timestamp": "2026-11-28T10:00:00+0000", "media_product_type": "FEED"}],
                            "paging": {"cursors": {"after": "s2"}}}
                return super().__call__(pfad, p)
        http = Zweiseitig()
        r = mz.nachfuehren(meta, plan, instagram=("IG", "T"), jetzt=DT(2026, 12, 4, 11, 0), http=http)
        self.assertEqual(r["instagram"]["geprueft"], 3)                                        # erster Lauf: alle der ersten Seite
        self.assertFalse(any("insights" in pf and pf.startswith("IG/") for pf, _ in http.aufrufe))   # keine Kontozahlen
        self.assertEqual(sum(1 for pf, p in http.aufrufe if pf == "IG/media"), 1)              # nur die erste Seite
        http2 = Zweiseitig(basis=120)                                                           # M1 (10 Uhr) ist 2 h alt
        r = mz.nachfuehren(meta, mz.Pruefplan(plan.pfad), instagram=("IG", "T"), jetzt=DT(2026, 12, 4, 12, 0), http=http2)
        self.assertEqual((r["instagram"]["geprueft"], r["instagram"]["neu"]), (1, 1))
        self.assertEqual([s["werte"]["views"] for s in meta.staende("instagram", "M1")], [100, 120])
        self.assertIn("zeit", meta.staende("instagram", "M1")[-1])

    def test_3_auslastung_bremst(self):
        meta, rw = _stores()
        mz._auslastung_merken({"X-Business-Use-Case-Usage": json.dumps({"1": [{"type": "instagram", "call_count": 62,
                                                                               "total_cputime": 3, "total_time": 5}]})})
        self.assertEqual(mz.AUSLASTUNG["prozent"], 62)
        http = FakeIG()
        r = mz.nachfuehren(meta, mz.Pruefplan(Path(tempfile.mkdtemp()) / "p.json"), instagram=("IG", "T"), http=http)
        self.assertTrue(r["instagram"]["begrenzt"])
        self.assertEqual(r["instagram"]["geprueft"], 0)
        mz._auslastung_merken({"X-App-Usage": json.dumps({"call_count": 4, "total_time": 2})})
        self.assertFalse(mz._zu_voll())

    def test_4_zu_wenig_zuschauer_ist_kein_fehler(self):
        meta, _ = _stores()

        class Wenig(FakeIG):
            def __call__(self, pfad, p):
                if pfad == "S1/insights":
                    return {"error": {"message": "(#10) Not enough viewers for the media to show insights", "code": 10}}
                return super().__call__(pfad, p)
        r = mz.stories_lauf(meta, "IG", "T", http=Wenig())
        self.assertEqual((r["fehler"], r["neu"]), ({}, 0))


class TestMZ9(unittest.TestCase):
    def test_1_aufteilungen_werden_abgerufen(self):
        class MitAufteilung(FakeIG):
            def __call__(self, pfad, p):
                bd = p.get("breakdown")
                if pfad == "IG/insights" and bd in ("follow_type", "media_product_type") and p.get("metric") != "follows_and_unfollows":
                    werte = {"follow_type": [["FOLLOWER", 60], ["NON_FOLLOWER", 40], ["UNKNOWN", 1]],
                             "media_product_type": [["REEL", 70], ["POST", 20], ["STORY", 9], ["IGTV", 1]]}[bd]
                    return {"data": [{"name": m, "total_value": {"breakdowns": [{"results": [     # je Metrik eine Reihe mit Namen
                        {"dimension_values": [k], "value": v} for k, v in werte]}]}} for m in p["metric"].split(",")]}
                return super().__call__(pfad, p)
        echt, zaehler = MitAufteilung(), []
        w, f, _ = mz.ig_zeitraum("IG", "T", date(2026, 12, 3), date(2026, 12, 4),
                                 http=lambda pf, p: zaehler.append(p["metric"]) or echt(pf, p))
        self.assertEqual(len(zaehler), 5, zaehler)               # Sammelabrufe: Konto, 3 Aufteilungen (P4: + Profil-Klicks nach Art), Follows
        self.assertEqual(f, {})
        w, f, _ = mz.ig_zeitraum("IG", "T", date(2026, 12, 3), date(2026, 12, 4), http=MitAufteilung())
        self.assertEqual((w["aufrufe_follower"], w["aufrufe_nichtfollower"], w["reichweite_nichtfollower"]), (60, 40, 40))
        self.assertEqual((w["aufrufe_reel"], w["aufrufe_beitrag"], w["aufrufe_story"], w["interaktionen_reel"]), (70, 20, 9, 70))
        self.assertEqual((w["reichweite_reel"], w["likes_story"], w["shares_beitrag"]), (70, 9, 20))   # P4: alle Werte je Format
        self.assertNotIn("aufrufe_igtv", w)

        class FbAufteilung(FakeMeta):
            def __call__(self, pfad, p):
                if p.get("breakdown") == "is_from_followers":
                    return {"data": [{"values": [{"value": 30, "end_time": _ende(date(2026, 12, 3)), "is_from_followers": "1"},
                                                 {"value": 70, "end_time": _ende(date(2026, 12, 3)), "is_from_followers": "0"}]}]}
                return super().__call__(pfad, p)
        d = mz.abrufen("P", "T", HEUTE, tage=5, http=FbAufteilung())
        self.assertEqual((d["tage"]["2026-12-03"]["aufrufe_follower"], d["tage"]["2026-12-03"]["aufrufe_nichtfollower"]), (30, 70))

    def test_2_ausbau(self):
        meta, rw = _stores()
        tage_ig, tage_fb = {}, {}
        for n in range(1, 36):
            d = (HEUTE - timedelta(days=n)).isoformat()
            neu = n <= 7
            tage_ig[d] = {"reichweite": 1000, "likes": 50 if neu else 40, "shares": 5, "saves": 2, "interaktionen": 80,
                          "aufrufe_follower": 600, "aufrufe_nichtfollower": 400 if neu else 200,
                          "reichweite_follower": 300, "reichweite_nichtfollower": 700,
                          "aufrufe_reel": 700, "aufrufe_story": 300, "interaktionen_reel": 60, "interaktionen_story": 20}
            tage_fb[d] = {"aufrufe": 1000, "zuschauer": 500, "interaktionen": 25, "aufrufe_follower": 250,
                          "aufrufe_nichtfollower": 750, "follower": 26000 + n}
        meta.schreiben(tage_ig, "instagram")
        meta.schreiben(tage_fb, "facebook")
        meta.schreiben({(HEUTE - timedelta(days=n)).isoformat(): {"summe": 1.0} for n in range(1, 6)}, "facebook", typ="einnahmen")
        meta.eintragen([{"typ": "beitrag", "plattform": "facebook", "id": "R", "format": "REEL", "datum": "2026-12-01",
                         "werte": {"fb_reels_total_plays": 900, "post_activity_by_action_type_like": 30}},
                        {"typ": "beitrag", "plattform": "facebook", "id": "F", "format": "added_photos", "datum": "2026-12-02",
                         "werte": {"post_media_view": 100, "post_activity_by_action_type_like": 10}}])
        rw.erfassen("instagram", "2026-11-23", {"follower_neu": 120}, quelle="api")
        a = mz.dashboard_ausbau(meta, HEUTE, rw=rw)
        n = a["neue_leute"]
        self.assertEqual((n["aktuell"]["instagram_aufrufe"], n["vorwoche"]["instagram_aufrufe"]), (40.0, 25.0))
        self.assertEqual((n["aktuell"]["instagram_reichweite"], n["aktuell"]["facebook_aufrufe"]), (70.0, 75.0))
        self.assertEqual(len(n["wochen"]), 8)
        self.assertEqual(a["format_mix"]["instagram"]["reel"], {"aufrufe": 4900, "interaktionen": 420})
        self.assertEqual(a["format_mix"]["facebook"]["reel"], {"aufrufe": 900, "interaktionen": 30, "beitraege": 1})
        self.assertEqual(a["format_mix"]["facebook"]["foto"]["beitraege"], 1)
        q = a["qualitaet"]
        self.assertEqual((q["instagram"]["likes"]["jetzt"], q["instagram"]["likes"]["schnitt"]), (50.0, 40.0))   # je 1.000
        self.assertEqual(q["facebook"]["interaktionen"]["jetzt"], 50.0)
        rpm = {x["monat"]: x for x in a["geld_je_1000"]}
        self.assertEqual(len(rpm), 6)
        self.assertEqual(rpm["2026-12"]["je_1000_usd_cent"], round(400 * 1000 / 4000, 1))      # 4 $ / 4.000 Aufrufe
        self.assertEqual(rpm["2026-11"]["je_1000_usd_cent"], round(100 * 1000 / 1000, 1))      # 30.11.: 1 $ / 1.000 Aufrufe
        self.assertEqual(a["wachstum"]["facebook"][(HEUTE - timedelta(days=1)).isoformat()], 26001)
        self.assertIn(120, [x["instagram"] for x in a["wachstum"]["netto_je_woche"]])

    def test_4_metas_7_tage_wert(self):
        meta, rw = _stores()
        mz.instagram_lauf(meta, rw, "IG", "T", HEUTE, http=FakeIG())
        f = meta.tage("instagram", "fenster7")
        gestern = (HEUTE - timedelta(days=1)).isoformat()
        self.assertEqual(list(f), [gestern])
        self.assertEqual(f[gestern]["reichweite"], 680)                                         # Metas Wert, nicht 7 x 100
        mz.instagram_lauf(meta, rw, "IG", "T", HEUTE, http=FakeIG())                            # gleicher Wert: nichts doppelt
        self.assertEqual(sum(1 for e in meta._ereignisse() if e["typ"] == "fenster7"), 1)
        meta.schreiben({gestern: {**f[gestern], "reichweite_follower": 25, "reichweite_nichtfollower": 75}}, "instagram",
                       typ="fenster7")
        a = mz.dashboard_ausbau(meta, HEUTE)
        self.assertEqual((a["neue_leute"]["quelle_instagram"], a["neue_leute"]["aktuell"]["instagram_reichweite"]), ("meta_7_tage", 75.0))
        self.assertEqual(a["qualitaet"]["instagram"]["likes"]["jetzt"], round(700 * 1000 / 680, 1))
        self.assertEqual(a["qualitaet"]["quelle_instagram"], "meta_7_tage")

    def test_3_verlauf_mit_alter(self):
        meta, _ = _stores()
        meta.eintragen([{"typ": "beitrag", "plattform": "instagram", "id": "Z", "datum": "2026-12-04",
                         "zeit": "2026-12-04T10:00:00+0000", "werte": {"views": 5}}])
        v = mz.beitrag_verlauf(meta, "instagram", "Z")
        self.assertIsNotNone(v["staende"][0]["alter_stunden"])
        self.assertIn("ts_utc", meta.staende("instagram", "Z")[0])
        self.assertEqual(mz._alter_stunden({"zeit": "2026-12-04T10:00:00+0000", "ts_utc": "2026-12-04T13:30:00+00:00"}), 3.5)
        self.assertIsNone(mz._alter_stunden({"ts": "2026-12-04T13:30:00"}))


class TestApi(ApiBasis):
    def test_1_endpunkt(self):
        meta, rw = _stores()
        with mock.patch.object(self.w, "_reichweite", return_value=rw), \
                mock.patch.object(self.w, "_meta_zahlen", return_value=meta), \
                mock.patch("orchestrator.core.meta_zahlen.seite_aus_env", return_value=("P", "T")), \
                mock.patch("orchestrator.core.meta_zahlen._http", FakeMeta()):
            r = self.c.post("/api/reichweite/facebook", json={"probe": True, "tage": 16}).json()
            self.assertTrue(r["ok"], r)
            self.assertTrue(r["probe"])
            self.assertEqual(rw.wochen()["facebook"], {})                     # Gegenprobe: Probe schreibt nichts
            r = self.c.post("/api/reichweite/facebook", json={}).json()
            self.assertTrue(r["ok"], r)
            self.assertTrue(rw.wochen()["facebook"])
            self.assertTrue(meta.tage())
        with mock.patch("orchestrator.core.meta_zahlen.seite_aus_env", return_value=("", "")):
            self.assertFalse(self.c.post("/api/reichweite/facebook", json={}).json()["ok"])

    def test_3_instagram_knopf_sichert_alles(self):
        meta, rw = _stores()
        snap = mock.Mock(followers=60075, reach=0)
        mi = mock.Mock(hole=mock.Mock(return_value=snap), beitraege=mock.Mock(return_value=[]))
        with mock.patch.object(self.w, "_reichweite", return_value=rw), \
                mock.patch.object(self.w, "_meta_zahlen", return_value=meta), \
                mock.patch("orchestrator.governance.instagram_token.ig_reader_aus_env",
                           return_value=mock.Mock(verfuegbar=True, token="T", own_id="IG")), \
                mock.patch("orchestrator.core.social_kit.MetaInsights", return_value=mi), \
                mock.patch("orchestrator.core.meta_zahlen.instagram_aus_env", return_value=("IG", "T")), \
                mock.patch("orchestrator.core.meta_zahlen._http", FakeIG()):
            r = self.c.post("/api/reichweite/instagram", json={}).json()
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["voll"]["tage_neu"], 3)
        self.assertTrue(meta.letzte("stand"))

    def test_5_rueckblick(self):                         # Rueckblick CEO 2026-12-06
        meta, rw = _stores()
        r = mz.facebook_lauf(meta, rw, "P", "T", HEUTE, tage=16, probe=True, http=FakeMeta(), beitraege=False)
        self.assertEqual(r["einnahmen_neu"], 16)
        r = mz.facebook_lauf(meta, rw, "P", "T", HEUTE, tage=16, probe=True, http=FakeMeta(), beitraege=False,
                             einnahmen_tage=40)
        self.assertEqual(r["einnahmen_neu"], 40)
        self.assertEqual(r["tage_gesamt"], 16)                              # Tageswerte bleiben beim eigenen Rueckblick
        with mock.patch.object(self.w, "_reichweite", return_value=rw), \
                mock.patch.object(self.w, "_meta_zahlen", return_value=meta), \
                mock.patch("orchestrator.core.meta_zahlen.seite_aus_env", return_value=("P", "T")), \
                mock.patch("orchestrator.core.meta_zahlen.instagram_aus_env", return_value=("IG", "T")), \
                mock.patch("orchestrator.core.meta_zahlen._http", FakeMeta()):
            r = self.c.post("/api/reichweite/facebook", json={"probe": True, "tage": 16, "einnahmen_tage": 40}).json()
            self.assertEqual(r["einnahmen_neu"], 40, r)
            self.assertFalse(self.c.post("/api/reichweite/facebook", json={"einnahmen_tage": "x"}).json()["ok"])
        with mock.patch.object(self.w, "_reichweite", return_value=rw), \
                mock.patch.object(self.w, "_meta_zahlen", return_value=meta), \
                mock.patch("orchestrator.core.meta_zahlen.instagram_aus_env", return_value=("IG", "T")), \
                mock.patch("orchestrator.core.meta_zahlen._http", FakeIG()), \
                mock.patch.object(mz, "date", _TestTag):             # BF-131: Rueckblick am Test-Tag, nicht am echten Datum
            r = self.c.post("/api/reichweite/instagram/rueckblick", json={"probe": True, "tage": 10}).json()
            self.assertTrue(r["ok"], r)
            self.assertEqual(r["tage_neu"], 10)
            self.assertEqual(meta.tage("instagram"), {})                      # Gegenprobe: Probe schreibt nichts
            self.assertFalse(self.c.post("/api/reichweite/instagram/rueckblick", json={"tage": 731}).json()["ok"])
            self.assertEqual(meta.tage("instagram"), {})
            r = self.c.post("/api/reichweite/instagram/rueckblick", json={}).json()
            self.assertTrue(r["ok"], r)
            self.assertEqual(r["tage_neu"], 30)
            self.assertEqual(len(meta.tage("instagram")), 30)
            self.assertTrue(meta.tage("alle", "engagement"))
        with mock.patch("orchestrator.core.meta_zahlen.instagram_aus_env", return_value=("", "")):
            self.assertFalse(self.c.post("/api/reichweite/instagram/rueckblick", json={}).json()["ok"])

    def test_6_alle_beitraege_route(self):
        meta, rw = _stores()
        with mock.patch.object(self.w, "_meta_zahlen", return_value=meta), \
                mock.patch("orchestrator.core.meta_zahlen.instagram_aus_env", return_value=("IG", "T")), \
                mock.patch("orchestrator.core.meta_zahlen._http", AlleSeiten()):
            r = self.c.post("/api/reichweite/instagram/alle-beitraege", json={"probe": True}).json()
            self.assertTrue(r["ok"], r)
            self.assertEqual((r["gesamt"], r["neu"], r["ohne_zahlen"], r["je_jahr"]), (4, 3, 1, {"2026": 1, "2023": 2}))
            self.assertEqual(meta.letzte("beitrag"), {})                     # Gegenprobe: Probe schreibt nichts
            r = self.c.post("/api/reichweite/instagram/alle-beitraege", json={}).json()
            self.assertEqual(r["neu"], 3)
            self.assertEqual(sorted(meta.letzte("beitrag")), ["A1", "A2", "A3"])
            self.assertNotIn("er_follower", meta.staende("instagram", "A2")[0])   # keine heutige Followerzahl fuer alte Beitraege
            self.assertEqual(self.c.post("/api/reichweite/instagram/alle-beitraege", json={}).json()["neu"], 0)

    def test_7_fb_alle_beitraege_route(self):
        meta, rw = _stores()
        with mock.patch.object(self.w, "_meta_zahlen", return_value=meta), \
                mock.patch("orchestrator.core.meta_zahlen.seite_aus_env", return_value=("P", "T")), \
                mock.patch("orchestrator.core.meta_zahlen._http", FakeMeta()):
            r = self.c.post("/api/reichweite/facebook/alle-beitraege", json={"probe": True}).json()
            self.assertTrue(r["ok"], r)
            self.assertEqual((r["gesamt"], r["neu"], r["je_format"]["REEL"]), (5, 5, 3))
            self.assertEqual(meta.letzte("beitrag", "facebook"), {})          # Gegenprobe: Probe schreibt nichts
            self.assertEqual(self.c.post("/api/reichweite/facebook/alle-beitraege", json={}).json()["neu"], 5)
            self.assertEqual(len(meta.letzte("beitrag", "facebook")), 5)
            self.assertNotIn("er_follower", meta.staende("facebook", "R1")[0])
            self.assertEqual(self.c.post("/api/reichweite/facebook/alle-beitraege", json={}).json()["neu"], 0)
        with mock.patch("orchestrator.core.meta_zahlen.seite_aus_env", return_value=("", "")):
            self.assertFalse(self.c.post("/api/reichweite/facebook/alle-beitraege", json={}).json()["ok"])

    def test_4_einnahmen_in_finanzen(self):
        meta, _ = _stores()
        meta.schreiben({"2026-11-03": {"content_monetization": 2.0, "summe": 2.0}}, von="t", typ="einnahmen")
        with mock.patch.object(self.w, "_meta_zahlen", return_value=meta), \
                mock.patch("orchestrator.core.wechselkurse.EzbKurse.kurs", return_value=("2026-11-03", 1.25)):
            d = self.c.get("/api/finanzen/plattform?jahr=2026").json()
            self.assertEqual(d["geschaetzt"][0]["eur_cent"], 160)
            s = self.c.get("/api/finanzen/saeulen?jahr=2026").json()
        self.assertEqual((s["geschaetzt"]["S2a"]["monate"][10], s["geschaetzt"]["S2a"]["summe_usd_cent"]), (160, 200))
        self.assertTrue(s["stimmig"])                                                          # Summen unveraendert

    def test_5_meta_endpunkt(self):
        meta, rw = _stores()
        mz.instagram_lauf(meta, rw, "IG", "T", HEUTE, http=FakeIG())
        with mock.patch.object(self.w, "_meta_zahlen", return_value=meta), \
                mock.patch.object(self.w, "ROOT", Path(tempfile.mkdtemp())):
            d = self.c.get("/api/reichweite/meta").json()
        self.assertEqual(d["instagram"]["stand"]["follower"], 60075)
        self.assertEqual(modul_fuer_pfad("GET", "/api/reichweite/meta"), "content_ops")

    def test_6_meta_vorschlag_endpunkt(self):
        from orchestrator.tests.test_postings import HEUTE as PH, _auftrag
        bh, ab, nr, ps = _auftrag()
        pid = f"{nr}-P1-1"
        datum = (PH - timedelta(days=7)).isoformat()
        ps.veroeffentlichen(pid, datum=datum, link="https://www.instagram.com/reel/ABC123/")
        meta, _ = _stores()
        meta.eintragen([{"typ": "beitrag", "plattform": "instagram", "id": "17", "datum": datum, "stand_am": PH.isoformat(),
                         "link": "https://www.instagram.com/reel/ABC123/", "werte": {"views": 4321}}])
        with mock.patch.object(self.w, "_postings", return_value=ps), mock.patch.object(self.w, "_meta_zahlen", return_value=meta):
            v = self.c.get(f"/api/crm/postings/{pid}/meta-vorschlag").json()
            self.assertEqual(v["vorschlag"]["werte"], {"aufrufe": 4321})
            self.assertIsNone(ps.get(pid).get("kennzahlen"))                                  # Vorschlag speichert nichts
            leer = self.c.get(f"/api/crm/postings/{nr}-P2-1/meta-vorschlag").json()
            self.assertEqual((leer["vorschlag"], leer["hinweis"]), (None, "Kein Link am Posting."))
            self.assertEqual(self.c.get("/api/crm/postings/XX-P9-9/meta-vorschlag").status_code, 404)

    def test_7_einnahmen_nur_mit_finanzrecht(self):
        meta, _ = _stores()
        meta.schreiben({(HEUTE - timedelta(days=1)).isoformat(): {"summe": 2.0}}, "facebook", typ="einnahmen")
        with mock.patch.object(self.w, "_meta_zahlen", return_value=meta), mock.patch.object(self.w, "ROOT", Path(tempfile.mkdtemp())):
            mit = self.c.get("/api/reichweite/meta").json()
            with mock.patch("orchestrator.core.team_auth.erlaubte_apps", return_value=["home", "trends"]):
                ohne = self.c.get("/api/reichweite/meta").json()
        self.assertIn("einnahmen", mit["dashboard"])
        self.assertIn("geld_je_1000", mit["ausbau"])
        self.assertNotIn("geld_je_1000", ohne["ausbau"])
        self.assertIn("einnahmen_30t_usd_cent", mit["facebook"])
        self.assertNotIn("einnahmen", ohne["dashboard"])                                     # Gegenprobe: ohne Finanzrecht
        self.assertNotIn("einnahmen_30t_usd_cent", ohne["facebook"])
        self.assertIn("woche", ohne["dashboard"])

    def test_8_verlauf_endpunkt(self):
        meta, rw = _stores()
        mz.instagram_lauf(meta, rw, "IG", "T", HEUTE, http=FakeIG())
        with mock.patch.object(self.w, "_meta_zahlen", return_value=meta):
            self.assertEqual(len(self.c.get("/api/reichweite/beitrag/instagram/M1").json()["staende"]), 1)
            self.assertEqual(self.c.get("/api/reichweite/beitrag/instagram/XX").status_code, 404)

    def test_2_oberflaeche(self):
        js = (Path(self.w.__file__).parent / "static" / "app-v2.js").read_text(encoding="utf-8")
        for teil in ("/api/reichweite/meta", "function mzHtml", 'label: "Social-Media"', "meta-vorschlag",
                     'class="v2-rw-abruf"', "function smDashboard", 'b.id === "content" && darf("trends")',
                     'kanalTile("Engagement-Rate", ', "function mzErKurve", "Engagement-Rate · Verlauf", "function mzAusbau",
                     "function mzBeitragDetail", 'data-act="mz-beitrag"'):
            self.assertIn(teil, js)
        self.assertIn('data-act="rw-fb"', js)
        self.assertIn("/api/reichweite/facebook", js)


if __name__ == "__main__":
    unittest.main()
