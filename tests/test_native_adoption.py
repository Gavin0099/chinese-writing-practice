"""Check tracked historical evidence for consistency, not native runtime behavior."""
from datetime import datetime
import hashlib
import re
import subprocess
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NLC = ROOT / "artifacts/evidence/native-codex/2026-12-13-nlc"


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


def test_native_release_fails_closed(tmp_path, monkeypatch):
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
    # Use genuine historical Git objects, but keep generated receipts outside the repo.
    oid = "83327bb71df480727605d2c83b3a1599a0fb3d8d"
    real_git = module._git
    monkeypatch.setattr(module, "_git", lambda root, *args: real_git(ROOT, *args))
    prepared = {
        "session_id": sid,
        "task_intent": "intent",
        "work_summary": "summary",
        "tools_used": ["tool"],
        "artifacts_referenced": [],
        "open_risks": [],
        "framework_binding": {"relative_path": "ai-governance-framework"},
        "gate_policy_binding": {
            "relative_path": "governance/gate_policy.yaml",
            "present": False,
            "sha256": None,
        },
    }
    fw_binding = prepared["framework_binding"]
    for file, field in (
        ("ai-governance-framework", "gitlink_oid"),
        (".gitmodules", "registration_blob"),
        ("governance/framework.lock.json", "lock_blob"),
    ):
        fw_binding[field] = git_object("rev-parse", f"{oid}:{file}").decode().strip()
    fw_binding["checkout_head"] = fw_binding["adopted_commit"] = fw_binding["gitlink_oid"]
    candidate = {"relative_path": candidate_path, "sha256": write(candidate_path, prepared)}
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
            "repo_binding": {"consumer_root": str(tmp_path), "source": "codex_session_start"},
            "repo_head_before": oid,
            "closeout_path": "artifacts/session-closeout.txt",
        },
    )
    canonical_path = f"{base}/closeouts/{sid}.json"
    canonical_sha = write(
        canonical_path,
        {
            "session_id": sid,
            "closeout_status": "valid",
            "task_intent": "intent",
            "work_summary": "summary",
            "open_risks": [],
            "evidence_summary": {"tools_used": ["tool"], "artifacts_referenced": []},
        },
    )
    required = [
        f"{base}/{kind}/{sid}.json"
        for kind in ("candidates", "curated", "summaries", "closeouts", "verdicts", "traces")
    ]
    required += [
        "artifacts/governance/runtime_phase_summary.json",
        f"artifacts/session/claim-enforcement/{sid}/claim-enforcement-check.json",
    ]
    for name in required:
        if name != canonical_path:
            write(name, {})
    write(
        f"{base}/closeout-completions/{sid}.json",
        {
            "session_id": sid,
            "required_artifacts": required,
            "canonical_closeout_sha256": canonical_sha,
        },
    )
    receipt_path = f"{base}/closeout-receipts/closeout_receipt_{rid}.json"
    receipt = {
        "schema_version": "1.5",
        "agent_id": "codex",
        "entrypoint": "governance_tools.session_closeout_entry",
        "linked_head_commit": oid,
        "session_id": sid,
        "r2_binding": binding,
        "checksum_of_cleaned_path": "a" * 64,
        "closeout_artifact_path": str(tmp_path / "artifacts/session-closeout.txt"),
        "trigger_mode": "native_hook",
        "exit_code": 0,
        "hook_outcome": {"ok": True, "gate_blocked": False, "errors": []},
        "memory_completion_claim_allowed": True,
        "memory_authority_guard_ran": True,
        "memory_eligibility_evaluated": True,
        "memory_workflow_dispatch_ran": True,
        "memory_workflow_blocker_codes": [],
        "memory_write_required": True,
        "daily_memory_state_status": "satisfied",
        "daily_memory_record_identity": "c" * 64,
        "memory_write_claim_verified": True,
    }
    release_path = f"{base}/shared-closeout/releases/{generation}.json"
    release = {**binding, "state": "RELEASED", "receipt_sha256": write(receipt_path, receipt)}
    write(release_path, release)
    module.check(tmp_path, sid, generation)

    # Rebind each modified object so failures test semantics, not stale hashes.
    def sync():
        candidate["sha256"] = write(candidate_path, prepared)
        release["receipt_sha256"] = write(receipt_path, receipt)
        write(release_path, release)

    for key, value in (
        ("memory_completion_claim_allowed", False),
        ("memory_write_claim_verified", False),
        ("memory_authority_guard_ran", False),
        ("daily_memory_state_status", "missing"),
    ):
        good = receipt[key]
        receipt[key] = value
        sync()
        with pytest.raises(ValueError):
            module.check(tmp_path, sid, generation)
        receipt[key] = good

    old_blob = fw_binding["lock_blob"]
    fw_binding["lock_blob"] = "0" * 40
    sync()
    with pytest.raises(ValueError):
        module.check(tmp_path, sid, generation)
    fw_binding["lock_blob"] = old_blob
    framework = prepared.pop("framework_binding")
    sync()
    with pytest.raises(ValueError):
        module.check(tmp_path, sid, generation)
    prepared["framework_binding"] = framework
    prepared["task_intent"] = "different"
    sync()
    with pytest.raises(ValueError):
        module.check(tmp_path, sid, generation)
    prepared["task_intent"] = "intent"
    receipt["linked_head_commit"] = "c" * 40
    sync()
    with pytest.raises(ValueError):
        module.check(tmp_path, sid, generation)
    receipt["linked_head_commit"] = oid
    receipt.update(memory_completion_claim_allowed=True, memory_eligibility_evaluated=False)
    sync()
    with pytest.raises(ValueError):
        module.check(tmp_path, sid, generation)
    receipt["memory_eligibility_evaluated"] = True
    completion_path = f"{base}/closeout-completions/{sid}.json"
    write(
        completion_path,
        {
            "session_id": sid,
            "required_artifacts": [canonical_path],
            "canonical_closeout_sha256": canonical_sha,
        },
    )
    sync()
    with pytest.raises(ValueError):
        module.check(tmp_path, sid, generation)
    write(
        completion_path,
        {"session_id": sid, "required_artifacts": required, "canonical_closeout_sha256": canonical_sha},
    )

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
    evidence = NLC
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
        verify_observed_hash(report["consumer"], run)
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


