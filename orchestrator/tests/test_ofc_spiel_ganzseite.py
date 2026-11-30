"""Ganzseite Spiel (CEO 2026-11-30): spiel_detail liefert das Mail-Protokoll des Spiels -- neueste zuerst, nur dieses
Spiel, ohne Adresse, ohne Mailtext/Kommentar."""
import unittest

from orchestrator.core.ofc_store import spiel_detail
from orchestrator.tests.test_ofc_tv4 import _Basis

SP = "HSV vs FCB"


class TestMails(_Basis):
    def test_protokoll_ohne_adresse(self):
        self.st.erfassen("ofc_mail", {"id": "M-1", "art": "zahlungsbitte", "spiel": SP, "nummer": "1004", "tickets": ["262236181415-1"],
                                      "an": "a…@example.org", "test": False, "status": "gesendet", "message_id": "<x@y>"})
        self.st.erfassen("ofc_mail", {"id": "M-2", "art": "tickets", "spiel": SP, "nummer": "1004", "tickets": ["262236181415-1", "262236181415-2"],
                                      "an": "a…@example.org", "test": False, "auto": True, "status": "gesendet", "kommentar": "geheim"})
        self.st.erfassen("ofc_mail", {"id": "M-3", "art": "tickets", "spiel": "Anderes Spiel", "nummer": "1004", "tickets": [], "status": "gesendet"})
        m = spiel_detail(self.st, SP)["mails"]
        self.assertEqual([(x["art"], x["karten"], x["auto"]) for x in m], [("tickets", 2, True), ("zahlungsbitte", 1, None)])
        for x in m:
            self.assertFalse({"an", "message_id", "kommentar", "tickets", "hinweis"} & set(x), x)

    def test_leer(self):
        self.assertEqual(spiel_detail(self.st, SP)["mails"], [])


if __name__ == "__main__":
    unittest.main()
