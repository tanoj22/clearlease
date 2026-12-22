"""Guard the test oracle itself: expected statuses match the spec table in PROTOTYPE_SPEC.md."""
import json
from pathlib import Path

LEDGER = json.loads((Path(__file__).resolve().parent.parent / "sample_data" / "expected_ledger.json")
                    .read_text(encoding="utf-8"))

SPEC = {
    "I1": "conflict",
    "I2": "promise_outstanding",
    "I3": "no_response",
    "I4": "resolved",
    "I5": "conflict_unverified",
    "MR-47102-1": "completed_unconfirmed",
    "MR-48213-1": "conflict",
    "MR-48390-1": "completed_unconfirmed",
    "MR-48655-1": "completed_unconfirmed",
}


def test_statuses_match_spec():
    assert {i["id"]: i["status"] for i in LEDGER["issues"]} == SPEC


def test_every_source_has_a_type():
    for issue in LEDGER["issues"]:
        sources = [issue["report_source"], *(f["source"] for f in issue["tenant_followups"]),
                   *(c["source"] for c in issue["claims"])]
        if issue["tenant_confirmed_fixed"]:
            sources.append(issue["tenant_confirmed_fixed"])
        assert all(s["source_type"] in ("email", "portal") for s in sources), issue["id"]


def test_leak_conflict_comes_from_followup_after_completion():
    leak = next(i for i in LEDGER["issues"] if i["id"] == "MR-48213-1")
    [completed] = leak["claims"]
    [f] = leak["tenant_followups"]
    assert f["followup_type"] == "problem_persists"
    assert f["date"] > completed["date"]
    assert leak["evidence"] == []  # no photo: the conflict rests on the email alone
