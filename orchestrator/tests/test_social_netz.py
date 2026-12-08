"""SOCIAL_ZAHLEN_NETZ N1 + N2 (CEO-Go 2026-12-07): eigener Taktgeber mit Nachholen/Nachversuch, jeden Tag ein Eintrag."""
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

from orchestrator.core import meta_zahlen as mz
from orchestrator.core import social_tageslauf as st

ROOT = Path(__file__).resolve().parents[2]
BOT = (ROOT / "orchestrator" / "channels" / "telegram" / "bot.py").read_text(encoding="utf-8")
T = date(2026, 12, 8)


def _status():
    return st.Tagesstatus(Path(tempfile.mkdtemp()) / "tageslauf.json")


def _um(h, m=0):
    return datetime(2026, 12, 8, h, m)


class Aufgaben:
    """Zaehlt Aufrufe; Ergebnis je Teil einstellbar."""

    def __init__(self, **ok):
        self.ok, self.aufrufe = {t: True for t in st.TEILE} | ok, []

    def __call__(self):
        def mach(t):
            def f():
                self.aufrufe.append(t)
                return (True, "") if self.ok[t] else (False, f"{t} kaputt")
            return f
        return {t: mach(t) for t in st.TEILE}


class TestN1Taktgeber(unittest.TestCase):
    def test_1_vor_5_uhr_nichts_ab_5_alles(self):
        s, a = _status(), Aufgaben()
        self.assertEqual(st.tageslauf(s, _um(4, 55), a()), {})
        erg = st.tageslauf(s, _um(5, 0), a())
        self.assertEqual(set(erg), set(st.TEILE))
        self.assertTrue(all(ok for ok, _ in erg.values()))
        self.assertEqual(st.tageslauf(s, _um(6, 0), a()), {})                    # erledigt -> kein zweiter Lauf

    def test_2_bot_um_5_aus_wird_spaeter_nachgeholt(self):
        s, a = _status(), Aufgaben()
        erg = st.tageslauf(s, _um(9, 20), a())                                     # erster Lauf erst um 9:20
        self.assertEqual(set(erg), set(st.TEILE))

    def test_3_fehler_stuendlicher_nachversuch_nur_fuer_den_teil(self):
        s, a = _status(), Aufgaben(facebook=False)
        st.tageslauf(s, _um(5, 0), a())
        self.assertEqual(st.tageslauf(s, _um(5, 30), a()), {})                     # vor Ablauf einer Stunde nichts
        a.aufrufe.clear()
        a.ok["facebook"] = True
        erg = st.tageslauf(s, _um(6, 0), a())
        self.assertEqual(a.aufrufe, ["facebook", "engagement"])                    # Instagram/Reichweite nicht erneut
        self.assertTrue(erg["facebook"][0] and erg["engagement"][0])

    def test_4_engagement_erst_fertig_wenn_facebook_und_instagram_fertig(self):
        s, a = _status(), Aufgaben(instagram=False)
        erg = st.tageslauf(s, _um(5, 0), a())
        self.assertEqual(erg["engagement"], (False, "wartet auf Facebook/Instagram"))
        self.assertEqual(s.teil("2026-12-08", "engagement")["versuche"], 0)       # Warten zaehlt nicht als Versuch

    def test_5_hoechstens_8_versuche_dann_meldung_einmal(self):
        s, a = _status(), Aufgaben(instagram=False)
        for h in range(5, 5 + st.MAX_VERSUCHE + 3):
            st.tageslauf(s, _um(h), a())
        self.assertEqual(a.aufrufe.count("instagram"), st.MAX_VERSUCHE)
        self.assertEqual(st.aufgegeben(s, "2026-12-08"), ["instagram"])
        self.assertEqual(st.aufgegeben(s, "2026-12-08"), [])                       # nur einmal gemeldet
        self.assertTrue(s.teil("2026-12-08", "engagement")["ok"])                  # Instagram aufgegeben -> fertig

    def test_6_ausnahme_stoppt_die_anderen_nicht(self):
        s = _status()
        auf = Aufgaben()()
        auf["facebook"] = lambda: 1 / 0
        erg = st.tageslauf(s, _um(5), auf)
        self.assertEqual(erg["facebook"], (False, "ZeroDivisionError"))
        self.assertTrue(erg["instagram"][0])

    def test_7_status_wird_gespeichert_und_alte_tage_entfernt(self):
        s, a = _status(), Aufgaben()
        st.tageslauf(s, _um(5), a())
        s.st["2026-01-01"] = {"facebook": {"ok": True}}
        s.speichern("2026-12-08")
        neu = json.loads(s.pfad.read_text())
        self.assertIn("2026-12-08", neu)
        self.assertNotIn("2026-01-01", neu)

    def test_8_im_bot_eigener_faden_nicht_mehr_an_der_buchhaltung(self):
        buch = BOT.split("def _start_buchhaltung_loop(ctx) -> None:")[1].split("\ndef ")[0]
        self.assertNotIn("facebook_lauf", buch)                                     # vorher nur in der 5-Uhr-Stunde
        self.assertNotIn("instagram_lauf", buch)
        self.assertIn("_start_social_loop(ctx)", BOT)
        social = BOT.split("def _start_social_loop(ctx) -> None:")[1].split("\ndef ")[0]
        self.assertIn("st.tageslauf(status, jetzt, _social_aufgaben(ctx, jetzt))", social)
        self.assertIn("st.aufgegeben(status", social)
        auf = BOT.split("def _social_aufgaben(ctx, jetzt) -> dict:")[1].split("\ndef _start_social_loop")[0]
        self.assertIn('fb["letzter_tag"] >= gestern', auf)                         # ok = Zahlen von gestern gesichert
        self.assertIn('ir["letzter_tag"] >= gestern', auf)


