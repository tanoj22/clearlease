"""Rule: message dates are the local date from the Date header, never UTC.

m10 (Oct 30 20:12 -0400) and m11 (Nov 2 21:47 -0500) are both on the NEXT
day in UTC, so converting to UTC would shift them by one day.
"""
import datetime as dt
import json
import re
from email import message_from_string
from email.utils import parsedate_to_datetime
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parent.parent / "sample_data"
THREAD = (DATA / "thread.txt").read_text(encoding="utf-8")

CASES = [
    # id, local date, UTC date (the wrong answer), expected offset
    ("m10", dt.date(2026, 10, 30), dt.date(2026, 10, 31), "-0400"),
    ("m11", dt.date(2026, 11, 2), dt.date(2026, 11, 3), "-0500"),
]


def header_dates() -> dict[str, str]:
    """Message-ID -> raw Date header, read straight from thread.txt."""
    out = {}
    for block in re.split(r"\n-{20,}\n", THREAD):
        msg = message_from_string(block.strip())
        mid = msg["Message-ID"].strip("<>").split("@")[0]
        out[mid] = msg["Date"]
    return out


@pytest.mark.parametrize("mid,local,utc,offset", CASES)
def test_thread_header_local_date_differs_from_utc(mid, local, utc, offset):
    raw = header_dates()[mid]
    assert raw.endswith(offset)
    parsed = parsedate_to_datetime(raw)
    assert parsed.date() == local
    assert parsed.astimezone(dt.timezone.utc).date() == utc  # the trap exists


def test_expected_ledger_uses_local_date_for_m11():
    ledger = json.loads((DATA / "expected_ledger.json").read_text(encoding="utf-8"))
    i5 = next(i for i in ledger["issues"] if i["id"] == "I5")
    assert i5["report_source"]["message_id"] == "m11"
    assert i5["first_reported"] == "2026-11-02"


@pytest.mark.parametrize("mid,local,utc,offset", CASES)
def test_parser_keeps_local_date(mid, local, utc, offset):
    parse = pytest.importorskip("parse", reason="parse.py not built yet (build step 2)")
    messages = {m.id: m for m in parse.parse_thread(THREAD)}
    assert messages[mid].date == local
