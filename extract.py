"""Messages (+ portal issues) -> LLM extraction -> one merged ledger of Issues.

The LLM returns:
  issues        issues first reported by email (ids, titles, rooms, typed quotes)
  portal_links  email facts it proposes attaching to EXISTING portal issues
Everything else is code:
  - dates: first_reported / claim / follow-up date = date of the cited message
  - merge: a portal link attaches its follow-ups/claims/confirmation to that portal
    issue; it never creates an issue. An email issue whose report repeats a quote
    already linked to a portal issue is rejected as a duplicate.
  - a fact citing an unknown message_id or portal issue id is dropped and recorded
    in ExtractionResult.rejected (no source, no row)
Quote checking (does the quote really appear in that message?) is verify.py,
build step 3, and applies to link quotes exactly like any other Source.
Every Source leaves here with verified=False.
"""
import json
import re

from pydantic import ValidationError

from llm import LLM, get_llm
from models import (
    ExtractionOutput,
    ExtractionResult,
    Issue,
    LandlordClaim,
    Message,
    RawClaim,
    RawFollowup,
    RawSource,
    Rejection,
    Source,
    TenantFollowup,
)

TASK = "extract"

SYSTEM_PROMPT = """\
You extract a repair-issue ledger from a tenant's records. The user message is JSON with:
- portal_issues: maintenance requests already tracked in the landlord's portal
  (id, title, description, requested_on, completed_on). These already exist.
- emails: id, role (tenant/landlord), date, subject, body.

Return JSON with two keys.

"issues": repair or habitability issues the TENANT first reported by email and that are
NOT one of the portal_issues. For each:
- id: "I1", "I2", ... numbered in order of the tenant's first report.
- title: short noun phrase, e.g. "Roaches in kitchen".
- room: lowercase room name if stated, else null.
- report: the tenant email that first reports the issue.
- tenant_followups: later tenant emails about the SAME issue. A follow-up is never a new
  issue. One email may follow up on several issues; cite the specific sentence for each.
  followup_type:
    problem_persists  the problem is still there, or came back after a repair
    status_request    the tenant asks for an update or chases a promise
    other             anything else
- claims: every landlord statement about this issue, with claim_type:
    fixed         landlord says the work is done or the problem is resolved, including
                  framing an action as the resolution ("traps placed, taken care of")
    scheduled     a visit or repair with a specific date or time
    will_fix      a promise to act, with no date
    denied        refuses, disputes, or says it is the tenant's responsibility
    info_request  asks the tenant for information or photos
- tenant_confirmed_fixed: the tenant email confirming the repair works, else null.

"portal_links": emails about a portal issue. Never create an issue for these. For each
portal issue that emails mention: {"issue_id": <portal id>, "tenant_followups": [...],
"claims": [...], "tenant_confirmed_fixed": ...}, same shapes and types as above.

Every source is {"message_id", "quote"} (follow-ups also carry followup_type, claims
claim_type). The quote must be copied character for character from that email's body:
one sentence or clause, no paraphrase, no ellipsis. If you cannot quote it, leave it out.

Ignore emails that are not about repairs (rent receipts, notices). Do not compute dates,
durations, or statuses.
"""


class ExtractionError(ValueError):
    """The LLM output did not match the extraction schema."""


