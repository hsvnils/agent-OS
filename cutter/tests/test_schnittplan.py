"""CUTTER_AUSBAU C3 Schnittplan (CEO-Go 2026-12-03): Plan bauen und pruefen (Dosierregel, Pixelreserve, ein Effekt je
Reel, Ramp nur ab 50 fps), Kurven Bild fuer Bild nachgerechnet (Anfang, Ende, keine Spruenge), echte Renders."""
from __future__ import annotations

import math
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cutter import ffmpeg_ops as fo
from cutter import pipeline as pl
from cutter import schnittplan as sp


def _werte(ausdruck: str, n: int, **umg) -> list[float]:
    """ffmpeg-Ausdruck fuer on = 0..n-1 nachrechnen."""
    py = re.sub(r"\bif\(", "_if(", ausdruck).replace("lt(", "_lt(").replace("between(", "_between(")
    g = {"_if": lambda c, a, b: a if c else b, "_lt": lambda a, b: a < b, "_between": lambda x, a, b: a <= x <= b,
         "min": min, "max": max, "exp": math.exp, "sin": math.sin, "pow": pow, **umg}
    return [eval(py, dict(g, on=i)) for i in range(n)]   # noqa: S307 (eigener Ausdruck)


def _clip(name, *, dauer=4.0, b=3840, h=2160, fps=30.0, spiel="A", moment=None, ueber=None):
    return {"datei": name, "dauer": dauer, "breite": b, "hoehe": h, "fps": fps, "spiel": spiel,
            "moment": moment, "ueber_median": ueber}


class Reserve(unittest.TestCase):
    def test_reserve_je_quelle(self):
        self.assertEqual(sp.reserve(3840, 2160), 1.125)       # 4K quer: ~12 % (Skill)
        self.assertEqual(sp.reserve(1920, 1080), sp.MIN_RESERVE)   # 1080p quer: schon hochgerechnet
        self.assertEqual(sp.reserve(1080, 1920), sp.MIN_RESERVE)
        self.assertEqual(sp.reserve(2160, 3840), sp.MAX_ZOOM)  # 4K hochkant: gedeckelt
        self.assertEqual(sp.reserve(0, 0), sp.MIN_RESERVE)


class PlanBauen(unittest.TestCase):
    def test_ein_impact_auf_dem_lautesten(self):
        clips = [_clip("a", moment=1.0, ueber=11.0), _clip("b", moment=2.0, ueber=14.0), _clip("c", moment=1.5, ueber=7.0),
                 _clip("d", spiel="B"), _clip("e", b=1920, h=1080, spiel="B")]
        plan = sp.erstellen(clips)
        self.assertEqual(sp.pruefen(plan, clips), [])
        e = {x["datei"]: x for x in plan["clips"]}
        self.assertEqual((e["b"]["effekt"], e["b"]["bewegung"], e["b"]["moment"]), ("shake", "statisch", 2.0))
        self.assertEqual([x["datei"] for x in plan["clips"] if x["effekt"]], ["b"])
        self.assertEqual((e["a"]["bewegung"], e["c"]["bewegung"]), ("punch_in", "punch_in"))
        self.assertLessEqual(e["a"]["ziel"], e["a"]["reserve"])
        self.assertEqual(e["d"]["bewegung"], "statisch")
        self.assertEqual((e["e"]["bewegung"], e["e"]["ziel"]), ("push_in", sp.MIN_RESERVE))   # 1080p: nur 5 %
        self.assertEqual(plan["uebergaenge"], ["hart", "hart", "weich", "hart"])           # weich nur beim Spielwechsel

    def test_ramp_nur_ab_50_fps(self):
        plan = sp.erstellen([_clip("a", fps=59.94, moment=2.0, ueber=13.0)])
        self.assertEqual(plan["clips"][0]["effekt"], "ramp")
        plan = sp.erstellen([_clip("a", fps=30.0, moment=2.0, ueber=13.0)])
        self.assertEqual(plan["clips"][0]["effekt"], "shake")
        self.assertIsNone(sp.erstellen([_clip("a", moment=2.0, ueber=8.0)])["clips"][0]["effekt"])   # nicht laut genug

    def test_pruefen_lehnt_regelverstoesse_ab(self):
        clips = [_clip("a", b=1920, h=1080, moment=1.0), _clip("b", moment=1.0)]
        schlecht = {"clips": [{"datei": "a", "bewegung": "push_in", "ziel": 1.12, "effekt": "shake", "moment": 1.0},
                              {"datei": "b", "bewegung": "statisch", "effekt": "ramp", "moment": 9.0}],
                    "uebergaenge": ["wisch"]}
        f = " | ".join(sp.pruefen(schlecht, clips))
        for teil in ("Mehr als ein Effekt", "ueber der Pixelreserve", "Effekt und Bewegung zugleich",
                     "Speed Ramp braucht", "ausserhalb des Ausschnitts", "unbekannter Uebergang"):
            self.assertIn(teil, f)
        self.assertTrue(sp.pruefen({"clips": [], "uebergaenge": []}, clips))


