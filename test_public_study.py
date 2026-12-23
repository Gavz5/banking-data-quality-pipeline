import unittest
import json
from pathlib import Path
import public_study

class PublicStudyTests(unittest.TestCase):
    def test_case_invariants(self):
        r=public_study.run()
        self.assertEqual((r["input_rows"], r["accepted"], r["quarantined"]), (500,491,9))
        self.assertEqual(r["accepted"]+r["quarantined"], r["input_rows"])
        self.assertTrue(r["identical_batch_replay_blocked"])
        self.assertEqual(r["canonical_rows_after_replay"], r["accepted"])
    def test_published_output_reproducible(self):
        expected=json.loads(Path(__file__).with_name("public_results.json").read_text())
        self.assertEqual(public_study.run(),expected)

if __name__ == "__main__":
    unittest.main()
