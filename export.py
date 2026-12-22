"""Dispute packets (markdown). Main output. Pure Python, no LLM.

Only verified facts appear. Every timeline entry carries its source: source type
plus message ID (email), request ID (portal) or file name (photo). Rejected facts
are listed in a footer by field, ID and reason; their quote text is never printed.

  python export.py      writes exports/ from the sample data (mock pipeline)
"""
from pathlib import Path

from models import Evidence, Issue, Ledger, Rejection

TRUST_LABEL = {
    "exif": "camera date (EXIF)",
    "user_entered": "user-entered date (not verified)",
    "none": "no date (unverified)",
}
PACKET_FILE = "dispute_packet.md"


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def _src(source) -> str:
    return f"{source.source_type} `{source.message_id}`"


def _quote(text: str) -> str:
    return '"' + text.replace("\n", " ") + '"'


def timeline(issue: Issue, record_dates: dict) -> list[tuple]:
    """(date, sort_key, line) for every dated verified fact, oldest first."""
    rows = []
    r = issue.report_source
    if r.verified:
        who = "Property manager created request" if r.quote.startswith("Requested by Property Manager") \
            else "Tenant reported"
        rows.append((issue.first_reported, 0, f"{who} · {_src(r)} · {_quote(r.quote)}"))
    for c in issue.claims:
        if c.source.verified:
            what = ("Portal marked completed" if c.source.source_type == "portal"
                    else f"Landlord: {c.claim_type.replace('_', ' ')}")
            rows.append((c.date, 1, f"{what} · {_src(c.source)} · {_quote(c.source.quote)}"))
    for f in issue.tenant_followups:
        if f.source.verified:
            what = {"problem_persists": "Tenant: problem persists",
                    "status_request": "Tenant: asked for an update"}.get(f.followup_type, "Tenant follow-up")
            rows.append((f.date, 2, f"{what} · {_src(f.source)} · {_quote(f.source.quote)}"))
    c = issue.tenant_confirmed_fixed
    if c and c.verified:
        rows.append((record_dates[c.message_id], 3, f"Tenant confirmed fixed · {_src(c)} · {_quote(c.quote)}"))
    for e in issue.evidence:
        if e.date:
            rows.append((e.date, 4, f"Photo taken · photo `{e.file}` · {TRUST_LABEL[e.date_trust]}"))
    return sorted(rows, key=lambda x: (x[0], x[1]))


def _evidence_table(evidence: list[Evidence]) -> list[str]:
    if not evidence:
        return ["No photos tagged to this issue."]
    lines = ["| File | Date | Trust | Note |", "|---|---|---|---|"]
    for e in evidence:
        lines.append(f"| `{e.file}` | {e.date or '-'} | {TRUST_LABEL[e.date_trust]} | {_cell(e.date_note or '')} |")
    return lines


def _durations(issue: Issue) -> str:
    parts = [f"{issue.days_since_report} days since report"]
    if issue.closed_in_days is not None:
        parts.append(f"marked completed {issue.closed_in_days} days after report")
        parts.append(f"unconfirmed for {issue.unconfirmed_days} days")
    return "; ".join(parts)


def _footer(rejected: list[Rejection]) -> list[str]:
    lines = ["## Excluded facts", ""]
    if not rejected:
        return lines + ["None: every extracted fact was verified against its source."]
    lines += ["These facts were extracted but failed verification, so they are not used above. "
              "Their text is not reproduced.", "",
              "| Issue | Field | Cited source | Reason |", "|---|---|---|---|"]
    for r in rejected:
        lines.append(f"| {r.issue_id or '-'} | {r.field} | `{r.message_id}` | {r.reason} |")
    return lines


def issue_section(issue: Issue, ledger: Ledger, level: int = 1) -> list[str]:
    h = "#" * level
    lines = [
        f"{h} {issue.id}: {issue.title}", "",
        f"- Status: **{issue.status}**",
        f"- Why: {issue.status_rule}",
        f"- Room: {issue.room or 'not stated'}",
        f"- First reported: {issue.first_reported} ({_durations(issue)}, as of {ledger.as_of_date})",
        "", f"{h}# Timeline", "",
    ]
    lines += [f"- **{d}** · {text}" for d, _, text in timeline(issue, ledger.record_dates)]
    lines += ["", f"{h}# Evidence", ""] + _evidence_table(issue.evidence)
    return lines


def issue_packet(issue: Issue, ledger: Ledger) -> str:
    rejected = [r for r in ledger.rejected if r.issue_id == issue.id]
    return "\n".join(issue_section(issue, ledger) + [""] + _footer(rejected)) + "\n"


def tenant_todo(issues: list[Issue]) -> list[str]:
    """What the tenant can do themselves before escalating."""
    todo = []
    for i in issues:
        if i.status == "completed_unconfirmed":
            todo.append(f"- [ ] {i.id} ({i.title}): marked completed {i.unconfirmed_days} days ago. "
                        "Check the repair yourself; if it holds, record a confirmation, if not, report it.")
        elif i.status == "conflict_unverified":
            todo.append(f"- [ ] {i.id} ({i.title}): your photo has no camera date. "
                        "Take a new photo with the phone camera (EXIF date) to make this a verified conflict.")
    return ["## Tenant to-do", ""] + (todo or ["Nothing to check yourself right now."])


def combined_packet(ledger: Ledger, unit: str = "Unit 4B") -> str:
    issues = [i for i in ledger.issues if i.status != "resolved"]
    lines = [
        f"# Dispute packet: {unit}", "",
        f"As of {ledger.as_of_date}. {len(issues)} unresolved issues. Every quote below was checked "
        "word for word against the email or portal page it cites.", "",
        "| Issue | Title | Status | Days since report | Sources |", "|---|---|---|---|---|",
    ]
    for i in issues:
        types = sorted({i.report_source.source_type, *(c.source.source_type for c in i.claims),
                        *(f.source.source_type for f in i.tenant_followups)})
        lines.append(f"| {i.id} | {_cell(i.title)} | {i.status} | {i.days_since_report} | {'+'.join(types)} |")
    lines += [""] + tenant_todo(issues)
    for i in issues:
        lines += ["", "---", ""] + issue_section(i, ledger, level=2)
    lines += ["", "---", ""] + _footer(ledger.rejected)
    return "\n".join(lines) + "\n"


def write_exports(ledger: Ledger, out_dir: Path) -> list[Path]:
    from draft import followup_email

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = [out_dir / PACKET_FILE]
    written[0].write_text(combined_packet(ledger), encoding="utf-8")
    for i in ledger.issues:
        p = out_dir / f"{i.id}.md"
        p.write_text(issue_packet(i, ledger), encoding="utf-8")
        written.append(p)
    email = out_dir / "followup_email.txt"
    email.write_text(followup_email(ledger, PACKET_FILE), encoding="utf-8")
    return written + [email]


if __name__ == "__main__":
    from pipeline import run_sample

    for path in write_exports(run_sample(), Path(__file__).resolve().parent / "exports"):
        print(path)
