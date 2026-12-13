"""Synthetic path tests for the registered D-04 publication advisory."""

import contextlib
import importlib.util
import io
from pathlib import Path
import sys
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
FRAMEWORK = REPO / "ai-governance-framework"
sys.path.insert(0, str(FRAMEWORK))
from governance_tools.domain_contract_loader import load_domain_contract
from governance_tools.domain_validator_loader import build_domain_validation_payload, run_domain_validators


def validate(paths):
    contract_path = REPO / "contract.yaml"
    contract = load_domain_contract(contract_path, skip_document_content=True)
    payload = build_domain_validation_payload(
        response_text="", checks={}, fields={}, resolved_rules=["common"],
        domain_contract=contract, contract_file=contract_path,
    )
    payload["changed_files"] = paths
    results = run_domain_validators(contract_file=contract_path, payload=payload, active_rule_ids=["common"])
    return next(result for result in results if result["name"] == "curriculum_publication")


class CurriculumPublicationTests(unittest.TestCase):
    def test_synthetic_and_nearby_paths_pass(self):
        paths = ["fixtures/synthetic-115.json", "data/curriculum-113.json",
                 "artifacts/runtime/curriculum-115-backup/example.json",
                 "artifacts/runtime/other/curriculum-115/example.json",
                 "fixtures/sinica-20260723.xlsx.example"]
        self.assertTrue(validate(paths)["ok"])

    def test_private_directory_and_moved_workbook_fail(self):
        paths = [r"ARTIFACTS\runtime\curriculum-115\synthetic.json",
                 "anywhere/SINICA-20260723.XLSX"]
        result = validate(paths)
        self.assertFalse(result["ok"])
        self.assertEqual(len(result["violations"]), 2)

    def test_normalized_path_and_component_boundaries(self):
        self.assertFalse(validate(["artifacts/runtime/x/../curriculum-115/synthetic.json"])["ok"])
        self.assertTrue(validate(["artifacts/runtime/curriculum-115/../public/synthetic.json"])["ok"])
        self.assertFalse(validate(["artifacts/runtime/curriculum-115"])["ok"])

    def test_missing_path_input_fails(self):
        self.assertFalse(validate(None)["ok"])

    def test_ci_entrypoint_handles_nul_separated_paths(self):
        spec = importlib.util.spec_from_file_location("check_governance", REPO / "scripts/check_governance.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with mock.patch.object(module.subprocess, "check_output", return_value=(
                b"fixtures/valid\nname.json\0artifacts/runtime/curriculum-115/synthetic.json\0")) as git:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertFalse(module.check_curriculum_paths(REPO, FRAMEWORK))
            self.assertEqual(git.call_args.args[0], ["git", "ls-files", "--cached", "-z"])
        with mock.patch.object(module.subprocess, "check_output", return_value=b"fixtures/valid\nname.json\0"):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertTrue(module.check_curriculum_paths(REPO, FRAMEWORK))


if __name__ == "__main__":
    unittest.main()
