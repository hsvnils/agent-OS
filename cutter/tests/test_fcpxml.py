"""CUTTER_AUSBAU C6: FCPXML fuer Resolve Free (CEO-Go 2026-12-03). Zeiten auf Bildgrenzen, Pfade fuer Windows,
Ueberblendung nur beim Spielwechsel, Zoom-Keyframes, Lautstaerke, Marken; gueltiges XML."""
from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET
from fractions import Fraction

from cutter import fcpxml as fx

Q = {"fps": Fraction(30), "breite": 1920, "hoehe": 1080, "dauer": 20.0, "ton": True, "hz": 48000, "kanaele": 2}
Q60 = dict(Q, fps=Fraction(60000, 1001))


def _seg():
    return [{"pfad": "/mnt/nas-clips/D/HSV vs FCB/a b.mov", "start": 1.0, "dauer": 4.6, "spiel": "HSV vs FCB", "zoom": True, "pegel_db": -5.4},
            {"pfad": "/mnt/nas-clips/D/HSV vs FCB/c.mov", "start": 2.0, "dauer": 4.6, "spiel": "HSV vs FCB", "zoom": True, "pegel_db": 3.0},
            {"pfad": "/mnt/nas-clips/D/SVW vs HSV/Köln ü.mov", "start": 0.5, "dauer": 3.0, "spiel": "SVW vs HSV", "zoom": False}]


def _xml(seg=None):
    seg = seg or _seg()
    quellen = {s["pfad"]: (Q60 if "Köln" in s["pfad"] else Q) for s in seg}
    text = fx.bauen(seg, name="Test", quellen=quellen)
    return text, ET.fromstring(text.split("\n", 2)[2])


class Zeiten(unittest.TestCase):
    def test_auf_bildgrenzen(self):
        self.assertEqual(fx.zeit(2.5), "5/2s")
        self.assertEqual(fx.zeit(1.0), "1s")
        self.assertEqual(fx.zeit(0.35), "1/3s")                         # 10,5 Bilder -> 10 Bilder (gerade Rundung)
        t = Fraction(fx.zeit(1.234, Fraction(60000, 1001)).rstrip("s"))
        self.assertEqual((t * Fraction(60000, 1001)).denominator, 1)   # ganze Bilder auch bei 59,94


class Pfade(unittest.TestCase):
    def test_windows_adresse(self):
        self.assertEqual(fx.src_url("/mnt/nas-clips/Dropbox-Medien/HSV vs Köln/a b.mov"),
                         "file://192.168.178.129/SocialMediaTeam/Dropbox-Medien/HSV%20vs%20K%C3%B6ln/a%20b.mov")
        self.assertEqual(fx.src_url("/mnt/c/Users/Nils/x.mov", {"/mnt/c": "file:///C:", "/mnt": "file://falsch"}),
                         "file:///C:/Users/Nils/x.mov")                  # laengste Zuordnung gewinnt
        self.assertEqual(fx.src_url("/mnt/nas-clipsX/a.mov"), "file:///mnt/nas-clipsX/a.mov")   # kein Teilwort-Treffer


class Bauen(unittest.TestCase):
    def test_struktur(self):
        _, r = _xml()
        self.assertEqual(r.get("version"), "1.9")
        clips = r.findall(".//spine/asset-clip")
        self.assertEqual([c.get("offset") for c in clips], ["0s", "23/5s", "46/5s"])
        self.assertEqual(r.find(".//sequence").get("duration"), "61/5s")
        self.assertEqual(len(r.findall(".//asset")), 3)
        self.assertTrue(all(c.find("adjust-conform").get("type") == "fill" for c in clips))

    def test_uebergang_nur_beim_spielwechsel(self):
        _, r = _xml()
        tr = r.findall(".//spine/transition")
        self.assertEqual(len(tr), 1)
        self.assertEqual(tr[0].get("offset"), fx.zeit(9.2 - fx.UEBERGANG_S / 2))
        kinder = list(r.find(".//spine"))
        self.assertEqual([k.tag for k in kinder], ["asset-clip", "asset-clip", "transition", "asset-clip"])

    def test_zoom_pegel_marken(self):
        _, r = _xml()
        c1, c2, c3 = r.findall(".//spine/asset-clip")
        k = c1.findall(".//keyframe")
        self.assertEqual([x.get("value") for x in k], ["1.0 1.0", "1.12 1.12"])
        self.assertEqual([x.get("time") for x in k], ["1s", "28/5s"])        # Quellzeit Start .. Start+Dauer
        self.assertIsNone(c3.find(".//keyframe"))
        self.assertEqual([c.find("adjust-volume").get("amount") if c.find("adjust-volume") is not None else None
                          for c in (c1, c2, c3)], ["-5.4dB", "+3.0dB", None])
        self.assertEqual([m.get("value") for m in r.findall(".//marker")], ["HSV vs FCB", "SVW vs HSV"])

    def test_sonderzeichen_im_namen(self):
        seg = _seg()
        seg[0]["pfad"] = '/mnt/nas-clips/D/HSV vs FCB/"Tor" & <Jubel>.mov'
        text, r = _xml(seg)
        self.assertEqual(r.findall(".//asset-clip")[0].get("name"), '"Tor" & <Jubel>.mov')


class AusMetadata(unittest.TestCase):
    def test_reihenfolge_spiel_und_pegel(self):
        meta = {"verwendete_clips": ["/s/HSV vs FCB/a.mov", "/s/SVW vs HSV/b_x.mov"],
                "schnitt": {"details": [{"datei": "001_b_x.mov", "typ": "broll", "ausschnitt": "2.0-6.6s"},
                                        {"datei": "000_a.mov", "typ": "sprache", "ausschnitt": "0.5-3.0s"},
                                        {"datei": "009_fehlt.mov", "typ": "broll", "ausschnitt": "0-1s"}],
                            "ton": [{"datei": "001_b_x.mov", "korrektur_db": -4.1}]}}
        seg = fx.aus_metadata(meta)
        self.assertEqual([(s["pfad"], s["spiel"], s["zoom"], s["pegel_db"]) for s in seg],
                         [("/s/SVW vs HSV/b_x.mov", "SVW vs HSV", True, -4.1), ("/s/HSV vs FCB/a.mov", "HSV vs FCB", False, None)])
        self.assertAlmostEqual(seg[0]["dauer"], 4.6)
