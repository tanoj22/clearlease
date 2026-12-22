"""Thread text -> list[Message].

Accepted input: one or more RFC-822 style header blocks (From:, Date:, optional
Message-ID:/To:/Subject:), each followed by a blank line and the body. Messages
are separated by a line of 10+ dashes. A single .eml file is one block.

Rules:
- Message date = the LOCAL date in the Date header (its own offset). Never UTC.
- Message id = local part of Message-ID if present, else m01, m02, ... by position.
- Role: sender matching tenant_email is "tenant", anyone else "landlord".
  If tenant_email is not given, the sender of the first message is the tenant
  (the thread starts with a tenant report).
"""
import re
from email import message_from_string
from email.message import Message as EmailMessage
from email.utils import parseaddr, parsedate_to_datetime

from models import Message

SEPARATOR = re.compile(r"^\s*-{10,}\s*$", re.MULTILINE)


class ThreadParseError(ValueError):
    """Input is empty or contains no parseable email messages."""


def _parse_block(block: str) -> EmailMessage | None:
    block = block.strip()
    if not block:
        return None
    msg = message_from_string(block)
    if not msg["From"] or not msg["Date"]:
        return None
    try:
        parsedate_to_datetime(msg["Date"])
    except (TypeError, ValueError, IndexError):
        return None
    return msg


def _body(msg: EmailMessage) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                payload = part.get_payload(decode=True) or b""
                return payload.decode(part.get_content_charset() or "utf-8", "replace").strip()
        return ""
    payload = msg.get_payload()
    return (payload if isinstance(payload, str) else "").strip()


def parse_thread(text: str, tenant_email: str | None = None) -> list[Message]:
    if text is None or not text.strip():
        raise ThreadParseError("The thread is empty. Paste an email thread or upload a .eml file.")

    parsed = [m for m in (_parse_block(b) for b in SEPARATOR.split(text)) if m is not None]
    if not parsed:
        raise ThreadParseError(
            "No email messages found. Each message needs header lines such as "
            "'From: Name <address>' and 'Date: Thu, 03 Sep 2026 08:42:00 -0400', "
            "then a blank line and the body; separate messages with a line of dashes."
        )

    tenant = (tenant_email or parseaddr(parsed[0]["From"])[1]).lower()
    messages = []
    for n, msg in enumerate(parsed, start=1):
        raw_id = (msg["Message-ID"] or "").strip().strip("<>").split("@")[0]
        address = parseaddr(msg["From"])[1].lower()
        messages.append(Message(
            id=raw_id or f"m{n:02d}",
            sender=msg["From"].strip(),
            role="tenant" if address == tenant else "landlord",
            # .date() on the offset-aware datetime keeps the header's local date.
            date=parsedate_to_datetime(msg["Date"]).date(),
            subject=(msg["Subject"] or "").strip() or None,
            body=_body(msg),
        ))

    ids = [m.id for m in messages]
    if len(set(ids)) != len(ids):
        raise ThreadParseError(f"Duplicate message ids in thread: {ids}")
    return messages
