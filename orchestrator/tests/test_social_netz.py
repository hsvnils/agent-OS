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
        self.assertEqual(a.aufrufe, ["facebook", "engagement", "luecken"])         # Instagram/Reichweite nicht erneut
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


# --- N3: Luecken-Waechter und Nachtrag -------------------------------------------------------------------------------
from orchestrator.core import betriebswaechter as bw   # noqa: E402
from orchestrator.core import social_luecken as sl     # noqa: E402

H = date(2026, 12, 20)
APP = (ROOT / "orchestrator" / "channels" / "web" / "app.py").read_text(encoding="utf-8")


def _d(n):
    return (H - timedelta(days=n)).isoformat()


class _Meta:
    """Attrappe fuer Facebook- und Instagram-Abrufe; zaehlt Abrufe, liefert fuer jeden Tag Werte (ausser `leer`)."""

    def __init__(self, leer=()):
        self.leer, self.abrufe = set(leer), []

    def __call__(self, pfad, p):
        self.abrufe.append((pfad, dict(p)))
        if pfad.startswith("P/"):
            if p.get("period") != "day" or p.get("breakdown") == "is_from_followers":
                return {"data": []}
            ab, bis = date.fromisoformat(p["since"]), date.fromisoformat(p["until"])
            tage = [ab + timedelta(days=i) for i in range((bis - ab).days)]
            extra = {"monetization_tool": "content_monetization"} if p.get("breakdown") == "monetization_tool" else {}
            return {"data": [{"values": [{"value": 100 if not extra else 1.5, "end_time": f"{(t + timedelta(days=1)).isoformat()}T08:00:00+0000", **extra}
                                         for t in tage if t.isoformat() not in self.leer]}]}
        if pfad == "IG/insights":
            if p.get("breakdown") or p.get("metric") == "follows_and_unfollows":
                return {"data": []}
            if str(p.get("since")) in self.leer_pt():
                return {"data": []}
            return {"data": [{"name": m, "total_value": {"value": 50}} for m in str(p["metric"]).split(",")]}
        return {"data": []}

    def leer_pt(self):
        return {str(mz._pt_grenze(date.fromisoformat(d))) for d in self.leer}


def _bestand(meta, ohne=None, bis=1):
    """Alle Reihen von vor 40 Tagen bis `bis` Tage vor H, ohne die Tage in `ohne` = {(typ, plattform): {tage}}."""
    ohne = ohne or {}
    for (typ, pl), (seit, _, _) in sl.REIHEN.items():
        tage = [_d(i) for i in range(40, bis - 1, -1) if _d(i) >= seit and _d(i) not in ohne.get((typ, pl), set())]
        werte = {"follower": 1000, "aufrufe": 10} if typ in ("tag", "stand") else {"x": 1}
        if typ == "engagement":
            werte = {"gesamt": 2.0}
        meta.schreiben({t: werte for t in tage}, pl, typ=typ)
    meta.eintragen([{"typ": "beitrag", "plattform": "instagram", "id": "B1", "format": "FEED", "datum": _d(12),
                     "stand_am": _d(9), "werte": {"total_interactions": 30, "reach": 300}}])


