# Renter Evidence Ledger: Project Spec

Case study prototype for the MiraFlores AI Engineer role. Hard time limit: 4 hours total.
Goal: one working workflow, traceable end to end. Narrow and working beats broad and broken.

## Problem
Landlord portals track repair tickets, but the landlord controls the record: they write the
status, close the ticket, and decide what "completed" means. Landlords make claims
("pest control done") that the tenant has no structured way to challenge. Weeks later the
evidence is scattered across notification emails and phone photos, and tenants can't contest
deposit deductions or stalled repairs.

This tool is the tenant-side verifier. It rebuilds the record from what the tenant already
holds (portal notification emails or an email thread, plus photos) and checks the landlord's
claims against it.

## What the portal doesn't do
- Challenge completed claims: a ticket marked "completed" is closed. Here a "fixed" claim is
  tested against later dated evidence and becomes `conflict` if contradicted.
- Recurrence linking: when a problem comes back, the portal opens a new ticket and the clock
  resets. Here a follow-up ("the roaches are back") links to the original issue.
- Promise tracking: "we will replace the fridge" is not a ticket state. Here an unfulfilled
  promise past stale_after_days becomes `promise_outstanding`.
- Evidence trust: here every photo date is labeled by trust (camera EXIF, user-entered, none),
  and only trusted dates can prove a conflict.
- Tenant-owned export: the portal record stays with the landlord. Here the tenant gets a
  per-issue dispute packet they keep.
- Tenant-side next action: the portal tells the landlord what to do next. Here the agent
  proposes the tenant's next step.

## Core workflow
Input: portal notification emails or an email thread (pasted text or .eml) + tagged photos.
Output: a ledger of issues where every field is traced to a source, a per-issue dispute
packet, plus proposed next actions.

Pipeline (fixed order, not agentic):
1. Parse thread into messages (id, sender, role tenant/landlord, date, body), and the portal
   page into portal issues (portal.py, regex, no LLM)
2. LLM extraction: issues first reported by email + proposed links from emails to existing
   portal issues, each fact with an exact quote and message id. Code merges both into one ledger.
3. Verify every quote exists in its message (normalized text + rapidfuzz). Reject failures.
   Fuzzy (partial_ratio >= 95, quote >= 20 chars) only forgives word typos: every number must
   match exactly, and the stored quote becomes the matched text from the message.
   Reports, follow-ups and confirmations must cite tenant emails; claims, landlord emails.
4. Read photo dates: EXIF DateTimeOriginal (high trust) > user-entered (low trust) > none (unverified)
5. Rules (pure Python, no LLM): status, days_since_report, conflicts
6. Export a per-issue dispute packet (markdown) from verified rows only (main output)
7. Next Action agent (small, see below) proposes actions for open issues
8. Draft follow-up email from verified rows only (secondary output)

## Non-negotiable rules
- No source, no row. Every extracted fact carries source_type (email | portal) + message_id + exact quote.
- Linked emails attach to the existing issue, never create a new one.
- LLM never does arithmetic or decides status. Code does.
- Message dates use the local date from the email's Date header (its own UTC offset), never converted to UTC. An evening message (e.g. m10 Oct 30 20:12 -0400 = Oct 31 UTC) keeps its local date.
- Unverified photos can never prove a conflict.
- Agent has no send tool. It proposes; the user approves.
- Default LLM_PROVIDER=mock so reviewers run it free with no API key.

## Stack
Python 3.11, Streamlit, Pydantic v2, rapidfuzz, Pillow + piexif, PyYAML, pandas, pytest.
LLM client behind one interface: `LLM_PROVIDER=mock|groq|gemini`, model name from env var.

