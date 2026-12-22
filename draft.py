"""Follow-up email draft (secondary output). Pure Python template, no LLM, never sent.

Covers only issues where the landlord has something to answer (EMAIL_STATUSES):
conflict, no_response, promise_outstanding. completed_unconfirmed and
conflict_unverified are tenant to-dos (see the combined packet), not landlord asks.
Verified facts only; cites the dispute packet. The tenant reviews and sends it.
"""
from models import Issue, Ledger

EMAIL_STATUSES = ("conflict", "no_response", "promise_outstanding")


def _fixed(issue: Issue):
    fixed = [c for c in issue.claims if c.source.verified and c.claim_type == "fixed"]
    return fixed[-1] if fixed else None


def _ref(source) -> str:
    return ("portal request " if source.source_type == "portal" else "email ") + source.message_id


def issue_paragraph(issue: Issue) -> str:
    head = f"- {issue.title} ({issue.id}, first reported {issue.first_reported}):"
    fixed = _fixed(issue)
    if issue.status == "conflict":
        later = [f"{e.file} taken {e.date}" for e in issue.evidence
                 if e.date_trust == "exif" and e.date and e.date > fixed.date]
        later += [f"my email {f.source.message_id} on {f.date}" for f in issue.tenant_followups
                  if f.source.verified and f.followup_type == "problem_persists" and f.date > fixed.date]
        return (f"{head} this was reported as fixed on {fixed.date} ({_ref(fixed.source)}), "
                f"but the problem continued afterwards ({'; '.join(later)}). Please arrange a repair.")
    if issue.status == "conflict_unverified":
        return (f"{head} this was reported as fixed on {fixed.date} ({_ref(fixed.source)}). "
                "I still see the problem and have a photo taken after that date. Please arrange "
                "an inspection; I will send a camera-dated photo.")
    if issue.status == "completed_unconfirmed":
        return (f"{head} {_ref(fixed.source)} was marked completed on {fixed.date}. "
                "I have not confirmed the repair. Please tell me what work was done and when.")
    if issue.status == "promise_outstanding":
        promise = [c for c in issue.claims if c.source.verified][-1]
        return (f"{head} on {promise.date} you wrote \"{promise.source.quote}\" ({_ref(promise.source)}). "
                "I have not had an update since. Please confirm a date.")
    if issue.status == "no_response":
        return (f"{head} I reported this in {_ref(issue.report_source)} and have not had a reply. "
                "Please let me know when it will be repaired.")
    return f"{head} this is still open. Please send an update."


def followup_email(ledger: Ledger, packet_name: str = "dispute_packet.md",
                   tenant: str = "Jordan Lee", unit: str = "Unit 4B",
                   to: str = "Harbor Property Management") -> str:
    issues = [i for i in ledger.issues if i.status in EMAIL_STATUSES]
    if not issues:
        return ""
    body = [
        f"To: {to}",
        f"Subject: {unit} - follow-up on {len(issues)} open repair issues",
        "",
        "Hello,",
        "",
        f"As of {ledger.as_of_date}, these repair issues in {unit} still need a response from you:",
        "",
        *[issue_paragraph(i) for i in issues],
        "",
        f"The attached {packet_name} has the dated timeline for each issue, with the exact "
        "wording and ID of every email and portal entry it relies on.",
        "",
        "Thank you,",
        tenant,
        unit,
        "",
        "[DRAFT - review before sending. Not sent automatically.]",
    ]
    return "\n".join(body) + "\n"