class TestN3Luecken(unittest.TestCase):
    def _meta(self):
        return mz.MetaZahlen(Path(tempfile.mkdtemp()) / "log.jsonl")

    def test_1_luecken_nur_ab_taeglich_und_im_fenster(self):
        meta = self._meta()
        _bestand(meta, ohne={("tag", "facebook"): {_d(5)}, ("stand", "instagram"): {_d(3)}})
        l = sl.luecken(meta, H)
        self.assertEqual(l, {("tag", "facebook"): [_d(5)], ("stand", "instagram"): [_d(3)]})
        # Gegenprobe: Instagram-Stand vor dem 08.12. war nur bei Aenderung -> keine Luecke
        meta2 = self._meta()
        _bestand(meta2, ohne={("stand", "instagram"): {"2026-12-07", "2026-12-06"}})
        self.assertEqual(sl.luecken(meta2, H), {})

    def test_2_geloeschter_tag_wird_nachgetragen_rest_vermerkt_und_einmal_gemeldet(self):
        meta = self._meta()
        _bestand(meta, ohne={("tag", "facebook"): {_d(5)}, ("einnahmen", "facebook"): {_d(5)},
                             ("tag", "instagram"): {_d(7)}, ("fenster7", "instagram"): {_d(4)},
                             ("engagement", "alle"): {_d(4)}, ("stand", "instagram"): {_d(3)}})
        res = sl.nachtragen(meta, _RW(), H, seite=("P", "T"), instagram=("IG", "T"), http=_Meta())
        self.assertEqual(res["nachgetragen"], {"facebook/tag": 1, "facebook/einnahmen": 1, "instagram/tag": 1,
                                               "instagram/fenster7": 1, "alle/engagement": 1})
        self.assertIn(_d(5), meta.tage("facebook"))
        self.assertIn(_d(7), meta.tage("instagram"))
        eng = [json.loads(z) for z in meta.pfad.read_text().splitlines() if '"engagement"' in z and _d(4) in z]
        self.assertTrue(eng[-1]["nachgetragen"])                                          # markiert „nachgetragen“
        self.assertEqual(eng[-1]["werte"]["instagram"], 3.0)                               # 30 Interaktionen / 1000
        self.assertEqual(res["fehlt_neu"], [{"reihe": "instagram/stand", "datum": _d(3),
                                             "grund": "Meta liefert den Profil-Stand nur fuer heute"}])
        self.assertIn("instagram/stand", sl.meldung(res))
        res2 = sl.nachtragen(meta, _RW(), H, seite=("P", "T"), instagram=("IG", "T"), http=_Meta())
        self.assertEqual((res2["luecken"], res2["fehlt_neu"], sl.meldung(res2)), ({}, [], ""))   # nur einmal

    def test_3_bot_zwei_tage_aus_nachtrag_und_warnung(self):
        meta = self._meta()
        _bestand(meta, bis=3)                                                              # H-2 und H-1 fehlen ueberall
        res = sl.nachtragen(meta, _RW(), H, seite=("P", "T"), instagram=("IG", "T"), http=_Meta())
        for r in ("facebook/tag", "facebook/einnahmen", "instagram/tag", "instagram/fenster7", "alle/engagement"):
            self.assertEqual(res["nachgetragen"].get(r), 2, r)
        self.assertEqual(sorted((f["reihe"], f["datum"]) for f in res["fehlt_neu"]),
                         [("instagram/demografie", _d(2)), ("instagram/demografie", _d(1)),
                          ("instagram/stand", _d(2)), ("instagram/stand", _d(1))])
        # Frische-Warnung des Waechters auf dem MACO470: letzter Erfolg vor 50 h
        pfad = Path(tempfile.mkdtemp()) / "tageslauf.json"
        pfad.write_text(json.dumps({_d(2): {"facebook": {"ok": True, "zuletzt": f"{_d(3)}T07:00"},
                                            "instagram": {"ok": True, "zuletzt": f"{_d(3)}T07:00"}}}))
        jetzt = datetime.fromisoformat(f"{_d(1)}T09:00").timestamp() + 3600   # Ortszeit Test ~= Berlin
        alter = bw.social_alter_h(pfad, jetzt)
        self.assertGreater(alter, 26)
        self.assertIn("social", bw.befunde({"bot_alter_min": 1, "social_alter_h": alter}, None))

    def test_4_frische_nur_wenn_beide_frisch(self):
        pfad = Path(tempfile.mkdtemp()) / "tageslauf.json"
        jetzt = datetime.fromisoformat(f"{H.isoformat()}T12:00").timestamp()
        pfad.write_text(json.dumps({H.isoformat(): {"facebook": {"ok": True, "zuletzt": f"{H.isoformat()}T05:00"},
                                                     "instagram": {"ok": False, "zuletzt": f"{H.isoformat()}T05:00"}},
                                    _d(2): {"instagram": {"ok": True, "zuletzt": f"{_d(2)}T05:00"}}}))
        self.assertGreater(bw.social_alter_h(pfad, jetzt), 50)                          # Instagram zaehlt (aelter)
        self.assertIsNone(bw.social_alter_h(pfad.with_name("fehlt.json"), jetzt))
        self.assertNotIn("social", bw.befunde({"bot_alter_min": 1, "social_alter_h": None}, None))   # unbekannt: still
        self.assertNotIn("social", bw.befunde({"bot_alter_min": 1, "social_alter_h": 25.9}, None))
        self.assertIn("social", bw.TEXTE)
        self.assertIn("social", bw.OK_TEXTE)
        st_ = bw.status(Path("/nix"), Path("/nix"), jetzt=jetzt, tageslauf=pfad)
        self.assertIn("social_alter_h", st_)
        self.assertIn('tageslauf=ROOT / "meta_zahlen" / "tageslauf.json"', APP)

    def test_5_letzte_chance_wird_vermerkt_sonst_offen(self):
        meta = self._meta()
        _bestand(meta, ohne={("tag", "instagram"): {_d(30), _d(10)}})
        res = sl.nachtragen(meta, _RW(), H, instagram=("IG", "T"), http=_Meta(leer={_d(30), _d(10)}))
        self.assertEqual([(f["reihe"], f["datum"]) for f in res["fehlt_neu"]], [("instagram/tag", _d(30))])
        self.assertEqual(res["offen"], {"instagram/tag": [_d(10)]})                     # morgen neuer Versuch

    def test_6_luecken_laufen_zuletzt_und_warten_auf_quellen(self):
        s, a = _status(), Aufgaben(instagram=False)
        erg = st.tageslauf(s, _um(5), a())
        self.assertEqual(erg["luecken"], (False, "wartet auf Facebook/Instagram"))
        self.assertNotIn("luecken", a.aufrufe)                                           # nicht vor dem Tag selbst
        s, a = _status(), Aufgaben()
        st.tageslauf(s, _um(5), a())
        self.assertEqual(a.aufrufe[-1], "luecken")
        auf = BOT.split("def _social_aufgaben(ctx, jetzt) -> dict:")[1].split("\ndef _start_social_loop")[0]
        self.assertIn("_sl.nachtragen(", auf)
        self.assertIn('"luecken": luecken', auf)
        self.assertIn("_sl.meldung(res)", auf)