def render_input(messages: list[Message], portal: list[Issue]) -> str:
    """The `user` input: data only, stable, so the mock key depends on the records alone."""
    data = {
        "portal_issues": [
            {"id": p.id, "title": p.title,
             "description": p.report_source.quote,
             "requested_on": p.first_reported.isoformat(),
             "completed_on": next((c.date.isoformat() for c in p.claims if c.claim_type == "fixed"), None)}
            for p in portal
        ],
        "emails": [
            {"id": m.id, "role": m.role, "date": m.date.isoformat(),
             "subject": m.subject, "body": m.body}
            for m in messages
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=1)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def extract_issues(messages: list[Message], llm: LLM | None = None,
                   portal: list[Issue] | None = None) -> ExtractionResult:
    if not messages:
        raise ExtractionError("No messages to extract from.")
    portal = [p.model_copy(deep=True) for p in (portal or [])]
    llm = llm or get_llm()
    raw = llm.complete_json(
        task=TASK,
        system=SYSTEM_PROMPT,
        user=render_input(messages, portal),
        schema=ExtractionOutput.model_json_schema(),
    )
    try:
        output = ExtractionOutput.model_validate(raw)
    except ValidationError as e:
        raise ExtractionError(f"LLM output does not match the extraction schema:\n{e}") from e

    portal_by_id = {p.id: p for p in portal}
    ids = [i.id for i in output.issues]
    if len(set(ids)) != len(ids) or set(ids) & set(portal_by_id):
        raise ExtractionError(f"LLM returned duplicate issue ids: {ids}")

    by_id = {m.id: m for m in messages}
    rejected: list[Rejection] = []

    def reject(issue_id, field, message_id, quote, reason):
        rejected.append(Rejection(issue_id=issue_id, field=field, message_id=message_id,
                                  quote=quote, reason=reason))

    def known(issue_id: str, field: str, src: RawSource | RawClaim | RawFollowup) -> bool:
        if src.message_id in by_id:
            return True
        reject(issue_id, field, src.message_id, src.quote, "unknown message_id")
        return False

    def source(src: RawSource | RawClaim | RawFollowup) -> Source:
        return Source(source_type="email", message_id=src.message_id, quote=src.quote)

    def claims_of(issue_id, raw_claims):
        return [LandlordClaim(claim_type=c.claim_type, date=by_id[c.message_id].date, source=source(c))
                for n, c in enumerate(raw_claims) if known(issue_id, f"claims[{n}]", c)]

    def followups_of(issue_id, raw_followups):
        return [TenantFollowup(followup_type=f.followup_type, date=by_id[f.message_id].date, source=source(f))
                for n, f in enumerate(raw_followups) if known(issue_id, f"tenant_followups[{n}]", f)]

    def confirmed_of(issue_id, raw_confirmed):
        if raw_confirmed and known(issue_id, "tenant_confirmed_fixed", raw_confirmed):
            return source(raw_confirmed)
        return None

    # 1. Portal links attach to existing portal issues; they never create one.
    linked_quotes: set[tuple[str, str]] = set()
    for link in output.portal_links:
        target = portal_by_id.get(link.issue_id)
        if target is None:
            for n, f in enumerate(link.tenant_followups):
                reject(link.issue_id, f"portal_links.tenant_followups[{n}]", f.message_id, f.quote, "unknown portal issue")
            for n, c in enumerate(link.claims):
                reject(link.issue_id, f"portal_links.claims[{n}]", c.message_id, c.quote, "unknown portal issue")
            if link.tenant_confirmed_fixed:
                c = link.tenant_confirmed_fixed
                reject(link.issue_id, "portal_links.tenant_confirmed_fixed", c.message_id, c.quote, "unknown portal issue")
            continue
        new_followups = followups_of(target.id, link.tenant_followups)
        new_claims = claims_of(target.id, link.claims)
        target.tenant_followups += new_followups
        target.claims += new_claims
        confirmed = confirmed_of(target.id, link.tenant_confirmed_fixed)
        if confirmed:
            target.tenant_confirmed_fixed = confirmed
        for s in [f.source for f in new_followups] + [c.source for c in new_claims] + ([confirmed] if confirmed else []):
            linked_quotes.add((s.message_id, _norm(s.quote)))

    # 2. Email-reported issues.
    issues: list[Issue] = []
    for raw_issue in output.issues:
        report = raw_issue.report
        if not known(raw_issue.id, "report", report):
            continue  # no source, no row
        key = (report.message_id, _norm(report.quote))
        if any(m == key[0] and (q in key[1] or key[1] in q) for m, q in linked_quotes):
            reject(raw_issue.id, "report", report.message_id, report.quote,
                   "duplicate of a linked portal issue")
            continue
        issues.append(Issue(
            id=raw_issue.id,
            title=raw_issue.title,
            room=raw_issue.room,
            first_reported=by_id[report.message_id].date,
            report_source=source(report),
            tenant_followups=followups_of(raw_issue.id, raw_issue.tenant_followups),
            claims=claims_of(raw_issue.id, raw_issue.claims),
            tenant_confirmed_fixed=confirmed_of(raw_issue.id, raw_issue.tenant_confirmed_fixed),
        ))

    for p in portal:
        p.tenant_followups.sort(key=lambda f: f.date)
        p.claims.sort(key=lambda c: c.date)
    return ExtractionResult(provider=llm.name, issues=issues + portal, rejected=rejected)
