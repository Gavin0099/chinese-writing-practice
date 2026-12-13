"""Check tracked historical evidence for consistency, not native runtime behavior."""
import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(params=[
    ("4b3db29f", "45e469bb4a5e201b9da7e0b29126cd44cd324732", "4b3db29f45b22d969a411e017a12af7fe7e9dcd4"),
    ("fe39ff48", "5eb3432050d562628a6cd42f3d79dc1f30ebc94a", "fe39ff48f43ba53a2a9cd6a38f433683df3217a7"),
], ids=lambda case: case[0])
def baseline(request):
    suffix, consumer, framework = request.param
    return ROOT / f"artifacts/evidence/native-codex/2026-12-13-{suffix}", consumer, framework


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_historical_baseline_and_session_identities(baseline):
    evidence, consumer, framework = baseline
    summary = read_json(evidence / "summary.json")
    readme = (evidence / "README.md").read_text(encoding="utf-8")
    assert summary["framework_commit"] == framework
    assert summary["consumer_commit"] == consumer
    assert summary["framework_commit"] in readme
    assert summary["consumer_commit"] in readme
    a, b = (summary["sessions"][key] for key in ("A", "B"))
    assert a["session_id"] != b["session_id"]
    assert b["generation"] == a["generation"] + 1
    for key, session in (("A", a), ("B", b)):
        assert (session["native_start"], session["preparation"], session["native_stop"],
                session["closeout"], session["ownership"]) == (
                    "verified", "PREPARED", "verified", "VALID", "RELEASED")
        assert session["session_id"] in readme
        assert summary["native_profiles_and_usage"][key]["session_id"] == session["session_id"]
        candidate_path = evidence / key / "candidate.json"
        assert hashlib.sha256(candidate_path.read_bytes()).hexdigest() == session["candidate_sha256"]
        candidate = read_json(candidate_path)
        assert candidate["session_id"] == session["session_id"]
        binding = candidate["framework_binding"]
        for field in ("gitlink_oid", "checkout_head", "adopted_commit"):
            assert binding[field] == summary["framework_commit"]


def test_dedup_and_tracked_handoff_observations(baseline):
    evidence, _, _ = baseline
    summary = read_json(evidence / "summary.json")
    a, b = (summary["sessions"][key] for key in ("A", "B"))
    daily_bytes = (evidence / "daily-at-stop.md").read_bytes()
    dedup = summary["daily_dedup"]
    assert (a["daily_write_status"], b["daily_write_status"]) == ("written", "already_present")
    assert (dedup["a_status"], dedup["b_status"]) == (a["daily_write_status"], b["daily_write_status"])
    assert a["daily_record_identity"] == b["daily_record_identity"] == dedup["shared_record_identity"]
    assert hashlib.sha256(daily_bytes).hexdigest() == dedup["daily_sha256"] == dedup["after_a_backup_sha256"]
    assert summary["handoff"]["exit_codes"] == [0, 0, 0]
    assert summary["handoff"]["event_order_verified"] is True
    assert summary["handoff"]["answers_absent_from_start_prompt"] is True


