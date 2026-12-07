"""BF-92 (CEO-Go 2026-12-07): Ueberblenden stueckweise -- nie mehr als zwei Clips gleichzeitig offen, bildgenau.

Hintergrund: Der alte Filtergraph oeffnete alle Segmente zugleich (gemessen 3,0 GB Spitze gegen 1,4 GB stueckweise auf dem
MACO470); die NAS (4 GB, davon ~1,6 GB frei) lagerte aus und lief in 5 von 8 Naechten in die 20-Minuten-Grenze."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cutter import ffmpeg_ops as fo


def _bilder(p: Path) -> int:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                        "stream=nb_read_frames", "-of", "csv=p=0", str(p)], capture_output=True, text=True, check=True)
    return int(r.stdout.strip())


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
class TestStueckweise(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="bf92_"))
        cls.segs = []
        for i, dauer in enumerate((2.0, 2.0, 1.5, 2.5)):
            p = cls.d / f"s{i}.mp4"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc2=s=1080x1920:r=30:d={dauer}",
                            "-f", "lavfi", "-i", f"sine=f={300 + 100 * i}:r=48000:d={dauer}", "-c:v", "libx264",
                            "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(p)], check=True)
            cls.segs.append(p)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def test_hoechstens_zwei_eingaenge_und_bildgenau(self):
        aufrufe = []
        echt = fo._run

        def merken(cmd):
            aufrufe.append(cmd)
            return echt(cmd)
        ziel = self.d / "reel.mp4"
        with mock.patch.object(fo, "_run", side_effect=merken):
            ok = fo.zusammenfuegen_v2(self.segs, ziel, weich=True, weich_an=[False, True, True], ziel_lufs=-14,
                                      arten=["fade", "smoothleft", "fade"])   # wie pipeline: XFADE je Schnitt
        self.assertTrue(ok, fo.letzter_fehler)
        self.assertLessEqual(max(c.count("-i") for c in aufrufe), 2)             # nie alle Clips zugleich
        soll = sum(round(fo.dauer_von(s) * 30) for s in self.segs) - 2 * 10      # zwei Ueberblendungen je 10 Bilder
        self.assertEqual(_bilder(ziel), soll)
        graphen = [c[c.index("-filter_complex") + 1] for c in aufrufe if "-filter_complex" in c]
        xf = [g for g in graphen if "xfade" in g]
        self.assertEqual(len(xf), 2)
        self.assertIn("transition=smoothleft", xf[0])                            # Art je Schnitt: whip am 2. Schnitt
        self.assertIn("transition=fade", xf[1])
        self.assertFalse(list(self.d.glob("*.stuecke")), "Zwischenordner muss weg sein")

    def test_zu_kurzes_segment_faellt_zurueck(self):
        kurz = self.d / "kurz.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=0.5",
                        "-f", "lavfi", "-i", "sine=r=48000:d=0.5", "-c:v", "libx264", "-preset", "ultrafast",
                        "-c:a", "aac", "-shortest", str(kurz)], check=True)
        ok = fo.zusammenfuegen_v2([self.segs[0], kurz, self.segs[1]], self.d / "x.mp4", weich=True,
                                  weich_an=[True, True], ziel_lufs=-14)
        self.assertFalse(ok)                                                     # Pipeline nimmt dann den harten Notweg


if __name__ == "__main__":
    unittest.main()
