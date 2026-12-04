"""CUTTER_AUSBAU C7 (CEO-Go 2026-12-04, G4): Folge-Hinweis ueber jedes Nachtlauf-Reel -- Pille am Anfang, Abspann am
Ende, Original bleibt bei Fehler oder Schalter aus. Echte Renders mit den Bausteinen aus `einblendungen/fertig/`."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from cutter import folge_hinweis as fh


def _bild(pfad: Path, t: float, x: int, y: int, w: int, h: int) -> bytes:
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t}", "-i", str(pfad), "-frames:v", "1",
                        "-vf", f"crop={w}:{h}:{x}:{y}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True, check=True)
    return r.stdout


def _abstand(a: bytes, b: bytes) -> float:
    return sum(abs(x - y) for x, y in zip(a, b)) / max(1, len(a))


class Logik(unittest.TestCase):
    def test_abspann_endet_mit_dem_reel(self):
        self.assertIn("setpts=PTS-STARTPTS+37.200/TB", fh.filter_graph(40.0))
        self.assertIn("+0.000/TB", fh.filter_graph(2.0))

    def test_schalter(self):
        self.assertTrue(fh.an({}))
        self.assertTrue(fh.an(None))
        for w in ("0", "aus", "off", "False"):
            self.assertFalse(fh.an({"CUTTER_FOLGE_HINWEIS": w}))

    def test_bausteine_liegen_im_repo(self):
        self.assertTrue(fh.PILLE.exists() and fh.ABSPANN.exists())


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
class EchterRender(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="folge_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.reel = self.tmp / "reel.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=0x808080:s=1080x1920:r=30:d=8",
                        "-f", "lavfi", "-i", "sine=f=440:r=48000:d=8", "-c:v", "libx264", "-preset", "ultrafast",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(self.reel)], check=True)
        self.orig = self.tmp / "orig.mp4"
        shutil.copy(self.reel, self.orig)

    def test_pille_vorn_abspann_hinten_dazwischen_unveraendert(self):
        res = fh.ueber_reel(self.reel, {})
        self.assertTrue(res.get("ok"), res)
        self.assertAlmostEqual(res["abspann_ab"], 5.2, delta=0.05)
        pille = (390, 300, 300, 60)                             # Mitte der Pille oben
        mitte = (340, 900, 400, 120)                            # Bildmitte (Abspann)
        self.assertGreater(_abstand(_bild(self.reel, 1.5, *pille), _bild(self.orig, 1.5, *pille)), 20)
        ecke = (60, 1500, 200, 200)                             # ausserhalb der Pille: durchsichtig (Alpha)
        self.assertLess(_abstand(_bild(self.reel, 1.5, *ecke), _bild(self.orig, 1.5, *ecke)), 3)
        self.assertLess(_abstand(_bild(self.reel, 4.8, *pille), _bild(self.orig, 4.8, *pille)), 3)
        self.assertLess(_abstand(_bild(self.reel, 4.8, *mitte), _bild(self.orig, 4.8, *mitte)), 3)
        self.assertGreater(_abstand(_bild(self.reel, 7.6, *mitte), _bild(self.orig, 7.6, *mitte)), 20)
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-show_entries",
                            "format=duration", "-of", "csv=p=0", str(self.reel)], capture_output=True, text=True)
        self.assertIn("audio", r.stdout)
        dauer = float([z for z in r.stdout.split() if z.replace(".", "").isdigit()][-1])
        self.assertAlmostEqual(dauer, 8.0, delta=0.1)
        self.assertFalse(any(p.name.endswith("_folge.mp4") for p in self.tmp.iterdir()))

    def test_schalter_aus_und_fehler_lassen_das_original(self):
        vorher = self.reel.read_bytes()
        self.assertTrue(fh.ueber_reel(self.reel, {"CUTTER_FOLGE_HINWEIS": "0"}).get("aus"))
        self.assertEqual(self.reel.read_bytes(), vorher)
        kaputt = self.tmp / "kaputt.mp4"
        kaputt.write_bytes(b"kein video")
        res = fh.ueber_reel(kaputt, {})
        self.assertFalse(res.get("ok"))
        self.assertEqual(kaputt.read_bytes(), b"kein video")
        self.assertFalse((self.tmp / "kaputt_folge.mp4").exists())


if __name__ == "__main__":
    unittest.main()
