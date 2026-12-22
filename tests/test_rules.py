import datetime as dt
import json
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from models import Evidence, Issue, LandlordClaim, Source, TenantFollowup
from pipeline import run_sample
from rules import RULES_FILE, apply_rules, load_config

DATA = Path(__file__).resolve().parent.parent / "sample_data"
EXPECTED = json.loads((DATA / "expected_ledger.json").read_text(encoding="utf-8"))
CFG = load_config()


@pytest.fixture(scope="module")
def ledger():
    return {i.id: i for i in run_sample().issues}


# --- sample data -------------------------------------------------------------
@pytest.mark.parametrize("exp", EXPECTED["issues"], ids=lambda e: e["id"])
def test_status_and_days_since_report_match_expected(ledger, exp):
    got = ledger[exp["id"]]
    fields = ("status", "days_since_report", "resolved_in_days", "closed_in_days", "unconfirmed_days")
    assert [getattr(got, f) for f in fields] == [exp[f] for f in fields]
    assert got.status_rule


def test_rejected_fake_claim_leaves_i3_no_response(ledger):
    assert ledger["I3"].status == "no_response"
    assert ledger["I3"].claims == []
    assert "m05" in ledger["I3"].status_rule


def test_status_rule_names_its_sources(ledger):
    assert all(s in ledger["I1"].status_rule for s in ("m03", "2026-09-05", "roach_kitchen.jpg", "m14"))
    assert all(s in ledger["MR-48213-1"].status_rule for s in ("MR-48213-1", "2026-12-08", "m15", "2026-12-14"))
    assert "mice.png" in ledger["I5"].status_rule and "m12" in ledger["I5"].status_rule
    assert "m10" in ledger["I4"].status_rule


def test_resolved_counts_to_as_of_and_resolved_in_days_to_confirmation(ledger):
    i4 = ledger["I4"]  # reported Oct 20, confirmed Oct 30, as_of Dec 20
    assert (i4.days_since_report, i4.resolved_in_days) == (61, 10)
    assert all(i.resolved_in_days is None for i in ledger.values() if i.status != "resolved")


def test_stale_after_days_in_rules_yaml_changes_i2(tmp_path):
    cfg = yaml.safe_load(RULES_FILE.read_text(encoding="utf-8"))
    cfg["stale_after_days"] = 200  # I2's promise (Sep 6) is 105 days old on Dec 20
    path = tmp_path / "rules.yaml"
    path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    ledger = {i.id: i for i in run_sample(config=load_config(path)).issues}
    assert ledger["I2"].status == "open"
    assert {i.id: i.status for i in run_sample().issues}["I2"] == "promise_outstanding"


def test_priority_order_comes_from_yaml():
    order = list(CFG.status_priority)
    order.remove("completed_unconfirmed")
    order.insert(0, "completed_unconfirmed")  # now outranks conflict
    ledger = {i.id: i for i in run_sample(config=CFG.model_copy(update={"status_priority": order})).issues}
    assert ledger["MR-48213-1"].status == "completed_unconfirmed"


@pytest.mark.parametrize("bad", [
    {"status_priority": ["resolved", "open"]},
    {"status_priority": list(CFG.status_priority) + ["open"]},
    {"stale_after_days": -1},
])
def test_invalid_config_rejected(bad):
    with pytest.raises(ValidationError):
        load_config(**bad)


# --- one test per rule, hand-built verified issues ----------------------------
D = dt.date
DATES = {"r1": D(2026, 9, 1), "c1": D(2026, 9, 10)}


def src(mid, verified=True, kind="email"):
    return Source(source_type=kind, message_id=mid, quote="q", verified=verified)


def claim(kind, date, mid="l1", verified=True):
    return LandlordClaim(claim_type=kind, date=date, source=src(mid, verified))


def photo(date, trust):
    return Evidence(file=f"{trust}.jpg", issue_id="X", date=date, date_trust=trust)


def followup(kind, date, verified=True):
    return TenantFollowup(followup_type=kind, date=date, source=src("t2", verified))


def status(**kw):
    issue = Issue(id="X", title="t", room=None, first_reported=D(2026, 9, 1), report_source=src("r1"), **kw)
    [out] = apply_rules([issue], DATES, CFG)
    return out


FIXED = claim("fixed", D(2026, 9, 5))


