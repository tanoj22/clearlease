import datetime as dt
from pathlib import Path

import pytest

from parse import ThreadParseError, parse_thread

THREAD = (Path(__file__).resolve().parent.parent / "sample_data" / "thread.txt").read_text(encoding="utf-8")
LANDLORD_IDS = {"m03", "m04", "m07", "m09", "m12", "m13"}


@pytest.fixture(scope="module")
def messages():
    return parse_thread(THREAD)


def test_sample_thread_ids_sequential_and_chronological(messages):
    assert [m.id for m in messages] == [f"m{n:02d}" for n in range(1, 16)]
    dates = [m.date for m in messages]
    assert dates == sorted(dates)


def test_roles(messages):
    for m in messages:
        assert m.role == ("landlord" if m.id in LANDLORD_IDS else "tenant"), m.id


def test_m13_is_rent_receipt_and_m14_is_tenant_followup(messages):
    by_id = {m.id: m for m in messages}
    assert by_id["m13"].role == "landlord"
    assert "rent payment" in by_id["m13"].body
    assert by_id["m14"].role == "tenant"
    assert by_id["m14"].body.startswith("Hi,\n\nStill waiting on the new fridge.")
    assert by_id["m13"].date == by_id["m14"].date == dt.date(2026, 12, 1)


def test_m15_is_tenant_leak_email_after_portal_completion(messages):
    m15 = messages[-1]
    assert (m15.id, m15.role, m15.date) == ("m15", "tenant", dt.date(2026, 12, 14))
    assert "The living room ceiling leak is back." in m15.body
    assert m15.date > dt.date(2026, 12, 8)  # portal completion of MR-48213-1


def test_body_excludes_headers(messages):
    assert "Message-ID" not in messages[0].body
    assert messages[0].sender == "Jordan Lee <jordan.lee@example.com>"
    assert messages[0].subject == "Unit 4B - roaches in kitchen"


@pytest.mark.parametrize("text", ["", "   \n\t\n", None])
def test_empty_input_raises(text):
    with pytest.raises(ThreadParseError, match="empty"):
        parse_thread(text)


@pytest.mark.parametrize("text", [
    "The sink is broken and nobody answers my calls.",
    "Subject: hello\n\nno sender or date here",
    "From: someone@example.com\nDate: not a date\n\nbody",
])
def test_non_email_text_raises(text):
    with pytest.raises(ThreadParseError, match="No email messages found"):
        parse_thread(text)


def test_single_eml_without_message_id_gets_positional_id():
    eml = ("From: Jordan Lee <jordan.lee@example.com>\n"
           "Date: Mon, 02 Nov 2026 21:47:00 -0500\n"
           "Subject: test\n\nThere are mice in the pantry.\n")
    [m] = parse_thread(eml)
    assert (m.id, m.role, m.date) == ("m01", "tenant", dt.date(2026, 11, 2))


def test_tenant_email_override():
    text = THREAD
    msgs = parse_thread(text, tenant_email="maintenance@harborpm.example")
    assert {m.id for m in msgs if m.role == "tenant"} == LANDLORD_IDS
