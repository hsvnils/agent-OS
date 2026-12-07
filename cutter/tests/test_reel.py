"""Tests fuer die Reel-Pipeline-Auswahl (Stufe B) -- reine Logik, kein ffmpeg noetig."""
import json
import shutil
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path

from cutter import gemini_video as gv
from cutter import reel_daily as rd
from cutter import reel_select as rs
from cutter import reel_source as rq


def _clip(pfad, spiel, energie):
    return {"pfad": pfad, "spiel": spiel, "energie": energie, "dauer": 4.0, "hat_audio": True}


def _clip_res(pfad, breite, hoehe):
    return {"pfad": pfad, "spiel": "S", "energie": 0.5, "breite": breite, "hoehe": hoehe}


class TestThemaRotation(unittest.TestCase):
    def test_deterministisch_und_kein_wiederholen(self):
        self.assertEqual(rs.thema_fuer_tag(date(2026, 7, 7)), rs.thema_fuer_tag(date(2026, 7, 7)))
        start = date(2026, 1, 1).toordinal()
        for d in range(0, 40):
            a = rs.thema_fuer_tag(date.fromordinal(start + d))
            b = rs.thema_fuer_tag(date.fromordinal(start + d + 1))
            self.assertNotEqual(a[0], b[0])                # nie zwei Tage am Stueck dasselbe Thema


class TestAuswahl(unittest.TestCase):
    def test_energie_und_spielstreuung(self):
        index = ([_clip(f"g1/{i}.mp4", "Spiel1", 0.9) for i in range(5)]
                 + [_clip(f"g2/{i}.mp4", "Spiel2", 0.9) for i in range(5)]
                 + [_clip(f"g3/{i}.mp4", "Spiel3", 0.1) for i in range(5)])
        aus = rs.waehle_clips(index, ("Tore & Highlights", "hoch", "x"), seed="fix", max_clips=6)
        self.assertTrue(aus)
        self.assertTrue(all(c["energie"] >= 0.55 for c in aus))     # nur hohe Energie
        self.assertGreaterEqual(len({c["spiel"] for c in aus}), 2)  # ueber mehrere Spiele gestreut

    def test_meidet_kuerzlich_genutzte(self):
        index = [_clip(f"g/{i}.mp4", "S", 0.5) for i in range(6)]
        genutzt = {"g/0.mp4", "g/1.mp4", "g/2.mp4"}
        aus = rs.waehle_clips(index, ("Beste Momente", "mix", "x"), genutzt=genutzt, seed="fix", max_clips=3)
        self.assertEqual(len(aus), 3)
        self.assertTrue(all(c["pfad"] not in genutzt for c in aus))


class TestOhneTon(unittest.TestCase):
    """CEO 2026-12-04: Clips ohne Tonspur meiden (sonst Stille im Reel)."""
    def test_clips_ohne_ton_werden_nie_gewaehlt(self):
        index = [_clip(f"g{i % 3}/{i}.mp4", f"Spiel{i % 3}", 0.9) for i in range(9)]
        for c in index[::2]:
            c["hat_audio"] = False
        aus = rs.waehle_clips(index, ("Tore & Highlights", "hoch", "x"), seed="fix", max_clips=9)
        self.assertEqual(len(aus), 4)
        self.assertTrue(all(c["hat_audio"] for c in aus))

    def test_alter_index_ohne_angabe_bleibt_und_nur_stumme_bleiben_auch(self):
        alt = [{"pfad": "a.mp4", "spiel": "S"}]
        self.assertEqual(rs.mit_ton(alt), alt)
        stumm = [dict(_clip("a.mp4", "S", 0.5), hat_audio=False)]
        self.assertEqual(rs.mit_ton(stumm), stumm)


class TestSpielordnerErkennung(unittest.TestCase):
    def test_erkennt_spiele_und_meidet_nicht_spiele(self):
        spiele = ["B04 vs HSV - 16.05.2026", "BMG vs. HSV - 24.08.2025", "HSV 2vs1 Stuttgart - 30.11.2025",
                  "HSV 5 vs Braunschweig 3", "29. Spieltag - VfB Stuttgart - Hamburger SV", "HSV vs BVB"]
        keine = ["A Message for Ludo", "AOOSTAR X Hanserautisch", "DanceForGood-Website",
                 "Community-Einsendungen Aufstiegsfeier", "Biggie & Henning - 30.05.2026"]
        for s in spiele:
            self.assertTrue(rq.ist_spielordner(s), s)
        for n in keine:
            self.assertFalse(rq.ist_spielordner(n), n)


