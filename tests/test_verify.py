import datetime as dt
import json
from pathlib import Path

import pytest

from extract import extract_issues
from llm import MockLLM
from models import Issue, LandlordClaim, Source, TenantFollowup
from parse import parse_thread
from portal import parse_portal, portal_issues
from verify import (
    attach_evidence,
    earliest_record,
    load_photos,
    match_quote,
    normalize,
    read_photo,
    verify_issues,
)

DATA = Path(__file__).resolve().parent.parent / "sample_data"
EDGE = DATA / "edge_cases"
AS_OF = dt.date(2026, 12, 20)
FABRICATED = "Our maintenance team repaired the cupboard door hinge on November 28."
EXPECTED = json.loads((DATA / "expected_ledger.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def messages():
    return parse_thread((DATA / "thread.txt").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def requests():
    return parse_portal((DATA / "portal_page.txt").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def body(messages):
    return {m.id: m.body for m in messages}


@pytest.fixture(scope="module")
def verified(messages, requests):
    extracted = extract_issues(messages, MockLLM(), portal=portal_issues(requests))
    return verify_issues(extracted.issues, messages, requests)


# --- match_quote ------------------------------------------------------------
def test_exact(body):
    assert match_quote("We will replace the fridge.", body["m04"]) == ("exact", "We will replace the fridge.", 100.0)


def test_smart_quotes_normalized(body):
    # m04 has a curly apostrophe; the quote uses a straight one.
    assert "We\u2019re" in body["m04"]
    method, quote, _ = match_quote("We're sorry about the condition of the appliance.", body["m04"])
    assert method == "normalized" and quote == "We're sorry about the condition of the appliance."


def test_whitespace_normalized(body):
    method, quote, _ = match_quote("We  will replace\nthe   fridge.", body["m04"])
    assert (method, quote) == ("normalized", "We will replace the fridge.")


def test_one_char_typo_is_fuzzy_and_replaced_by_message_text(body):
    method, quote, score = match_quote("Our techncian fixed it today.", body["m09"])
    assert method == "fuzzy" and score >= 95
    assert quote == "Our technician fixed it today."  # stored text comes from the message


def test_fabricated_quote_rejected(body):
    assert match_quote(FABRICATED, body["m13"]) is None
    assert all(match_quote(FABRICATED, b) is None for b in body.values())


def test_paraphrase_rejected(body):
    assert match_quote("The exterminator finished the kitchen this morning.", body["m03"]) is None


@pytest.mark.parametrize("quote,mid", [
    ("Amount: $1,880.00", "m13"),                             # one digit off in an amount
    ("Date received: December 7, 2026", "m13"),               # one digit off in a date
    ("Confirmation number: HPM-2026-12-4B-0198", "m13"),
])
def test_fuzzy_never_changes_a_number(body, quote, mid):
    assert match_quote(quote, body[mid]) is None


def test_short_quote_never_fuzzy(body):
    assert match_quote("We wil replace", body["m04"]) is None


def test_quote_from_another_message_rejected(body):
    assert match_quote("We will replace the fridge.", body["m03"]) is None


def test_normalize():
    assert normalize("\u201cDone\u201d \u2013 it\u2019s\u00a0fixed\u2026  ") == '"Done" - it\'s fixed...'


# --- verify_issues on the mock run -------------------------------------------
def test_only_the_fabricated_claim_is_rejected(verified):
    assert [(r.issue_id, r.field, r.message_id, r.quote, r.reason) for r in verified.rejected] == [
        ("I3", "claims[0]", "m13", FABRICATED, "quote not found")]
    i3 = next(i for i in verified.issues if i.id == "I3")
    assert i3.claims == []  # so rules.py will see no landlord claim -> no_response


def test_every_kept_source_verified(verified):
    assert len(verified.issues) == 9
    for issue in verified.issues:
        sources = [issue.report_source, *(f.source for f in issue.tenant_followups),
                   *(c.source for c in issue.claims)]
        if issue.tenant_confirmed_fixed:
            sources.append(issue.tenant_confirmed_fixed)
        assert all(s.verified for s in sources), issue.id


def test_portal_and_link_quotes_checked(verified):
    by = {(c.issue_id, c.field): c for c in verified.checks}
    assert by[("MR-48213-1", "report")].source_type == "portal"
    assert by[("MR-48213-1", "claims[0]")].source_type == "portal"
    assert (by[("MR-48213-1", "tenant_followups[0]")].source_type,
            by[("MR-48213-1", "tenant_followups[0]")].message_id) == ("email", "m15")


def test_end_to_end_matches_expected_ledger_except_rules(messages, requests, verified):
    """parse -> portal -> extract (mock) -> verify -> photos equals expected, minus status/days_since_report."""
    earliest = earliest_record(messages, requests)
    evidence, warnings = load_photos(DATA / "photo_tags.json", DATA / "photos", earliest, AS_OF)
    issues, attach_warnings = attach_evidence(verified.issues, evidence)
    assert warnings == attach_warnings == []
    rules_fields = {'status_rule', 'closed_in_days', 'resolved_in_days', 'unconfirmed_days', 'days_since_report', 'status'}
    got = [i.model_dump(mode="json", exclude=rules_fields) for i in issues]
    want = [{k: v for k, v in e.items() if k not in rules_fields} for e in EXPECTED["issues"]]
    assert got == want


# --- verify_issues on hand-built cases ---------------------------------------
def email(mid, quote):
    return Source(source_type="email", message_id=mid, quote=quote)


def issue(**kw):
    base = dict(id="X1", title="t", room=None, first_reported=dt.date(2026, 9, 3),
                report_source=email("m01", "I'm seeing roaches in the kitchen"))
    return Issue(**{**base, **kw})


def test_rejected_report_drops_issue(messages):
    res = verify_issues([issue(report_source=email("m01", "There is a snake in the bath."))], messages)
    assert res.issues == []
    assert [(r.field, r.reason) for r in res.rejected] == [("report", "quote not found")]


def test_claim_must_cite_landlord_and_followup_tenant(messages):
    bad_claim = LandlordClaim(claim_type="fixed", date=dt.date(2026, 9, 3),
                              source=email("m01", "I'm seeing roaches in the kitchen"))
    bad_followup = TenantFollowup(followup_type="other", date=dt.date(2026, 9, 5),
                                  source=email("m03", "The extermination was completed"))
    res = verify_issues([issue(claims=[bad_claim], tenant_followups=[bad_followup])], messages)
    [kept] = res.issues
    assert kept.claims == [] and kept.tenant_followups == []
    assert [(r.field, r.reason) for r in res.rejected] == [
        ("claims[0]", "cites a tenant message, expected landlord"),
        ("tenant_followups[0]", "cites a landlord message, expected tenant")]


def test_unknown_email_and_portal_ids(messages, requests):
    portal_src = Source(source_type="portal", message_id="MR-00000-0", quote="x")
    res = verify_issues([issue(report_source=email("m99", "x")), issue(id="X2", report_source=portal_src)],
                        messages, requests)
    assert [r.reason for r in res.rejected] == ["unknown message_id", "unknown portal request"]


def test_portal_quote_must_be_in_its_own_card(messages, requests):
    wrong = Source(source_type="portal", message_id="MR-47102-1",
                   quote="This request was completed on 12/08/2026")  # leak's date, not the closet rod's
    res = verify_issues([issue(report_source=wrong)], messages, requests)
    assert [r.reason for r in res.rejected] == ["quote not found"]


def test_input_not_mutated(messages):
    original = issue()
    verify_issues([original], messages)
    assert original.report_source.verified is False


# --- photos -----------------------------------------------------------------
SEP_3 = dt.date(2026, 9, 3)


def test_sample_photo_trust(messages, requests):
    evidence, warnings = load_photos(DATA / "photo_tags.json", DATA / "photos",
                                     earliest_record(messages, requests), AS_OF)
    assert warnings == []
    assert {(e.file, e.date_trust, str(e.date)) for e in evidence} == {
        ("roach_kitchen.jpg", "exif", "2026-09-12"),
        ("fridge.jpg", "exif", "2026-09-04"),
        ("cupboard.jpg", "exif", "2026-09-15"),
        ("thermostat.jpg", "exif", "2026-10-22"),
        ("mice.png", "user_entered", "2026-11-20"),
    }


def test_exif_beats_user_entered():
    ev, _ = read_photo(DATA / "photos" / "fridge.jpg", "I2", dt.date(2026, 12, 1), SEP_3, AS_OF)
    assert (ev.date_trust, ev.date) == ("exif", dt.date(2026, 9, 4))


def test_no_exif_no_user_date_is_none():
    ev, warning = read_photo(DATA / "photos" / "mice.png", "I5", None, SEP_3, AS_OF)
    assert (ev.date_trust, ev.date, ev.date_note, warning) == ("none", None, None, None)


def test_corrupted_image_skipped_with_warning():
    ev, warning = read_photo(EDGE / "corrupted.jpg", "I1", None, SEP_3, AS_OF)
    assert ev is None and "corrupted.jpg: not a readable image, skipped" in warning


def test_missing_file_skipped_with_warning():
    ev, warning = read_photo(EDGE / "nope.jpg", "I1", None, SEP_3, AS_OF)
    assert ev is None and "skipped" in warning


@pytest.mark.parametrize("file,phrase", [
    ("future.jpg", "after the as-of date"),
    ("before_thread.jpg", "before the first record"),
])
def test_implausible_exif_downgraded_to_none(file, phrase):
    ev, warning = read_photo(EDGE / file, "I1", None, SEP_3, AS_OF)
    assert (ev.date_trust, ev.date) == ("none", None)
    assert phrase in ev.date_note and warning == f"{file}: {ev.date_note}"


def test_implausible_user_date_downgraded():
    ev, _ = read_photo(DATA / "photos" / "mice.png", "I5", dt.date(2027, 2, 1), SEP_3, AS_OF)
    assert (ev.date_trust, ev.date) == ("none", None) and "user-entered date" in ev.date_note


def test_edge_case_tags_file():
    evidence, warnings = load_photos(EDGE / "photo_tags.json", EDGE, SEP_3, AS_OF)
    assert [e.file for e in evidence] == ["future.jpg", "before_thread.jpg"]
    assert all(e.date_trust == "none" for e in evidence)
    assert len(warnings) == 3 and "corrupted.jpg" in warnings[0]


def test_photo_tagged_to_unknown_issue_warns():
    ev, _ = read_photo(DATA / "photos" / "fridge.jpg", "I99", None, SEP_3, AS_OF)
    issues, warnings = attach_evidence([issue()], [ev])
    assert issues[0].evidence == [] and warnings == ["fridge.jpg: tagged to unknown issue I99, not attached"]
