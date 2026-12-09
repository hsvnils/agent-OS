"""BETRIEB_ROADMAP Etappe 3 (CEO-Go 2026-09-29): Waechter auf dem MACO470 meldet stille Ausfaelle von LUNA-OS, Bot,
Telegram-Zustellung und Backup -- erst nach zwei Laeufen, einmal, mit Erinnerung je 24 h und „wieder in Ordnung“."""
import json
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from orchestrator.core.betriebswaechter import (backup_info, befunde, entscheiden, herzschlag_schreiben, status)

JETZT = datetime(2026, 9, 30, 12, 0)


class TestStatus(unittest.TestCase):
    def test_1_herzschlag_und_outbox(self):
        d = Path(tempfile.mkdtemp())
        t = JETZT.timestamp()
        herzschlag_schreiben(d / "hs.json", t - 10 * 60)
        log = d / "n.jsonl"
        log.write_text("\n".join(json.dumps(e) for e in (
            {"ts": (JETZT - timedelta(minutes=50)).isoformat(), "id": "N1", "typ": "queued"},
            {"ts": (JETZT - timedelta(minutes=49)).isoformat(), "id": "N1", "typ": "sent"},
            {"ts": (JETZT - timedelta(minutes=40)).isoformat(), "id": "N2", "typ": "queued"},
            {"ts": (JETZT - timedelta(minutes=5)).isoformat(), "id": "N3", "typ": "queued"})) + "\nkaputt\n")
        self.assertEqual(status(d / "hs.json", log, jetzt=t),
                         {"bot_alter_min": 10.0, "unzugestellt": 2, "aelteste_unzugestellt_min": 40.0, "social_alter_h": None,
                          "stories_alter_h": None})
        self.assertEqual(status(d / "fehlt.json", d / "fehlt.jsonl", jetzt=t),
                         {"bot_alter_min": None, "unzugestellt": 0, "aelteste_unzugestellt_min": None, "social_alter_h": None,
                          "stories_alter_h": None})

    def test_1b_briefing_meldung_kein_fehlalarm(self):
        """BF-52: eine nachts eingereihte Briefing-Meldung haengt erst, wenn sie nach dem Morgen-Briefing (08:00)
        noch nicht zugestellt ist -- im Container (UTC) wie lokal."""
        import os
        import time as _time
        for tz in ("UTC", "Europe/Berlin"):
            alt = os.environ.get("TZ")
            os.environ["TZ"] = tz
            _time.tzset()
            try:
                from zoneinfo import ZoneInfo
                nacht = datetime(2026, 10, 2, 3, 23, tzinfo=ZoneInfo("Europe/Berlin")).astimezone().replace(tzinfo=None)
                d = Path(tempfile.mkdtemp())
                log = d / "n.jsonl"
                log.write_text(json.dumps({"ts": nacht.isoformat(), "id": "B1", "typ": "queued", "nach_briefing": True}) + "\n")
                frueh = datetime(2026, 10, 2, 7, 13, tzinfo=ZoneInfo("Europe/Berlin")).timestamp()
                spaet = datetime(2026, 10, 2, 8, 40, tzinfo=ZoneInfo("Europe/Berlin")).timestamp()
                r = status(d / "x.json", log, jetzt=frueh)
                self.assertEqual((r["unzugestellt"], r["aelteste_unzugestellt_min"]), (0, None), tz)
                r = status(d / "x.json", log, jetzt=spaet)
                self.assertEqual((r["unzugestellt"], r["aelteste_unzugestellt_min"]), (1, 40.0), tz)
            finally:
                if alt is None:
                    os.environ.pop("TZ", None)
                else:
                    os.environ["TZ"] = alt
                _time.tzset()

    def test_2_befunde(self):
        gut = {"bot_alter_min": 12, "aelteste_unzugestellt_min": None}
        self.assertEqual(befunde(gut, {"ok": True, "alter_h": 9}), [])
        self.assertEqual(befunde(None, None), ["luna_os"])
        self.assertEqual(befunde({"bot_alter_min": 50, "aelteste_unzugestellt_min": 31}, {"ok": True, "alter_h": 27}),
                         ["bot_stumm", "zustellung", "backup"])
        self.assertEqual(befunde({"bot_alter_min": None}, {"ok": False, "alter_h": 2}), ["bot_stumm", "backup"])

    def test_3_backup_aus_systemctl(self):
        self.assertEqual(backup_info("Result=success\nExecMainExitTimestamp=Wed 2026-09-30 03:20:42 CEST\n", JETZT),
                         {"ok": True, "alter_h": 8.7})
        self.assertEqual(backup_info("Result=exit-code\nExecMainExitTimestamp=Wed 2026-09-30 03:20:42 CEST", JETZT)["ok"],
                         False)
        self.assertEqual(backup_info("Result=success\nExecMainExitTimestamp=n/a", JETZT), {"ok": False, "alter_h": None})
        self.assertIsNone(backup_info("", JETZT))
        # BF-128: nach Neustart leerer Zeitstempel -> letzter Lauf des Zeitplans zaehlt (kein Fehlalarm)
        nach_neustart = "Result=success\nExecMainExitTimestamp=\n\nLastTriggerUSec=Wed 2026-09-30 03:20:51 CEST\n"
        self.assertEqual(backup_info(nach_neustart, JETZT), {"ok": True, "alter_h": 8.7})
        self.assertEqual(backup_info("Result=success\nExecMainExitTimestamp=\n", JETZT), {"ok": False, "alter_h": None})
        self.assertEqual(backup_info("Result=success\nExecMainExitTimestamp=\nLastTriggerUSec=Mon 2026-09-28 03:20:51 CEST", JETZT)["alter_h"],
                         56.7)                                                         # alter Zeitplan-Lauf -> zu alt


