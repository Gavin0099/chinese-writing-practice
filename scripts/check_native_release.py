"""Read-only, fail-closed check of one native R2 release in this checkout."""

import argparse
import subprocess
import os
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

ROOT = Path(__file__).resolve().parents[1]
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")
RECEIPT = re.compile(r"[0-9]{8}T[0-9]{12}Z_r2_[0-9a-f]{32}\Z")


class HookOutcomeError(ValueError):
    """A release exists, but its native gate did not pass."""


def _git(root, *args):
    # Verify the recorded release tree even after this checkout advances.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env["GIT_NO_LAZY_FETCH"] = "1"
    result = subprocess.run(["git", "--no-replace-objects", *args], cwd=root, env=env, capture_output=True)
    if result.returncode:
        raise ValueError("recorded Git evidence unavailable")
    return result.stdout


def check(root, session, generation):
    root = Path(root).resolve()

    def require(condition):
        if not condition:
            raise ValueError("evidence invalid or incomplete")

    def path(name):
        require(isinstance(name, str) and bool(name))
        rel = PurePosixPath(name.replace("\\", "/"))
        require(not rel.is_absolute() and ".." not in rel.parts and ":" not in name)
        require(rel.parts and rel.parts[0] == "artifacts" and "transcript" not in name.lower())
        result = root.joinpath(*rel.parts)
        require(result.resolve().is_relative_to(root) and result.resolve() == result)
        return result

    def load(name):
        obj = json.loads(path(name).read_text(encoding="utf-8"))
        require(isinstance(obj, dict))
        return obj

    def digest(name, expected):
        require(isinstance(expected, str) and SHA.fullmatch(expected))
        require(hashlib.sha256(path(name).read_bytes()).hexdigest() == expected)

    require(isinstance(session, str) and ID.fullmatch(session))
    require(type(generation) is int and generation > 0)
    base = "artifacts/runtime"
    release = load(f"{base}/shared-closeout/releases/{generation}.json")
    require(release.get("schema_version") == "1.0" and release.get("state") == "RELEASED")
    require(
        release.get("session_id") == session
        and type(release.get("generation")) is int
        and release["generation"] == generation
    )
    require(release.get("consumer_root") == str(root))
    candidate = release.get("candidate_identity")
    require(isinstance(candidate, dict) and set(candidate) == {"relative_path", "sha256"})
    candidate_path = candidate["relative_path"]
    require(
        isinstance(candidate_path, str)
        and path(candidate_path).parent == path(f"{base}/closeout_candidates/{session}")
        and path(candidate_path).suffix == ".json"
    )
    digest(candidate_path, candidate["sha256"])
    prepared = load(candidate_path)
    require(prepared.get("session_id") == session)
    for key in ("task_intent", "work_summary"):
        require(isinstance(prepared.get(key), str) and bool(prepared[key].strip()))
    for key in ("tools_used", "artifacts_referenced", "open_risks"):
        require(isinstance(prepared.get(key), list) and all(isinstance(v, str) for v in prepared[key]))
    framework = prepared.get("framework_binding")
    oid = re.compile(r"[0-9a-f]{40}\Z")
    require(isinstance(framework, dict) and framework.get("relative_path") == "ai-governance-framework")
    require(
        all(
            isinstance(framework.get(k), str) and oid.fullmatch(framework[k])
            for k in ("gitlink_oid", "checkout_head", "adopted_commit", "registration_blob", "lock_blob")
        )
    )
    require(framework["gitlink_oid"] == framework["checkout_head"] == framework["adopted_commit"])
    policy = prepared.get("gate_policy_binding")
    require(isinstance(policy, dict) and policy.get("relative_path") == "governance/gate_policy.yaml")
    require(
        type(policy.get("present")) is bool
        and (
            (
                policy["present"]
                and isinstance(policy.get("sha256"), str)
                and SHA.fullmatch(policy["sha256"])
            )
            or (not policy["present"] and policy.get("sha256") is None)
        )
    )
    envelope = load(f"{base}/sessions/{session}/session-envelope.json")
    require(
        envelope.get("schema_version") == "1.1"
        and envelope.get("session_id") == session
        and envelope.get("provider") == "codex"
    )
    require(
        isinstance(envelope.get("repo_binding"), dict)
        and envelope["repo_binding"].get("consumer_root") == str(root)
        and envelope["repo_binding"].get("source") == "codex_session_start"
        and envelope.get("closeout_path") == "artifacts/session-closeout.txt"
        and isinstance(envelope.get("repo_head_before"), str)
        and oid.fullmatch(envelope["repo_head_before"])
    )
    rid = release.get("receipt_identity")
    require(isinstance(rid, str) and RECEIPT.fullmatch(rid))
    receipt_path = f"{base}/closeout-receipts/closeout_receipt_{rid}.json"
    digest(receipt_path, release.get("receipt_sha256"))
    receipt = load(receipt_path)
    binding = {
        k: release.get(k)
        for k in (
            "schema_version",
            "consumer_root",
            "session_id",
            "generation",
            "candidate_identity",
            "expected_text_digest",
            "receipt_identity",
        )
    }
    require(receipt.get("r2_binding") == binding and receipt.get("session_id") == session)
    require(
        isinstance(release.get("expected_text_digest"), str)
        and SHA.fullmatch(release["expected_text_digest"])
    )
    require(
        receipt.get("checksum_of_cleaned_path") == release["expected_text_digest"]
        and receipt.get("closeout_artifact_path") == str(root / "artifacts" / "session-closeout.txt")
    )
    require(
        receipt.get("schema_version") == "1.5"
        and receipt.get("agent_id") == "codex"
        and receipt.get("entrypoint") == "governance_tools.session_closeout_entry"
        and receipt.get("trigger_mode") == "native_hook"
        and type(receipt.get("exit_code")) is int
        and receipt["exit_code"] == 0
    )
    head = receipt.get("linked_head_commit")
    require(isinstance(head, str) and oid.fullmatch(head))
    # Normal work can add commits between SessionStart and Stop.
    _git(root, "merge-base", "--is-ancestor", envelope["repo_head_before"], head)
    for file, field in (
        ("ai-governance-framework", "gitlink_oid"),
        (".gitmodules", "registration_blob"),
        ("governance/framework.lock.json", "lock_blob"),
    ):
        require(_git(root, "rev-parse", "--verify", f"{head}:{file}").decode().strip() == framework[field])
    lock = json.loads(_git(root, "cat-file", "blob", framework["lock_blob"]))
    require(isinstance(lock, dict) and lock.get("adopted_commit") == framework["adopted_commit"])
    policy_entry = _git(root, "ls-tree", head, "--", policy["relative_path"])
    require(bool(policy_entry) == policy["present"])
    if policy_entry:
        raw = _git(root, "cat-file", "blob", head + ":" + policy["relative_path"])
        require(
            policy["sha256"]
            in {
                hashlib.sha256(b).hexdigest()
                for b in (raw, raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
            }
        )
    outcome = receipt.get("hook_outcome")
    require(isinstance(outcome, dict))
    if (
        outcome.get("ok") is not True
        or outcome.get("gate_blocked") is not False
        or outcome.get("errors") != []
    ):
        raise HookOutcomeError("native hook gate failed or lacks a successful outcome")
    require(receipt.get("memory_completion_claim_allowed") is True)
    require(receipt.get("memory_authority_guard_ran") is True)
    if receipt.get("memory_write_required") is True:
        require(receipt.get("daily_memory_state_status") == "satisfied")
    require(
        receipt.get("memory_eligibility_evaluated") is True
        and receipt.get("memory_workflow_dispatch_ran") is True
        and receipt.get("memory_workflow_blocker_codes") == []
    )
    if receipt.get("daily_memory_state_status") == "satisfied":
        require(
            receipt.get("memory_write_claim_verified") is True
            and isinstance(receipt.get("daily_memory_record_identity"), str)
            and SHA.fullmatch(receipt["daily_memory_record_identity"])
        )
    completion = load(f"{base}/closeout-completions/{session}.json")
    require(
        completion.get("session_id") == session
        and isinstance(completion.get("required_artifacts"), list)
        and bool(completion["required_artifacts"])
    )
    required = {path(name) for name in completion["required_artifacts"]}
    expected = {
        path(f"{base}/{kind}/{session}.json")
        for kind in ("candidates", "curated", "summaries", "closeouts", "verdicts", "traces")
    }
    expected.update(
        {
            path("artifacts/governance/runtime_phase_summary.json"),
            path(f"artifacts/session/claim-enforcement/{session}/claim-enforcement-check.json"),
        }
    )
    require(expected <= required and all(p.is_file() for p in required))
    canonical_path = f"{base}/closeouts/{session}.json"
    digest(canonical_path, completion.get("canonical_closeout_sha256"))
    canonical = load(canonical_path)
    require(canonical.get("session_id") == session and canonical.get("closeout_status") == "valid")
    require(all(canonical.get(k) == prepared[k] for k in ("task_intent", "work_summary", "open_risks")))
    evidence = canonical.get("evidence_summary")
    require(
        isinstance(evidence, dict)
        and all(evidence.get(k) == prepared[k] for k in ("tools_used", "artifacts_referenced"))
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session_id")
    parser.add_argument("generation", type=int)
    args = parser.parse_args()
    try:
        check(ROOT, args.session_id, args.generation)
    except HookOutcomeError as exc:
        print(f"NOT VERIFIED: {exc}")
        return 1
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        print("NOT VERIFIED: evidence invalid or incomplete")
        return 1
    print("VERIFIED: native release and unblocked hook outcome")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
