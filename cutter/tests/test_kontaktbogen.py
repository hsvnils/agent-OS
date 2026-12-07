"""CUTTER_ARBEITSWEISE W3 (CEO-Go 2026-12-07): Kontaktbogen je Reel -- Bild, Einreichen bei LUNA-OS, Telegram nach dem Video."""
import base64
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cutter import ereignisse as ev
from cutter import kontaktbogen as kb
from cutter import luna_bridge
from orchestrator.core import reel_telegram as rt
from orchestrator.core.reel_store import ReelStore


def _tab():
    st = [{"datei": "a", "start": 0, "quell_dauer": 3.0, "dauer": 3.0, "plan": {"bewegung": "push_in"}},
          {"datei": "b", "start": 0, "quell_dauer": 3.0, "dauer": 3.0, "plan": {"bewegung": "statisch", "effekt": "shake", "moment": 1.0}},
          {"datei": "c", "start": 0, "quell_dauer": 3.0, "dauer": 3.0, "plan": {}}]
    return ev.tabelle(st, ["hart", "weich"])


class TestZeilen(unittest.TestCase):
    def test_hook_schnitte_und_effekt(self):
        z = kb.zeilen(_tab())
        self.assertEqual([x["titel"].split(" ·")[0] for x in z], ["Einstieg (Hook)", "Schnitt 1", "Shake (Clip 2)", "Schnitt 2"])
        self.assertEqual(z[1]["zeiten"], [2.8, 3.0, 3.2])                         # kurz davor, auf, kurz danach
        self.assertEqual(z[3]["zeiten"], [5.45, 5.825, 6.2])                      # weich: Mitte der Ueberblendung
        self.assertIn("Bild 90", z[1]["titel"])
        self.assertIn("weich", z[3]["titel"])
        ende = _tab()["dauer_sek"]
        self.assertTrue(all(0 <= t < ende for x in z for t in x["zeiten"]))        # nie hinter dem letzten Bild

    def test_schnitt_kurz_vor_ende_wird_geklemmt(self):
        st = [{"datei": "a", "start": 0, "quell_dauer": 3.0, "dauer": 3.0, "plan": {}},
              {"datei": "b", "start": 0, "quell_dauer": 0.1, "dauer": 0.1, "plan": {}}]
        tab = ev.tabelle(st, ["hart"])
        nach = kb.zeilen(tab)[1]["zeiten"][2]
        self.assertLess(nach, tab["dauer_sek"])                                  # nicht hinter dem letzten Bild
        self.assertAlmostEqual(nach, tab["dauer_sek"] - 1 / 30, places=3)

    def test_begrenzt(self):
        st = [{"datei": str(i), "start": 0, "quell_dauer": 1.0, "dauer": 1.0, "plan": {}} for i in range(30)]
        self.assertEqual(len(kb.zeilen(ev.tabelle(st, ["hart"] * 29))), kb.MAX_ZEILEN)


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
class TestBild(unittest.TestCase):
    def test_jpeg_hochkant_unter_telegram_grenzen(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        v = d / "r.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=8.65",
                        "-c:v", "libx264", "-preset", "ultrafast", str(v)], check=True)
        r = kb.erstellen(v, _tab(), d / "bogen.jpg", titel="Test")
        self.assertTrue(r["ok"], r)
        from PIL import Image
        im = Image.open(d / "bogen.jpg")
        self.assertEqual(im.format, "JPEG")
        self.assertEqual(im.size, (r["breite"], r["hoehe"]))
        self.assertGreater(im.size[1], im.size[0])                                # hochkant fuers iPhone
        self.assertLessEqual(sum(im.size), 10000)                                 # Telegram sendPhoto
        self.assertEqual(r["zeilen"], 4)

    def test_fehler_bricht_nie(self):
        self.assertFalse(kb.erstellen("/gibt/es/nicht.mp4", {"kaputt": 1}, "/tmp/x.jpg")["ok"])


class TestEinreichenUndTelegram(unittest.TestCase):
    def test_bruecke_schickt_bogen_mit(self):
        d = Path(tempfile.mkdtemp())
        (d / "r.mp4").write_bytes(b"mp4")
        (d / "b.jpg").write_bytes(b"\xff\xd8\xffJPEG")
        br = luna_bridge.LunaBridge("http://x", "u", "p")
        with mock.patch.object(br, "_req", return_value={"ok": True}) as req:
            br.reel_einreichen(str(d / "r.mp4"), {"thema": "T"}, kontaktbogen=str(d / "b.jpg"))
        daten = req.call_args.kwargs["data"]
        self.assertEqual(base64.b64decode(daten["kontaktbogen_b64"]), b"\xff\xd8\xffJPEG")

    def test_luna_os_speichert_nur_jpeg(self):
        from fastapi.testclient import TestClient
        from orchestrator.channels.web import app as webapp
        d = Path(tempfile.mkdtemp())
        st = ReelStore(d / "log.jsonl")
        with mock.patch.object(webapp, "reel_store", st), mock.patch.object(webapp, "REEL_DIR", d), \
                mock.patch.object(webapp.notifications, "enqueue"):
            c = TestClient(webapp.app)
            vid = base64.b64encode(b"mp4").decode()
            r1 = c.post("/api/reel/einreichen", json={"thema": "T", "video_b64": vid,
                                                      "kontaktbogen_b64": base64.b64encode(b"\xff\xd8\xffJPEG").decode()}).json()
            r2 = c.post("/api/reel/einreichen", json={"thema": "T", "video_b64": vid,
                                                      "kontaktbogen_b64": base64.b64encode(b"<script>").decode()}).json()
        reels = {r["id"]: r for r in st.liste(limit=10)}
        self.assertEqual(Path(reels[r1["id"]]["kontaktbogen"]).read_bytes(), b"\xff\xd8\xffJPEG")
        self.assertFalse(reels[r2["id"]].get("kontaktbogen"))                     # kein JPEG -> nicht gespeichert

    def test_bogen_nach_dem_video_und_nur_dann(self):
        d = Path(tempfile.mkdtemp())
        st = ReelStore(d / "log.jsonl")
        (d / "v.mp4").write_bytes(b"mp4")
        (d / "b.jpg").write_bytes(b"\xff\xd8\xff")
        rid = st.einreichen(datum="2026-12-07", thema="T", caption="c", video=str(d / "v.mp4"), kontaktbogen=str(d / "b.jpg"))
        folge = []
        video_ok = lambda *a: folge.append("video") or {"ok": True, "result": {"message_id": 1}}
        bild = lambda tok, chat, pfad, text: folge.append(("bild", pfad.name)) or {"ok": True}
        self.assertEqual(rt.anbieten(st, "T", "1", senden=video_ok, bild_senden=bild), [rid])
        self.assertEqual(folge, ["video", ("bild", "b.jpg")])
        ev_bogen = [json.loads(z) for z in (d / "log.jsonl").read_text().splitlines() if '"telegram_bogen"' in z]
        self.assertEqual([(e["id"], e["ok"]) for e in ev_bogen], [(rid, True)])
        # Video scheitert -> kein Bogen
        rid2 = st.einreichen(datum="2026-12-07", thema="T", caption="c", video=str(d / "v.mp4"), kontaktbogen=str(d / "b.jpg"))
        folge.clear()
        rt.anbieten(st, "T", "1", senden=lambda *a: {"ok": False, "description": "x"}, bild_senden=bild)
        self.assertNotIn(("bild", "b.jpg"), folge)
        self.assertTrue(rid2)


if __name__ == "__main__":
    unittest.main()