class TestMelden(unittest.TestCase):
    def test_zwei_laeufe_einmal_erinnern_entwarnen(self):
        m, z = entscheiden(["bot_stumm"], {}, JETZT)                                  # Lauf 1: nur vormerken
        self.assertEqual(m, [])
        m, z = entscheiden(["bot_stumm"], z, JETZT + timedelta(minutes=15))           # Lauf 2: Alarm
        self.assertEqual(len(m), 1)
        self.assertIn("Telegram-Bot", m[0])
        self.assertIn("seit 30.09. 12:00", m[0])
        m, z = entscheiden(["bot_stumm"], z, JETZT + timedelta(hours=5))              # bleibt: kein Spam
        self.assertEqual(m, [])
        m, z = entscheiden(["bot_stumm"], z, JETZT + timedelta(hours=24, minutes=20))  # Erinnerung
        self.assertTrue(m[0].startswith("⏰ Weiterhin"))
        m, z = entscheiden([], z, JETZT + timedelta(hours=25))                        # Entwarnung
        self.assertEqual(m, ["✅ Wieder in Ordnung: Der Telegram-Bot auf der NAS meldet sich wieder."])
        self.assertEqual(z, {})

    def test_neustart_blip_bleibt_still(self):
        m, z = entscheiden(["luna_os"], {}, JETZT)
        m2, z2 = entscheiden([], z, JETZT + timedelta(minutes=15))
        self.assertEqual((m, m2, z2), ([], [], {}))


class TestApi(unittest.TestCase):
    def test_status_endpunkt(self):
        from fastapi.testclient import TestClient
        from orchestrator.channels.web.app import app
        r = TestClient(app).get("/api/betrieb/status")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(set(r.json()), {"bot_alter_min", "unzugestellt", "aelteste_unzugestellt_min",
                                         "social_alter_h", "stories_alter_h"})   # SOCIAL_ZAHLEN_NETZ N3/N4


if __name__ == "__main__":
    unittest.main()


class TestLaufwerk(unittest.TestCase):
    """BF-127 (CEO 2026-12-09): Clip-Laufwerk eingehaengt und lesbar; haengender Zugriff wird abgebrochen, nicht abgewartet."""
    MOUNTS = "//192.168.178.129/SocialMediaTeam /mnt/nas-clips cifs rw 0 0\nC:\\ /mnt/c 9p rw 0 0\n"

    def test_1_eingehaengt(self):
        from orchestrator.core.betriebswaechter import eingehaengt
        self.assertTrue(eingehaengt("/mnt/nas-clips", self.MOUNTS))
        self.assertFalse(eingehaengt("/mnt/nas-clips", "C:\\ /mnt/c 9p rw 0 0\n"))
        self.assertFalse(eingehaengt("/mnt/nas", self.MOUNTS))                       # kein Teilstring-Treffer

    def test_2_status(self):
        import subprocess
        import tempfile
        from orchestrator.core.betriebswaechter import laufwerk_status
        d = tempfile.mkdtemp()
        (Path(d) / "HSV vs X").mkdir()
        self.assertEqual(laufwerk_status(d, mounts=f"x {d} cifs rw 0 0\n"), {"eingehaengt": True, "lesbar": True})
        self.assertEqual(laufwerk_status(d, mounts=""), {"eingehaengt": False, "lesbar": False})
        leer = tempfile.mkdtemp()                                                      # eingehaengt, aber leer = nicht lesbar
        self.assertFalse(laufwerk_status(leer, mounts=f"x {leer} cifs rw 0 0\n")["lesbar"])
        getoetet = []

        class Haengt:
            stdout = None
            def wait(self, timeout=None): raise subprocess.TimeoutExpired("ls", timeout)
            def kill(self): getoetet.append(True)
        t0 = time.time()
        r = laufwerk_status(d, mounts=f"x {d} cifs rw 0 0\n", sekunden=0.1, popen=lambda *a, **k: Haengt())
        self.assertEqual((r["lesbar"], r.get("haengt"), getoetet), (False, True, [True]))
        self.assertLess(time.time() - t0, 2)                                           # nie warten, bis es antwortet

    def test_3_befund_und_meldung(self):
        gut = {"bot_alter_min": 12, "aelteste_unzugestellt_min": None}
        self.assertEqual(befunde(gut, None, {"eingehaengt": True, "lesbar": True}), [])
        self.assertEqual(befunde(gut, None, {"eingehaengt": True, "lesbar": False}), ["laufwerk"])
        self.assertEqual(befunde(gut, None, {"eingehaengt": False, "lesbar": False}), ["laufwerk"])
        self.assertEqual(befunde(gut, None, None), [])                                  # nicht geprueft -> kein Alarm
        m, z = entscheiden(["laufwerk"], {}, JETZT)
        m, z = entscheiden(["laufwerk"], z, JETZT + timedelta(minutes=15))
        self.assertIn("Clip-Laufwerk /mnt/nas-clips", m[0])
        self.assertIn("MACO470 neu starten", m[0])
        m, z = entscheiden([], z, JETZT + timedelta(minutes=30))
        self.assertEqual(m, ["✅ Wieder in Ordnung: Das Clip-Laufwerk /mnt/nas-clips antwortet wieder."])
