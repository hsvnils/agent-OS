"""CUTTER_AUSBAU C3a: Zuschnitt aufs Motiv (CEO-Go 2026-12-03). Kurven werden nachgerechnet (Anfang, Ende, keine
Spruenge, Tempo-Grenze), der echte Render zeigt ein Motiv am Bildrand, das der Mittenausschnitt verliert."""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from cutter import ffmpeg_ops as fo
from cutter import motiv as mv


def _x_werte(ausdruck: str, zeiten, iw=3413.0, ow=1080.0) -> list[float]:
    """Rechnet den ffmpeg-Ausdruck nach (if/lt/max/min wie in ffmpeg)."""
    py = re.sub(r"\bif\(", "_if(", ausdruck).replace("lt(", "_lt(")
    umg = {"_if": lambda c, a, b: a if c else b, "_lt": lambda a, b: a < b, "max": max, "min": min, "iw": iw, "ow": ow}
    return [eval(py, dict(umg, t=t)) for t in zeiten]   # noqa: S307 (eigener Ausdruck)


def _bild(spalte_hell: int | None, b=mv.ANALYSE_B, h=mv.ANALYSE_H) -> bytes:
    return bytes(255 if (spalte_hell is not None and i % b in range(spalte_hell, spalte_hell + 4)) else 0
                 for i in range(b * h))


class Spielraum(unittest.TestCase):
    def test_nur_bei_querformat(self):
        self.assertTrue(mv.lohnt(1920, 1080))
        self.assertTrue(mv.lohnt(1440, 1920))            # 3:4 hat noch 25 % Spielraum
        self.assertFalse(mv.lohnt(1080, 1920))
        self.assertFalse(mv.lohnt(0, 0))


class Schwerpunkt(unittest.TestCase):
    def test_bewegung_rechts(self):
        bilder = [_bild(80), _bild(84), _bild(80)]
        werte = mv.schwerpunkte(bilder)
        self.assertEqual(len(werte), 2)
        for x, staerke in werte:
            self.assertGreater(x, 0.8)
            self.assertGreater(staerke, 0)

    def test_stillstand_ist_mitte_ohne_staerke(self):
        self.assertEqual(mv.schwerpunkte([_bild(10), _bild(10)]), [(0.5, 0.0)])


class Fuehrung(unittest.TestCase):
    def test_schwache_bewegung_bleibt_mitte(self):
        self.assertEqual(set(mv.fuehrung([(0.95, 0.1)] * 12)), {mv.fuehrung([(0.95, 0.1)] * 12)[0]})
        self.assertAlmostEqual(mv.fuehrung([(0.95, 0.1)] * 12)[0], 0.5, delta=0.02)

    def test_sprung_wird_zum_ruhigen_schwenk(self):
        werte = [(0.2, 50.0)] * 8 + [(0.9, 50.0)] * 16
        spur = mv.fuehrung(werte)
        schritte = [abs(b - a) for a, b in zip(spur, spur[1:])]
        self.assertLessEqual(max(schritte), mv.MAX_TEMPO / mv.ANALYSE_FPS + 1e-9)
        self.assertLess(spur[0], 0.3)
        self.assertGreater(spur[-1], spur[0] + 0.3)

    def test_kleines_zittern_gibt_festen_ausschnitt(self):
        spur = mv.fuehrung([(0.70 + (0.01 if i % 2 else -0.01), 40.0) for i in range(20)])
        self.assertEqual(len(set(spur)), 1)
        self.assertAlmostEqual(spur[0], 0.70, delta=0.02)


class Ausdruck(unittest.TestCase):
    def test_kurve_anfang_ende_ohne_spruenge(self):
        spur = mv.fuehrung([(0.2, 50.0)] * 6 + [(0.85, 50.0)] * 14)
        kn = mv.knoten(spur, dauer=5.0)
        self.assertEqual((kn[0][0], kn[-1][0]), (0.0, 5.0))
        a = mv.ausdruck(kn)
        zeiten = [i / 30 for i in range(151)]
        xs = _x_werte(a, zeiten)
        self.assertAlmostEqual(xs[0], max(0, min(3413 - 1080, kn[0][1] * 3413 - 540)), delta=1)
        self.assertAlmostEqual(xs[-1], max(0, min(3413 - 1080, kn[-1][1] * 3413 - 540)), delta=1)
        sprung = max(abs(b - a) for a, b in zip(xs, xs[1:]))
        self.assertLessEqual(sprung, mv.MAX_TEMPO * 3413 / 30 + 2)       # Tempo-Grenze auch im Ausdruck
        self.assertTrue(all(0 <= x <= 3413 - 1080 for x in xs))           # nie ueber den Rand

    def test_fest_und_leer(self):
        self.assertEqual(_x_werte(mv.ausdruck([(0.0, 0.9), (2.0, 0.9)]), [0, 1, 2]), [3413 - 1080] * 3)
        self.assertEqual(mv.ausdruck([]), "(iw-ow)/2")

    def test_filter_nutzt_ausdruck_nur_wenn_gegeben(self):
        self.assertNotIn(":x=", fo._vertikal_filter_v2(False, 3.0))
        self.assertIn(":x='0.8000*iw'", fo._vertikal_filter_v2(False, 3.0, "0.8000*iw"))
        self.assertIn(":x='0.8000*iw'", fo._vertikal_filter_v2(True, 3.0, "0.8000*iw"))


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
class EchtesVideo(unittest.TestCase):
    """Querformat 1920x1080, ein weisser Ball huepft am rechten Rand (x ~ 85 %). Der Mittenausschnitt (34-66 %)
    zeigt ihn nie; mit Motiv-Zuschnitt ist er im Reel."""

    def setUp(self):
        self.ordner = Path(tempfile.mkdtemp(prefix="c3a_"))
        self.addCleanup(shutil.rmtree, self.ordner, ignore_errors=True)
        self.quelle = self.ordner / "quer.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=1920x1080:r=30:d=3",
                        "-f", "lavfi", "-i", "color=c=white:s=160x160:r=30:d=3", "-filter_complex",
                        "[0][1]overlay=x='1580+60*sin(6*t)':y='400+200*sin(4*t)'",          # drawbox kennt kein t
                        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(self.quelle)], check=True)

    def _helligkeit(self, motiv: bool) -> float:
        ziel = self.ordner / f"seg_{motiv}.mp4"
        self.assertTrue(fo.segment_normalisieren(self.quelle, ziel, start=0.0, dauer=3.0, hat_audio=False, zoom=False,
                                                 randschnitt=False, stil="v2", motiv=motiv), fo.letzter_fehler)
        r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(ziel), "-vf", "signalstats,metadata=print:key=lavfi.signalstats.YAVG",
                            "-f", "null", "-"], capture_output=True, text=True, check=True)
        werte = [float(x.split("=")[1]) for x in r.stderr.splitlines() if "YAVG=" in x]
        return sum(werte) / len(werte)

    def test_motiv_ist_im_bild(self):
        ohne, mit = self._helligkeit(False), self._helligkeit(True)
        self.assertLess(ohne, 20)                  # Mitte: nur Schwarz
        self.assertGreater(mit, ohne + 4)           # Motiv: Ball (~4 % der Flaeche) im Ausschnitt

    def test_hochformat_bleibt_unberuehrt(self):
        self.assertIsNone(fo._motiv_ausdruck(self.quelle, 0.0, 3.0, "crop=1080:1920:0:0,"))
