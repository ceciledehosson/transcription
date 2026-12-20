"""Tests sans audio réel, GPU, jeton ni dépendances externes."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

from batch import transcribe_batch as tb


class FakeEngine:
    def __init__(self):
        self.calls = []
        self.fail_names = set()

    def transcribe(self, audio):
        self.calls.append(audio.name)
        if audio.name in self.fail_names:
            raise RuntimeError("échec simulé")
        return {"language":"fr", "duration":4.5, "diarized":True,
                "segments":[
                    {"start":0.0,"end":1.2,"speaker":"SPEAKER_00","text":"Absorbance"},
                    {"start":1.2,"end":2.5,"speaker":"SPEAKER_01","text":"Concentration"},
                    {"start":2.5,"end":3.0,"text":"Voilà"},
                ]}


class TestBatch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.audio = self.root / "audio"
        self.audio.mkdir()
        (self.audio/"C1").mkdir()
        (self.audio/"C2").mkdir()
        (self.audio/"C1"/"B01.wav").write_bytes(b"synthetic A")
        (self.audio/"C2"/"B01.wav").write_bytes(b"synthetic B")
        (self.audio/"notes.txt").write_text("non audio")
        self.output = self.root / "outputs"
        self.entries = tb.collect_audio(self.audio)
        self.config = {"model":"small", "diarize": True}
        self.fake = FakeEngine()
        self.count_factory = 0

    def factory(self, config):
        self.count_factory += 1
        return self.fake

    def run_dir(self):
        return self.output / ("run_"+tb.stable_hash(self.config)[:16])

    def run_batch(self, force=False):
        return tb.run_batch(self.entries, self.output, self.config, self.factory, force)

    def test_inventory_and_paths(self):
        self.assertEqual(len(self.entries),2)
        self.assertEqual({name.as_posix() for _,name in self.entries},{"C1/B01.wav","C2/B01.wav"})

    def test_export_reprise_and_single_load(self):
        self.assertEqual(self.run_batch(),{"total":2,"done":2,"skipped":0,"failed":0})
        self.assertEqual(self.count_factory,1)
        folder = self.run_dir()/"C1"/"B01.wav"
        self.assertTrue((folder/"termine.json").exists())
        with (folder/"segments.csv").open(encoding="utf-8-sig",newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([r["locuteur"] for r in rows],["Locuteur 1","Locuteur 2","Locuteur indéterminé"])
        self.assertEqual(rows[1]["debut_s"], "1.2")
        self.assertIn("00:00:01,200 --> 00:00:02,500",(folder/"sous_titres.srt").read_text())
        self.assertEqual(json.loads((folder/"segments.json").read_text())["source_file"],"C1/B01.wav")
        self.assertEqual(self.run_batch(),{"total":2,"done":0,"skipped":2,"failed":0})
        self.assertEqual(self.count_factory,1)  # pas de chargement du modèle si tout est vérifié

    def test_modified_input_or_output_recomputed(self):
        self.run_batch()
        (self.run_dir()/"C1"/"B01.wav"/"transcription.txt").write_text("corrompu")
        (self.audio/"C2"/"B01.wav").write_bytes(b"new content")
        self.assertEqual(self.run_batch()["done"],2)

    def test_missing_output_recomputed(self):
        self.run_batch()
        (self.run_dir()/"C1"/"B01.wav"/"segments.csv").unlink()
        counts = self.run_batch()
        self.assertEqual((counts["done"],counts["skipped"]),(1,1))

    def test_failure_no_completion_and_recover(self):
        self.fake.fail_names = {"B01.wav"}
        self.assertEqual(self.run_batch()["failed"],2)
        folder = self.run_dir()/"C1"/"B01.wav"
        self.assertTrue((folder/"erreur.json").exists())
        self.assertFalse((folder/"termine.json").exists())
        self.fake.fail_names.clear()
        self.assertEqual(self.run_batch()["done"],2)
        self.assertFalse((folder/"erreur.json").exists())

    def test_config_change_separate_run(self):
        self.run_batch()
        original = self.run_dir()
        self.config = {"model":"medium","diarize":True}
        self.assertEqual(self.run_batch()["done"],2)
        self.assertNotEqual(original,self.run_dir())
        self.assertTrue(original.exists())

    def test_non_diarized_empty_and_nonfinite(self):
        folder = self.root/"misc"
        folder.mkdir()
        result = {"segments":[{"start":None,"end":float("nan"),"text":"test"}],"diarized":False}
        tb.write_outputs(folder,result,Path("test.wav"))
        self.assertIsNone(json.loads((folder/"segments.json").read_text())["segments"][0]["end"])
        self.assertNotIn("Locuteur",(folder/"transcription.txt").read_text())
        self.assertEqual((folder/"sous_titres.srt").read_text(),"")
        tb.write_outputs(folder,{"segments":[],"diarized":False},Path("test.wav"))
        self.assertEqual((folder/"transcription.txt").read_text(),"")

    def test_dry_run_and_no_audio(self):
        self.assertEqual(tb.main([str(self.audio),"--dry-run"]),0)
        empty = self.root/"empty"
        empty.mkdir()
        self.assertEqual(tb.main([str(empty),"--dry-run"]),2)


class TestNotebooks(unittest.TestCase):
    def test_notebooks_parse_and_compile(self):
        for name in ("transcription_simple.ipynb", "transcription_lots.ipynb"):
            path = Path(__file__).resolve().parents[1]/"colab"/name
            content = json.loads(path.read_text())
            self.assertEqual(content["nbformat"],4)
            self.assertEqual(len({c["id"] for c in content["cells"]}),len(content["cells"]))
            for cell in content["cells"]:
                if cell["cell_type"] == "code":
                    compile("".join(cell["source"]), str(path), "exec")
                    self.assertEqual(cell["outputs"],[])
                    self.assertIsNone(cell["execution_count"])


if __name__ == "__main__":
    unittest.main()
