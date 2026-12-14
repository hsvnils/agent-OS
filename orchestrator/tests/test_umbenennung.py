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



class TestU3Maco(unittest.TestCase):
    """U3 (CEO-Go 2026-12-14): alle Dienstdateien des MACO470 liegen in deploy/ und zeigen auf ~/LUNA-OS."""
    SKRIPT = ROOT / "deploy" / "u3_maco_umzug.sh"

    def _einheiten(self):
        import re
        return re.search(r'^EINHEITEN="([^"]+)"', self.SKRIPT.read_text(encoding="utf-8"), re.M).group(1).split()

    def test_einheiten_im_repo_mit_neuem_pfad(self):
        e = self._einheiten()
        self.assertEqual(len(e), 9)
        for name in e:
            t = (ROOT / "deploy" / name).read_text(encoding="utf-8")
            self.assertNotIn("/home/luna/ki-unternehmen", t, name)
            if name.endswith(".service"):
                self.assertIn("/home/luna/LUNA-OS", t, name)

    def test_skript(self):
        import subprocess
        t = self.SKRIPT.read_text(encoding="utf-8")
        self.assertEqual(subprocess.run(["bash", "-n", str(self.SKRIPT)]).returncode, 0)
        self.assertIn('ln -s LUNA-OS "$ALT"', t)                       # Verknuepfung haelt Vergessenes am Laufen
        self.assertIn('--zurueck', t)
        self.assertIn('[ ! -e "$NEU" ] ||', t)                          # nie ueber einen vorhandenen Ordner
        self.assertIn("laeuft_nichts", t)                               # nicht waehrend Nachtlauf/Backup
        self.assertIn("python3 -m venv --clear .venv", t)



class TestU4Nas(unittest.TestCase):
    """U4 (CEO-Go 2026-12-14): NAS-Ordner umbenennen -- gleiche Container, Verknuepfung, Rueckweg, nie in der Nacht."""
    SKRIPT = ROOT / "deploy" / "u4_nas_umzug.sh"

    def test_skript(self):
        import subprocess
        t = self.SKRIPT.read_text(encoding="utf-8")
        self.assertEqual(subprocess.run(["bash", "-n", str(self.SKRIPT)]).returncode, 0)
        self.assertIn('ln -s LUNA-OS "$ALT"', t)
        self.assertIn('[ ! -e "$NEU" ] ||', t)                          # nie ueber einen vorhandenen Ordner
        self.assertIn("03|04|05)", t)                                   # nicht waehrend Backup/Nachtlaeufen
        self.assertIn("--zurueck", t)
        self.assertIn('netz_sperre.sh" an', t)                          # Netz-Agent erst nach gesetzter Sperre
        self.assertIn('CONTAINER="luna-telegram luna-os luna-netz ofc-portal"', t)
        self.assertIn('if ! mv "$ALT" "$NEU"; then', t)                 # Umbenennen fehlgeschlagen -> alter Ort startet wieder

    def test_compose_ohne_festen_ordner(self):
        c = (ROOT / "deploy" / "docker-compose.yml").read_text(encoding="utf-8")
        zeilen = [z for z in c.splitlines() if not z.lstrip().startswith("#")]
        self.assertFalse([z for z in zeilen if "/volume1/docker/" in z])     # nur relative Pfade -> Umzug ohne Aenderung


if __name__ == "__main__":
    unittest.main()
