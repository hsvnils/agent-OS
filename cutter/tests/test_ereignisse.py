"""CUTTER_ARBEITSWEISE W2 (CEO-Go 2026-12-07): Ereignistabelle je Reel und Clip-Tausch bei festem Timing."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cutter import ereignisse as ev
from cutter import ffmpeg_ops as fo
from cutter import pipeline as pl
from cutter import reel_daily as rd
from cutter import schnittplan as sp


def _bilder(pfad: Path) -> int:
    """Anzahl der Videobilder (genauer als die Container-Dauer, die das Ton-Polster der AAC-Spur mitzaehlt)."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                        "stream=nb_read_frames", "-of", "csv=p=0", str(pfad)], capture_output=True, text=True, check=True)
    return int(r.stdout.strip())


def _stueck(name, dauer, plan=None, start=0.0, quell=None):
    return {"datei": name, "start": start, "quell_dauer": quell or dauer, "dauer": dauer, "plan": plan or {}}


class TestTabelle(unittest.TestCase):
    def test_zeitleiste_mit_ueberblendung(self):
        t = ev.tabelle([_stueck("a", 4.0, {"bewegung": "push_in", "ziel": 1.1}), _stueck("b", 3.0),
                        _stueck("c", 5.0, {"bewegung": "punch_in", "ziel": 1.1, "moment": 1.5})], ["hart", "weich"])
        clips = [e for e in t["ereignisse"] if e["art"] == "clip"]
        self.assertEqual([c["sek"] for c in clips], [0.0, 4.0, 6.667])         # weich ueberlappt 10 Bilder, hart nicht
        self.assertEqual([c["bild"] for c in clips], [0, 120, 200])
        self.assertEqual(t["dauer_sek"], 11.667)
        self.assertEqual(t["bilder"], 350)
        self.assertEqual(ev.schnittpunkte(t), [120, 200])
        u = [e for e in t["ereignisse"] if e["art"] == "uebergang"]
        self.assertEqual([(e["typ"], e["dauer"]) for e in u], [("hart", 0.0), ("weich", 0.333)])
        punch = [e for e in t["ereignisse"] if e.get("typ") == "punch_in"][0]
        self.assertEqual(punch["sek"], 8.167)
        push = [e for e in t["ereignisse"] if e.get("typ") == "push_in"][0]
        self.assertEqual(push["sek"], 0.0)
        bilder = [e["bild"] for e in t["ereignisse"]]
        self.assertEqual(bilder, sorted(bilder))
        self.assertEqual(t["ereignisse"][-1]["art"], "ende")

    def test_zeitlupe_verschiebt_den_moment(self):
        plan = {"bewegung": "statisch", "effekt": "ramp", "moment": 2.0}
        stuecke = sp.ramp_stuecke(2.0, 4.0)
        t = ev.tabelle([_stueck("a", round(sp.ramp_dauer(stuecke), 3), plan, quell=4.0)], [])
        effekt = [e for e in t["ereignisse"] if e["art"] == "effekt"][0]
        soll = sum((min(b, 2.0) - a) / tempo for a, b, tempo in stuecke if a < 2.0)
        self.assertAlmostEqual(effekt["sek"], soll, places=3)
        self.assertGreater(effekt["sek"], 2.0)                                  # Zeitlupe vor dem Moment

    def test_shake_auf_dem_moment(self):
        t = ev.tabelle([_stueck("a", 3.0), _stueck("b", 4.0, {"bewegung": "statisch", "effekt": "shake", "moment": 1.0})], ["hart"])
        self.assertEqual([e["sek"] for e in t["ereignisse"] if e["art"] == "effekt"], [4.0])

    def test_falsche_anzahl_uebergaenge(self):
        with self.assertRaises(ValueError):
            ev.tabelle([_stueck("a", 3.0), _stueck("b", 3.0)], [])

    def test_einblendungen(self):
        t = ev.mit_einblendungen(ev.tabelle([_stueck("a", 10.0)], []), pille=(0.3, 3.6), abspann_ab=7.2)
        e = [(x["typ"], x["bild"]) for x in t["ereignisse"] if x["art"] == "einblendung"]
        self.assertEqual(e, [("folge_pille", 9), ("abspann", 216)])

    def test_abweichungen(self):
        alt = ev.tabelle([_stueck("a", 4.0), _stueck("b", 3.0, {"bewegung": "push_in"}), _stueck("c", 5.0)], ["hart", "weich"])
        gleich = ev.tabelle([_stueck("a", 4.0), _stueck("x", 3.0, {"bewegung": "statisch", "effekt": "shake", "moment": 1}),
                             _stueck("c", 5.0)], ["hart", "weich"])
        self.assertEqual(ev.abweichungen(alt, gleich, ausser_clip=2), [])         # Inhalt von Clip 2 darf anders sein
        self.assertTrue(ev.abweichungen(alt, gleich))                           # ohne Ausnahme faellt er auf
        laenger = ev.tabelle([_stueck("a", 4.0), _stueck("x", 3.5), _stueck("c", 5.0)], ["hart", "weich"])
        self.assertTrue(ev.abweichungen(alt, laenger, ausser_clip=2))           # Zeitleiste verschoben -> gemeldet


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
class TestEchterSchnittUndTausch(unittest.TestCase):
    """Echter Schnitt mit erzeugten Clips aus zwei Spielen: Tabelle passt aufs Bild, Tausch haelt das Timing."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="w2test_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def _clip(self, ordner: Path, name: str, hz: int, dauer: float = 4.0) -> Path:
        ordner.mkdir(parents=True, exist_ok=True)
        p = ordner / name
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc2=s=1080x1920:r=30:d={dauer}",
                        "-f", "lavfi", "-i", f"sine=f={hz}:r=48000:d={dauer},volume=0.2", "-c:v", "libx264",
                        "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(p)], check=True)
        return p

    def _schneiden(self):
        quellen = [self._clip(self.tmp / "SpielA", "a1.mp4", 440), self._clip(self.tmp / "SpielA", "a2.mp4", 550),
                   self._clip(self.tmp / "SpielB", "b1.mp4", 660)]
        arbeit = self.tmp / "arbeit"
        arbeit.mkdir()
        gruppen = {}
        for i, q in enumerate(quellen):
            ziel = arbeit / f"{i:03d}_{q.name}"
            ziel.symlink_to(q)
            gruppen[ziel.name] = q.parent.name
        ausgabe = self.tmp / "out" / "reel.mp4"
        ausgabe.parent.mkdir()
        with mock.patch.object(pl, "_lade_env", return_value={"CUTTER_SZENEN": "0"}):
            b = pl.schneide_ordner(arbeit, ausgabe, gemini=False, transkribieren=False, gruppen=gruppen, broll_dauer=2.5)
        self.assertTrue(b["ok"], b.get("fehler"))
        return b, ausgabe, {f"{i:03d}_{q.name}": str(q) for i, q in enumerate(quellen)}

    def test_tabelle_passt_zum_video_und_tausch_haelt_timing(self):
        b, ausgabe, pfade = self._schneiden()
        tab = b["ereignisse"]
        self.assertIn("ereignisse", tab, tab)
        echt = _bilder(ausgabe)
        self.assertLessEqual(abs(tab["bilder"] - echt), 1, (tab["bilder"], echt))   # auf das Bild genau (+/- 1)
        self.assertEqual(sum(e["art"] == "clip" for e in tab["ereignisse"]), b["verwendet"])
        self.assertIn("weich", b["ablauf"]["uebergaenge"])                        # Spielwechsel A -> B

        tab2, ablauf = rd._tabelle_und_ablauf(b, pfade)
        meta = {"datum": "2026-12-07", "thema": "Test", "reel": str(ausgabe), "ereignisse": tab2, "ablauf": ablauf}
        mpfad = ausgabe.with_name("metadata.json")
        mpfad.write_text(json.dumps(meta), "utf-8")
        neu = self._clip(self.tmp / "SpielC", "c1.mp4", 770, dauer=6.0)
        state = self.tmp / "state"
        state.mkdir()
        with mock.patch.object(pl, "_lade_env", return_value={"CUTTER_SZENEN": "0", "CUTTER_FOLGE_HINWEIS": "0"}):
            r = rd.tauschen(mpfad, 2, neu, state=state)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["abweichungen"], [])
        self.assertTrue(Path(r["reel"]).exists())
        self.assertLessEqual(abs(_bilder(Path(r["reel"])) - echt), 1)
        nmeta = json.loads(Path(r["metadata"]).read_text("utf-8"))
        self.assertEqual(nmeta["getauscht"]["neu"], str(neu))
        self.assertEqual(nmeta["ablauf"]["clips"][1]["pfad"], str(neu))
        c2 = nmeta["ablauf"]["clips"][1]
        self.assertEqual(c2["start"], 1.2)                                       # eigener Ausschnitt (20 % von 6 s)
        self.assertEqual(c2["quell_dauer"], ablauf["clips"][1]["dauer"])          # gleiche Laenge wie der alte Platz
        self.assertEqual(ev.schnittpunkte(nmeta["ereignisse"]), ev.schnittpunkte(tab2))
        self.assertIn(str(neu), (state / "used.jsonl").read_text("utf-8"))      # Sperre gilt auch fuer den neuen Clip

    def test_tausch_ohne_tabelle_und_falsche_nummer(self):
        m = self.tmp / "alt.json"
        m.write_text(json.dumps({"datum": "2026-12-01", "reel": "x.mp4"}), "utf-8")
        self.assertIn("keine Ereignistabelle", rd.tauschen(m, 1, m)["fehler"])
        m.write_text(json.dumps({"datum": "2026-12-01", "reel": "x.mp4", "ereignisse": {"ereignisse": [1]},
                                 "ablauf": {"clips": [{"pfad": "a"}], "uebergaenge": []}}), "utf-8")
        self.assertIn("gibt es nicht", rd.tauschen(m, 3, m)["fehler"])


if __name__ == "__main__":
    unittest.main()
