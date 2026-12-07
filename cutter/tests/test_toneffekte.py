"""CUTTER_ARBEITSWEISE W4 (CEO-Go 2026-12-07): Toneffekte aus ffmpeg auf Bildereignisse, Schalter Standard aus."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from cutter import ereignisse as ev
from cutter import ffmpeg_ops as fo
from cutter import qualitaet
from cutter import toneffekte as tf


def _tab(uebergang="whip"):
    st = [{"datei": "a", "start": 0, "quell_dauer": 2.0, "dauer": 2.0,
           "plan": {"bewegung": "statisch", "effekt": "shake", "moment": 1.0}},
          {"datei": "b", "start": 0, "quell_dauer": 1.5, "dauer": 1.5, "plan": {}}]
    return ev.tabelle(st, [uebergang])


class TestPlan(unittest.TestCase):
    def test_stufen(self):
        self.assertEqual(tf.stufe({}), "aus")                                     # Standard: Ton wie heute
        self.assertEqual(tf.stufe({"CUTTER_TONEFFEKTE": "AN"}), "an")
        self.assertEqual(tf.stufe({"CUTTER_TONEFFEKTE": "quatsch"}), "aus")
        self.assertEqual(tf.plan(_tab(), "aus"), [])

    def test_auf_den_ereignissen(self):
        p = tf.plan(_tab("whip"), "an")
        self.assertEqual([(x["typ"], x["auf"]) for x in p], [("impact", 1.0), ("whoosh", 1.834)])
        whoosh = p[1]
        self.assertAlmostEqual(whoosh["sek"], whoosh["auf"] - tf.WHOOSH_S / 2, places=3)    # Hoehepunkt auf der Mitte
        self.assertEqual([x["typ"] for x in tf.plan(_tab("weich"), "an")], ["impact"])
        voll = tf.plan(_tab("weich"), "voll")
        self.assertEqual([x["typ"] for x in voll], ["impact", "whoosh"])
        self.assertLess(voll[1]["pegel"], tf.PEGEL["whoosh"])                     # Blende nur leise

    def test_graph(self):
        g = tf.graph(tf.plan(_tab("whip"), "an"))
        self.assertIn("adelay=1000|1000", g)
        self.assertIn("amix=inputs=3:duration=first:normalize=0", g)
        self.assertIn("alimiter=limit=0.7", g)                                    # Spitzen abfangen

    def test_tabelle_bekommt_ton(self):
        t = ev.mit_ton(_tab("whip"), tf.plan(_tab("whip"), "an"))
        self.assertEqual([e["typ"] for e in t["ereignisse"] if e["art"] == "ton"], ["impact", "whoosh"])

    def test_sprache_abstand(self):
        text = "\n".join(f"t: {t / 10:.1f} TARGET:-23 LUFS M: {(-12.0 if 10 <= t <= 20 else -30.0):.1f} S: -20"
                         for t in range(0, 40))
        r = qualitaet.sprache_abstand(text, [(1.0, 2.0)])
        self.assertEqual((r["sprache_lufs"], r["rest_lufs"], r["abstand_db"], r["ok"]), (-12.0, -30.0, 18.0, True))
        self.assertIsNone(qualitaet.sprache_abstand(text, []))
        leise = text.replace("M: -12.0", "M: -20.0")                             # nur 10 dB Abstand
        self.assertEqual((qualitaet.sprache_abstand(leise, [(1.0, 2.0)])["abstand_db"],
                          qualitaet.sprache_abstand(leise, [(1.0, 2.0)])["ok"]), (10.0, False))


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
class TestEcht(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="w4_"))
        self.addCleanup(shutil.rmtree, self.d, ignore_errors=True)

    def _reel(self, ton: str, dauer: float = 3.5) -> Path:
        p = self.d / "reel.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc2=s=540x960:r=30:d={dauer}",
                        "-f", "lavfi", "-i", ton, "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-ar", "48000", "-ac", "2", "-shortest", str(p)], check=True)
        return p

    def test_impact_bildgenau_und_bild_unveraendert(self):
        p = self._reel("anullsrc=r=48000:cl=stereo:d=3.5")                       # Stille -> Einsatz messbar
        bild_md5 = lambda: subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-map", "0:v", "-c", "copy", "-f", "md5", "-"],  # noqa: E731
                                          capture_output=True, text=True).stdout
        vorher = bild_md5()
        r = tf.einmischen(p, _tab("weich"), stufe_="an", ziel_lufs=-14, mastern=False)
        self.assertTrue(r["ok"], r)
        s = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(p), "-af", "silencedetect=n=-50dB:d=0.05", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
        einsatz = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", s)]
        self.assertTrue(einsatz, s[-400:])
        self.assertLessEqual(abs(einsatz[0] - 1.0), 1 / 30)                      # +/- 1 Bild
        self.assertEqual(vorher, bild_md5())                                      # Bild bit-gleich kopiert

    def test_lautheit_und_spitze_nach_dem_mischen(self):
        p = self._reel("sine=f=220:r=48000:d=12,volume=0.1", dauer=12)           # realistischer als 3,5 s mit 3 Effekten
        r = tf.einmischen(p, _tab("whip"), stufe_="voll", ziel_lufs=fo.ZIEL_LUFS_V2)
        self.assertTrue(r["ok"], r)
        q = qualitaet.pruefe_video(p, ziel_lufs=fo.ZIEL_LUFS_V2)
        self.assertLessEqual(q["werte"]["true_peak"], -1.0)
        self.assertAlmostEqual(q["werte"]["lufs"], fo.ZIEL_LUFS_V2, delta=1.5)

    def test_aus_laesst_die_datei_in_ruhe(self):
        p = self._reel("anullsrc=r=48000:cl=stereo:d=3.5")
        inhalt = p.read_bytes()
        self.assertEqual(tf.einmischen(p, _tab("whip"), stufe_="aus", ziel_lufs=-14), {"ok": True, "effekte": []})
        self.assertEqual(p.read_bytes(), inhalt)                                  # bit-gleich


if __name__ == "__main__":
    unittest.main()