class Kurven(unittest.TestCase):
    def test_push_in(self):
        n = 120
        z = _werte(sp.zoom_ausdruck({"bewegung": "push_in", "ziel": 1.12}, 4.0), n)
        self.assertAlmostEqual(z[0], 1.0)
        self.assertAlmostEqual(z[-1], 1.12, places=4)
        self.assertTrue(all(b >= a for a, b in zip(z, z[1:])))
        self.assertLess(max(b - a for a, b in zip(z, z[1:])), 0.0025)

    def test_punch_in_schnell_dann_halten(self):
        e = {"bewegung": "punch_in", "ziel": 1.2, "moment": 1.0}
        z = _werte(sp.zoom_ausdruck(e, 4.0), 120)
        n0 = 30
        self.assertEqual(set(z[:n0 + 1]), {1.0})
        self.assertAlmostEqual(z[n0 + sp.PUNCH_BILDER], 1.2)
        self.assertEqual(set(round(x, 6) for x in z[n0 + sp.PUNCH_BILDER:]), {1.2})          # haelt bis zum Schnitt
        schritte = [z[i + 1] - z[i] for i in range(n0, n0 + sp.PUNCH_BILDER)]
        self.assertTrue(all(a >= b for a, b in zip(schritte, schritte[1:])))                 # Ease-out
        self.assertLessEqual(max(schritte), 0.2 * 2 / sp.PUNCH_BILDER + 1e-9)

    def test_shake_klingt_ab_und_bleibt_im_bild(self):
        e = {"bewegung": "statisch", "effekt": "shake", "moment": 1.0}
        self.assertEqual(sp.zoom_ausdruck(e, 4.0), f"{sp.SHAKE_ZOOM:.4f}")
        iw, zoom = 2160.0, sp.SHAKE_ZOOM
        x = _werte(sp.versatz_ausdruck(e, "x"), 120, iw=iw, ih=3840.0, zoom=zoom)
        mitte = iw / 2 - iw / zoom / 2
        aus = [v - mitte for v in x]
        self.assertEqual(set(aus[:30]), {0.0})
        self.assertEqual(set(aus[30 + sp.SHAKE_BILDER + 1:]), {0.0})
        self.assertLessEqual(max(abs(v) for v in aus), mitte)                                # nie ueber den Bildrand
        self.assertGreater(abs(aus[31]), abs(aus[30 + sp.SHAKE_BILDER - 1]))
        self.assertEqual(sp.versatz_ausdruck({"bewegung": "push_in"}, "y"), "ih/2-(ih/zoom/2)")

    def test_ramp_stetig_und_laenger(self):
        st = sp.ramp_stuecke(2.0, 4.0)
        self.assertEqual(st[0][0], 0.0)
        self.assertEqual(st[-1][1], 4.0)
        self.assertIn(sp.RAMP_TEMPO, [t for *_, t in st])
        ausdruck = sp.ramp_setpts(st).replace("/TB", "")
        f = lambda T: _werte(ausdruck, 1, T=T)[0]
        for _von, bis, _t in st[:-1]:
            self.assertAlmostEqual(f(bis - 1e-6), f(bis + 1e-6), places=4)                    # keine Spruenge
        werte = [f(i / 100) for i in range(401)]
        self.assertTrue(all(b > a for a, b in zip(werte, werte[1:])))
        self.assertAlmostEqual(f(4.0), sp.ramp_dauer(st), places=3)
        self.assertGreater(sp.ramp_dauer(st), 4.0)
        self.assertEqual(sp.ramp_stuecke(0.1, 4.0)[0][0], 0.0)                               # Moment am Anfang
        self.assertAlmostEqual(sp.ramp_stuecke(3.9, 4.0)[-1][1], 4.0)

    def test_uebergangsart_im_graph(self):
        with mock.patch.object(fo, "dauer_von", return_value=4.0):
            f, _, _ = fo._uebergang_graph([Path(x) for x in "abc"], [True, True], 0.35, ["zoomin", "smoothleft"])
        xf = [x for x in f if "xfade" in x]
        self.assertIn("transition=zoomin", xf[0])
        self.assertIn("transition=smoothleft", xf[1])


