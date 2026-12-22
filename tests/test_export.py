import re

import pytest

from draft import followup_email
from export import TRUST_LABEL, combined_packet, issue_packet, write_exports
from pipeline import run_sample

FABRICATED = "Our maintenance team repaired the cupboard door hinge on November 28."
SOURCE = re.compile(r"· (email|portal|photo) `[^`]+`")


@pytest.fixture(scope="module")
def ledger():
    return run_sample()


@pytest.fixture(scope="module")
def by_id(ledger):
    return {i.id: i for i in ledger.issues}


@pytest.fixture(scope="module")
def combined(ledger):
    return combined_packet(ledger)


@pytest.fixture(scope="module")
def packets(ledger):
    return {i.id: issue_packet(i, ledger) for i in ledger.issues}


def timeline_lines(md: str) -> list[str]:
    """Bullet lines in every Timeline section."""
    out, inside = [], False
    for line in md.splitlines():
        if line.lstrip("#").strip() == "Timeline" and line.startswith("#"):
            inside = True
        elif line.startswith("#"):
            inside = False
        elif inside and line.startswith("- "):
            out.append(line)
    return out


def test_no_rejected_quotes_anywhere(ledger, combined, packets):
    email = followup_email(ledger)
    for text in [combined, email, *packets.values()]:
        assert FABRICATED not in text
        for r in ledger.rejected:
            assert r.quote not in text


def test_rejected_fact_listed_in_footer(combined, packets):
    for text in (combined, packets["I3"]):
        footer = text.split("Excluded facts")[1]
        assert "| I3 | claims[0] | `m13` | quote not found |" in footer
    assert "None: every extracted fact was verified" in packets["I1"]


def test_every_timeline_entry_has_a_source(combined, packets):
    lines = timeline_lines(combined) + [l for p in packets.values() for l in timeline_lines(p)]
    assert lines
    for line in lines:
        assert re.match(r"- \*\*\d{4}-\d{2}-\d{2}\*\* · ", line), line
        assert SOURCE.search(line), line


def test_timeline_quotes_are_verified_text(ledger, packets):
    for issue in ledger.issues:
        sources = [issue.report_source, *(c.source for c in issue.claims),
                   *(f.source for f in issue.tenant_followups)]
        for s in sources:
            assert f'"{s.quote}"' in packets[issue.id]


def test_timeline_in_date_order(packets):
    for md in packets.values():
        dates = [l[4:14] for l in timeline_lines(md)]
        assert dates == sorted(dates)


def test_resolved_excluded_from_combined(by_id, combined):
    assert by_id["I4"].status == "resolved"
    assert "I4" not in combined and "Heater not working" not in combined
    summary = combined.split("\n---\n")[0]
    rows = [l for l in summary.splitlines() if re.match(r"\| (I\d|MR-)", l)]
    assert len(rows) == 8


def test_photo_trust_labels(packets):
    assert "| `roach_kitchen.jpg` | 2026-09-12 | camera date (EXIF) |" in packets["I1"]
    assert "| `mice.png` | 2026-11-20 | user-entered date (not verified) |" in packets["I5"]
    assert "No photos tagged to this issue." in packets["MR-48213-1"]


def test_durations_shown_for_completed_unconfirmed(packets):
    assert "18 days since report; marked completed 2 days after report; unconfirmed for 16 days" \
           in packets["MR-48655-1"]


def test_email_only_landlord_asks_and_cites_packet(ledger):
    email = followup_email(ledger)
    assert "dispute_packet.md" in email and "Not sent automatically" in email
    for i in ledger.issues:
        wanted = i.status in ("conflict", "no_response", "promise_outstanding")
        assert (f"({i.id}," in email) == wanted, i.id
    assert sorted(i.id for i in ledger.issues if f"({i.id}," in email) == ["I1", "I2", "I3", "MR-48213-1"]
    assert "my email m15 on 2026-12-14" in email


def test_tenant_todo_section(combined):
    todo = combined.split("## Tenant to-do")[1].split("\n---\n")[0]
    items = [l for l in todo.splitlines() if l.startswith("- [ ]")]
    assert sorted(l.split()[3] for l in items) == ["I5", "MR-47102-1", "MR-48390-1", "MR-48655-1"]
    assert "camera date" in next(l for l in items if " I5 " in l)
    assert "Check the repair yourself" in next(l for l in items if "MR-48655-1" in l)


def test_write_exports(ledger, tmp_path):
    paths = write_exports(ledger, tmp_path)
    assert {p.name for p in paths} >= {"dispute_packet.md", "I1.md", "MR-48213-1.md", "followup_email.txt"}