# --- N4: Lebenszeichen des Story-Laufs --------------------------------------------------------------------------------
class TestN4Stories(unittest.TestCase):
    def test_1_vermerk_je_lauf_mit_anzahl_und_verlauf(self):
        pfad = Path(tempfile.mkdtemp()) / "stories_lauf.json"
        t0 = datetime(2026, 12, 8, 10, 0).timestamp()
        mz.stories_vermerk(pfad, {"stories": 3, "neu": 2, "fehler": {}}, jetzt=t0)
        x = mz.stories_vermerk(pfad, {"stories": 3, "neu": 0, "fehler": {"story_1": "x"}}, jetzt=t0 + 3600)
        self.assertEqual((x["stories"], x["neu"], x["fehler"], x["ok"]), (3, 0, 1, True))   # Einzelfehler: Lauf lief
        self.assertEqual(len(x["verlauf"]), 2)
        x = mz.stories_vermerk(pfad, {"stories": 0, "neu": 0, "fehler": {"stories": "Token"}}, jetzt=t0 + 7200)
        self.assertFalse(x["ok"])                                                          # Liste nicht abrufbar
        x = mz.stories_vermerk(pfad, None, jetzt=t0 + 10800, grund="kein Instagram-Zugang")
        self.assertEqual((x["ok"], x["grund"]), (False, "kein Instagram-Zugang"))
        for i in range(mz.STORIES_VERLAUF + 5):
            x = mz.stories_vermerk(pfad, {"stories": 1, "neu": 0, "fehler": {}}, jetzt=t0 + i)
        self.assertEqual(len(json.loads(pfad.read_text())["verlauf"]), mz.STORIES_VERLAUF)   # eine Woche, nicht mehr

    def test_2_waechter_meldet_ab_drei_stunden_ohne_lauf(self):
        pfad = Path(tempfile.mkdtemp()) / "stories_lauf.json"
        t0 = datetime(2026, 12, 8, 10, 0).timestamp()
        mz.stories_vermerk(pfad, {"stories": 1, "neu": 0, "fehler": {}}, jetzt=t0)
        self.assertEqual(bw.stories_alter_h(pfad, t0 + 2.5 * 3600), 2.5)
        st_ = bw.status(Path("/nix"), Path("/nix"), jetzt=t0 + 3.5 * 3600, stories_lauf=pfad)
        self.assertEqual(st_["stories_alter_h"], 3.5)
        self.assertIn("stories", bw.befunde({"bot_alter_min": 1, **st_}, None))
        self.assertNotIn("stories", bw.befunde({"bot_alter_min": 1, "stories_alter_h": 2.9}, None))
        self.assertNotIn("stories", bw.befunde({"bot_alter_min": 1, "stories_alter_h": None}, None))   # unbekannt: still
        self.assertIsNone(bw.stories_alter_h(pfad.with_name("fehlt.json"), t0))
        self.assertIn("stories", bw.TEXTE)
        self.assertIn("stories", bw.OK_TEXTE)
        self.assertIn('stories_lauf=ROOT / "meta_zahlen" / "stories_lauf.json"', APP)

    def test_3_bot_vermerkt_jeden_lauf_auch_ohne_zugang(self):
        loop = BOT.split("def _start_meta_stories_loop(ctx, secrets) -> None:")[1].split("\ndef ")[0]
        self.assertIn('mz.stories_vermerk(ROOT / "meta_zahlen" / "stories_lauf.json", r,', loop)
        self.assertLess(loop.index("mz.stories_vermerk("), loop.index("mz.nachfuehren("))   # vor der langen Nachfuehrung
        self.assertIn("            r = None\n", loop)                                    # kein NameError ohne Zugang
        self.assertIn('if r and (r["neu"] or r["fehler"]):', loop)