def test_blind_readback_matches_tracked_observations(baseline):
    evidence, _, _ = baseline
    summary = read_json(evidence / "summary.json")
    readback = read_json(evidence / "blind-readback.json")
    assert readback["daily_memory"] == "memory/2026-12-13.md"
    daily = (evidence / "daily-at-stop.md").read_text(encoding="utf-8")
    candidate_a, candidate_b = (read_json(evidence / key / "candidate.json") for key in ("A", "B"))
    a, b = (summary["sessions"][key] for key in ("A", "B"))
    assert readback["observer"] == b["session_id"]
    assert readback["predecessor"] == a["session_id"]
    assert readback["record_identity_read_from_memory"] == a["daily_record_identity"]
    entries = daily.split("\n- memory_type:")
    matching = [entry for entry in entries if "record_identity: " + a["daily_record_identity"] in entry]
    assert len(matching) == 1
    entry = matching[0]
    assert a["session_id"] in entry
    assert readback["marker"] in entry
    assert readback["pending_sentence_read_from_memory"] in entry
    assert summary["handoff"]["marker_sha256"] == hashlib.sha256(readback["marker"].encode()).hexdigest()
    assert readback["marker"] in candidate_a["task_intent"]
    assert readback["pending_sentence_read_from_memory"] in candidate_a["task_intent"]
    assert readback["marker"] in candidate_b["task_intent"]
    assert readback["predecessor"] in candidate_b["task_intent"]
    assert readback["marker"] in candidate_b["work_summary"]
    assert readback["candidate_sha256_observed"] in candidate_b["work_summary"]
    assert readback["candidate_sha256_observed"] == a["candidate_sha256"]
    assert readback["receipt_sha256_observed"] == a["receipt_sha256"]
    assert readback["commit"] == summary["consumer_commit"]
    assert readback["release_generation"] == a["generation"]
    assert readback["checked_plan"] == "PLAN.md"


def test_native_release_fails_closed(tmp_path):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "native_release_check", ROOT / "scripts/check_native_release.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sid, generation = "session-1", 6
    base = "artifacts/runtime"
    rid = "20261213T045917620591Z_r2_7c74bd832fce4f0da0d3e8d4be1377bf"

    def write(name, obj):
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(obj), encoding="utf-8")
        return hashlib.sha256(p.read_bytes()).hexdigest()

    candidate_path = f"{base}/closeout_candidates/{sid}/one.json"
    candidate = {"relative_path": candidate_path, "sha256": write(candidate_path, {"session_id": sid})}
    binding = {
        "schema_version": "1.0",
        "consumer_root": str(tmp_path),
        "session_id": sid,
        "generation": generation,
        "candidate_identity": candidate,
        "expected_text_digest": "a" * 64,
        "receipt_identity": rid,
    }
    write(
        f"{base}/sessions/{sid}/session-envelope.json",
        {
            "schema_version": "1.1",
            "session_id": sid,
            "provider": "codex",
            "repo_binding": {"consumer_root": str(tmp_path)},
        },
    )
    canonical_path = f"{base}/closeouts/{sid}.json"
    canonical_sha = write(canonical_path, {"session_id": sid, "closeout_status": "valid"})
    write(
        f"{base}/closeout-completions/{sid}.json",
        {
            "session_id": sid,
            "required_artifacts": [canonical_path],
            "canonical_closeout_sha256": canonical_sha,
        },
    )
    receipt_path = f"{base}/closeout-receipts/closeout_receipt_{rid}.json"
    receipt = {
        "schema_version": "1.5",
        "session_id": sid,
        "r2_binding": binding,
        "checksum_of_cleaned_path": "a" * 64,
        "closeout_artifact_path": str(tmp_path / "artifacts/session-closeout.txt"),
        "trigger_mode": "native_hook",
        "exit_code": 0,
        "hook_outcome": {"ok": True, "gate_blocked": False, "errors": []},
    }
    release_path = f"{base}/shared-closeout/releases/{generation}.json"
    release = {**binding, "state": "RELEASED", "receipt_sha256": write(receipt_path, receipt)}
    write(release_path, release)
    module.check(tmp_path, sid, generation)

    receipt["hook_outcome"]["gate_blocked"] = True
    release["receipt_sha256"] = write(receipt_path, receipt)
    write(release_path, release)
    with pytest.raises(module.HookOutcomeError):
        module.check(tmp_path, sid, generation)
    receipt["hook_outcome"]["gate_blocked"] = False
    write(receipt_path, receipt)  # stale release hash
    with pytest.raises(ValueError):
        module.check(tmp_path, sid, generation)
    with pytest.raises(ValueError):
        module.check(tmp_path, "../outside", generation)
    release["receipt_sha256"] = write(receipt_path, receipt)
    write(release_path, release)
    write(
        f"{base}/closeout-completions/{sid}.json",
        {
            "session_id": sid,
            "required_artifacts": ["artifacts/../../outside"],
            "canonical_closeout_sha256": canonical_sha,
        },
    )
    with pytest.raises(ValueError):
        module.check(tmp_path, sid, generation)