def test_rule1_resolved_beats_conflict():
    out = status(claims=[FIXED], evidence=[photo(D(2026, 9, 20), "exif")], tenant_confirmed_fixed=src("c1"))
    assert (out.status, out.days_since_report, out.resolved_in_days) == ("resolved", 110, 9)


def test_rule2_conflict_exif_photo_after_claim():
    assert status(claims=[FIXED], evidence=[photo(D(2026, 9, 6), "exif")]).status == "conflict"


def test_rule2_conflict_followup_persists_after_claim():
    assert status(claims=[FIXED], tenant_followups=[followup("problem_persists", D(2026, 9, 6))]).status == "conflict"


@pytest.mark.parametrize("kw", [
    {"evidence": [photo(D(2026, 9, 5), "exif")]},                         # same day, not later
    {"evidence": [photo(D(2026, 9, 2), "exif")]},                         # before the claim
    {"tenant_followups": [followup("status_request", D(2026, 9, 6))]},    # not "it persists"
    {"tenant_followups": [followup("problem_persists", D(2026, 9, 4))]},  # before the claim
])
def test_rule2_not_triggered(kw):
    assert status(claims=[FIXED], **kw).status == "completed_unconfirmed"


def test_rule2_uses_latest_fixed_claim():
    claims = [FIXED, claim("fixed", D(2026, 9, 15), "l2")]
    assert status(claims=claims, evidence=[photo(D(2026, 9, 10), "exif")]).status == "completed_unconfirmed"


def test_rule3_conflict_unverified_user_entered_photo():
    out = status(claims=[FIXED], evidence=[photo(D(2026, 9, 6), "user_entered")])
    assert out.status == "conflict_unverified"


def test_rule3_undated_photo_proves_nothing():
    assert status(claims=[FIXED], evidence=[photo(None, "none")]).status == "completed_unconfirmed"


def test_rule4_completed_unconfirmed():
    out = status(claims=[FIXED])
    assert out.status == "completed_unconfirmed"
    assert (out.closed_in_days, out.unconfirmed_days) == (4, (D(2026, 12, 20) - D(2026, 9, 5)).days)


def test_completion_durations_only_for_completed_unconfirmed(ledger):
    for i in ledger.values():
        has = i.closed_in_days is not None and i.unconfirmed_days is not None
        assert has == (i.status == "completed_unconfirmed"), i.id
    lock = ledger["MR-48655-1"]  # requested 12/02, completed 12/04, as_of 12/20
    assert (lock.days_since_report, lock.closed_in_days, lock.unconfirmed_days) == (18, 2, 16)


@pytest.mark.parametrize("promise_date,expected", [
    (D(2026, 11, 19), "promise_outstanding"),  # 31 days old
    (D(2026, 11, 20), "open"),                 # exactly 30: not MORE than stale_after_days
])
def test_rule5_promise_outstanding_threshold(promise_date, expected):
    assert status(claims=[claim("will_fix", promise_date)]).status == expected


def test_rule5_scheduled_counts_and_later_claim_cancels():
    assert status(claims=[claim("scheduled", D(2026, 9, 5))]).status == "promise_outstanding"
    later = [claim("will_fix", D(2026, 9, 5)), claim("info_request", D(2026, 9, 8), "l2")]
    assert status(claims=later).status == "open"


def test_rule6_no_response():
    assert status().status == "no_response"


def test_rule7_open():
    out = status(claims=[claim("info_request", D(2026, 9, 5))])
    assert out.status == "open" and "asked for information" in out.status_rule


# --- only verified sources count ----------------------------------------------
def test_unverified_claim_ignored():
    assert status(claims=[claim("fixed", D(2026, 9, 5), verified=False)]).status == "no_response"


def test_unverified_followup_and_confirmation_ignored():
    out = status(claims=[FIXED], tenant_followups=[followup("problem_persists", D(2026, 9, 6), verified=False)],
                 tenant_confirmed_fixed=src("c1", verified=False))
    assert out.status == "completed_unconfirmed"


def test_unverified_report_refused():
    issue = Issue(id="X", title="t", room=None, first_reported=D(2026, 9, 1), report_source=src("r1", False))
    with pytest.raises(ValueError, match="not verified"):
        apply_rules([issue], DATES, CFG)