## Structure
```
app.py              Streamlit UI
parse.py            thread -> messages
portal.py           portal page -> portal issues (regex, no LLM)
extract.py          LLM extraction -> Pydantic, merge with portal issues
verify.py           quote verification, photo date trust
rules.py            status, days_since_report, conflicts
rules.yaml          as_of_date, stale_after_days, status_priority; editable
pipeline.py         fixed-order runner: parse -> portal -> extract -> verify -> photos -> rules
export.py           per-issue dispute packet (markdown), main output
agent.py            Next Action agent loop
draft.py            follow-up email (secondary output)
llm.py              provider interface + mock
models.py           Pydantic schemas
mock_responses/     recorded LLM outputs (JSON) keyed by input hash
sample_data/        synthetic thread + photos + expected_ledger.json
scripts/make_sample_data.py
tests/
README.md
```

## Schemas (models.py)
```python
class Source(BaseModel):
    source_type: Literal["email", "portal"]
    message_id: str       # email id (m01) or portal request id (MR-48213-1)
    quote: str            # must appear verbatim (after normalization) in message
    verified: bool = False

class LandlordClaim(BaseModel):
    claim_type: Literal["fixed", "scheduled", "will_fix", "denied", "info_request"]
    date: date
    source: Source

class TenantFollowup(BaseModel):
    followup_type: Literal["problem_persists", "status_request", "other"]  # labeled by LLM
    date: date            # date of the cited message (code)
    source: Source

class Evidence(BaseModel):
    file: str
    issue_id: str          # user-tagged
    date: date | None
    date_trust: Literal["exif", "user_entered", "none"]
    date_note: str | None  # why a date was ignored (implausible), set by verify.py

class Issue(BaseModel):
    id: str
    title: str
    room: str | None
    first_reported: date
    report_source: Source
    tenant_followups: list[TenantFollowup]   # later tenant messages on the same issue, not new issues
    claims: list[LandlordClaim]
    tenant_confirmed_fixed: Source | None
    evidence: list[Evidence]
    status: Literal["open", "no_response", "promise_outstanding", "conflict",
                    "conflict_unverified", "completed_unconfirmed", "resolved"] | None  # set by rules.py
    days_since_report: int | None   # as_of_date - first_reported, every issue
    resolved_in_days: int | None    # resolved only: report -> tenant confirmation
    closed_in_days: int | None      # completed_unconfirmed only: report -> landlord completion
    unconfirmed_days: int | None    # completed_unconfirmed only: completion -> as_of_date
    status_rule: str | None      # human-readable rule that produced status
```

