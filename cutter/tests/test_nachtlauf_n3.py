"""NACHTLAUF_MACO N3 (CEO-Go 2026-12-07): NAS schneidet nur noch als Ersatz; Reel-Archiv im Backup („Backup ja“)."""
import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from cutter import reel_daily as rd

ROOT = Path(__file__).resolve().parents[2]
TAG = date(2026, 12, 8)


class TestNurFallsFehlt(unittest.TestCase):
    def test_erkennt_nur_das_nachtlauf_reel_des_tages(self):
        self.assertTrue(rd.nacht_reel_vorhanden(TAG, [{"art": "nacht", "datum": "2026-12-08"}]))
        self.assertFalse(rd.nacht_reel_vorhanden(TAG, [{"art": "nacht", "datum": "2026-12-07"}]))   # gestern
        self.assertFalse(rd.nacht_reel_vorhanden(TAG, [{"datum": "2026-12-08", "thema": "Torjubel"}]))  # Themen-Reel
        self.assertFalse(rd.nacht_reel_vorhanden(TAG, []))                                         # LUNA-OS weg/leer

    def _main(self, vorhanden: bool, *extra):
        with mock.patch.object(rd, "nacht_reel_vorhanden", return_value=vorhanden), \
                mock.patch.object(rd, "clip_texte_nachts", return_value=[]), \
                mock.patch.object(rd, "gebremst", return_value=None), \
                mock.patch.object(rd, "lauf", return_value={"ok": False}) as lauf, \
                mock.patch.object(rd, "_melde_fehlschlag", return_value=True):
            code = rd.main(["--einreichen", "--nur-falls-fehlt", "--datum", "2026-12-08", *extra])
        return code, lauf.called

    def test_nas_ueberspringt_wenn_maco_geliefert_hat(self):
        self.assertEqual(self._main(True), (0, False))

    def test_nas_schneidet_wenn_reel_fehlt(self):
        self.assertEqual(self._main(False), (1, True))

    def test_nachtlauf_reel_wird_gekennzeichnet(self):
        gesendet = {}

        class Br:
            def aktiv(self):
                return True

            def reel_einreichen(self, pfad, meta, **kw):
                gesendet.update(meta)
                return {"ok": True, "id": "R"}
        with mock.patch.object(rd, "_bruecke", return_value=Br()):
            rd._einreichen({"reel": "x.mp4", "datum": "2026-12-08"}, art="nacht")
        self.assertEqual(gesendet["art"], "nacht")
        gesendet.clear()
        with mock.patch.object(rd, "_bruecke", return_value=Br()):
            rd._einreichen({"reel": "x.mp4", "datum": "2026-12-08"})
        self.assertNotIn("art", gesendet)                                         # Themen-Reel: keine Kennung

    def test_main_kennzeichnet_nur_den_automatischen_lauf(self):
        for extra, soll in (([], "nacht"), (["--thema", "Torjubel"], None)):
            with mock.patch.object(rd, "clip_texte_nachts", return_value=[]), \
                    mock.patch.object(rd, "gebremst", return_value=None), \
                    mock.patch.object(rd, "lauf", return_value={"ok": True, "reel": "x"}), \
                    mock.patch.object(rd, "_melde_qualitaet", return_value=True), \
                    mock.patch.object(rd, "_einreichen", return_value={}) as ein:
                rd.main(["--einreichen", *extra])
            self.assertEqual(ein.call_args.kwargs.get("art"), soll, extra)

    def test_luna_os_speichert_die_kennung(self):
        from fastapi.testclient import TestClient
        from orchestrator.channels.web import app as webapp
        from orchestrator.core.reel_store import ReelStore
        import base64
        d = Path(tempfile.mkdtemp())
        st = ReelStore(d / "log.jsonl")
        with mock.patch.object(webapp, "reel_store", st), mock.patch.object(webapp, "REEL_DIR", d), \
                mock.patch.object(webapp, "REEL_ARCHIV", d / "archiv"), mock.patch.object(webapp.notifications, "enqueue"):
            c = TestClient(webapp.app)
            c.post("/api/reel/einreichen", json={"datum": "2026-12-08", "art": "nacht",
                                                 "video_b64": base64.b64encode(b"v").decode()})
            reels = c.get("/api/reel").json()["reels"]
        self.assertTrue(rd.nacht_reel_vorhanden(TAG, reels))                      # Ende-zu-Ende ueber die echte Liste


@unittest.skipUnless(shutil.which("tar") and shutil.which("find"), "tar/find fehlen")
class TestBackupSpiegel(unittest.TestCase):
    """Fuehrt deploy/backup-from-nas.sh gegen eine nachgebaute NAS aus (falsches `ssh` im PATH, nichts verlaesst den Rechner)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.nas = self.tmp / "nas"
        tag = self.nas / "reel_work" / "outbox" / "2026-12-08"
        tag.mkdir(parents=True)
        (tag / "reel.mp4").write_bytes(b"video" * 100)
        (tag / "metadata.json").write_text("{}")
        (self.nas / "antraege").mkdir()
        (self.nas / "antraege" / "log.jsonl").write_text('{"a": 1}\n')
        bin_ = self.tmp / "bin"
        bin_.mkdir()
        ssh = bin_ / "ssh"
        ssh.write_text("#!/usr/bin/env bash\ncmd=\"${@: -1}\"\ncmd=\"${cmd//\\/volume1\\/docker\\/ki-unternehmen/$FAKE_NAS}\"\n"
                       "exec bash -c \"$cmd\"\n")
        ssh.chmod(ssh.stat().st_mode | stat.S_IEXEC)
        self.env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}", FAKE_NAS=str(self.nas),
                        BACKUP_DIR=str(self.tmp / "backup"), BACKUP_MELDEN="0")

    def _lauf(self) -> str:
        r = subprocess.run(["bash", str(ROOT / "deploy" / "backup-from-nas.sh")], env=self.env, capture_output=True,
                           text=True, timeout=120)
        return r.stdout + r.stderr

    def test_reel_archiv_wird_gespiegelt_und_nur_neues_geholt(self):
        aus = self._lauf()
        spiegel = self.tmp / "backup" / "reel_archiv" / "2026-12-08"
        self.assertEqual((spiegel / "reel.mp4").read_bytes(), b"video" * 100, aus)
        self.assertTrue((spiegel / "metadata.json").exists())
        self.assertIn("Reel-Archiv-Spiegel: 2 neue Datei(en)", aus)
        self.assertIn("Reel-Archiv-Spiegel: 0 neue Datei(en)", self._lauf())       # zweiter Lauf holt nichts doppelt


if __name__ == "__main__":
    unittest.main()