class TestQualitaet(unittest.TestCase):
    def test_wirft_deutlich_schlechtere_raus(self):
        clips = [_clip_res("a", 1080, 1920), _clip_res("b", 1080, 1920),
                 _clip_res("c", 1080, 1920), _clip_res("schlecht", 360, 640)]
        pfade = {c["pfad"] for c in rs.filter_qualitaet(clips)}
        self.assertIn("a", pfade)
        self.assertNotIn("schlecht", pfade)

    def test_720p_bleibt_neben_1080p(self):
        clips = [_clip_res("hd", 1080, 1920), _clip_res("sd", 720, 1280)]
        self.assertEqual(len(rs.filter_qualitaet(clips)), 2)

    def test_alles_niedrig_bleibt_erhalten(self):
        clips = [_clip_res("a", 360, 640), _clip_res("b", 360, 640)]
        self.assertEqual(len(rs.filter_qualitaet(clips)), 2)   # Fallback: nicht alles wegwerfen

    def test_unbekannte_aufloesung_bleibt(self):
        clips = [{"pfad": "x", "spiel": "S", "energie": 0.5}]
        self.assertEqual(rs.filter_qualitaet(clips), clips)


class TestContentTags(unittest.TestCase):
    def test_parse_tags_filtert_und_prueft_laenge(self):
        self.assertEqual(gv._parse_tags('[["tor","xx"],["fans"]]', 2), [["tor"], ["fans"]])
        self.assertEqual(gv._parse_tags('[["a"],["b"]]', 2), [[], []])   # unbekannte Tags -> leer
        self.assertIsNone(gv._parse_tags('[["tor"]]', 2))                 # Laenge passt nicht
        self.assertIsNone(gv._parse_tags('kein json', 1))

    def test_thema_bevorzugt_passende_tags(self):
        clips = [{"pfad": "fan", "spiel": "S", "energie": 0.5, "themen": ["fans"]},
                 {"pfad": "tor", "spiel": "S", "energie": 0.5, "themen": ["tor"]}]
        sortiert = rs._nach_tags(clips, ("Tore & Highlights", "hoch", "x"))
        self.assertEqual(sortiert[0]["pfad"], "tor")                     # Tor-Clip nach vorn

    def test_ungetaggt_kein_effekt(self):
        clips = [{"pfad": "a", "spiel": "S", "energie": 0.5},
                 {"pfad": "b", "spiel": "S", "energie": 0.5}]
        self.assertEqual([c["pfad"] for c in rs._nach_tags(clips, ("Tore & Highlights", "hoch", "x"))],
                         ["a", "b"])                                      # Reihenfolge unveraendert


