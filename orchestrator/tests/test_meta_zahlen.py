"""META_ZAHLEN MZ1: Facebook-Seite automatisch. Meta-Antworten sind nachgebaut (keine echten Daten).

Gegenproben: Trockenlauf schreibt nichts; Zuschauer werden nie aus Tageswerten addiert; unvollstaendige Woche und der
heutige Tag werden nicht uebernommen; ein Metrik-Fehler stoppt die anderen nicht und wird gemeldet; zweiter Lauf ohne
Aenderung schreibt nichts; Schalter META_ZAHLEN=0."""
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from orchestrator.core import meta_zahlen as mz
from orchestrator.core.reichweite import Reichweite
from orchestrator.tests.test_angebote import ApiBasis

HEUTE = date(2026, 12, 5)                       # Samstag; letzte volle Woche Mo 23.11. - So 29.11.


def _ende(tag: date) -> str:                    # Wert fuer `tag` -> Meta stempelt das Ende (naechster Tag, 0 Uhr Pazifik)
    return (tag + timedelta(days=1)).isoformat() + "T08:00:00+0000"


class FakeMeta:
    """Tageswert je Metrik = fester Wert je Tag; Wochenwert = eigener Wert (bewusst NICHT die Summe der Tage)."""

    def __init__(self, kaputt: str = "", tag_basis: int = 100):
        self.kaputt, self.tag_basis, self.aufrufe = kaputt, tag_basis, []

    def __call__(self, pfad, p):
        self.aufrufe.append((pfad, dict(p)))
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

    def test_4_schalter(self):
        self.assertTrue(mz.aktiv({}))
        self.assertFalse(mz.aktiv({"META_ZAHLEN": "0"}))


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

    def test_2_oberflaeche(self):
        js = (Path(self.w.__file__).parent / "static" / "app-v2.js").read_text(encoding="utf-8")
        self.assertIn('data-act="rw-fb"', js)
        self.assertIn("/api/reichweite/facebook", js)


if __name__ == "__main__":
    unittest.main()
