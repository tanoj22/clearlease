"""Request lifecycle for ClearLease: pure code, no AI.

    submitted -> in_progress -> awaiting_confirmation -> completed
                                                      -> partially_completed
                                                      -> disputed

- The manager can never set `completed`. "Mark completed" needs a note and moves the
  request to awaiting_confirmation. Only the tenant, or the auto-confirm rule, completes it.
- Auto-confirm: no tenant answer for MORE than auto_confirm_after_days -> completed, with a
  system event `auto_confirmed`, labeled "Auto-confirmed (no tenant response)".
- A new request linked to an earlier one (linked_request_id) is a recurrence; so is
  reopening a request after it was marked completed. Both flag the original "Recurred".
Thresholds come from rules.yaml.
"""
import datetime as dt
import sqlite3
from pathlib import Path

import yaml

import db

RULES_FILE = Path(__file__).resolve().parent / "rules.yaml"

STATUSES = ("submitted", "in_progress", "awaiting_confirmation", "completed", "partially_completed", "disputed")
URGENCIES = ("emergency", "urgent", "routine")
LABELS = {
    "submitted": "Submitted",
    "in_progress": "In progress",
    "awaiting_confirmation": "Awaiting your confirmation",
    "partially_completed": "Partially completed",
    "disputed": "Disputed",
    "completed": "Completed",
    "auto_confirmed": "Auto-confirmed (no tenant response)",
}

# action -> (actor, statuses it is allowed from, new status, note required)
ACTIONS = {
    "start":          ("manager", {"submitted", "disputed", "partially_completed"}, "in_progress", False),
    "mark_completed": ("manager", {"submitted", "in_progress", "disputed", "partially_completed"},
                       "awaiting_confirmation", True),
    "confirm":        ("tenant", {"awaiting_confirmation"}, "completed", False),
    "partially_fixed": ("tenant", {"awaiting_confirmation"}, "partially_completed", True),
    "not_fixed":      ("tenant", {"awaiting_confirmation"}, "disputed", True),
    "reopen":         ("tenant", {"completed", "disputed", "partially_completed"}, "submitted", True),
}
# The event type each action records.
EVENT_TYPE = {"start": "in_progress", "mark_completed": "marked_completed", "confirm": "confirmed",
              "partially_fixed": "partially_fixed", "not_fixed": "not_fixed", "reopen": "reopened"}


class LifecycleError(ValueError):
    """An action that the lifecycle doesn't allow (wrong role, wrong status, missing note)."""


def load_settings(path: Path = RULES_FILE) -> dict:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    settings = {k: data[k] for k in ("as_of_date", "stale_after_days", "auto_confirm_after_days",
                                     "repeat_issue_window_days")}
    for k in ("stale_after_days", "auto_confirm_after_days", "repeat_issue_window_days"):
        if not isinstance(settings[k], int) or settings[k] < 0:
            raise ValueError(f"rules.yaml: {k} must be a non-negative integer.")
    return settings


def _iso(d: dt.date | str) -> str:
    return d.isoformat() if isinstance(d, dt.date) else dt.date.fromisoformat(d).isoformat()


def _days(a: str, b: str) -> int:
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


def add_event(conn: sqlite3.Connection, request_id: str, date, actor: str, type_: str,
              text: str | None = None, photo_file: str | None = None) -> None:
    conn.execute("INSERT INTO events (request_id, date, actor, type, text, photo_file) VALUES (?, ?, ?, ?, ?, ?)",
                 (request_id, _iso(date), actor, type_, text, photo_file))


def create_request(conn: sqlite3.Connection, *, unit_id: str, title: str, description: str, date,
                   urgency: str = "routine", room: str | None = None, category: str | None = None,
                   request_id: str | None = None, linked_request_id: str | None = None,
                   photo_file: str | None = None) -> str:
    if not description.strip():
        raise LifecycleError("Describe the problem before submitting.")
    if urgency not in URGENCIES:
        raise LifecycleError(f"Unknown urgency {urgency!r}.")
    if linked_request_id:
        orig = db.get_request(conn, linked_request_id)
        if not orig or orig["unit_id"] != unit_id:  # a request can only link to its own unit's history
            raise LifecycleError(f"Linked request {linked_request_id} does not exist.")
    rid = request_id or db.next_request_id(conn)
    conn.execute("""INSERT INTO requests (id, unit_id, title, description, room, category, urgency, status,
                    created_at, linked_request_id) VALUES (?, ?, ?, ?, ?, ?, ?, 'submitted', ?, ?)""",
                 (rid, unit_id, title, description, room, category, urgency, _iso(date), linked_request_id))
    add_event(conn, rid, date, "tenant", "submitted", description, photo_file)
    if linked_request_id:
        add_event(conn, linked_request_id, date, "system", "recurrence_linked", f"Reported again as {rid}.")
    return rid