## Status rules (rules.py, in priority order)
A "fixed" claim is an email claim of type fixed or a portal completion. "After" means a
strictly later date than the latest fixed claim.
1. tenant_confirmed_fixed present -> resolved
2. fixed claim AND either -> conflict
   (a) evidence with date_trust=exif dated after the claim, or
   (b) a tenant follow-up with followup_type=problem_persists dated after the claim
       (the email header's local date counts as trusted)
3. fixed claim AND evidence after the claim but trust user_entered/none -> conflict_unverified
4. fixed claim, no tenant confirmation, no later evidence -> completed_unconfirmed
5. claim "will_fix"/"scheduled" and no later claim, older than stale_after_days -> promise_outstanding
6. no landlord claims -> no_response
7. else open
Unverified photos alone never reach rule 2; a tenant's follow-up email can.

## Portal input (portal.py)
Harbor PM portal page copied as text, one card per request, newest first:
```
<description, optional>
Requested by You|Property Manager on MM/DD/YY
Maintenance Request #NNNNN-N
This request was completed on MM/DD/YYYY      (absent while open)
```
- Regex only, no LLM. Issue id and source message_id: `MR-<number>`, source_type portal.
- Report quote: the description, or the "Requested by ..." line if there is none.
- No description -> title "Unknown (manager-created)". Otherwise title = first sentence
  of the description; room = first known room name in it, else null.
- Completion line -> LandlordClaim(claim_type="fixed", date=completion date).
- Empty page, no cards, or a "Requested by" line without a request number -> clear error.

## Merge (core)
One ledger from portal issues and email issues. The LLM receives the portal issues next
to the emails and returns `portal_links`: email follow-ups, claims or confirmations for an
existing portal issue, each with message_id + exact quote. Code attaches them to that
issue; a link quote is a Source like any other and goes through verify.py. A link to an
unknown portal id is rejected. An email issue whose report repeats a linked quote is
rejected as a duplicate: linked emails never create a new issue.
days_since_report = as_of_date - first_reported for every issue. resolved_in_days = confirmation
date - first_reported (resolved only). closed_in_days / unconfirmed_days: completed_unconfirmed only.
rules.yaml holds as_of_date (2026-12-20), stale_after_days (30) and status_priority (first match
wins); rules.py has no hardcoded thresholds. Rules read verified Sources only.
Every issue gets status_rule: one sentence naming the rule and the message IDs, portal IDs or
files it used.

## Dispute packet (export.py)
Main output. Pure Python, no LLM. One markdown packet per issue, built from verified rows only.
- Header: issue id and title, room, unit, status + status_rule, days_since_report, as_of_date.
- Timeline, oldest first: tenant report, landlord claims, tenant follow-ups, tenant
  confirmation, and photos, each row with date, who, and what.
- Every message row shows the exact quote, its source type, and its ID (e.g. email `m03`,
  portal `MR-48213-1`).
- Every photo row shows the file name, date, and trust label: "camera date (EXIF)",
  "user-entered date (not verified)", or "no date (unverified)".
- States facts, not conclusions: "Landlord stated fixed on 2026-09-05 (m03). Photo dated
  2026-09-12 (camera date) shows the issue." No legal language.
- Rejected facts (quote not found, unknown message) never appear in a packet body. A footer
  "Excluded facts" lists each by issue, field, cited ID and reason, without its quote text.
- Outputs: one packet per issue, and one combined packet for all non-resolved issues with a
  summary table (issue, title, status, days_since_report, source types) at the top.
  `python export.py` writes exports/ (dispute_packet.md, <issue>.md, followup_email.txt).
- The combined packet has a "Tenant to-do" section after the summary: completed_unconfirmed
  (check the repair yourself) and conflict_unverified (take a camera-dated photo).
The follow-up email (draft.py) stays as a secondary output: a template (no LLM) covering only
conflict, no_response and promise_outstanding issues, from verified facts, citing
dispute_packet.md. Never sent automatically.

## Next Action agent (agent.py)
Plain tool-calling loop, no LangGraph. Max 5 tool calls per issue.
Tools (read-only except drafting):
- get_issue(id), get_evidence(id), get_thread_history(id), draft_message(id, type)
  type in: reminder, escalation, evidence_request, confirm_closure
Actions: the four draft types, plus verify_later (no draft): for an issue whose completion
depends on a future condition (e.g. a leak that only happens when it rains), tell the
tenant to check after that condition occurs. Use it only when no later evidence exists
(no later photo, no later tenant follow-up).
Reads verified ledger only, never raw emails.
Output per issue: {action, reason, cited_fields, draft}. Reject actions citing fields that don't exist.
Show full tool-call trace in UI. User approves/rejects each action.

## Synthetic data (scripts/make_sample_data.py)
Fictional tenant "Jordan Lee", landlord "Harbor Property Management", unit 4B. Year 2026.
as_of_date for tests: 2026-12-20.

Planted cases:
| id | Issue | Thread | Photos | Expected status |
|---|---|---|---|---|
| I1 | Roaches, kitchen | Reported Sep 3; landlord "extermination was completed" Sep 5 | roach_kitchen.jpg EXIF Sep 12 | conflict |
| I2 | Fridge stains | Reported Sep 4; landlord "we will replace the fridge" Sep 6; nothing after | fridge.jpg EXIF Sep 4 | promise_outstanding |
| I3 | Loose cupboard door | Reported Sep 15; no reply | cupboard.jpg EXIF Sep 15 | no_response |
| I4 | Heater not working | Reported Oct 20; landlord asks for thermostat photo Oct 21; "technician fixed it" Oct 28; tenant "confirmed working" Oct 30 | thermostat.jpg EXIF Oct 22 | resolved |
| I5 | Mice in pantry | Reported Nov 2; landlord "traps have been placed" Nov 5, framed as fixed | mice.png no EXIF, user-entered Nov 20 | conflict_unverified |

Extra thread messages (no new issues):
- m13, Harbor PM, Dec 1 09:00 -0500: December rent receipt -> produces no issue.
- m14, Jordan, Dec 1 10:15 -0500: "Still waiting on the new fridge. Also the roaches are back under the sink." -> tenant_followups on I2 and I1; statuses unchanged.
Message IDs m01..m15 are sequential in chronological order.
Date offsets: -0400 through Oct 31, -0500 from Nov 1 (DST ended Nov 1, 2026).

Generate photos as simple labeled placeholder images; write EXIF with piexif where specified.
Write expected_ledger.json with the statuses above.

Portal page (sample_data/portal_page.txt), Harbor PM:
| id | Request | Requested | Completed | Thread | Expected status |
|---|---|---|---|---|---|
| MR-47102-1 | Closet rod, bedroom | You, 10/05/26 | 10/09/2026 | none | completed_unconfirmed |
| MR-48213-1 | Ceiling leak when it rains, living room | You, 11/16/26 | 12/08/2026 | m15, Jordan, Dec 14 07:40 -0500: "The living room ceiling leak is back. It leaked again during last night's rain." -> problem_persists follow-up, linked (not a new issue) | conflict |
| MR-48390-1 | No description -> "Unknown (manager-created)" | Property Manager, 11/20/26 | 11/20/2026 | none | completed_unconfirmed |
| MR-48655-1 | Front door lock | You, 12/02/26 | 12/04/2026 | none | completed_unconfirmed |

Agent demo hard case: I5. Expected action: evidence_request (ask for a dated photo), not escalation.
Agent negative case: MR-48213-1 (rain-dependent leak) must NOT get verify_later, because m15
is later evidence.

## Invalid and hard inputs (must be handled, shown in demo)
- Mock LLM response containing a fabricated quote -> rejected by verify.py, shown in UI as "rejected: quote not found"
- Empty thread or non-email text -> clear error, no crash
- Empty or malformed portal page -> clear error, no crash
- Corrupted image file -> skipped with warning
- Photo date in the future or before first message -> date_trust downgraded to none, date dropped, date_note says why
- Quote that differs from the message only in a number (date, amount) -> rejected, never fuzzy-matched
Edge-case files: sample_data/edge_cases/ (corrupted.jpg, future.jpg, before_thread.jpg,
photo_tags.json, empty_thread.txt, not_email.txt).
- Quote differing only in whitespace/smart quotes -> still verified

## Tests
- test_dates.py: message dates are local, not UTC (m10 -> Oct 30, m11 -> Nov 2)
- test_portal.py: 4 requests parsed, manager-created title, completion -> fixed claim, errors
- test_extract.py: m15 links to MR-48213-1 (no new issue), unknown portal id rejected, duplicate rejected
- test_verify.py: exact, normalized, fabricated quotes
- test_rules.py: each status from expected_ledger.json, incl. conflict via follow-up (MR-48213-1) and completed_unconfirmed
- test_pipeline.py: mock end-to-end equals expected_ledger.json
- test_export.py: no rejected quotes in packets or email; every timeline entry has a source; resolved issues excluded from the combined packet; timeline in date order; trust labels
- test_app.py: headless Streamlit AppTest: sample builds the ledger, rejected quote shown, edge photos warn, bad thread shows a clear error
- test_agent.py: I5 -> evidence_request; MR-48213-1 not verify_later; action with fake citation rejected

## Build order
1. models.py, make_sample_data.py, expected_ledger.json
2. parse.py, portal.py, llm.py (mock first), extract.py (with portal merge)
3. verify.py + tests
4. rules.py + rules.yaml + tests
5. export.py (dispute packet) + tests
6. agent.py + tests
7. app.py
8. README (setup, run, sample inputs, expected outputs, implemented/mocked/deferred)
If behind at the agent step: skip it, mark "designed, deferred" in README.

## README must include
Setup, run commands, dependencies, sample data, example input -> expected output,
time spent, how AI was used and how output was checked, implemented / mocked / deferred.
