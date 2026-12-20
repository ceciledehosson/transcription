import json,tempfile,unittest
from pathlib import Path
from batch.compare_runs import write_report

class CompareTest(unittest.TestCase):
    def make(self,root,name,text,sha="same"):
        run=root/name; folder=run/"sample.wav"; folder.mkdir(parents=True)
        (run/"configuration.json").write_text(json.dumps({"vad":name=="a","batch_size":4}))
        (folder/"termine.json").write_text(json.dumps({"source_sha256":sha}))
        (folder/"segments.json").write_text(json.dumps({"duration":10,"segments":[{"text":text,"start":1,"end":5,"words":[]}]}))
        return folder/"segments.json"
    def test_comparison(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); a=self.make(root,"a","Bonjour monde"); b=self.make(root,"b","Bonjour à tous")
            report=root/"rapport.txt"
            summary=write_report(a,b,report)
            self.assertEqual(summary["matches"],1)
            self.assertIn("audio original",report.read_text())
            self.assertIn("monde",report.read_text())
    def test_different_sources(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); a=self.make(root,"a","Un"); b=self.make(root,"b","Deux","other")
            with self.assertRaises(ValueError):write_report(a,b,root/"rapport.txt")
