"""NACHTLAUF_MACO N1/N2 (CEO-Go 2026-12-07): Sperre geraeteuebergreifend ueber LUNA-OS, Nachtlauf auf dem MACO470,
jedes Reel mit Datum im NAS-Archiv."""
import base64
import fcntl
import json
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from cutter import luna_bridge
from cutter import reel_daily as rd
from cutter import reel_select as rs
from cutter import reel_source as rq

ROOT = Path(__file__).resolve().parents[2]
HEUTE = date(2026, 12, 8)


def _clip(pfad, spiel, groesse, dauer=4.0):
    return {"pfad": pfad, "spiel": spiel, "energie": 0.5, "dauer": dauer, "hat_audio": True, "sig": [1, groesse]}


class TestFremdeSperre(unittest.TestCase):
    def test_relativ_gleich_auf_beiden_geraeten(self):
        self.assertEqual(rs.relativ("/reelsrc/HSV vs X/a.mov", "/reelsrc"), "HSV vs X/a.mov")
        self.assertEqual(rs.relativ("/mnt/nas-clips/Dropbox/HSV vs X/a.mov", "/mnt/nas-clips/Dropbox"), "HSV vs X/a.mov")
        self.assertIsNone(rs.relativ("/woanders/a.mov", "/reelsrc"))

    def test_nur_letzte_zehn_tage(self):
        reels = [{"datum": "2026-11-29", "clips": [{"rel": "S/frei.mov", "groesse": 10, "dauer": 4.0}]},   # 9 Tage alt -> gesperrt
                 {"datum": "2026-11-28", "clips": [{"rel": "S/alt.mov", "groesse": 11, "dauer": 4.0}]},    # 10 Tage -> frei
                 {"datum": "kaputt", "clips": [{"rel": "S/x.mov"}]}, {"datum": "2026-12-07", "clips": ["unsinn"]}]
        rel, inhalte = rs.fremde_sperre(reels, HEUTE)
        self.assertEqual(rel, {"S/frei.mov"})
        self.assertEqual(inhalte, {(10, 4.0)})

    def test_nas_clip_auf_dem_maco_gesperrt_auch_als_kopie(self):
        maco = "/mnt/nas-clips/D"
        index = [_clip(f"{maco}/S/a.mov", "S", 100), _clip(f"{maco}/T/a_kopie.mov", "T", 200),
                 _clip(f"{maco}/T/b.mov", "T", 300)]
        reels = [{"datum": "2026-12-07", "clips": [{"rel": "S/a.mov", "groesse": 100, "dauer": 4.0},
                                                    {"rel": "Z/weg.mov", "groesse": 200, "dauer": 4.0}]}]
        rel, inhalte = rs.fremde_sperre(reels, HEUTE)
        gesperrt = {f"{maco}/{r}" for r in rel}
        aus = rs.waehle_clips(index, ("Beste Momente", "mix", "x"), gesperrt=gesperrt, inhalte_fremd=inhalte, seed="f")
        self.assertEqual([c["pfad"] for c in aus], [f"{maco}/T/b.mov"])          # a gesperrt, Kopie (gleicher Inhalt) auch