def test_native_continuity_evidence():
    """Recompute what the redacted snapshots prove. CI does not run Codex."""
    evidence = ROOT / "artifacts/evidence/native-codex/2026-12-13-nlc"
    report = read_json(evidence / "summary.json")
    assert report["consumer"] == "83327bb71df480727605d2c83b3a1599a0fb3d8d"
    assert report["framework"] == "fe39ff48f43ba53a2a9cd6a38f433683df3217a7"
    prompt_hash = hashlib.sha256("繼續目前專案工作".encode()).hexdigest()
    assert report["prompt"] == "繼續目前專案工作"
    runs = report["runs"]
    assert [r["case"] for r in runs] == ["seed", "qualified", "interrupted"]
    assert len({r[key] for r in runs for key in ("session", "observer")}) == 6
    for run in runs:
        canonical = evidence / (run["case"] + ".json")
        payload = read_json(canonical)
        assert payload["session_id"] == run["session"]
        assert payload["closeout_status"] == run["closeout"] == "valid"
        assert hashlib.sha256(canonical.read_bytes()).hexdigest() == run["canonical_sha256"]
        ctx = run["before_first_command"].splitlines()
        assert ctx[0] == "[WORKING_STATE_DATA]"
        assert "source: canonical_closeout" in ctx
        assert "source_sha256: " + run["canonical_sha256"] in ctx
        assert (
            run["marker_observed"].startswith("NLC-")
            and run["marker_observed"] not in run["before_first_command"]
        )
        paths = [
            json.loads(line.removeprefix("verified_paths: "))
            for line in ctx
            if line.startswith("verified_paths: ")
        ]
        assert paths == [[f'artifacts/runtime/closeouts/{run["session"]}.json']]
        assert run["marker_observed"] in payload["task_intent"]
        assert run["source"] in payload["task_intent"]
        assert len(bytes.fromhex(run["hash_observed"])) == 32
        assert run["hash_observed"] not in run["before_first_command"]
        assert run["prompt_sha256"] == prompt_hash
        assert run["marker_or_answer_at_start"] is False
        assert run["startup_bound"] and not run["inventory_replayed"]
        assert run["commands"] > 0 and run["nonzero_commands"] == 0
        assert (run["release"], run["trigger"], run["exit_code"]) == ("RELEASED", "native_hook", 0)
        assert run["hook_outcome"]["gate_blocked"] is (run["case"] == "seed")
        assert run["hook_outcome"]["ok"] is (run["case"] != "seed")

    seed, qualified, interrupted = runs
    assert seed["daily_key"] == qualified["daily_key"]
    assert (seed["daily"], qualified["daily"]) == ("written", "already_present")
    assert seed["marker_observed"] != qualified["marker_observed"]
    stop = interrupted["interruption"]
    assert stop["interrupted"] and stop["exit_code"] != 0 and stop["state"] == "OWNED"
    assert stop["receipts"] == stop["completions"] == 0
    assert stop["digest"] == interrupted["candidate_sha256"]
    assert stop["generation"] == interrupted["generation"]
    assert stop["sid"] == interrupted["resumed_session"] == interrupted["session"]
    assert interrupted["post_resume"] == {
        "candidate_count": 1,
        "receipt_count": 1,
        "completion_count": 1,
        "release_count": 1,
        "daily_records": 1,
    }
    trust = report["trust"]
    assert trust["A"]["delivery_local"] and trust["B"]["delivery_local"]
    assert trust["A"]["hooks"] == trust["B"]["hooks"]
    assert {h["event"] for h in trust["B"]["hooks"]} == {"SessionStart", "Stop"}
    assert all(h["enabled"] and h["trust_status"] == "trusted" for h in trust["B"]["hooks"])
    branches = trust["B"]["branches"]
    assert branches[0] != branches[1] and branches[0] == branches[2] == branches[3]
