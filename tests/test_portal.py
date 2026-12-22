import datetime as dt
from pathlib import Path

import pytest

from portal import UNKNOWN_TITLE, PortalParseError, parse_portal, portal_issues

PAGE = (Path(__file__).resolve().parent.parent / "sample_data" / "portal_page.txt").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def requests():
    return parse_portal(PAGE)


@pytest.fixture(scope="module")
def issues(requests):
    return {i.id: i for i in portal_issues(requests)}


def test_four_requests_oldest_first(requests):
    assert [r.id for r in requests] == ["MR-47102-1", "MR-48213-1", "MR-48390-1", "MR-48655-1"]
    assert all(r.completed_on for r in requests)


def test_dates_and_requester(requests):
    leak = next(r for r in requests if r.number == "48213-1")
    assert (leak.requested_by, leak.requested_on, leak.completed_on) == (
        "tenant", dt.date(2026, 11, 16), dt.date(2026, 12, 8))
    manager = next(r for r in requests if r.number == "48390-1")
    assert (manager.requested_by, manager.description) == ("landlord", None)


def test_manager_created_issue(issues):
    i = issues["MR-48390-1"]
    assert (i.title, i.room) == (UNKNOWN_TITLE, None)
    assert i.report_source.quote == "Requested by Property Manager on 11/20/26"


def test_titles_and_rooms_by_code(issues):
    assert (issues["MR-48213-1"].title, issues["MR-48213-1"].room) == (
        "The living room ceiling leaks when it rains", "living room")
    assert (issues["MR-47102-1"].title, issues["MR-47102-1"].room) == (
        "The closet rod in the bedroom fell down", "bedroom")
    assert issues["MR-48655-1"].room is None


def test_completion_becomes_fixed_claim_with_portal_source(issues, requests):
    for r in requests:
        [claim] = issues[r.id].claims
        assert (claim.claim_type, claim.date) == ("fixed", r.completed_on)
        assert claim.source.source_type == "portal"
        assert claim.source.message_id == r.id
        assert claim.source.quote in r.text
        assert issues[r.id].report_source.quote in r.text


def test_open_request_without_completion_line():
    page = "Bathroom fan is loud.\nRequested by You on 12/10/26\nMaintenance Request #49001-1\n"
    [r] = parse_portal(page)
    assert r.completed_on is None
    assert portal_issues([r])[0].claims == []


def test_cards_without_blank_lines_between():
    page = PAGE.replace("\n\n", "\n")
    assert [r.id for r in parse_portal(page)] == [r.id for r in parse_portal(PAGE)]


@pytest.mark.parametrize("page,match", [
    ("", "empty"),
    ("   \n", "empty"),
    ("My landlord never answers.", "No maintenance requests found"),
    ("Leak.\nRequested by You on 11/16/26\nThis request was completed on 12/08/2026\n", "not followed by"),
])
def test_bad_pages_raise(page, match):
    with pytest.raises(PortalParseError, match=match):
        parse_portal(page)