class _IG:
    """Minimaler Instagram-Abruf fuer instagram_lauf."""

    def __init__(self, follower=1000, demo=None):
        self.follower, self.demo = follower, demo or {"M": 7, "F": 3}

    def __call__(self, pfad, p):
        if pfad == "IG":
            return {"followers_count": self.follower, "follows_count": 5, "media_count": 9}
        if pfad == "IG/insights" and p.get("metric") == "follower_demographics":
            return {"data": [{"total_value": {"breakdowns": [{"results": [{"dimension_values": [k], "value": v}
                                                                           for k, v in self.demo.items()]}]}}]}
        if pfad == "IG/media":
            return {"data": []}
        return {"data": []}


class _RW:
    def wochen(self):
        return {}

    def erfassen(self, *a, **k):
        pass


class TestN2JedenTag(unittest.TestCase):
    def _meta(self):
        return mz.MetaZahlen(Path(tempfile.mkdtemp()) / "log.jsonl")

    def test_1_profil_stand_und_zielgruppe_jeden_tag_auch_unveraendert(self):
        meta = self._meta()
        for i in range(3):
            mz.instagram_lauf(meta, _RW(), "IG", "T", T + timedelta(days=i), http=_IG(), tage=1, wochen=0)
        self.assertEqual(sorted(meta.tage("instagram", "stand")), [(T + timedelta(days=i)).isoformat() for i in range(3)])
        self.assertEqual(len(meta.tage("instagram", "demografie")), 3)
        mz.instagram_lauf(meta, _RW(), "IG", "T", T + timedelta(days=2), http=_IG(), tage=1, wochen=0)   # gleicher Tag
        roh = [json.loads(z) for z in meta.pfad.read_text().splitlines()]
        self.assertEqual(sum(1 for e in roh if e.get("typ") == "stand"), 3)                    # kein doppelter Tag

    def test_2_beitrag_tagesstand_bis_30_tage(self):
        meta = self._meta()
        jung = {"id": "J", "format": "FEED", "datum": (T - timedelta(days=10)).isoformat(), "werte": {"views": 5}}
        alt = {"id": "A", "format": "FEED", "datum": (T - timedelta(days=40)).isoformat(), "werte": {"views": 5}}
        for i in range(2):
            neu, _ = mz._beitrag_ereignisse(meta, "instagram", [jung, alt], T + timedelta(days=i), 1000)
            meta.eintragen(neu)
        verlauf = lambda mid: [s["stand_am"] for s in mz.beitrag_verlauf(meta, "instagram", mid)["staende"]]   # noqa: E731
        self.assertEqual(verlauf("J"), [T.isoformat(), (T + timedelta(days=1)).isoformat()])  # jung: taeglich
        self.assertEqual(verlauf("A"), [T.isoformat()])                                         # alt: nur bei Aenderung
        self.assertEqual(mz.pruef_abstand_stunden(20 * 24), 24)

    def test_3_facebook_28_tage_werte_je_tag(self):
        meta = self._meta()

        def fb(pfad, p):
            if pfad.endswith("/insights") and p.get("period") == "days_28" and p.get("metric") == "page_total_media_view_unique":
                return {"data": [{"values": [{"value": 4000, "end_time": f"{(T - timedelta(days=1)).isoformat()}T08:00:00+0000"}]}]}
            if pfad.endswith("/insights") and p.get("period") == "day" and p.get("metric") == "page_total_media_view_unique":
                return {"data": [{"values": [{"value": 200, "end_time": f"{(T - timedelta(days=1)).isoformat()}T08:00:00+0000"}]}]}
            return {"data": []}
        mz.facebook_lauf(meta, _RW(), "P", "T", T, tage=2, http=fb, beitraege=False, einnahmen=False)
        werte = next(iter(meta.tage("facebook").values()))
        self.assertTrue(any(k.endswith("_28t") and v == 4000 for k, v in werte.items()), werte)


if __name__ == "__main__":
    unittest.main()
