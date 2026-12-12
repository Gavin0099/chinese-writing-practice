"""Run the pinned framework's adoption checks for this repository."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


def check_curriculum_paths(repo: Path, framework: Path) -> bool:
    """Check the index through the registered domain validator (not file contents)."""
    sys.path.insert(0, str(framework))
    from governance_tools.domain_contract_loader import load_domain_contract
    from governance_tools.domain_validator_loader import build_domain_validation_payload, run_domain_validators

    contract_path = repo / "contract.yaml"
    contract = load_domain_contract(contract_path, skip_document_content=True)
    raw = subprocess.check_output(["git", "ls-files", "--cached", "-z"], cwd=repo)
    paths = [os.fsdecode(path) for path in raw.split(b"\0") if path]
    payload = build_domain_validation_payload(
        response_text="", checks={}, fields={}, resolved_rules=["common"],
        domain_contract=contract, contract_file=contract_path,
    )
    payload["changed_files"] = paths
    results = run_domain_validators(contract_file=contract_path, payload=payload, active_rule_ids=["common"])
    selected = [item for item in results if item["name"] == "curriculum_publication"]
    if len(selected) != 1:
        print("curriculum_publication validator missing or duplicated", file=sys.stderr)
        return False
    result = selected[0]
    print(f"curriculum_publication: {result['evidence_summary']}")
    for message in result.get("violations", []) + result.get("errors", []):
        print(message, file=sys.stderr)
    return bool(result["ok"])


def run_runtime_smoke(repo: Path, env: dict[str, str]) -> bool:
    """Exercise the real contract without writing runtime state into the checkout."""
    failed = False
    with TemporaryDirectory(prefix="governance-runtime-smoke-") as directory:
        scratch = Path(directory)
        shutil.copyfile(repo / "PLAN.md", scratch / "PLAN.md")
        (scratch / ".governance").mkdir()
        shutil.copyfile(repo / ".governance/version_manifest.yaml", scratch / ".governance/version_manifest.yaml")
        for event in ("session_start", "pre_task", "post_task"):
            arguments = [
                "--harness", "codex", "--event-type", event,
                "--project-root", str(scratch), "--plan-path", str(scratch / "PLAN.md"),
                "--contract", str(repo / "contract.yaml"),
            ]
            print(f"\nruntime_hooks.smoke_test {' '.join(arguments)}", flush=True)
            result = subprocess.run(
                [sys.executable, "-m", "runtime_hooks.smoke_test", *arguments],
                cwd=scratch, env={**env, "PYTHONDONTWRITEBYTECODE": "1"}, check=False,
            )
            failed |= result.returncode != 0
    return not failed


def main() -> int:
    repo = Path(__file__).resolve().parents[1]
    framework = repo / "ai-governance-framework"
    if not (framework / "governance_tools").is_dir():
        print("Run git submodule update --init --recursive first.", file=sys.stderr)
        return 1

    lock = json.loads((repo / "governance/framework.lock.json").read_text(encoding="utf-8"))
    checkout = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=framework, text=True).strip()
    if lock.get("adopted_commit") != checkout:
        print(f"Framework lock and checkout disagree (checkout {checkout}).", file=sys.stderr)
        return 1

    env = {**os.environ, "PYTHONPATH": str(framework), "PYTHONUTF8": "1",
           "AI_GOVERNANCE_NO_LEDGER_WRITE": "1"}
    framework_args = ["--repo", ".", "--framework-root", framework.name]
    checks = [
        ("governance_tools.domain_contract_loader", ["--contract", "contract.yaml"]),
        ("governance_tools.governance_drift_checker", framework_args),
        ("governance_tools.hook_install_validator", framework_args),
        ("governance_tools.external_repo_readiness", framework_args),
        ("governance_tools.memory_workflow", ["--check", "--repo", ".", "--run-guard", "--fail-on-blocker"]),
    ]
    failed = not check_curriculum_paths(repo, framework)
    for module, arguments in checks:
        print(f"\n{module} {' '.join(arguments)}", flush=True)
        result = subprocess.run([sys.executable, "-m", module, *arguments], cwd=repo, env=env, check=False)
        failed |= result.returncode != 0
    failed |= not run_runtime_smoke(repo, env)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
