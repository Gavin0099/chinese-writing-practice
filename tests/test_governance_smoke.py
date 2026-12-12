"""Regression coverage for runtime smoke isolation from a live session."""

import importlib.util
import os
from pathlib import Path
import shutil
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "ai-governance-framework"
spec = importlib.util.spec_from_file_location("check_governance", ROOT / "scripts/check_governance.py")
check_governance = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_governance)


class RuntimeSmokeIsolationTest(unittest.TestCase):
    def run_case(self, invalid_manifest: bool) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            shutil.copyfile(ROOT / "PLAN.md", repo / "PLAN.md")
            (repo / ".governance").mkdir()
            shutil.copyfile(ROOT / ".governance/version_manifest.yaml", repo / ".governance/version_manifest.yaml")
            shutil.copyfile(ROOT / "contract.yaml", repo / "contract.yaml")
            shutil.copytree(ROOT / "governance/rules", repo / "governance/rules")
            (repo / "governance/validators").mkdir(parents=True)
            shutil.copyfile(ROOT / "governance/validators/curriculum_publication.py",
                            repo / "governance/validators/curriculum_publication.py")
            if invalid_manifest:
                (repo / ".governance/version_manifest.yaml").write_text("invalid: [", encoding="utf-8")
            runtime = repo / "artifacts/runtime"
            runtime.mkdir(parents=True)
            marker = runtime / ".current-session-id"
            marker.write_bytes(b'{"session_id":"2026-12-13-01","written_at":"2026-12-13T00:00:00Z"}\n')
            receipt = runtime / "existing-receipt.json"
            receipt.write_bytes(b'{"original": true}\n')
            before_paths = {p.relative_to(runtime) for p in runtime.rglob("*")}
            before = {p.relative_to(runtime): p.read_bytes() for p in runtime.rglob("*") if p.is_file()}
            env = {**os.environ, "PYTHONPATH": str(FRAMEWORK), "PYTHONUTF8": "1",
                   "AI_GOVERNANCE_NO_LEDGER_WRITE": "1"}
            self.assertEqual(check_governance.run_runtime_smoke(repo, env), not invalid_manifest)
            after = {p.relative_to(runtime): p.read_bytes() for p in runtime.rglob("*") if p.is_file()}
            self.assertEqual(after, before)
            self.assertEqual({p.relative_to(runtime) for p in runtime.rglob("*")}, before_paths)

    def test_success_preserves_live_runtime(self):
        self.run_case(False)

    def test_failure_preserves_live_runtime(self):
        self.run_case(True)


if __name__ == "__main__":
    unittest.main()
