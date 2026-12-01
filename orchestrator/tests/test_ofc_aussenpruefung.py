"""MP6 Teil C: Pruefskript von aussen -- erkennt fehlende Header, offene LUNA-Pfade, fehlende Weiterleitungen (mit
gespieltem Abruf, keine echte Verbindung)."""
import importlib.util
import unittest
from pathlib import Path

_s = importlib.util.spec_from_file_location("ap", Path(__file__).resolve().parents[2] / "scripts" / "ofc_aussenpruefung.py")
ap = importlib.util.module_from_spec(_s)
_s.loader.exec_module(ap)
H = {k.lower(): "x" for k in ap.HEADER_PFLICHT}


def gut(url):
    if url.startswith("http://"):
        return 301, {"location": url.replace("http://", "https://")}
    if "://www." in url:
        return 301, {"location": "https://hsvinside.de/"}
    if url.startswith(ap.PORTAL):
        p = url[len(ap.PORTAL):]
        if p.startswith("/mein"):
            return 303, {"location": "/anmelden"}
        return (200, H) if p == "/" else (404, {})
    p = url[len(ap.WEBSITE):]
    return (403, {}) if p == "/assets/" else (200, H)


class TestAussen(unittest.TestCase):
    def test_alles_gut(self):
        self.assertTrue(all(ok for ok, _ in ap.pruefen(hole=gut)))

    def test_gegenproben(self):
        def schlecht(url):
            code, h = gut(url)
            if url == ap.PORTAL + "/api/ofc/uebersicht":
                return 200, {}
            if url == ap.WEBSITE + "/":
                return 200, {k: v for k, v in H.items() if k != "strict-transport-security"}
            return code, h
        fehler = [t for ok, t in ap.pruefen(hole=schlecht) if not ok]
        self.assertEqual(len(fehler), 2)
        self.assertTrue(any("/api/ofc/uebersicht" in t for t in fehler))
        self.assertTrue(any("Strict-Transport-Security" in t for t in fehler))


if __name__ == "__main__":
    unittest.main()
