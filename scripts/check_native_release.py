"""Read-only, fail-closed check of one native R2 release in this checkout."""

import argparse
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
    require(load(candidate_path).get("session_id") == session)
    envelope = load(f"{base}/sessions/{session}/session-envelope.json")
    require(
        envelope.get("schema_version") == "1.1"
        and envelope.get("session_id") == session
        and envelope.get("provider") == "codex"
    )
    require(
        isinstance(envelope.get("repo_binding"), dict)
        and envelope["repo_binding"].get("consumer_root") == str(root)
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
        and receipt.get("trigger_mode") == "native_hook"
        and type(receipt.get("exit_code")) is int
        and receipt["exit_code"] == 0
    )
    outcome = receipt.get("hook_outcome")
    require(isinstance(outcome, dict))
    if (
        outcome.get("ok") is not True
        or outcome.get("gate_blocked") is not False
        or outcome.get("errors") != []
    ):
        raise HookOutcomeError("native hook gate failed or lacks a successful outcome")
    completion = load(f"{base}/closeout-completions/{session}.json")
    require(
        completion.get("session_id") == session
        and isinstance(completion.get("required_artifacts"), list)
        and bool(completion["required_artifacts"])
    )
    for name in completion["required_artifacts"]:
        require(path(name).is_file())
    canonical_path = f"{base}/closeouts/{session}.json"
    require(path(canonical_path) in [path(name) for name in completion["required_artifacts"]])
    digest(canonical_path, completion.get("canonical_closeout_sha256"))
    canonical = load(canonical_path)
    require(canonical.get("session_id") == session and canonical.get("closeout_status") == "valid")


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