class Pipeline(unittest.TestCase):
    def _a(self, name, moment=None, ueber=None, pegel=None, fps=30.0):
        return pl.Auswahl(fo.ClipInfo(Path(f"/s/{name}"), 10.0, True, 3840, 2160, fps), "broll", 2.0, 4.0, [],
                          pegel=pegel, moment=moment, ueber_median=ueber)

    def test_plan_aus_auswahlen(self):
        auswahl = [self._a("a.mov", moment=4.0, ueber=12.0), self._a("b.mov", moment=3.0, pegel=-14.0)]
        plan, fehler = pl._schnittplan(auswahl, {"a.mov": "X", "b.mov": "Y"}, [None, -22.0], "weich")
        self.assertEqual(fehler, [])
        self.assertEqual((plan["clips"][0]["effekt"], plan["clips"][0]["moment"]), ("shake", 2.0))   # relativ zum Ausschnitt
        self.assertEqual(plan["clips"][1]["bewegung"], "punch_in")          # Spitze -14 gegen Mittel -22 = 8 LU
        self.assertEqual(plan["uebergaenge"], ["weich"])

    def test_ungueltiger_plan_wird_abgelehnt(self):
        with mock.patch("cutter.schnittplan.pruefen", return_value=["kaputt"]):
            plan, fehler = pl._schnittplan([self._a("a.mov")], None, [None], "weich")
        self.assertEqual((plan, fehler), (None, ["kaputt"]))


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
class EchteRenders(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="c3_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def _quelle(self, fps: int, dauer: float = 4.0) -> Path:
        p = self.tmp / f"q{fps}.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc2=s=1280x720:r={fps}:d={dauer}",
                        "-f", "lavfi", "-i", f"sine=f=440:r=48000:d={dauer}", "-c:v", "libx264", "-preset", "ultrafast",
                        "-c:a", "aac", "-shortest", str(p)], check=True)
        return p

    def _dauern(self, p: Path) -> tuple[float, float]:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "csv=p=0", str(p)],
                           capture_output=True, text=True, check=True)
        d = {z.split(",")[0]: float(z.split(",")[1]) for z in r.stdout.split() if "," in z}
        return d["video"], d["audio"]

    def _segment(self, q: Path, plan: dict, dauer: float = 3.0) -> Path:
        ziel = self.tmp / f"seg_{plan.get('effekt') or plan['bewegung']}.mp4"
        self.assertTrue(fo.segment_normalisieren(q, ziel, start=0.5, dauer=dauer, hat_audio=True, randschnitt=False,
                                                 stil="v2", ton="atmo", plan=plan), fo.letzter_fehler)
        return ziel

    def test_ramp_verlaengert_bild_und_ton_gleich(self):
        q = self._quelle(60)
        plan = {"bewegung": "statisch", "effekt": "ramp", "moment": 1.5}
        v, a = self._dauern(self._segment(q, plan))
        soll = sp.ramp_dauer(sp.ramp_stuecke(1.5, 3.0))
        self.assertAlmostEqual(v, soll, delta=0.1)
        self.assertAlmostEqual(a, soll, delta=0.1)

    def test_ramp_ton_laeuft_in_echtzeit(self):
        """CEO 2026-12-04: keine Zeitlupe im Ton. Ein Ton-Einsatz bei Quelle 3,0 s (Ausschnitt ab 0,5 s) muss im
        Segment bei 2,5 s liegen -- gedehnter Ton laege deutlich spaeter."""
        q = self.tmp / "einsatz.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=60:d=6",
                        "-f", "lavfi", "-i", "aevalsrc='if(gte(t,3),0.5*sin(2*PI*440*t),0)':s=48000:d=6",
                        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(q)], check=True)
        seg = self._segment(q, {"bewegung": "statisch", "effekt": "ramp", "moment": 1.5})
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(seg), "-af", "silencedetect=n=-40dB:d=0.3",
                            "-f", "null", "-"], capture_output=True, text=True)
        ende = [float(z.split("silence_end:")[1].split()[0]) for z in r.stderr.splitlines() if "silence_end:" in z]
        self.assertTrue(ende, r.stderr[-500:])
        self.assertAlmostEqual(ende[0], 2.5, delta=0.15)

    def test_freeze_haengt_standbild_an(self):
        v, a = self._dauern(self._segment(self._quelle(30), {"bewegung": "statisch", "effekt": "freeze"}))
        self.assertAlmostEqual(v, 3.0 + sp.FREEZE_S, delta=0.1)
        self.assertAlmostEqual(a, 3.0 + sp.FREEZE_S, delta=0.1)

    def test_punch_und_shake_rendern(self):
        q = self._quelle(30)
        for plan in ({"bewegung": "punch_in", "ziel": 1.1, "moment": 1.0},
                     {"bewegung": "statisch", "effekt": "shake", "moment": 1.0}):
            v, _ = self._dauern(self._segment(q, plan))
            self.assertAlmostEqual(v, 3.0, delta=0.1)
