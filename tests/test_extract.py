import json
from pathlib import Path

import pytest

from extract import ExtractionError, extract_issues
from llm import LLMError, MockLLM, get_llm
from parse import parse_thread
from portal import parse_portal, portal_issues

DATA = Path(__file__).resolve().parent.parent / "sample_data"
THREAD = (DATA / "thread.txt").read_text(encoding="utf-8")
PAGE = (DATA / "portal_page.txt").read_text(encoding="utf-8")
EXPECTED = json.loads((DATA / "expected_ledger.json").read_text(encoding="utf-8"))["issues"]
FABRICATED = "Our maintenance team repaired the cupboard door hinge on November 28."


@pytest.fixture(scope="module")
def messages():
    return parse_thread(THREAD)


@pytest.fixture(scope="module")
def portal():
    return portal_issues(parse_portal(PAGE))


@pytest.fixture(scope="module")
def result(messages, portal):
    return extract_issues(messages, MockLLM(), portal=portal)


def src(s):
    return {"source_type": s.source_type, "message_id": s.message_id, "quote": s.quote}


def exp_src(s):
    return {k: s[k] for k in ("source_type", "message_id", "quote")}


def test_default_provider_is_mock(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    assert get_llm().name == "mock"


def test_one_ledger_email_then_portal_issues(result):
    assert [i.id for i in result.issues] == [e["id"] for e in EXPECTED]
    assert result.provider == "mock"
    assert result.rejected == []  # ids all exist; quote checks are verify.py


def test_no_issue_from_rent_receipt_or_leak_email(result):
    reports = {i.report_source.message_id for i in result.issues}
    assert not reports & {"m13", "m14", "m15"}


def test_m15_links_to_portal_leak(result):
    leak = next(i for i in result.issues if i.id == "MR-48213-1")
    [f] = leak.tenant_followups
    assert (f.followup_type, f.date.isoformat()) == ("problem_persists", "2026-12-14")
    assert src(f.source) == {"source_type": "email", "message_id": "m15",
                             "quote": "The living room ceiling leak is back."}
    # the portal completion claim is still there, from the portal
    assert [(c.claim_type, c.source.source_type) for c in leak.claims] == [("fixed", "portal")]


def test_matches_expected_ledger_except_planted_claim(result):
    for issue, exp in zip(result.issues, EXPECTED):
        assert (issue.id, issue.title, issue.room, issue.first_reported.isoformat()) == \
               (exp["id"], exp["title"], exp["room"], exp["first_reported"])
        assert src(issue.report_source) == exp_src(exp["report_source"])
        assert [(f.followup_type, f.date.isoformat(), src(f.source)) for f in issue.tenant_followups] == [
            (f["followup_type"], f["date"], exp_src(f["source"])) for f in exp["tenant_followups"]]
        claims = [c for c in issue.claims if c.source.quote != FABRICATED]
        assert [(c.claim_type, c.date.isoformat(), src(c.source)) for c in claims] == [
            (c["claim_type"], c["date"], exp_src(c["source"])) for c in exp["claims"]]
        confirmed = issue.tenant_confirmed_fixed
        assert (src(confirmed) if confirmed else None) == (
            exp_src(exp["tenant_confirmed_fixed"]) if exp["tenant_confirmed_fixed"] else None)


def test_every_source_has_type_and_nothing_verified_yet(result):
    for issue in result.issues:
        sources = [issue.report_source, *(f.source for f in issue.tenant_followups),
                   *(c.source for c in issue.claims)]
        assert all(s.source_type in ("email", "portal") and not s.verified for s in sources)
        assert issue.status is None and issue.days_since_report is None


def test_mock_contains_one_fabricated_quote_for_step_3(result, messages):
    """Guard: the planted hallucination is present and really is in no message."""
    i3 = next(i for i in result.issues if i.id == "I3")
    [claim] = i3.claims
    assert (claim.claim_type, claim.source.message_id, claim.source.quote) == ("fixed", "m13", FABRICATED)
    assert all(FABRICATED not in m.body for m in messages)


def test_input_portal_issues_not_mutated(messages, portal):
    extract_issues(messages, MockLLM(), portal=portal)
    assert next(p for p in portal if p.id == "MR-48213-1").tenant_followups == []


class FakeLLM:
    name = "fake"

    def __init__(self, payload):
        self.payload = payload

    def complete_json(self, task, system, user, schema):
        return self.payload


def raw_issue(**overrides):
    base = {"id": "I1", "title": "Mice", "room": None,
            "report": {"message_id": "m11", "quote": "There are mice in the pantry."},
            "tenant_followups": [], "claims": [], "tenant_confirmed_fixed": None}
    return {**base, **overrides}


LEAK_FOLLOWUP = {"followup_type": "problem_persists", "message_id": "m15",
                 "quote": "The living room ceiling leak is back."}


def link(issue_id="MR-48213-1", followups=(LEAK_FOLLOWUP,)):
    return {"issue_id": issue_id, "tenant_followups": list(followups), "claims": [],
            "tenant_confirmed_fixed": None}


def test_unknown_message_id_is_rejected_not_kept(messages):
    payload = {"portal_links": [], "issues": [
        raw_issue(),
        raw_issue(id="I2", report={"message_id": "m99", "quote": "ghost"}),
        raw_issue(id="I3", claims=[{"claim_type": "fixed", "message_id": "m77", "quote": "done"}]),
    ]}
    res = extract_issues(messages, FakeLLM(payload))
    assert [i.id for i in res.issues] == ["I1", "I3"]
    assert res.issues[1].claims == []
    assert [(r.issue_id, r.field, r.reason) for r in res.rejected] == [
        ("I2", "report", "unknown message_id"), ("I3", "claims[0]", "unknown message_id")]


def test_link_to_unknown_portal_issue_is_rejected(messages, portal):
    res = extract_issues(messages, FakeLLM({"issues": [], "portal_links": [link("MR-00000-0")]}), portal=portal)
    assert all(not i.tenant_followups for i in res.issues)
    assert [(r.issue_id, r.reason) for r in res.rejected] == [("MR-00000-0", "unknown portal issue")]


def test_linked_email_never_creates_new_issue(messages, portal):
    """LLM both links m15 AND reports it as a new issue: code drops the duplicate."""
    dup = raw_issue(id="I6", title="Ceiling leak",
                    report={"message_id": "m15", "quote": "The living room ceiling leak is back."})
    res = extract_issues(messages, FakeLLM({"issues": [dup], "portal_links": [link()]}), portal=portal)
    assert "I6" not in [i.id for i in res.issues]
    assert [(r.issue_id, r.reason) for r in res.rejected] == [("I6", "duplicate of a linked portal issue")]
    leak = next(i for i in res.issues if i.id == "MR-48213-1")
    assert [f.source.message_id for f in leak.tenant_followups] == ["m15"]


@pytest.mark.parametrize("payload", [
    {"portal_links": [], "issues": [raw_issue(claims=[{"claim_type": "maybe", "message_id": "m12", "quote": "x"}])]},
    {"portal_links": [], "issues": [raw_issue(status="resolved")]},  # LLM may not set status
    {"portal_links": [], "issues": [raw_issue(tenant_followups=[{"message_id": "m14", "quote": "x"}])]},  # untyped
    {"issues": []},  # portal_links required
    {"wrong": []},
])
def test_schema_violations_raise(messages, payload):
    with pytest.raises(ExtractionError):
        extract_issues(messages, FakeLLM(payload))


def test_issue_id_colliding_with_portal_id_raises(messages, portal):
    payload = {"portal_links": [], "issues": [raw_issue(id="MR-48213-1")]}
    with pytest.raises(ExtractionError, match="duplicate issue ids"):
        extract_issues(messages, FakeLLM(payload), portal=portal)


def test_mock_without_recording_raises_clear_error(messages):
    with pytest.raises(LLMError, match="no recorded response"):
        extract_issues(messages[:3], MockLLM())