def apply(conn: sqlite3.Connection, request_id: str, action: str, actor: str, date,
          note: str | None = None, photo_file: str | None = None) -> str:
    """Run one lifecycle action. Returns the new status; raises LifecycleError if not allowed."""
    if action not in ACTIONS:
        raise LifecycleError(f"Unknown action {action!r}.")
    who, allowed_from, new_status, needs_note = ACTIONS[action]
    req = db.get_request(conn, request_id)
    if req is None:
        raise LifecycleError(f"Request {request_id} does not exist.")
    if actor != who:
        raise LifecycleError(f"Only the {who} can {action.replace('_', ' ')}.")
    if req["status"] not in allowed_from:
        raise LifecycleError(f"Can't {action.replace('_', ' ')} a request that is {LABELS[req['status']].lower()}.")
    if needs_note and not (note and note.strip()):
        raise LifecycleError(f"A note is required to {action.replace('_', ' ')}.")
    conn.execute("UPDATE requests SET status = ? WHERE id = ?", (new_status, request_id))
    add_event(conn, request_id, date, actor, EVENT_TYPE[action], note, photo_file)
    return new_status


def comment(conn: sqlite3.Connection, request_id: str, actor: str, date, text: str,
            photo_file: str | None = None) -> None:
    """A message on the request that doesn't change its status."""
    if not db.get_request(conn, request_id):
        raise LifecycleError(f"Request {request_id} does not exist.")
    add_event(conn, request_id, date, actor, "comment", text, photo_file)


def allowed_actions(status: str, actor: str) -> list[str]:
    return [a for a, (who, frm, _, _) in ACTIONS.items() if who == actor and status in frm]


def _last(evs, type_):
    return next((e for e in reversed(evs) if e["type"] == type_), None)


def auto_confirm(conn: sqlite3.Connection, today, after_days: int) -> list[str]:
    """Complete every awaiting request whose 'marked completed' is MORE than after_days old.
    The event is dated the day the window ran out, not `today`."""
    today = _iso(today)
    done = []
    for req in conn.execute("SELECT * FROM requests WHERE status = 'awaiting_confirmation'").fetchall():
        marked = _last(db.events(conn, req["id"]), "marked_completed")
        if marked and _days(marked["date"], today) > after_days:
            when = (dt.date.fromisoformat(marked["date"]) + dt.timedelta(days=after_days)).isoformat()
            conn.execute("UPDATE requests SET status = 'completed' WHERE id = ?", (req["id"],))
            add_event(conn, req["id"], when, "system", "auto_confirmed",
                      f"No tenant response {after_days} days after it was marked completed.")
            done.append(req["id"])
    return done


# --- derived views (code, for the UI) -----------------------------------------------
def display_status(conn: sqlite3.Connection, req: sqlite3.Row) -> str:
    """Status key for pills. A completed request is 'auto_confirmed' unless the tenant confirmed it."""
    if req["status"] == "completed":
        evs = db.events(conn, req["id"])
        last = next((e for e in reversed(evs) if e["type"] in ("confirmed", "auto_confirmed")), None)
        if last and last["type"] == "auto_confirmed":
            return "auto_confirmed"
    return req["status"]


def is_overdue(conn: sqlite3.Connection, req: sqlite3.Row, today, stale_after_days: int) -> bool:
    """Submitted / in progress with no status change for MORE than stale_after_days."""
    if req["status"] not in ("submitted", "in_progress"):
        return False
    changes = [e for e in db.events(conn, req["id"]) if e["type"] in ("submitted", "in_progress", "reopened")]
    since = changes[-1]["date"] if changes else req["created_at"]
    return _days(since, _iso(today)) > stale_after_days


def repeat_issues(conn: sqlite3.Connection, today=None, window_days: int | None = None) -> list[dict]:
    """Completed work that came back: a linked new request, or a reopen after 'marked completed'.
    With today and window_days, only recurrences reported within the window."""
    rows = []
    for req in db.list_requests(conn):
        if req["linked_request_id"]:
            orig = db.get_request(conn, req["linked_request_id"])
            marked = _last([e for e in db.events(conn, orig["id"]) if e["date"] <= req["created_at"]],
                           "marked_completed")
            if marked:
                rows.append(_repeat_row(orig, marked, req["id"], req["created_at"]))
        evs = db.events(conn, req["id"])
        for i, e in enumerate(evs):
            if e["type"] == "reopened":
                marked = _last(evs[:i], "marked_completed")
                if marked:
                    rows.append(_repeat_row(req, marked, req["id"], e["date"]))
    if today is not None and window_days is not None:
        rows = [r for r in rows if _days(r["recurrence_date"], _iso(today)) <= window_days]
    return sorted(rows, key=lambda r: r["recurrence_date"])


def _repeat_row(orig, marked, recurrence_id, recurrence_date) -> dict:
    return {"original_id": orig["id"], "original_title": orig["title"], "completed_date": marked["date"],
            "completion_note": marked["text"], "recurrence_id": recurrence_id, "recurrence_date": recurrence_date,
            "days_between": _days(marked["date"], recurrence_date)}


def recurred(conn: sqlite3.Connection, request_id: str) -> bool:
    return any(r["original_id"] == request_id for r in repeat_issues(conn))
