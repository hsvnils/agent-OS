"""CUTTER_AUSBAU C5 Stufe 1 (CEO 2026-12-03: lokal, stetig, langsam ist ok): Clip-Beschreibungen aus Messwerten,
Speicher je Datei-Signatur, Nutzung in Auswahl/Hook-Suche, Leerlauf-Hintergrund im Worker, Nachtlauf-Schritt."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cutter import clip_texte as ct
from cutter import ffmpeg_ops as fo
from cutter import pipeline as pl
from cutter import reel_daily as rd
from cutter import worker as wk


class Messwerte(unittest.TestCase):
    def test_hoehepunkte_ueber_median_mit_abstand(self):
        verlauf = [(i / 10, -30.0) for i in range(200)]
        verlauf[50] = (5.0, -18.0)                       # +12 LU
        verlauf[52] = (5.2, -19.0)                       # zu nah am ersten
        verlauf[150] = (15.0, -23.0)                     # +7 LU
        verlauf[100] = (10.0, -27.0)                     # nur +3 LU
        h = ct.hoehepunkte(verlauf)
        self.assertEqual([x["t"] for x in h], [4.8, 14.8])
        self.assertEqual(h[0]["ueber_median"], 12.0)
        self.assertEqual(ct.hoehepunkte([(0.0, -30.0)] * 3), [])

    def test_lautester_wie_bisher(self):
        verlauf = [(1.0, -30.0), (2.0, -12.5), (3.0, -20.0)]
        text = "\n".join(f"t: {t} TARGET:-23 LUFS M: {m} S: -30" for t, m in verlauf)
        self.assertEqual(ct.lautester_aus(verlauf), fo.lies_lautesten(text))
        self.assertIsNone(ct.lautester_aus([(1.0, -80.0)]))

    def test_bewegung_zusammengefasst(self):
        werte = [(0.5, 0.5)] * 8 + [(0.2, 9.0)] * 4 + [(0.5, 3.0)] * 2 + [(0.8, 9.0)] * 12   # 4 Bilder je Sekunde
        b = ct.bewegung(werte, 4, 6.5)
        # je Sekunde: ruhig, ruhig, viel links, Bewegung rechts, viel rechts, viel rechts -> die beiden
        # 1-s-Abschnitte gehen im vorigen auf
        self.assertEqual([(x["von"], x["bis"], x["art"], x["lage"]) for x in b],
                         [(0, 4, "ruhig", ""), (4, 6, "viel Bewegung", "rechts")])
        text = ct.als_text({"pfad": "/a/Spiel/x.mp4", "spiel": "Spiel", "dauer": 6.5, "format": "1920x1080", "ton": True,
                            "hoehepunkte": [{"t": 3.0, "ueber_median": 13.0}], "szenen": [2.0], "bewegung": b,
                            "sprache": [], "sprache_geprueft": False})
        self.assertIn("Laute Momente: 0:03 (+13 LU, sehr laut – Jubel?)", text)
        self.assertIn("1 Szenenwechsel: 0:02", text)
        self.assertIn("0:04–0:06 viel Bewegung rechts", text)
        self.assertIn("noch nicht geprueft", text)


class Speicher(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def _clip(self, wurzel: str, spiel: str, name: str, inhalt=b"video") -> Path:
        p = self.tmp / wurzel / spiel / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(inhalt)
        os.utime(p, (1_788_000_000.4, 1_788_000_000.4))
        return p

    def test_signatur_geraeteunabhaengig(self):
        nas = self._clip("reelsrc", "HSV vs FCB - 28.11.26", "a.mov")
        maco = self._clip("mnt/nas-clips/Dateianfragen", "HSV vs FCB - 28.11.26", "a.mov")
        self.assertEqual(ct.signatur(nas), ct.signatur(maco))
        link = self.tmp / "arbeit" / "000_a.mov"
        link.parent.mkdir()
        link.symlink_to(nas)
        self.assertEqual(ct.signatur(link), ct.signatur(nas))            # Staging-Link im Nachtlauf
        nas.write_bytes(b"anders")
        self.assertNotEqual(ct.signatur(nas), ct.signatur(maco))

    def test_weiter_stetig_und_nachholen(self):
        src = self.tmp / "src"
        for i in range(3):
            self._clip("src", "HSV vs FCB - 28.11.26", f"c{i}.mov")
        self._clip("src", "Fotos", "kein_spiel.mov")
        state = self.tmp / "state"
        gesehen = []

        def fake(p, sprache=True):
            gesehen.append((p.name, sprache))
            return {"stand": ct.STAND, "pfad": str(p), "ton": True, "sprache_geprueft": False, "text": p.name}

        with mock.patch.object(ct, "beschreiben", side_effect=fake), \
                mock.patch("cutter.transkription.verfuegbar", return_value=""):
            self.assertEqual(ct.weiter(src, state, max_n=2), ["c0.mov", "c1.mov"])
            self.assertEqual(ct.weiter(src, state, max_n=2), ["c2.mov"])
            self.assertEqual(ct.weiter(src, state, max_n=2), [])                 # alles beschrieben
        with mock.patch.object(ct, "beschreiben", side_effect=fake), \
                mock.patch("cutter.transkription.verfuegbar", return_value="whisper.cpp"):
            self.assertEqual(len(ct.weiter(src, state, max_n=5)), 3)             # Sprache wird nachgeholt
        with mock.patch.object(ct, "beschreiben", side_effect=fake), \
                mock.patch("cutter.transkription.verfuegbar", return_value="whisper.cpp"):
            self.assertEqual(ct.weiter(src, state, max_n=5, sprache=False), [])  # NAS: ohne Sprache kein Nachholen
        self.assertNotIn("kein_spiel.mov", [g[0] for g in gesehen])
        self.assertEqual(ct.ClipTexte(state).holen(src / "HSV vs FCB - 28.11.26" / "c0.mov")["text"], "c0.mov")

    def test_unlesbar_wird_gemerkt(self):
        self._clip("src", "HSV vs FCB - 28.11.26", "kaputt.mov")
        with mock.patch.object(ct, "beschreiben", return_value=None):
            self.assertEqual(ct.weiter(self.tmp / "src", self.tmp / "st"), ["kaputt.mov"])
            self.assertEqual(ct.weiter(self.tmp / "src", self.tmp / "st"), [])


class Nutzung(unittest.TestCase):
    def _info(self):
        return fo.ClipInfo(Path("/x/a.mov"), 20.0, True, 1920, 1080)

    def test_auswahl_liest_gespeicherten_moment(self):
        b = {"lautester": {"t": 12.0, "lufs": -14.0}, "szenen": []}
        with mock.patch.object(fo, "lautester_moment", side_effect=AssertionError("neu gemessen")):
            a = pl._clip_auswaehlen(self._info(), "", 14.0, 4.0, "de", {}, "v2", beschreibung=b)
        self.assertEqual((a.start, a.pegel), (12.0 - 0.4 * 4.0, -14.0))

    def test_ohne_beschreibung_eine_messung(self):
        verlauf = [(i / 10, -30.0) for i in range(200)] + [(5.2, -18.0)]
        with mock.patch.object(ct, "lautheit_verlauf", return_value=verlauf) as m, \
                mock.patch.object(fo, "lautester_moment", side_effect=AssertionError("doppelt gemessen")):
            a = pl._clip_auswaehlen(self._info(), "", 14.0, 4.0, "de", {}, "v2")
        m.assert_called_once()
        self.assertEqual((a.pegel, a.moment, a.ueber_median), (-18.0, 5.0, 12.0))   # Spitze gegen den ganzen Clip

    def test_szenen_aus_beschreibung(self):
        with mock.patch.object(fo, "szenen_zeiten", side_effect=AssertionError("neu gemessen")):
            start = pl._broll_start(self._info(), 4.0, {}, szenen=[2.0, 15.0])
        self.assertAlmostEqual(start, 2.3)


class Hintergrund(unittest.TestCase):
    def test_worker_beschreibt_nur_im_leerlauf(self):
        aufrufe = []
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        env = {"CUTTER_INBOX": str(tmp / "in"), "CUTTER_OUTBOX": str(tmp / "out"), "REEL_STATE": str(tmp / "st"),
               "REEL_SOURCE": str(tmp / "src")}

        class Br:
            def __init__(self, jobs):
                self.jobs = jobs
            def aktiv(self): return True
            def offene_jobs(self): return self.jobs
            def melden(self, **k): pass

        for jobs, erwartet in (([], 1), ([{"id": "j", "projekt": "fehlt"}], 0)):
            aufrufe.clear()
            with mock.patch.object(wk, "_lade_env", return_value=env), \
                    mock.patch.object(wk.LunaBridge, "from_env", return_value=Br(jobs)), \
                    mock.patch("cutter.clip_texte.weiter", side_effect=lambda *a, **k: aufrufe.append(k) or []):
                wk.loop(einmal=True)
            self.assertEqual(len(aufrufe), erwartet)
        with mock.patch.object(wk, "_lade_env", return_value=env | {"CUTTER_CLIP_TEXTE": "0"}), \
                mock.patch.object(wk.LunaBridge, "from_env", return_value=Br([])), \
                mock.patch("cutter.clip_texte.weiter", side_effect=AssertionError("abgeschaltet")):
            wk.loop(einmal=True)

    def test_nachtlauf_beschreibt_vorher_ohne_sprache(self):
        gesehen = []
        with mock.patch("cutter.clip_texte.weiter", side_effect=lambda s, st, **k: gesehen.append(k) or []), \
                mock.patch.object(rd, "lauf", return_value={"ok": False}):
            rd.main(["--source", "/x", "--outbox", "/y", "--state", "/z"])
        self.assertEqual(gesehen, [{"max_n": 20, "sprache": False}])
        self.assertEqual(rd.clip_texte_nachts(Path("/x"), Path("/z"), {"CUTTER_CLIP_TEXTE": "0"}), [])


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
class EchterClip(unittest.TestCase):
    def test_lauter_moment_und_szenenwechsel(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        p = tmp / "HSV vs FCB - 28.11.26" / "jubel.mp4"
        p.parent.mkdir()
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error",
                        "-f", "lavfi", "-i", "color=c=blue:s=320x240:r=30:d=8,drawbox=c=white:t=fill:enable='gte(t,4)'",
                        "-f", "lavfi", "-i", "anoisesrc=d=8:c=pink:r=48000:a=0.05,volume='if(between(t,5,6),12,1)':eval=frame",
                        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(p)], check=True)
        d = ct.beschreiben(p, sprache=False)
        self.assertEqual(d["spiel"], "HSV vs FCB - 28.11.26")
        self.assertTrue(d["hoehepunkte"])
        self.assertAlmostEqual(d["hoehepunkte"][0]["t"], 5.0, delta=1.0)
        self.assertTrue(any(3.5 <= t <= 4.5 for t in d["szenen"]), d["szenen"])
        self.assertIn("Laute Momente: 0:0", d["text"])
        st = ct.ClipTexte(tmp / "st")
        st.speichern(p, d)
        self.assertEqual(json.loads(st.pfad.read_text().splitlines()[0])["sig"], ct.signatur(p))


class Bildbeschreibung(unittest.TestCase):
    """C5 Stufe 2 (CEO-Go 2026-12-03): Standbilder mit lokalem gemma3:12b ueber Ollama, im Leerlauf nachgeholt."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.clip = self.tmp / "src" / "HSV vs FCB - 28.11.26" / "a.mov"
        self.clip.parent.mkdir(parents=True)
        self.clip.write_bytes(b"video")

    def test_zeiten_und_zerlegen(self):
        self.assertEqual(ct.bild_zeiten({"dauer": 20.0, "lautester": {"t": 11.0}}), [11.0, 16.0])   # Mitte zu nah dran
        self.assertEqual(ct.bild_zeiten({"dauer": 20.0}), [6.0, 10.0, 16.0])
        self.assertEqual(ct.bild_zeiten({"dauer": 1.5}), [0.45])
        self.assertEqual(ct.bild_zeiten({"dauer": 0}), [])
        text, worte = ct.zerlegen("Fans mit Fahnen.\n\n**Stichworte:** Stadion, Fans, Fahnen.")
        self.assertEqual((text, worte), ("Fans mit Fahnen.", ["Stadion", "Fans", "Fahnen"]))

    def test_bild_beschreiben(self):
        gefragt = []
        with mock.patch.object(ct, "standbild", return_value=b"jpeg"):
            b = ct.bild_beschreiben(self.clip, {"dauer": 20.0}, frage=lambda j: gefragt.append(j) or
                                    "Choreo im Block.\nStichworte: Choreo, Fans, fans")
        self.assertEqual(len(gefragt), 3)
        self.assertEqual(b["stichworte"], ["Choreo", "Fans"])               # Doppelte (auch Gross/Klein) fallen weg
        self.assertEqual([x["t"] for x in b["bilder"]], [6.0, 10.0, 16.0])
        with mock.patch.object(ct, "standbild", return_value=b"jpeg"):
            self.assertIsNone(ct.bild_beschreiben(self.clip, {"dauer": 20.0}, frage=lambda j: 1 / 0))   # Modell weg

    def _vorhanden(self, **extra):
        st = ct.ClipTexte(self.tmp / "st")
        st.speichern(self.clip, {"stand": ct.STAND, "pfad": str(self.clip), "spiel": "HSV vs FCB - 28.11.26", "dauer": 20.0,
                                 "ton": False, "sprache_geprueft": True, "text": "alt", **extra})
        return st

    def test_nachholen_nur_bildteil(self):
        st = self._vorhanden()
        bild = {"modell": "gemma3:12b", "bilder": [{"t": 6.0, "text": "Fans", "stichworte": ["Fans"]}], "stichworte": ["Fans"]}
        with mock.patch.object(ct, "bildmodell_bereit", return_value=True), \
                mock.patch.object(ct, "beschreiben", side_effect=AssertionError("neu gemessen")), \
                mock.patch.object(ct, "bild_beschreiben", return_value=bild):
            self.assertEqual(ct.weiter(self.tmp / "src", self.tmp / "st", bild=True), ["a.mov"])
            self.assertEqual(ct.weiter(self.tmp / "src", self.tmp / "st", bild=True), [])      # einmal reicht
        e = st.holen(self.clip)
        self.assertEqual(e["bild"], bild)
        self.assertIn("Bildinhalt 0:06: Fans", e["text"])
        self.assertIn("Stichworte: Fans", e["text"])

    def test_ohne_ollama_nichts_und_spaeter(self):
        self._vorhanden()
        with mock.patch.object(ct, "bildmodell_bereit", return_value=False), \
                mock.patch.object(ct, "bild_beschreiben", side_effect=AssertionError("ohne Modell gefragt")):
            self.assertEqual(ct.weiter(self.tmp / "src", self.tmp / "st", bild=True), [])
        with mock.patch.object(ct, "bildmodell_bereit", return_value=True), \
                mock.patch.object(ct, "bild_beschreiben", return_value=None):
            self.assertEqual(ct.weiter(self.tmp / "src", self.tmp / "st", bild=True), [])      # Fehler -> nicht speichern
        self.assertNotIn("bild", ct.ClipTexte(self.tmp / "st").holen(self.clip))

    def test_sprache_nachholen_behaelt_bild(self):
        bild = {"modell": "m", "bilder": [{"t": 1.0, "text": "Choreo", "stichworte": ["Choreo"]}], "stichworte": ["Choreo"]}
        self._vorhanden(ton=True, sprache_geprueft=False, bild=bild)
        neu = {"stand": ct.STAND, "pfad": str(self.clip), "spiel": "HSV vs FCB - 28.11.26", "dauer": 20.0, "ton": True,
               "sprache_geprueft": True, "sprache": [{"start": 1.0, "ende": 2.0, "text": "Tor!"}], "text": "neu"}
        with mock.patch("cutter.transkription.verfuegbar", return_value="whisper.cpp"), \
                mock.patch.object(ct, "beschreiben", return_value=dict(neu)), \
                mock.patch.object(ct, "bildmodell_bereit", return_value=True), \
                mock.patch.object(ct, "bild_beschreiben", side_effect=AssertionError("Bild neu gefragt")):
            self.assertEqual(ct.weiter(self.tmp / "src", self.tmp / "st", bild=True), ["a.mov"])
        e = ct.ClipTexte(self.tmp / "st").holen(self.clip)
        self.assertEqual(e["bild"], bild)
        self.assertIn("Bildinhalt 0:01: Choreo", e["text"])
        self.assertIn("„Tor!“", e["text"])

    def test_worker_reicht_bildschalter_durch(self):
        gesehen = []
        env = {"CUTTER_INBOX": str(self.tmp / "in"), "CUTTER_OUTBOX": str(self.tmp / "out"), "REEL_STATE": str(self.tmp / "st"),
               "REEL_SOURCE": str(self.tmp / "src"), "CUTTER_BILD_MODELL": "gemma3:4b"}

        class Br:
            def aktiv(self): return True
            def offene_jobs(self): return []

        for extra, erwartet in (({}, True), ({"CUTTER_BILD": "0"}, False)):
            with mock.patch.object(wk, "_lade_env", return_value=env | extra), \
                    mock.patch.object(wk.LunaBridge, "from_env", return_value=Br()), \
                    mock.patch("cutter.clip_texte.weiter", side_effect=lambda *a, **k: gesehen.append(k) or []):
                wk.loop(einmal=True)
            self.assertEqual((gesehen[-1]["bild"], gesehen[-1]["bild_modell"]), (erwartet, "gemma3:4b"))

    def test_nachtlauf_ohne_bild(self):
        gesehen = []
        with mock.patch("cutter.clip_texte.weiter", side_effect=lambda s, st, **k: gesehen.append(k) or []):
            rd.clip_texte_nachts(Path("/x"), Path("/z"), {})
        self.assertNotIn("bild", gesehen[0])                                 # Standard bild=False: NAS fragt Ollama nicht


class ErfundeneSprache(unittest.TestCase):
    def test_typische_whisper_erfindungen(self):
        from cutter import transkription as tr
        for t in ("Musik", "Musik.", "Untertitel im Auftrag des ZDF, 2021", "[Applaus]", "*Police*"):
            self.assertTrue(tr._nur_geraeusch(t), t)
        for t in ("Musik ist super heute", "Ja, das ist ein Tor.", "Robert Glatzel"):
            self.assertFalse(tr._nur_geraeusch(t), t)