# --- N5: Abdeckung sichtbar -------------------------------------------------------------------------------------------
STATIC = ROOT / "orchestrator" / "channels" / "web" / "static"
JS = (STATIC / "app-v2.js").read_text(encoding="utf-8")
CSS = (STATIC / "style-v2.css").read_text(encoding="utf-8")


class TestN5Abdeckung(unittest.TestCase):
    def _meta(self):
        return mz.MetaZahlen(Path(tempfile.mkdtemp()) / "log.jsonl")

    def _zeile(self, a, rid):
        r = next(x for x in a["reihen"] if x["id"] == rid)
        return dict(zip(a["tage"], r["zellen"])), r

    def test_1_zustaende_je_tag(self):
        meta = self._meta()
        _bestand(meta, ohne={("tag", "facebook"): {_d(5)}, ("stand", "instagram"): {_d(3), _d(6)},
                             ("tag", "instagram"): {_d(4)}})
        sl.nachtragen(meta, _RW(), H, seite=("P", "T"), instagram=("IG", "T"), http=_Meta(leer={_d(4)}))
        a = sl.abdeckung(meta, H)
        self.assertEqual((len(a["tage"]), a["tage"][-1]), (30, H.isoformat()))
        fb, r = self._zeile(a, "facebook/tag")
        self.assertEqual((fb[_d(5)], fb[_d(6)], fb[H.isoformat()]), ("nach", "ok", "morgen"))   # nachgeholt, normal, heute
        self.assertEqual((r["gesichert"], r["erwartet"]), (29, 29))                             # heute zaehlt nicht
        st_, _ = self._zeile(a, "instagram/stand")
        self.assertEqual((st_[_d(3)], st_[_d(6)]), ("fehlt", "fehlt"))
        self.assertEqual(st_[_d(20)], "vor")                                                    # vor dem 08.12.: nur bei Aenderung
        ig, _ = self._zeile(a, "instagram/tag")
        self.assertEqual(ig[_d(4)], "offen")                                                    # Meta lieferte nichts: morgen neu

    def test_2_frueher_gespeichert_ist_nicht_nachgetragen(self):
        # Gegenprobe zur verworfenen Faustregel: ein Tag, der erst Tage spaeter (z. B. per Rueckblick) gespeichert wurde, ist
        # gesichert -- „nachgetragen“ nur mit ausdruecklichem Vermerk des Luecken-Waechters
        meta = self._meta()
        _bestand(meta)
        a = sl.abdeckung(meta, H)
        self.assertNotIn("nach", sum((r["zellen"] for r in a["reihen"]), []))

    def test_3_nachtrag_wird_vermerkt(self):
        meta = self._meta()
        _bestand(meta, ohne={("engagement", "alle"): {_d(4)}, ("fenster7", "instagram"): {_d(2)}})
        sl.nachtragen(meta, _RW(), H, instagram=("IG", "T"), http=_Meta())
        v = {(json.loads(z)["werte"]["reihe"], json.loads(z)["datum"]) for z in meta.pfad.read_text().splitlines()
             if '"typ": "nachtrag"' in z}
        self.assertEqual(v, {("alle/engagement", _d(4)), ("instagram/fenster7", _d(2))})

    def test_4_story_status(self):
        pfad = Path(tempfile.mkdtemp()) / "stories_lauf.json"
        t0 = datetime(2026, 12, 8, 10, 0).timestamp()
        self.assertIsNone(sl.stories_status(pfad, jetzt=t0))
        for i in range(30):                                                                     # 30 Laeufe, stuendlich
            mz.stories_vermerk(pfad, {"stories": 2, "neu": 0, "fehler": {}}, jetzt=t0 + i * 3600)
        x = sl.stories_status(pfad, jetzt=t0 + 29 * 3600 + 1800)
        self.assertEqual((x["stories"], x["ok"], x["alter_h"], x["vermerke_24h"]), (2, True, 0.5, 24))

    def test_5_endpunkt_und_oberflaeche(self):
        self.assertIn('u["abdeckung"] = _sl.abdeckung(meta, datetime.now(ZoneInfo("Europe/Berlin")).date())', APP)
        self.assertIn('u["stories_lauf"] = _sl.stories_status(', APP)
        self.assertIn("+ mzAbdeckung(m.abdeckung, m.stories_lauf)", JS)
        self.assertIn("grid-template-columns: repeat(30, minmax(0, 1fr))", CSS)                # volle Breite, keine Leerflaeche
        self.assertIn(".v2-abd-zahl.warn", CSS)                                                 # offen = gelb, nicht rot
        import re
        ohne_kommentare = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)                          # Regeln nicht in einem Kommentar
        for regel in (".v2-abd-gitter {", ".v2-abd.fehlt {", ".v2-abd-tage { display: grid"):
            self.assertIn(regel, ohne_kommentare)
        self.assertNotIn("GLAS G1", ohne_kommentare)                                           # Kommentar davor intakt
        self.assertLess(CSS.index(".v2-abd-gitter {"), CSS.index("GLAS G1 (CEO"))             # fuer beide Stile, nicht nur Glas
        self.assertIn('r.zellen.includes("fehlt") ? "err" : r.zellen.includes("offen") ? "warn"', JS)

    def test_6_kurven_verbinden_keine_luecken(self):
        linie = JS.split("function mzLinie(")[1].split("\nfunction ")[0]
        er = JS.split("function mzErKurve(")[1].split("\nfunction ")[0]
        for teil in (linie, er):
            self.assertIn("mzTagesachse(", teil)
            self.assertIn("mzStuecke(", teil)
        self.assertNotIn(".filter(Boolean).join", er)                                         # vorher: Nullwerte weggefiltert


