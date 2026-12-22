"""Portal page text -> portal requests -> Issues. Regex only, no LLM.

Card format (Harbor PM portal, copied as text; cards may or may not be separated
by blank lines):
    <description, optional, one or more lines>
    Requested by You|Property Manager on MM/DD/YY
    Maintenance Request #NNNNN-N
    This request was completed on MM/DD/YYYY      (absent while the request is open)

Mapping to the ledger:
- issue id and source message_id: "MR-" + request number
- requested by You -> reported by the tenant; Property Manager -> manager-created
- report_source quote: the description, or the "Requested by ..." line if there is none
- completion line -> LandlordClaim(claim_type="fixed", date=completion date)
- title: first sentence of the description (code, not LLM), or
  "Unknown (manager-created)" when there is no description
- room: first known room name found in the description, else None
Dates are portal dates as shown (no time zone): MM/DD/YY and MM/DD/YYYY.
"""
import datetime as dt
import re

from pydantic import BaseModel

from models import Issue, LandlordClaim, Role, Source

REQUESTED = re.compile(r"^Requested by (?P<by>You|Property Manager) on (?P<date>\d{2}/\d{2}/\d{2})$")
NUMBER = re.compile(r"^Maintenance Request #(?P<number>\d{5}-\d+)$")
COMPLETED = re.compile(r"^This request was completed on (?P<date>\d{2}/\d{2}/\d{4})$")
ROOMS = ["living room", "bedroom", "bathroom", "kitchen", "pantry", "hallway", "closet"]
UNKNOWN_TITLE = "Unknown (manager-created)"
MAX_TITLE = 60


class PortalParseError(ValueError):
    """Portal text is empty or not in the expected card format."""


class PortalRequest(BaseModel):
    id: str                       # "MR-48213-1"
    number: str                   # "48213-1"
    requested_by: Role            # You -> tenant, Property Manager -> landlord
    requested_on: dt.date
    completed_on: dt.date | None
    description: str | None
    text: str                     # the card's lines, for quote verification
    requested_line: str
    completed_line: str | None


def parse_portal(text: str) -> list[PortalRequest]:
    if text is None or not text.strip():
        raise PortalParseError("The portal page is empty. Paste the text of the maintenance requests page.")

    lines = [ln.strip() for ln in text.splitlines()]
    requests: list[PortalRequest] = []
    desc: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        m_req = REQUESTED.match(line)
        if not m_req:
            if line:
                desc.append(line)
            i += 1
            continue

        nxt = next((j for j in range(i + 1, len(lines)) if lines[j]), None)
        m_num = NUMBER.match(lines[nxt]) if nxt is not None else None
        if not m_num:
            raise PortalParseError(f"Line {i + 1}: '{line}' is not followed by 'Maintenance Request #NNNNN-N'.")
        after = next((j for j in range(nxt + 1, len(lines)) if lines[j]), None)
        m_done = COMPLETED.match(lines[after]) if after is not None else None

        description = " ".join(desc) or None
        card = ([description] if description else []) + [line, lines[nxt]] + ([lines[after]] if m_done else [])
        number = m_num["number"]
        requests.append(PortalRequest(
            id=f"MR-{number}",
            number=number,
            requested_by="tenant" if m_req["by"] == "You" else "landlord",
            requested_on=dt.datetime.strptime(m_req["date"], "%m/%d/%y").date(),
            completed_on=dt.datetime.strptime(m_done["date"], "%m/%d/%Y").date() if m_done else None,
            description=description,
            text="\n".join(card),
            requested_line=line,
            completed_line=lines[after] if m_done else None,
        ))
        desc = []
        i = (after if m_done else nxt) + 1

    if not requests:
        raise PortalParseError(
            "No maintenance requests found. Each request needs the lines "
            "'Requested by You on MM/DD/YY' and 'Maintenance Request #NNNNN-N'."
        )
    if desc:
        raise PortalParseError(f"Text after the last request is not part of any request: {' '.join(desc)[:80]!r}")
    ids = [r.id for r in requests]
    if len(set(ids)) != len(ids):
        raise PortalParseError(f"Duplicate maintenance request numbers: {ids}")
    return sorted(requests, key=lambda r: (r.requested_on, r.number))


def _title(description: str | None) -> str:
    if not description:
        return UNKNOWN_TITLE
    first = re.split(r"(?<=[.!?])\s", description, maxsplit=1)[0].rstrip(".!?")
    if len(first) <= MAX_TITLE:
        return first
    return first[:MAX_TITLE].rsplit(" ", 1)[0] + "…"


def _room(description: str | None) -> str | None:
    text = (description or "").lower()
    return next((r for r in ROOMS if re.search(rf"\b{r}\b", text)), None)


def portal_issues(requests: list[PortalRequest]) -> list[Issue]:
    issues = []
    for r in requests:
        def source(quote: str) -> Source:
            return Source(source_type="portal", message_id=r.id, quote=quote)

        claims = []
        if r.completed_on:
            claims.append(LandlordClaim(claim_type="fixed", date=r.completed_on,
                                        source=source(r.completed_line)))
        issues.append(Issue(
            id=r.id,
            title=_title(r.description),
            room=_room(r.description),
            first_reported=r.requested_on,
            report_source=source(r.description or r.requested_line),
            claims=claims,
        ))
    return issues
