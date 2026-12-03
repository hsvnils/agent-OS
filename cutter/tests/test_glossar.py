"""Whisper-Glossar (CEO 2026-12-03): Namen als Hinweis an die Transkription, bekannte Hoerfehler danach ersetzt."""
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from cutter import glossar as gl
from cutter import transkription as tr

G = {"begriffe": ["Hanserautisch", "Robert Glatzel", "Ransford Königsdörffer"],
     "ersetzen": {"Hanser Autisch": "Hanserautisch", "Glatzl": "Glatzel", "Königsdörfer": "Königsdörffer"}}


class TestGlossar(unittest.TestCase):
    def test_korrigieren_ganze_woerter(self):
        self.assertEqual(gl.korrigieren("Tor durch glatzl, hanser  autisch jubelt", G), "Tor durch Glatzel, Hanserautisch jubelt")
        self.assertEqual(gl.korrigieren("Königsdörfer flankt", G), "Königsdörffer flankt")
        self.assertEqual(gl.korrigieren("Königsdörffer flankt", G), "Königsdörffer flankt")   # richtig bleibt richtig
        self.assertEqual(gl.korrigieren("Glatzlhuber", G), "Glatzlhuber")                     # kein Teilwort

    def test_prompt_gekuerzt_auf_ganze_begriffe(self):
        self.assertEqual(gl.prompt(G), "Hanserautisch, Robert Glatzel, Ransford Königsdörffer.")
        lang = {"begriffe": [f"Spieler Nummer {i}" for i in range(200)]}
        p = gl.prompt(lang)
        self.assertLessEqual(len(p), gl.PROMPT_MAX)
        self.assertTrue(p.endswith("."))
        self.assertTrue(p[:-1].split(", ")[-1].startswith("Spieler Nummer"))
        self.assertEqual(gl.prompt({"begriffe": []}), "")

    def test_laden_und_kaputte_datei(self):
        with tempfile.TemporaryDirectory() as d:
            ok, kaputt = Path(d) / "g.json", Path(d) / "k.json"
            ok.write_text(json.dumps({"begriffe": ["HSV", "HSV", " "], "ersetzen": {"a": "b"}}), encoding="utf-8")
            kaputt.write_text("{kein json", encoding="utf-8")
            self.assertEqual(gl.laden(ok), {"begriffe": ["HSV"], "ersetzen": {"a": "b"}})
            self.assertEqual(gl.laden(kaputt), {"begriffe": [], "ersetzen": {}})
            self.assertEqual(gl.laden(Path(d) / "fehlt.json"), {"begriffe": [], "ersetzen": {}})

    def test_repo_glossar_gueltig(self):
        g = gl.laden(gl.STANDARD)
        self.assertIn("Hanserautisch", g["begriffe"])
        self.assertTrue(gl.prompt(g))
        for falsch, richtig in g["ersetzen"].items():
            self.assertEqual(gl.korrigieren(falsch, g), richtig)


class TestTranskriptionNutztGlossar(unittest.TestCase):
    def test_faster_whisper_bekommt_hinweis_und_text_wird_korrigiert(self):
        gesehen = {}

        class Modell:
            def __init__(self, *a, **k):
                pass

            def transcribe(self, pfad, **k):
                gesehen.update(k)
                return [types.SimpleNamespace(start=0.0, end=1.0, text=" Tor durch Glatzl ")], None

        fake = types.ModuleType("faster_whisper")
        fake.WhisperModel = Modell
        with mock.patch.dict(sys.modules, {"faster_whisper": fake}), \
                mock.patch.object(tr, "verfuegbar", return_value="faster-whisper"):
            seg = tr.transkribiere(Path("x.mp4"), glossar=G)
        self.assertEqual(gesehen["initial_prompt"], gl.prompt(G))
        self.assertEqual(seg, [{"start": 0.0, "ende": 1.0, "text": "Tor durch Glatzel"}])

    def test_whisper_cpp_bekommt_prompt(self):
        aufrufe = []
        with mock.patch.object(tr, "_wav16k", return_value=Path(tempfile.mkdtemp()) / "audio.wav"), \
                mock.patch.object(tr, "_whisper_cpp_binary", return_value="whisper-cli"), \
                mock.patch.object(tr, "_whisper_cpp_modell", return_value="m.bin"), \
                mock.patch.object(tr.subprocess, "run", side_effect=lambda cmd, **k: aufrufe.append(cmd)):
            tr._whisper_cpp(Path("x.mp4"), "de", "Hanserautisch.")
            tr._whisper_cpp(Path("x.mp4"), "de", "")
        self.assertEqual(aufrufe[0][-2:], ["--prompt", "Hanserautisch."])
        self.assertNotIn("--prompt", aufrufe[1])

    def test_whisper_cpp_threads_und_laerm(self):
        aufrufe = []
        tmp = Path(tempfile.mkdtemp())
        (tmp / "out.json").write_text(json.dumps({"transcription": [
            {"offsets": {"from": 0, "to": 900}, "text": " *Police* "},
            {"offsets": {"from": 900, "to": 2000}, "text": " Ja, das ist ein Tor. "},
            {"offsets": {"from": 2000, "to": 2500}, "text": "[Musik]"}]}), encoding="utf-8")
        with mock.patch.object(tr, "_wav16k", return_value=tmp / "audio.wav"), \
                mock.patch.object(tr, "_whisper_cpp_binary", return_value="whisper-cli"), \
                mock.patch.object(tr, "_whisper_cpp_modell", return_value="m.bin"), \
                mock.patch.object(tr.subprocess, "run", side_effect=lambda cmd, **k: aufrufe.append(cmd)):
            seg = tr._whisper_cpp(Path("x.mp4"), "de", "")
        self.assertEqual([x["text"] for x in seg], ["Ja, das ist ein Tor."])          # Laerm-Segmente fallen weg
        self.assertIn("-sns", aufrufe[0])
        self.assertEqual(aufrufe[0][aufrufe[0].index("-t") + 1], str(tr.THREADS))
        self.assertLessEqual(tr.THREADS, 8)

    def test_programm_suche(self):
        tmp = Path(tempfile.mkdtemp())
        prog = tmp / "whisper-cli"
        prog.write_text("#!/bin/sh\n")
        prog.chmod(0o755)
        with mock.patch.dict(os.environ, {"WHISPER_CPP_BIN": str(prog)}):
            self.assertEqual(tr._whisper_cpp_binary(), str(prog))                     # Umgebungsvariable zuerst
        eigen = tmp / "home" / "whisper.cpp" / "build" / "bin"
        eigen.mkdir(parents=True)
        (eigen / "whisper-cli").write_text("#!/bin/sh\n")
        (eigen / "whisper-cli").chmod(0o755)
        with mock.patch.dict(os.environ, {"WHISPER_CPP_BIN": ""}), mock.patch.object(tr.shutil, "which", return_value=None), \
                mock.patch.object(tr.Path, "home", return_value=tmp / "home"):
            self.assertEqual(tr._whisper_cpp_binary(), str(eigen / "whisper-cli"))   # eigener Bau ohne sudo
        with mock.patch.dict(os.environ, {"WHISPER_CPP_BIN": ""}), mock.patch.object(tr.shutil, "which", return_value=None), \
                mock.patch.object(tr.Path, "home", return_value=tmp / "leer"):
            self.assertEqual(tr._whisper_cpp_binary(), "")

    def test_ohne_weg_leer(self):
        with mock.patch.object(tr, "verfuegbar", return_value=""):
            self.assertEqual(tr.transkribiere(Path("x.mp4"), glossar=G), [])


if __name__ == "__main__":
    unittest.main()
