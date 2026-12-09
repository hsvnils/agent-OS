"""UMBENENNUNG U2 (CEO-Go 2026-12-09): Wirksame Pfade sind namensunabhaengig -- `ki-unternehmen` oder `LUNA-OS`.
Docker-Einstellungen relativ zum Repo, Skripte finden den Ordner auf NAS bzw. MACO470 selbst (`LUNA-OS` zuerst)."""
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class TestNamensunabhaengig(unittest.TestCase):
    def test_1_docker_compose_ohne_festen_repo_pfad(self):
        c = (ROOT / "deploy" / "docker-compose.yml").read_text(encoding="utf-8")
        zeilen = [z for z in c.splitlines() if not z.lstrip().startswith("#")]
        self.assertFalse([z for z in zeilen if "ki-unternehmen" in z])
        self.assertIn("      - ..:/app", c)
        self.assertIn("      - ../orchestrator/.env", c)

    def test_2_skripte_finden_den_ordner(self):
        for f in ("deploy/sync-to-nas.sh", "deploy/backup-from-nas.sh"):
            s = (ROOT / f).read_text(encoding="utf-8")
            self.assertIn("for d in /volume1/docker/LUNA-OS /volume1/docker/ki-unternehmen;", s, f)
            self.assertNotIn('NAS_PATH="/volume1/docker/ki-unternehmen"\n', s, f)
        self.assertIn("for d in ~/LUNA-OS ~/ki-unternehmen;", (ROOT / "deploy" / "sync-to-maco.sh").read_text(encoding="utf-8"))
        for f in ("deploy/youtube_oauth.py", "deploy/google_oauth_neu.py"):
            self.assertIn('"/volume1/docker/LUNA-OS/orchestrator/.env", "/volume1/docker/ki-unternehmen/orchestrator/.env"',
                          (ROOT / f).read_text(encoding="utf-8"))

    def test_3_erkennung_bevorzugt_luna_os(self):
        """Die Shell-Funktion `nas_ordner` mit einem Ersatz-ssh, der den Befehl auf einem Test-Verzeichnis ausfuehrt."""
        tmp = Path(tempfile.mkdtemp())
        alt, neu = tmp / "volume1/docker/ki-unternehmen", tmp / "volume1/docker/LUNA-OS"
        (alt / "orchestrator").mkdir(parents=True)
        bin_ = tmp / "bin"
        bin_.mkdir()
        (bin_ / "ssh").write_text('#!/usr/bin/env bash\ncmd="${@: -1}"\nexec bash -c "${cmd//\\/volume1/' + str(tmp) + '\\/volume1}"\n')
        (bin_ / "ssh").chmod(0o755)
        fkt = subprocess.run(["sed", "-n", "/^nas_ordner()/,/^}/p", str(ROOT / "deploy" / "backup-from-nas.sh")],
                             capture_output=True, text=True).stdout

        def lauf():
            return subprocess.run(["bash", "-c", fkt + "\nNAS_SSH=x nas_ordner"], capture_output=True, text=True,
                                  env={"PATH": f"{bin_}:/usr/bin:/bin"}).stdout.strip()
        self.assertTrue(lauf().endswith("/volume1/docker/ki-unternehmen"))            # vor dem Umzug
        (neu / "orchestrator").mkdir(parents=True)
        self.assertTrue(lauf().endswith("/volume1/docker/LUNA-OS"))                     # nach dem Umzug: neuer Name zuerst
        (neu / "orchestrator").rmdir()
        self.assertTrue(lauf().endswith("/volume1/docker/ki-unternehmen"))            # leerer neuer Ordner zaehlt nicht


if __name__ == "__main__":
    unittest.main()
