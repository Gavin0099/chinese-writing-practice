"""Regression checks for evidence in a native closeout summary. No runtime writes."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT/"ai-governance-framework"))
from governance_tools.session_end_hook import _check_content
def fields(work):
    return {"TASK_INTENT": "Check the curriculum release boundary", "WORK_COMPLETED":work, "CHECKS_RUN":"Read the test_curriculum_publication.py result."}
def test_invalid_work_summary_with_only_a_hash_and_test_count_is_rejected():
    state,issues=_check_content(fields("At 84d4987 all five curriculum publication tests passed."))
    assert state=="insufficient"
    assert [(i["field"],i["type"]) for i in issues]==[("WORK_COMPLETED","no_observable_anchor")]
def test_single_filename_is_sufficient_at_the_summary_boundary():
    assert _check_content(fields("All five checks in test_curriculum_publication.py passed."))==("sufficient",[])
def test_release_summary_still_requires_separate_check_evidence():
    value=fields("Verified the held release against owner.json.")
    value["CHECKS_RUN"]="Only an unbound check was described."
    status,issues=_check_content(value)
    assert status=="insufficient"
    assert [(i["field"],i["type"]) for i in issues]==[("CHECKS_RUN","no_observable_anchor")]