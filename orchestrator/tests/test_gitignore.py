"""BF-139: Git kennt keine Kommentare hinter einem Muster -- Datenordner duerfen nie ins (oeffentliche) Repo geraten."""
import re
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[2]


class TestGitignore(unittest.TestCase):
    def test_kein_kommentar_hinter_einem_muster(self):
        zeilen = (WURZEL / ".gitignore").read_text(encoding="utf-8").split("\n")
        self.assertEqual([z for z in zeilen if re.match(r"^[^#\s].*\s#", z)], [])
        for ordner in ("fanclub/", "todos/", "meta_zahlen/", "app_kennzahlen/", "regeln/", "gedaechtnis/", "wochenplan/", "mail_auftraege/"):
            self.assertIn(ordner, zeilen)


if __name__ == "__main__":
    unittest.main()
