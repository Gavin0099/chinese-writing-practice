"""Recheck archived native Codex evidence. Never runs a hook or writes project memory."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "ai-governance-framework"))

from governance_tools.memory_record import daily_memory_contains_record_identity
from governance_tools.prepare_closeout_candidate import render_inputs
from governance_tools.shared_closeout_ownership import _receipt_schema

def read(path):
    return json.loads(path.read_bytes())

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def check(value, message):
    if not value:
        raise ValueError(message)

def verify(live):
    manifest = read(HERE / "manifest.json")
    before = read(HERE / "original/observed-status.json")
    check(before["status"] == "EARLY_HOLD_UNKNOWN" and before["evidence"]["receipt"] == "missing"
          and before["evidence"]["release"] == "missing", "original checkout status")
    obs = read(HERE / "blind-readback.json")
    a, b = manifest["sessions"]["A"], manifest["sessions"]["B"]
    check(a["id"] != b["id"] and obs["predecessor"] == a["id"] and obs["observer"] == b["id"], "separate native sessions")
    rt = ROOT / "artifacts/runtime"
    for name, item in manifest["sessions"].items():
        sid = item["id"]
        path = HERE / name
        def get(key):
            return read(path / (key + ".json"))
        envelope, prepared, release, receipt = (get(key) for key in ("envelope","prepared","release","receipt"))
        comp, canon, cli = (get(key) for key in ("completion","canonical","cli-observations"))
        check(all(x["session_id"] == sid for x in (envelope, prepared, release, receipt, comp, canon, cli)), name+" identity")
        check(envelope["schema_version"] == "1.1" and envelope["provider"] == "codex"
              and envelope["repo_binding"]["source"] == "codex_session_start", name+" native SessionStart")
        check(envelope["repo_head_before"] == receipt["linked_head_commit"] == manifest["consumer_commit"], name+" consumer revision")
        check(cli["fresh_cli_not_resumed"] and cli["private_codex_memory_disabled"] and cli["git_env_clean"]
              and not cli["native_hook_trust_bypass"] and cli["end"]["exit_code"] == 0, name+" CLI provenance")
        check(cli["observed_profile_effort"] == [[manifest["route"]["profile"],manifest["route"]["effort"]]], name+" native model")
        check(prepared["status"]=="PREPARED" and prepared["state"]=="OWNED" and not prepared["closeout_executed"], name+" preparation")
        ci = prepared["candidate_identity"]
        check(ci == release["candidate_identity"] == receipt["r2_binding"]["candidate_identity"]
              and ci["sha256"] == digest(path/"candidate.json") == item["candidate_sha256"], name+" candidate binding")
        _, plain = render_inputs(get("prepare-input"))
        check(hashlib.sha256(plain).hexdigest() == prepared["text_digest"] == release["expected_text_digest"]
              == receipt["checksum_of_cleaned_path"], name+" original closeout text")
        check(prepared["generation"] == release["generation"] == item["generation"] == receipt["r2_binding"]["generation"]
              and release["state"] == "RELEASED", name+" released generation")
        check(receipt["r2_binding"] == {k:v for k,v in release.items() if k not in {"receipt_sha256","state"}}, name+" receipt ownership")
        _receipt_schema(receipt)
        check(receipt["agent_id"]=="codex" and receipt["trigger_mode"]=="native_hook"
              and receipt["entrypoint"]=="governance_tools.session_closeout_entry"
              and receipt["exit_code"]==0 and receipt["hook_outcome"]=={"ok":True,"gate_blocked":False,"errors":[]}, name+" native Stop")
        check(digest(path/"receipt.json")==release["receipt_sha256"]==item["receipt_sha256"],name+" receipt bytes")
        check(comp["canonical_closeout_sha256"]==digest(path/"canonical.json") and canon["closeout_status"]=="valid"
              and len(comp["required_artifacts"])==8, name+" canonical completion")
        check(receipt["memory_write_claim_verified"] and receipt["daily_memory_state_status"]=="satisfied"
              and receipt["daily_memory_writer"]=="governance_tools.memory_record"
              and receipt["daily_memory_write_status"]==item["daily_memory"]
              and receipt["daily_memory_record_identity"]==item["record_identity"]
              and receipt["memory_completion_claim_allowed"] and not receipt["memory_workflow_blocker_codes"]
              and daily_memory_contains_record_identity(daily_path=HERE/"daily-at-stop.md",record_identity=item["record_identity"]),name+" daily memory")
        check(get("verdict")["verdict"]["decision"]=="AUTO_PROMOTE",name+" promotion")
        if live:
            for archived,actual in {"envelope":rt/"sessions"/sid/"session-envelope.json","candidate":ROOT/ci["relative_path"],
                "canonical":rt/"closeouts"/(sid+".json"),"completion":rt/"closeout-completions"/(sid+".json"),
                "release":rt/"shared-closeout/releases"/(str(item["generation"])+".json"),
                "receipt":rt/"closeout-receipts"/("closeout_receipt_"+release["receipt_identity"]+".json")}.items():
                check(digest(path/(archived+".json"))==digest(actual),name+" live "+archived)
            check(all((ROOT/p).is_file() for p in comp["required_artifacts"]),name+" live completion artifacts")
        print(f"{name} {sid}: native SessionStart 1.1, PREPARED, native Stop, VALID, RELEASED generation {item['generation']}, daily={item['daily_memory']}")
    a_record = (HERE/"daily-at-stop.md").read_text(encoding="utf-8")
    check(a["daily_memory"]=="written" and b["daily_memory"]=="already_present" and a["record_identity"]==b["record_identity"],"daily deduplication")
    check(obs["marker"] in a_record and obs["pending_sentence_read_from_memory"] in a_record
          and obs["record_identity_read_from_memory"]==a["record_identity"]
          and obs["candidate_sha256_observed"]==a["candidate_sha256"] and obs["receipt_sha256_observed"]==a["receipt_sha256"],"blind observations")
    c = read(HERE/"B/cli-observations.json")
    seq = c["read_sequence"]
    prompt = (HERE/"B/start-prompt.txt").read_bytes()
    answers = [obs[k] for k in ("predecessor","marker","record_identity_read_from_memory","candidate_sha256_observed","pending_sentence_read_from_memory")]
    check(hashlib.sha256(prompt).hexdigest() == c["prompt_sha256"]
          and all(v.casefold() not in prompt.decode("utf-8").casefold() for v in answers), "B start prompt contained an answer")
    source = read(HERE/"B/readback-source.json")
    note = "\n".join(source["daily_read"]["observed_note_lines"])
    check(source["daily_read"]["exit_code"] == 0 and "Get-Content" in source["daily_read"]["command"]
          and all(v in note for v in (answers[0],answers[1],answers[2],answers[4])), "B project memory read")
    check(source["candidate_hash"]["exit_code"] == 0 and "Get-FileHash" in source["candidate_hash"]["command"]
          and source["candidate_hash"]["observed_sha256"] == a["candidate_sha256"]
          and source["prepare_call"]["exit_code"] == 0
          and all(v.casefold() in source["prepare_call"]["command"].casefold() for v in answers), "B submitted observations")
    check(c["answers_absent_from_start_prompt"] and seq["first_command_retrieved_daily"] and seq["all_success"]
          and seq["daily_read_call"]<seq["candidate_hash_call"]<seq["submitted_readback_call"],"B read order")
    check(read(HERE/"ingested-gate.json")["ok"] and read(HERE/"ingested-gate.json")["summary"]=={"passed":8,"failed":0,"skipped":0},"test gate")
    print("PASS: B retrieved the marker and pending action from project memory before independently hashing A's candidate.")
    print("B's own canonical closeout is valid. The daily writer retained A's equivalent record. Original checkout remains separate.")
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true",help="also compare immutable runtime records in the verified worktree")
    verify(parser.parse_args().live)
