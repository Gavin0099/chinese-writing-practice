"""Check tracked historical evidence for consistency, not native runtime behavior."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "artifacts/evidence/native-codex/2026-12-13-4b3db29f"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_historical_baseline_and_session_identities():
    summary = read_json(EVIDENCE / "summary.json")
    readme = (EVIDENCE / "README.md").read_text(encoding="utf-8")
    assert summary["framework_commit"] == "4b3db29f45b22d969a411e017a12af7fe7e9dcd4"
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
        candidate_path = EVIDENCE / key / "candidate.json"
        assert hashlib.sha256(candidate_path.read_bytes()).hexdigest() == session["candidate_sha256"]
        candidate = read_json(candidate_path)
        assert candidate["session_id"] == session["session_id"]
        binding = candidate["framework_binding"]
        for field in ("gitlink_oid", "checkout_head", "adopted_commit"):
            assert binding[field] == summary["framework_commit"]


def test_dedup_and_tracked_handoff_observations():
    summary = read_json(EVIDENCE / "summary.json")
    a, b = (summary["sessions"][key] for key in ("A", "B"))
    daily_bytes = (EVIDENCE / "daily-at-stop.md").read_bytes()
    dedup = summary["daily_dedup"]
    assert (a["daily_write_status"], b["daily_write_status"]) == ("written", "already_present")
    assert (dedup["a_status"], dedup["b_status"]) == (a["daily_write_status"], b["daily_write_status"])
    assert a["daily_record_identity"] == b["daily_record_identity"] == dedup["shared_record_identity"]
    assert hashlib.sha256(daily_bytes).hexdigest() == dedup["daily_sha256"] == dedup["after_a_backup_sha256"]
    assert summary["handoff"]["exit_codes"] == [0, 0, 0]
    assert summary["handoff"]["event_order_verified"] is True
    assert summary["handoff"]["answers_absent_from_start_prompt"] is True


def test_blind_readback_matches_tracked_observations():
    summary = read_json(EVIDENCE / "summary.json")
    readback = read_json(EVIDENCE / "blind-readback.json")
    assert readback["daily_memory"] == "memory/2026-12-13.md"
    daily = (EVIDENCE / "daily-at-stop.md").read_text(encoding="utf-8")
    candidate_a, candidate_b = (read_json(EVIDENCE / key / "candidate.json") for key in ("A", "B"))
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