class TestAbdeckungRichtungLegende(unittest.TestCase):
    """CEO 2026-12-08: heute links, nach rechts in die Vergangenheit; Legende sauber (eigene Felder wie im Raster)."""

    def test_1_heute_links(self):
        f = JS.split("function mzAbdeckung(")[1].split("\nfunction ")[0]
        self.assertIn("tage: [...a.tage].reverse()", f)
        self.assertIn("zellen: [...r.zellen].reverse()", f)
        achse = f.split("v2-abd-tage-achse")[1].split("</div>")[0]
        self.assertLess(achse.index("heute"), achse.index("a.tage.length - 1"))            # heute zuerst, aeltester Tag rechts

    def test_2_legende_eigen_und_vollstaendig(self):
        f = JS.split("function mzAbdeckung(")[1].split("\nfunction ")[0]
        leg = f.split("const leg = ")[1].split(";\n")[0]
        self.assertNotIn("v2-legend", leg)                                                   # deren <i> sind runde Punkte
        self.assertIn('<b class="v2-abd ${z}">', leg)
        for z in ("ok:", "nach:", "fehlt:", "offen:", "morgen:", "vor:"):
            self.assertIn(z, f.split("const LEG = ")[1].split("};")[0])
        import re
        ohne = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
        self.assertIn(".v2-abd-leg .v2-abd { width: 22px; height: 18px;", ohne)


if __name__ == "__main__":
    unittest.main()