def git_object(*args):
    """Use the full history fetched by governance-drift.yml, never today's working bytes."""
    return subprocess.check_output(["git", *args], cwd=ROOT)


def verify_observed_hash(commit, run):
    sources = {
        "seed": "tests/test_native_adoption.py",
        "qualified": "tests/test_curriculum_publication.py",
        "interrupted": "tests/test_governance_smoke.py",
    }
    source = sources[run["case"]]
    assert run["source"] == source
    ref = f"{commit}:{source}"
    assert git_object("rev-parse", "--verify", ref).decode().strip() == run["source_git_blob"]
    lf = git_object("cat-file", "blob", ref)
    assert b"\r" not in lf
    assert hashlib.sha256(lf.replace(b"\n", b"\r\n")).hexdigest() == run["hash_observed"]


def trusted_hooks(hooks):
    assert len(hooks) == 2 and {h["event"] for h in hooks} == {"SessionStart", "Stop"}
    for h in hooks:
        assert h["enabled"] is True and h["trust_status"] == "trusted"
        assert h["state"] == "installed_trusted"
        assert re.fullmatch(r"sha256:[a-f0-9]{64}", h["current_hash"])
    return {h["event"]: {k: v for k, v in h.items() if k != "event"} for h in hooks}


def test_native_review_counterexamples():
    report = read_json(NLC / "summary.json")
    run = report["runs"][1]
    for edit in ({"source_git_blob": "0" * 40}, {"hash_observed": "0" * 64}):
        with pytest.raises(AssertionError):
            verify_observed_hash(report["consumer"], {**run, **edit})
    hooks = report["trust"]["B"]["hooks"]
    with pytest.raises(AssertionError):
        trusted_hooks([{**hooks[0], "state": "installed_untrusted"}, hooks[1]])