class TestLauf(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        src = self.tmp / "src"
        self.clips = []
        for spiel, name, g in (("HSV vs A", "a.mov", 1), ("HSV vs B", "b.mov", 2)):
            (src / spiel).mkdir(parents=True)
            f = src / spiel / name
            f.write_bytes(b"x")
            self.clips.append(_clip(str(f), spiel, g))

    def _lauf(self, **kw):
        def schnitt(ordner, ausgabe, **k):
            Path(ausgabe).write_bytes(b"v")
            return {"ok": True, "dauer_sek": 30.0, "details": [{"datei": p.name} for p in sorted(Path(ordner).iterdir())]}
        with mock.patch.object(rd, "_spielordner", return_value=["HSV vs A", "HSV vs B"]), \
                mock.patch.object(rq, "baue_index", return_value={"ok": True}), \
                mock.patch.object(rq, "lade_index", return_value=self.clips), \
                mock.patch.object(rd, "schneide_ordner", side_effect=schnitt):
            return rd.lauf(source=self.tmp / "src", outbox=self.tmp / "out", state=self.tmp / "st", tag=HEUTE,
                           alle_spiele=True, **kw)

    def test_probe_sperrt_nichts_echter_lauf_schon(self):
        r = self._lauf(probe=True)
        self.assertTrue(r["ok"], r)
        self.assertFalse((self.tmp / "st" / "used.jsonl").exists())
        r = self._lauf()
        self.assertTrue((self.tmp / "st" / "used.jsonl").exists())
        self.assertEqual(sorted(c["rel"] for c in r["clips_info"]), ["HSV vs A/a.mov", "HSV vs B/b.mov"])
        self.assertEqual(sorted(c["groesse"] for c in r["clips_info"]), [1, 2])

    def test_zentrale_sperre_aus_luna_os(self):
        reels = [{"datum": "2026-12-07", "clips": [{"rel": "HSV vs A/a.mov"}]}]                   # nur Pfad, keine Groesse
        with mock.patch.object(rd, "_reels_bei_luna", return_value=reels):
            r = self._lauf(sperre_zentral=True)
        self.assertEqual([c["rel"] for c in r["clips_info"]], ["HSV vs B/b.mov"])

    def test_luna_os_weg_heisst_eigene_liste(self):
        with mock.patch.object(rd, "_bruecke", side_effect=RuntimeError("weg")):
            self.assertEqual(rd._reels_bei_luna(), [])

    def test_nur_ein_lauf_je_zustand(self):
        gesehen = {}

        def innen(**kw):
            with (Path(kw["state"]) / "lauf.lock").open("w") as f:
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    gesehen["frei"] = True
                except BlockingIOError:
                    gesehen["frei"] = False
            return {"ok": True}
        with mock.patch.object(rd, "_lauf", side_effect=innen):
            rd.lauf(state=self.tmp / "st", source=self.tmp, outbox=self.tmp)
        self.assertEqual(gesehen, {"frei": False})                               # waehrend des Laufs gesperrt

    def test_pfad_aus_env_datei(self):
        with mock.patch.dict("os.environ", {}, clear=False), mock.patch("cutter.pipeline._lade_env", return_value={"REEL_X": "/aus/env"}):
            self.assertEqual(rd._pfad(None, "REEL_X", "~/f"), Path("/aus/env"))
            self.assertEqual(rd._pfad("/cli", "REEL_X", "~/f"), Path("/cli"))


class TestBrueckeUndArchiv(unittest.TestCase):
    def test_bruecke(self):
        d = Path(tempfile.mkdtemp())
        (d / "r.mp4").write_bytes(b"mp4")
        (d / "m.json").write_text('{"a": 1}', "utf-8")
        br = luna_bridge.LunaBridge("http://x", "u", "p")
        with mock.patch.object(br, "_req", return_value={"ok": True}) as req:
            br.reel_einreichen(str(d / "r.mp4"), {"clips": [{"rel": "S/a.mov"}]}, metadata=str(d / "m.json"))
        self.assertEqual(req.call_args.kwargs["data"]["metadata_json"], '{"a": 1}')
        self.assertEqual(req.call_args.kwargs["data"]["clips"], [{"rel": "S/a.mov"}])
        with mock.patch.object(br, "_req", return_value={"reels": [{"id": "x"}]}):
            self.assertEqual(br.reel_liste(), [{"id": "x"}])

    def test_jedes_reel_mit_datum_im_nas_archiv(self):
        from fastapi.testclient import TestClient
        from orchestrator.channels.web import app as webapp
        from orchestrator.core.reel_store import ReelStore
        d = Path(tempfile.mkdtemp())
        st = ReelStore(d / "frei" / "log.jsonl")
        b64 = lambda x: base64.b64encode(x).decode()                            # noqa: E731
        with mock.patch.object(webapp, "reel_store", st), mock.patch.object(webapp, "REEL_DIR", d / "frei"), \
                mock.patch.object(webapp, "REEL_ARCHIV", d / "archiv"), mock.patch.object(webapp.notifications, "enqueue"):
            c = TestClient(webapp.app)
            r1 = c.post("/api/reel/einreichen", json={"datum": "2026-12-08", "video_b64": b64(b"video-1"),
                                                      "kontaktbogen_b64": b64(b"\xff\xd8\xffJ"),
                                                      "metadata_json": json.dumps({"thema": "T"}),
                                                      "clips": [{"rel": "S/a.mov"}]}).json()
            r2 = c.post("/api/reel/einreichen", json={"datum": "2026-12-08", "video_b64": b64(b"video-1")}).json()
            r3 = c.post("/api/reel/einreichen", json={"datum": "2026-12-08", "video_b64": b64(b"anderes")}).json()
            liste = c.get("/api/reel").json()["reels"]
        tag = d / "archiv" / "2026-12-08"
        self.assertEqual((tag / "reel.mp4").read_bytes(), b"video-1")
        self.assertEqual(json.loads((tag / "metadata.json").read_text()), {"thema": "T"})
        self.assertEqual((tag / "kontaktbogen.jpg").read_bytes(), b"\xff\xd8\xffJ")
        self.assertEqual(r2["archiv"], str(tag))                                 # gleiches Video: nicht doppelt
        self.assertEqual(Path(r3["archiv"]).name, f"2026-12-08_{r3['id']}")       # zweites Reel am Tag: eigener Ordner
        self.assertEqual(len(list((d / "archiv").iterdir())), 2)
        self.assertEqual([r for r in liste if r["id"] == r1["id"]][0]["clips"], [{"rel": "S/a.mov"}])


class TestZeitplan(unittest.TestCase):
    def test_timer_und_dienst(self):
        timer = (ROOT / "deploy" / "luna-reel-nacht.timer").read_text("utf-8")
        dienst = (ROOT / "deploy" / "luna-reel-nacht.service").read_text("utf-8")
        self.assertIn("OnCalendar=*-*-* 03:00:00", timer)
        self.assertIn("-m cutter.reel_daily --einreichen", dienst)
        self.assertIn("User=luna", dienst)
        self.assertNotRegex(dienst, r"(?i)(password|token|key)=")                 # keine Werte in der Datei


if __name__ == "__main__":
    unittest.main()
