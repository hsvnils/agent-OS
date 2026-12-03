"""CUTTER_AUSBAU C4 Ton (CEO-Go 2026-12-03): Pegel je Clip angleichen, Ton-Ketten fuer Sprache und Stadion-Atmo,
Limiter. Echte Messung mit ffmpeg: leiser und lauter Clip landen beim gleichen Pegel, nichts uebersteuert."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cutter import ffmpeg_ops as fo
from cutter import pipeline as pl


class Korrektur(unittest.TestCase):
    def test_ziel_und_grenzen(self):
        self.assertEqual(fo.pegel_korrektur(-20.0, "atmo"), -4.0)
        self.assertEqual(fo.pegel_korrektur(-45.0, "atmo"), fo.MAX_PEGEL_KORREKTUR)      # leiser Clip: hoechstens +12
        self.assertEqual(fo.pegel_korrektur(-2.0, "atmo"), -fo.MAX_PEGEL_KORREKTUR)
        self.assertEqual(fo.pegel_korrektur(-22.0, "sprache"), 6.0)                     # Sprache 8 dB ueber Atmo
        self.assertEqual(fo.pegel_korrektur(None, "atmo"), 0.0)                         # ohne Messung nichts

    def test_ketten(self):
        atmo, sprache = fo.ton_kette("atmo", 3.5), fo.ton_kette("sprache", -2.0)
        self.assertIn("highpass=f=40", atmo)
        self.assertIn("volume=3.50dB", atmo)
        self.assertNotIn("afftdn", atmo)                                                  # Fangesang ist kein Rauschen
        for teil in ("highpass=f=80", "afftdn", "deesser", "acompressor", "volume=-2.00dB"):
            self.assertIn(teil, sprache)
        for k in (atmo, sprache):
            self.assertIn("alimiter=limit=0.891:level=false", k)

    def test_schalter(self):
        quelle = Path(pl.__file__).read_text(encoding="utf-8")
        self.assertIn('env.get("CUTTER_TON", "1")', quelle)
        self.assertIn('"CUTTER_TON"', quelle)


def _clip(ordner: Path, name: str, lautstaerke: float, dauer: float = 3.0) -> Path:
    p = ordner / name
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=gray:s=1080x1920:r=30:d={dauer}",
                    "-f", "lavfi", "-i", f"anoisesrc=d={dauer}:c=pink:r=48000:a={lautstaerke}",
                    "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(p)], check=True)
    return p


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
class EchterTon(unittest.TestCase):
    def setUp(self):
        self.ordner = Path(tempfile.mkdtemp(prefix="c4_"))
        self.addCleanup(shutil.rmtree, self.ordner, ignore_errors=True)
        self.leise = _clip(self.ordner, "leise.mp4", 0.12)          # ~ -34 LUFS, ~17 dB leiser, im Bereich +-12
        self.laut = _clip(self.ordner, "laut.mp4", 0.9)             # ~ -16 LUFS

    def _segment(self, quelle: Path, ton: bool) -> Path:
        ziel = self.ordner / f"seg_{quelle.stem}_{ton}.mp4"
        gemessen = fo.segment_lautheit(quelle, 0.0, 3.0)
        self.assertIsNotNone(gemessen)
        k = fo.pegel_korrektur(gemessen, "atmo") if ton else 0.0
        self.assertTrue(fo.segment_normalisieren(quelle, ziel, start=0.0, dauer=3.0, hat_audio=True, randschnitt=False,
                                                 stil="v2", ton=("atmo" if ton else None), pegel_db=k), fo.letzter_fehler)
        return ziel

    def test_gleicher_pegel_nach_angleich(self):
        vorher = abs(fo.segment_lautheit(self.leise, 0, 3) - fo.segment_lautheit(self.laut, 0, 3))
        self.assertGreater(vorher, 15)
        a, b = (fo.segment_lautheit(self._segment(q, True), 0, 3) for q in (self.leise, self.laut))
        self.assertLess(abs(a - b), 1.5, (a, b))
        self.assertAlmostEqual(b, fo.ZIEL_SEGMENT_ATMO, delta=1.5)
        ohne = [fo.segment_lautheit(self._segment(q, False), 0, 3) for q in (self.leise, self.laut)]
        self.assertGreater(abs(ohne[0] - ohne[1]), 15)                                   # Gegenprobe ohne C4

    def test_limiter_haelt_spitzen(self):
        seg = self.ordner / "seg_spitze.mp4"
        self.assertTrue(fo.segment_normalisieren(self.laut, seg, start=0.0, dauer=3.0, hat_audio=True, randschnitt=False,
                                                 stil="v2", ton="atmo", pegel_db=12.0), fo.letzter_fehler)
        m = fo.messe_lautheit(seg, ziel_lufs=-24)
        self.assertLessEqual(float(m["input_tp"]), -0.5)

    def test_stille_wird_nicht_gemessen(self):
        still = self.ordner / "still.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=gray:s=320x240:r=30:d=2",
                        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "2", "-c:v", "libx264", "-preset",
                        "ultrafast", "-c:a", "aac", str(still)], check=True)
        self.assertIsNone(fo.segment_lautheit(still, 0, 2))
        self.assertEqual(fo.pegel_korrektur(fo.segment_lautheit(still, 0, 2), "atmo"), 0.0)

    def test_pipeline_bericht(self):
        arbeit = self.ordner / "arbeit"
        arbeit.mkdir()
        for q in (self.leise, self.laut):
            shutil.copy(q, arbeit / q.name)
        with mock.patch.object(pl, "_lade_env", return_value={}):
            r = pl.schneide_ordner(arbeit, self.ordner / "reel.mp4", transkribieren=False, gemini=False, broll_dauer=2.0)
        self.assertTrue(r["ok"], r)
        self.assertEqual([t["art"] for t in r["ton"]], ["atmo", "atmo"])
        k = {t["datei"]: t["korrektur_db"] for t in r["ton"]}
        self.assertGreater(k["leise.mp4"], k["laut.mp4"] + 12)
        with mock.patch.object(pl, "_lade_env", return_value={"CUTTER_TON": "0"}):
            r = pl.schneide_ordner(arbeit, self.ordner / "reel2.mp4", transkribieren=False, gemini=False, broll_dauer=2.0)
        self.assertIsNone(r["ton"])                                                       # abschaltbar
