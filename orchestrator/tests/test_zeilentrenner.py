"""BF-130 (2026-12-11): Ein Instagram-Text mit U+2028 (Zeilentrenner) liess `splitlines()` die JSONL-Zeile zerschneiden ->
JSONDecodeError in jedem Social-Lauf (Facebook, Instagram, YouTube, Stories) seit 10.12. Nur „\\n“ trennt Datensaetze."""
import json
import tempfile
import unittest
from pathlib import Path

from orchestrator.core import meta_zahlen as mz
from orchestrator.core.ofc_nachrichten import NachrichtenStore
from orchestrator.core.reichweite import Reichweite

TEXT = "Erste Zeile\u2028zweite Zeile\u2029dritte\x85vierte\x0bfuenfte\x0csechste\x1cende"


class TestZeilentrenner(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

    def test_meta_texte(self):
        m = mz.MetaZahlen(self.d / "log.jsonl")
        m.texte_eintragen([{"plattform": "instagram", "id": "1", "text": TEXT}, {"plattform": "instagram", "id": "2", "text": "b"}])
        t = m.texte()
        self.assertEqual(t["instagram|1"]["text"], TEXT)
        self.assertEqual(t["instagram|2"]["text"], "b")

    def test_meta_staende(self):
        m = mz.MetaZahlen(self.d / "log.jsonl")
        (self.d / "beitraege").mkdir()
        (self.d / "beitraege" / "2026-12.jsonl").write_text(
            json.dumps({"typ": "beitrag", "plattform": "instagram", "id": "9", "text": TEXT}, ensure_ascii=False) + "\n", encoding="utf-8")
        self.assertEqual([e["text"] for e in m.staende("instagram")], [TEXT])

    def test_nachrichten(self):
        ns = NachrichtenStore(self.d)
        ns.erfassen({"id": "a", "text": TEXT})
        ns.erfassen({"id": "b", "text": "x"})
        self.assertEqual([n["text"] for n in ns.alle()], [TEXT, "x"])

    def test_reichweite(self):
        p = self.d / "rw.jsonl"
        p.write_text(json.dumps({"typ": "x", "notiz": TEXT}, ensure_ascii=False) + "\n", encoding="utf-8")
        self.assertEqual(Reichweite(p)._ereignisse()[0]["notiz"], TEXT)


if __name__ == "__main__":
    unittest.main()