def test_reviewed_startup_and_recovery_order():
    # The raw conversation remains private. Check only the recorded observations.
    review = read_json(NLC / "review.json")
    report = read_json(NLC / "summary.json")
    for run in report["runs"]:
        obs = review["continuity"][run["case"]]
        assert obs["observer"] == run["observer"]
        assert obs["unique_user_prompts"] == obs["inventory_count"] == 1
        assert (
            0
            <= obs["delivery_event"]
            < obs["first_tool"]
            < obs["first_marker_result"]
            < obs["answer_event"]
        )
        assert obs["shell_commands"] == run["commands"]
    crash = review["interruption"]
    assert crash["native_turns"] == 2 and crash["resume_uses_original_id"] is True
    assert crash["end"] == report["runs"][2]["interruption"]["end"]
    closed = read_json(NLC / "interrupted.json")["closed_at"]
    assert (
        datetime.fromisoformat(crash["end"])
        < datetime.fromisoformat(crash["resume"])
        < datetime.fromisoformat(closed)
    )
    assert crash["status_after"] == "valid"


def test_per_checkout_trust_and_upgrade():
    review = read_json(NLC / "review.json")
    report = read_json(NLC / "summary.json")
    for label, phases in (
        ("A", ["trusted-1", "final"]),
        ("B", ["trusted-1", "branch", "returned", "final"]),
    ):
        series = review["trust"][label]
        prior = report["trust"][label]
        assert [s["phase"] for s in series] == prior["checks"] == phases
        assert [s["readback"]["branch"] for s in series] == prior["branches"]
        for sample in series:
            readback = sample["readback"]
            assert readback["head"] == report["consumer"] and readback["state"] == "installed_trusted"
            assert trusted_hooks(readback["hooks"]) == trusted_hooks(prior["hooks"])
            raw = json.dumps(readback, indent=2).replace("\n", "\r\n").encode()
            assert hashlib.sha256(raw).hexdigest() == sample["sha256"]

    old, new = review["upgrade-results"]
    assert old["consumer"] == "b1cad9d70c5af6c4441851cb455abed91a719375"
    assert new["consumer"] == "c402ac60ee6bf66ab18bd4e76a0f03afde26ca70"
    assert old["session"] != new["session"] and old["framework"] != new["framework"]
    assert new["framework"] == report["framework"]
    assert git_object("rev-parse", new["consumer"] + "^").decode().strip() == old["consumer"]
    for sample in (old, new):
        commit = sample["consumer"]
        assert sample["session_head"] == commit and sample["exit"] == 0
        assert (
            git_object("rev-parse", commit + ":ai-governance-framework").decode().strip()
            == sample["framework"]
        )
        blob = git_object("rev-parse", commit + ":.codex/hooks.json").decode().strip()
        assert blob == sample["hook_blob"] == report["hook_blob"]
        assert sample["hooks"] == trusted_hooks(report["trust"]["B"]["hooks"])
        assert sample["delivery_seen"] is True
        assert sample["source_sha256"] == report["runs"][2]["canonical_sha256"]
    main = review["pr-observed"]
    assert main["before_head"] == review["reviewed_head"] == "a33e608b0bf857f8af8794cf6057640dd178fead"
    assert main["no_commands"] is True and main["framework"] == report["framework"]
    assert (
        main["verified_session"]
        == read_json(NLC.parent / "2026-12-13-fe39ff48/summary.json")["sessions"]["B"]["session_id"]
    )
    assert main["source_sha256"] == "f600d1bcf47b15ff58e0d85f71bc3f11a94db10a5521bc30f336bb5bdbf23fd0"
