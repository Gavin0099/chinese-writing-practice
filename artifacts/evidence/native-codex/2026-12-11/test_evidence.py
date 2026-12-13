"""Negative controls run only on temporary copies of the acceptance evidence."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import importlib.util

DIR = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("cwp_native_evidence", DIR/"verify.py")
proof = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proof)

class NativeEvidenceTests(unittest.TestCase):
    def test_archived_evidence_passes_without_local_runtime(self):
        proof.verify(False)

    def verify_rejection(self, path, change, message):
        with tempfile.TemporaryDirectory() as temp:
            copy = Path(temp)/"archived"
            shutil.copytree(DIR, copy)
            target = copy/path
            data=json.loads(target.read_bytes())
            change(data)
            target.write_text(json.dumps(data,ensure_ascii=False), encoding="utf-8")
            with patch.object(proof, "HERE", copy), self.assertRaisesRegex(ValueError, message):
                proof.verify(False)

    def test_modified_candidate_does_not_qualify(self):
        self.verify_rejection("A/candidate.json",lambda j: j.update(work_summary="modified"),"candidate binding")

    def test_failure_of_blind_prompt_check_is_reported(self):
        self.verify_rejection("B/cli-observations.json",lambda j: j.update(answers_absent_from_start_prompt=False),"B read order")

    def test_invalid_manual_receipt_does_not_qualify(self):
        self.verify_rejection("B/receipt.json",lambda j: j.update(trigger_mode="unknown"),"native Stop")

if __name__=="__main__":
    unittest.main(verbosity=2)
