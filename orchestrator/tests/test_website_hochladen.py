"""Website W4: Hochladen per FTPS -- Trockenlauf ist Standard, Vergleich ueber Pruefsummen, nie ausserhalb des Ordners,
geloescht wird nur mit `aufraeumen`, Zugangsdaten nur aus der `.env` (gespielter FTP-Server, keine echte Verbindung)."""
import importlib.util
import io
import tempfile
import unittest
from ftplib import error_perm
from pathlib import Path

_s = importlib.util.spec_from_file_location("wh", Path(__file__).resolve().parents[2] / "website" / "hochladen.py")
wh = importlib.util.module_from_spec(_s)
_s.loader.exec_module(wh)


class FakeFtp:
    def __init__(self, dateien=None):
        self.dateien = dict(dateien or {})
        self.ordner = set()

    def retrbinary(self, cmd, cb):
        n = cmd.split(" ", 1)[1]
        if n not in self.dateien:
            raise error_perm("550")
        cb(self.dateien[n])

    def storbinary(self, cmd, f):
        self.dateien[cmd.split(" ", 1)[1]] = f.read()

    def mkd(self, p):
        self.ordner.add(p)

    def delete(self, p):
        del self.dateien[p]


class TestHochladen(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dist = Path(self.tmp.name) / "dist"
        (self.dist / "karten").mkdir(parents=True)
        (self.dist / "index.html").write_text("a")
        (self.dist / "karten" / "index.html").write_text("b")
        (self.dist / ".htaccess").write_text("c")

    def tearDown(self):
        self.tmp.cleanup()

    def test_plan_und_hochladen(self):
        ftp = FakeFtp({"alt.html": b"x"})
        lok = wh.lokal(self.dist)
        p = wh.plan(lok, wh.fern_stand(ftp))
        self.assertEqual((sorted(p["neu"]), p["geaendert"], p["ueberfluessig"]), ([".htaccess", "index.html", "karten/index.html"], [], []))
        r = wh.hochladen(ftp, self.dist, p, lok)
        self.assertEqual(r, {"hochgeladen": 3, "geloescht": 0})
        self.assertIn("karten", ftp.ordner)
        self.assertIn("alt.html", ftp.dateien)                                    # fremde Datei bleibt (nicht in unserer Liste)
        (self.dist / "index.html").write_text("a2")
        (self.dist / ".htaccess").unlink()
        p = wh.plan(wh.lokal(self.dist), wh.fern_stand(ftp))
        self.assertEqual((p["geaendert"], p["ueberfluessig"], p["gleich"]), (["index.html"], [".htaccess"], 1))
        wh.hochladen(ftp, self.dist, p, wh.lokal(self.dist))
        self.assertIn(".htaccess", ftp.dateien)                                   # ohne aufraeumen nichts geloescht
        wh.hochladen(ftp, self.dist, wh.plan(wh.lokal(self.dist), {".htaccess": "x"}), wh.lokal(self.dist), aufraeumen=True)
        self.assertNotIn(".htaccess", ftp.dateien)

    def test_gegenproben(self):
        for schlecht in ("../x", "/etc/passwd", "a/../../b", ""):
            with self.assertRaises(ValueError):
                wh._sicher(schlecht)
        env = Path(self.tmp.name) / ".env"
        env.write_text("HSVINSIDE_FTP_HOST=h\nHSVINSIDE_FTP_USER=u\nANDERES=geheim\n")
        with self.assertRaises(SystemExit):
            wh.zugang(env)                                                        # Passwort fehlt
        env.write_text("HSVINSIDE_FTP_HOST=h\nHSVINSIDE_FTP_USER=u\nHSVINSIDE_FTP_PASSWORT='p w'\nANDERES=geheim\n")
        z = wh.zugang(env)
        self.assertEqual((z["HSVINSIDE_FTP_PASSWORT"], z["HSVINSIDE_FTP_ORDNER"], "ANDERES" in z), ("p w", "/", False))


if __name__ == "__main__":
    unittest.main()