class TestPersistenz(unittest.TestCase):
    def test_lade_genutzte_nur_im_zeitfenster(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "used.jsonl"
            p.write_text(json.dumps({"ts": time.time() - 30 * 86400, "clips": ["alt.mp4"]}) + "\n"
                         + json.dumps({"ts": time.time() - 1 * 86400, "clips": ["neu.mp4"]}) + "\n", "utf-8")
            g = rs.lade_genutzte(p, tage=14)
            self.assertIn("neu.mp4", g)
            self.assertNotIn("alt.mp4", g)

    def test_lade_index_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "clip_index.json"
            p.write_text('{"clips":[{"pfad":"x.mp4","spiel":"S","energie":0.4}]}', "utf-8")
            idx = rq.lade_index(p)
            self.assertTrue(idx and idx[0]["pfad"] == "x.mp4")
            self.assertEqual(rq.lade_index(Path(d) / "fehlt.json"), [])


class TestSpielHashtag(unittest.TestCase):
    def test_vs_mit_datum(self):
        self.assertEqual(rq.spiel_hashtag("HSV vs FCB - 2026-05-01"), "#HSVFCB")

    def test_score_schreibweise(self):
        self.assertEqual(rq.spiel_hashtag("HSV 2vs1 FCB"), "#HSVFCB")

    def test_ohne_teams_leer(self):
        self.assertEqual(rq.spiel_hashtag("29. Spieltag - 2026-05-01"), "")
        self.assertEqual(rq.spiel_hashtag(""), "")


class TestSpielRotation(unittest.TestCase):
    def test_nie_genutztes_zuerst(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "used_games.jsonl"
            p.write_text(json.dumps({"ts": time.time(), "spiel": "A"}) + "\n", "utf-8")
            # A wurde eben genutzt, B nie -> B kommt dran.
            self.assertEqual(rd.waehle_spiel(["A", "B"], p, seed="x"), "B")

    def test_am_laengsten_nicht_dran_zuerst(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "used_games.jsonl"
            p.write_text(json.dumps({"ts": time.time() - 5 * 86400, "spiel": "A"}) + "\n"
                         + json.dumps({"ts": time.time() - 1 * 86400, "spiel": "B"}) + "\n", "utf-8")
            self.assertEqual(rd.waehle_spiel(["A", "B"], p, seed="x"), "A")

    def test_leere_liste(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(rd.waehle_spiel([], Path(d) / "used_games.jsonl", seed="x"))


class TestSpielordnerFilter(unittest.TestCase):
    """Ordner ohne Videodatei duerfen nicht in die Rotation -- sonst blockieren sie sie dauerhaft:
    sie werden nie erfolgreich genutzt, bleiben also „nie genutzt" und stehen jede Nacht wieder vorn."""

    def _quelle(self):
        d = Path(tempfile.mkdtemp())
        (d / "HSV vs FCB - 2026-05-01").mkdir()
        (d / "HSV vs FCB - 2026-05-01" / "a.mp4").write_bytes(b"x")
        (d / "HSV vs SVW - 2026-05-08").mkdir()                      # komplett leer
        (d / "HSV vs BVB - 2026-05-15").mkdir()
        (d / "HSV vs BVB - 2026-05-15" / "foto.jpeg").write_bytes(b"x")   # nur Fotos
        (d / "Kein Spiel").mkdir()
        (d / "Kein Spiel" / "b.mp4").write_bytes(b"x")               # Heuristik: kein Spielordner
        return d

    def test_leere_und_fotoordner_fliegen_raus(self):
        d = self._quelle()
        try:
            self.assertEqual(rd._spielordner(d, None), ["HSV vs FCB - 2026-05-01"])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_abschaltbar(self):
        d = self._quelle()
        try:
            self.assertEqual(len(rd._spielordner(d, None, nur_mit_video=False)), 3)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_allowlist_filtert_ebenfalls_leere(self):
        d = self._quelle()
        try:
            allow = {"HSV vs FCB - 2026-05-01", "HSV vs SVW - 2026-05-08"}
            self.assertEqual(rd._spielordner(d, allow), ["HSV vs FCB - 2026-05-01"])
        finally:
            shutil.rmtree(d, ignore_errors=True)


class TestSpieluebergreifend(unittest.TestCase):
    """CEO 2026-12-03: Standard ist ueber alle Spiele; Einzelspiel nur gezielt oder ausdruecklich."""
    def test_modus(self):
        self.assertTrue(rd.alle_spiele_modus(None, False, False, {}))                       # Nachtlauf: alle
        self.assertFalse(rd.alle_spiele_modus("HSV vs FCB - 2026-05-01", False, False, {}))   # gezielt ein Spiel
        self.assertFalse(rd.alle_spiele_modus(None, False, True, {}))                       # --ein-spiel
        self.assertFalse(rd.alle_spiele_modus(None, False, False, {"REEL_EIN_SPIEL": "1"}))
        self.assertTrue(rd.alle_spiele_modus(None, True, False, {"REEL_EIN_SPIEL": "1"}))   # --alle-spiele gewinnt

    def test_main_reicht_modus_durch_und_index_bleibt_zwischengespeichert(self):
        from unittest import mock
        gesehen = []
        with mock.patch.object(rd, "lauf", side_effect=lambda **k: gesehen.append(k["alle_spiele"]) or {"ok": False}):
            rd.main(["--source", "/x", "--outbox", "/y", "--state", "/z"])
            rd.main(["--source", "/x", "--outbox", "/y", "--state", "/z", "--ein-spiel"])
        self.assertEqual(gesehen, [True, False])
        tmp = Path(tempfile.mkdtemp())
        try:
            (tmp / "src" / "HSV vs FCB - 2026-05-01").mkdir(parents=True)
            idx = []
            with mock.patch.object(rd, "_spielordner", return_value=["HSV vs FCB - 2026-05-01"]), \
                    mock.patch.object(rq, "baue_index", side_effect=lambda *a, **k: idx.append(k["neu"]) or {"ok": False}):
                rd.lauf(source=tmp / "src", outbox=tmp / "out", state=tmp / "st", alle_spiele=True)
                rd.lauf(source=tmp / "src", outbox=tmp / "out", state=tmp / "st", alle_spiele=False)
            self.assertEqual(idx, [False, True])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestPostingText(unittest.TestCase):
    """CEO 2026-12-03: nur #hsv #hanserautisch #Volksparkstadion + Hashtags der enthaltenen Spiele, sonst nichts."""
    def test_nur_hashtags(self):
        self.assertEqual(rd.posting_text(["HSV vs FCB - 28.11.26", "SVW vs HSV - 22.11.2026", "HSV vs FCB - 01.05.2026",
                                          "29. Spieltag - Fotos", "?"]),
                         "#hsv #hanserautisch #Volksparkstadion #HSVFCB #SVWHSV")
        self.assertEqual(rd.posting_text([]), "#hsv #hanserautisch #Volksparkstadion")

    def test_lauf_setzt_posting_text_ohne_thementext(self):
        from unittest import mock
        tmp = Path(tempfile.mkdtemp())
        try:
            clips = []
            for spiel in ("HSV vs BMG - 06.11.2026", "TSG vs HSV - 10.10.2026"):
                (tmp / "src" / spiel).mkdir(parents=True)
                f = tmp / "src" / spiel / "a.mp4"
                f.write_bytes(b"x")
                clips.append(_clip(str(f), spiel, 0.9))

            def schnitt(ordner, ausgabe, **k):
                Path(ausgabe).write_bytes(b"v")
                return {"ok": True, "dauer_sek": 30.0, "details": [{"datei": p.name} for p in sorted(Path(ordner).iterdir())]}

            with mock.patch.object(rd, "_spielordner", return_value=[c["spiel"] for c in clips]), \
                    mock.patch.object(rq, "baue_index", return_value={"ok": True}), \
                    mock.patch.object(rq, "lade_index", return_value=clips), \
                    mock.patch.object(rs, "waehle_clips", return_value=clips), \
                    mock.patch.object(rd, "schneide_ordner", side_effect=schnitt):
                r = rd.lauf(source=tmp / "src", outbox=tmp / "out", state=tmp / "st", alle_spiele=True)
            self.assertTrue(r["ok"], r)
            self.assertEqual(r["caption"], "#hsv #hanserautisch #Volksparkstadion #HSVBMG #TSGHSV")
            meta = json.loads(Path(r["metadata"]).read_text("utf-8"))
            self.assertEqual(meta["caption"], r["caption"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestSperre10Tage(unittest.TestCase):
    """CEO 2026-12-07: ein Rohvideo fruehestens 10 Tage nach seiner Nutzung wieder in einem Reel."""
    def _used(self, d, zeilen):
        p = Path(d) / "used.jsonl"
        p.write_text("".join(json.dumps(z) + "\n" for z in zeilen), "utf-8")
        return p

    def test_sperre_nach_kalendertagen(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._used(d, [{"ts": 0, "datum": "2026-11-27", "clips": ["frei.mov"]},     # vor 10 Tagen -> frei
                               {"ts": 0, "datum": "2026-11-28", "clips": ["neun.mov"]},     # vor 9 Tagen -> gesperrt
                               {"ts": 0, "datum": "2026-12-06", "clips": ["gestern.mov"]}])
            g = rs.lade_gesperrte(p, date(2026, 12, 7))
            self.assertEqual(g, {"neun.mov", "gestern.mov"})
            self.assertEqual(rs.SPERR_TAGE, 10)

    def test_gesperrte_nie_auch_nicht_als_rueckfall(self):
        index = [_clip(f"g{i % 2}/{i}.mp4", f"S{i % 2}", 0.5) for i in range(6)]
        gesperrt = {"g0/0.mp4", "g1/1.mp4", "g0/2.mp4", "g1/3.mp4"}
        aus = rs.waehle_clips(index, ("Beste Momente", "mix", "x"), genutzt=set(gesperrt), gesperrt=gesperrt,
                              seed="fix", max_clips=6)
        self.assertEqual(sorted(c["pfad"] for c in aus), ["g0/4.mp4", "g1/5.mp4"])   # lieber weniger Clips

    def test_kopie_unter_anderem_namen_gesperrt(self):
        a = {**_clip("S/Dennis - IMG_4702.mov", "S", 0.5), "sig": [1, 5000], "dauer": 7.04}
        b = {**_clip("T/IMG_4702 Dennis.mov", "T", 0.5), "sig": [2, 5000], "dauer": 7.0}
        c = {**_clip("T/anders.mov", "T", 0.5), "sig": [3, 5000], "dauer": 9.0}
        aus = rs.waehle_clips([a, b, c], ("Beste Momente", "mix", "x"), gesperrt={a["pfad"]}, seed="fix")
        self.assertEqual([x["pfad"] for x in aus], ["T/anders.mov"])

    def test_lauf_meldet_alles_gesperrt(self):
        from unittest import mock
        tmp = Path(tempfile.mkdtemp())
        try:
            (tmp / "st").mkdir()
            clips = [_clip("S/a.mp4", "S", 0.9), _clip("S/b.mp4", "S", 0.9)]
            heute = date(2026, 12, 7)
            self._used(tmp / "st", [{"ts": 0, "datum": "2026-12-06", "clips": ["S/a.mp4", "S/b.mp4"]}])
            with mock.patch.object(rd, "_spielordner", return_value=["S"]), \
                    mock.patch.object(rq, "baue_index", return_value={"ok": True}), \
                    mock.patch.object(rq, "lade_index", return_value=clips), \
                    mock.patch.object(rd, "schneide_ordner") as schnitt:
                r = rd.lauf(source=tmp / "src", outbox=tmp / "out", state=tmp / "st", tag=heute, alle_spiele=True)
            self.assertFalse(r["ok"])
            self.assertIn("10 Tagen", r["fehler"])
            schnitt.assert_not_called()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
