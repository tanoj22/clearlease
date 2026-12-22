"""Mock end-to-end run equals expected_ledger.json."""
import json
from pathlib import Path

import pytest

from parse import ThreadParseError
from pipeline import run_pipeline, run_sample

DATA = Path(__file__).resolve().parent.parent / "sample_data"
EXPECTED = json.loads((DATA / "expected_ledger.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def ledger():
    return run_sample()


def test_mock_end_to_end_equals_expected_ledger(ledger):
    assert ledger.as_of_date.isoformat() == EXPECTED["as_of_date"]
    got = [i.model_dump(mode="json", exclude={"status_rule"}) for i in ledger.issues]
    assert got == EXPECTED["issues"]


def test_trace(ledger):
    assert ledger.provider == "mock"
    assert [(r.issue_id, r.reason) for r in ledger.rejected] == [("I3", "quote not found")]
    assert ledger.warnings == []
    assert all(i.status_rule for i in ledger.issues)


@pytest.mark.parametrize("name", ["empty_thread.txt", "not_email.txt"])
def test_bad_thread_is_clear_error(name):
    with pytest.raises(ThreadParseError):
        run_pipeline((DATA / "edge_cases" / name).read_text(encoding="utf-8"))
