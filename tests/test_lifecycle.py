"""ClearLease request lifecycle (lifecycle.py) and the seeded demo database."""
import pytest

import db
import lifecycle as lc
from scripts.seed_db import seed

AS_OF = "2026-12-20"


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "t.db")
    c.execute("INSERT INTO units (id, address, tenant_name) VALUES ('4B', 'Unit 4B, 22 Harbor St', 'Jordan Lee')")
    return c


@pytest.fixture
def seeded(tmp_path):
    return seed(tmp_path / "seed.db")


def new(conn, **kw):
    args = dict(unit_id="4B", title="Leak", description="Water drips from the ceiling.", date="2026-12-01")
    return lc.create_request(conn, **{**args, **kw})


# --- manager can never complete --------------------------------------------------------
def test_mark_completed_goes_to_awaiting_not_completed(conn):
    rid = new(conn)
    assert lc.apply(conn, rid, "mark_completed", "manager", "2026-12-02", "Fixed the pipe.") == "awaiting_confirmation"
    assert db.get_request(conn, rid)["status"] == "awaiting_confirmation"


def test_manager_has_no_action_that_completes():
    targets = {lc.ACTIONS[a][2] for a in lc.ACTIONS if lc.ACTIONS[a][0] == "manager"}
    assert "completed" not in targets
    for status in lc.STATUSES:
        assert "confirm" not in lc.allowed_actions(status, "manager")


def test_manager_cannot_confirm(conn):
    rid = new(conn)
    lc.apply(conn, rid, "mark_completed", "manager", "2026-12-02", "Done.")
    with pytest.raises(lc.LifecycleError, match="Only the tenant"):
        lc.apply(conn, rid, "confirm", "manager", "2026-12-03")


def test_mark_completed_requires_note(conn):
    rid = new(conn)
    for note in (None, "", "   "):
        with pytest.raises(lc.LifecycleError, match="note is required"):
            lc.apply(conn, rid, "mark_completed", "manager", "2026-12-02", note)
    assert db.get_request(conn, rid)["status"] == "submitted"


# --- tenant answers ---------------------------------------------------------------------
@pytest.mark.parametrize("action,status", [("confirm", "completed"), ("partially_fixed", "partially_completed"),
                                           ("not_fixed", "disputed")])
def test_tenant_answers(conn, action, status):
    rid = new(conn)
    lc.apply(conn, rid, "mark_completed", "manager", "2026-12-02", "Done.")
    assert lc.apply(conn, rid, action, "tenant", "2026-12-03", "It still drips a little.") == status


@pytest.mark.parametrize("action", ["partially_fixed", "not_fixed"])
def test_partial_and_not_fixed_need_a_note(conn, action):
    rid = new(conn)
    lc.apply(conn, rid, "mark_completed", "manager", "2026-12-02", "Done.")
    with pytest.raises(lc.LifecycleError, match="note is required"):
        lc.apply(conn, rid, action, "tenant", "2026-12-03", "")


def test_tenant_cannot_confirm_before_marked_completed(conn):
    rid = new(conn)
    with pytest.raises(lc.LifecycleError, match="submitted"):
        lc.apply(conn, rid, "confirm", "tenant", "2026-12-02")


def test_not_fixed_keeps_photo(conn):
    rid = new(conn)
    lc.apply(conn, rid, "mark_completed", "manager", "2026-12-02", "Done.")
    lc.apply(conn, rid, "not_fixed", "tenant", "2026-12-03", "Still leaking.", "leak.jpg")
    assert db.events(conn, rid)[-1]["photo_file"] == "leak.jpg"


# --- auto-confirm -----------------------------------------------------------------------
def test_auto_confirm_after_window_is_labeled_not_tenant_confirmed(conn):
    rid = new(conn)
    lc.apply(conn, rid, "mark_completed", "manager", "2026-12-02", "Done.")
    assert lc.auto_confirm(conn, "2026-12-09", 7) == []          # exactly 7 days: not yet
    assert lc.auto_confirm(conn, "2026-12-10", 7) == [rid]       # more than 7 days
    req = db.get_request(conn, rid)
    assert req["status"] == "completed"
    assert lc.display_status(conn, req) == "auto_confirmed"
    last = db.events(conn, rid)[-1]
    assert (last["actor"], last["type"], last["date"]) == ("system", "auto_confirmed", "2026-12-09")
    assert lc.LABELS["auto_confirmed"] == "Auto-confirmed (no tenant response)"


def test_tenant_confirmed_shows_completed(conn):
    rid = new(conn)
    lc.apply(conn, rid, "mark_completed", "manager", "2026-12-02", "Done.")
    lc.apply(conn, rid, "confirm", "tenant", "2026-12-03")
    assert lc.display_status(conn, db.get_request(conn, rid)) == "completed"


def test_auto_confirm_ignores_answered_requests(conn):
    rid = new(conn)
    lc.apply(conn, rid, "mark_completed", "manager", "2026-12-02", "Done.")
    lc.apply(conn, rid, "not_fixed", "tenant", "2026-12-03", "Still leaking.")
    assert lc.auto_confirm(conn, "2026-12-30", 7) == []
    assert db.get_request(conn, rid)["status"] == "disputed"


# --- recurrence -------------------------------------------------------------------------
def test_linked_request_flags_original_recurred(conn):
    old = new(conn, date="2026-09-03")
    lc.apply(conn, old, "mark_completed", "manager", "2026-09-05", "Exterminated.")
    lc.apply(conn, old, "confirm", "tenant", "2026-09-06")
    again = new(conn, description="They're back.", date="2026-12-01", linked_request_id=old)
    assert lc.recurred(conn, old)
    [row] = lc.repeat_issues(conn)
    assert (row["original_id"], row["recurrence_id"], row["days_between"]) == (old, again, 87)


def test_reopen_after_completion_counts_as_repeat(conn):
    rid = new(conn)
    lc.apply(conn, rid, "mark_completed", "manager", "2026-12-08", "Resealed.")
    lc.apply(conn, rid, "not_fixed", "tenant", "2026-12-14", "Leak is back.")
    assert lc.repeat_issues(conn) == []                           # disputed alone isn't a recurrence
    lc.apply(conn, rid, "reopen", "tenant", "2026-12-20", "Dripping again after the rain.")
    assert db.get_request(conn, rid)["status"] == "submitted"
    assert [r["days_between"] for r in lc.repeat_issues(conn)] == [12]


def test_link_to_missing_request_rejected(conn):
    with pytest.raises(lc.LifecycleError, match="does not exist"):
        new(conn, linked_request_id="MR-99999-1")


def test_repeat_window(conn):
    old = new(conn, date="2026-01-03")
    lc.apply(conn, old, "mark_completed", "manager", "2026-01-05", "Done.")
    new(conn, date="2026-02-01", linked_request_id=old)
    assert lc.repeat_issues(conn, AS_OF, 90) == []
    assert len(lc.repeat_issues(conn)) == 1


# --- seeded demo database ---------------------------------------------------------------
def test_seed_statuses(seeded):
    got = {r["id"]: lc.display_status(seeded, r) for r in db.list_requests(seeded, "4B")}
    assert got == {
        "MR-46810-1": "auto_confirmed", "MR-46825-1": "in_progress", "MR-46990-1": "submitted",
        "MR-47102-1": "awaiting_confirmation", "MR-47350-1": "completed", "MR-47700-1": "disputed",
        "MR-48213-1": "disputed", "MR-48600-1": "submitted", "MR-48655-1": "awaiting_confirmation",
    }


def test_seed_demo_counts(seeded):
    statuses = [r["status"] for r in db.list_requests(seeded, "4B")]
    assert statuses.count("awaiting_confirmation") == 2
    assert statuses.count("disputed") == 2


def test_seed_overdue_and_repeats(seeded):
    s = lc.load_settings()
    overdue = {r["id"] for r in db.list_requests(seeded, "4B") if lc.is_overdue(seeded, r, AS_OF, s["stale_after_days"])}
    assert overdue == {"MR-46825-1", "MR-46990-1"}
    assert [(r["original_id"], r["recurrence_id"]) for r in lc.repeat_issues(seeded)] == [("MR-46810-1", "MR-48600-1")]


def test_seed_lease_and_fine(seeded):
    caps = {c["number"]: c["max_fine"] for c in db.clauses(seeded)}
    assert len(caps) == 41 and caps[11] == 500 and caps[14] == 100 and caps[18] == 300 and caps[1] is None
    # the demo's "not covered" question: nothing in the lease about a gym or pool
    assert not any(w in c["text"].lower() for c in db.clauses(seeded) for w in ("gym", "pool"))
    [fine] = db.fines(seeded, "4B")
    assert (fine["amount"], fine["status"], fine["outcome"], fine["verified"]) == (100, "issued", "supported", 1)


def test_seed_jordan_demo_story(seeded):
    """Jordan's unit: a disputed leak, two awaiting confirmation, one in progress for the demo loop."""
    rows = {r["id"]: r["status"] for r in db.list_requests(seeded, "4B")}
    assert rows["MR-48213-1"] == "disputed"
    assert sorted(k for k, v in rows.items() if v == "awaiting_confirmation") == ["MR-47102-1", "MR-48655-1"]
    assert [k for k, v in rows.items() if v == "in_progress"] == ["MR-46825-1"]


def test_seed_accounts_are_hashed(seeded):
    import bcrypt
    users = {u["email"]: u for u in seeded.execute("SELECT * FROM users")}
    assert set(users) == {"tenant@clearlease.demo", "manager@clearlease.demo"}
    for u in users.values():
        assert u["password_hash"] != "demo123" and bcrypt.checkpw(b"demo123", u["password_hash"].encode())
    assert users["tenant@clearlease.demo"]["unit_id"] == "4B" and users["manager@clearlease.demo"]["unit_id"] is None
    assert not seeded.execute("SELECT 1 FROM users WHERE company_id = 'northgate'").fetchall()  # Northgate: no logins


def test_link_across_units_rejected(seeded):
    with pytest.raises(lc.LifecycleError, match="does not exist"):
        lc.create_request(seeded, unit_id="2A", title="x", description="Roaches again.", date=AS_OF, linked_request_id="MR-46810-1")


def test_parse_lease_errors():
    with pytest.raises(ValueError, match="No numbered clauses"):
        db.parse_lease("just some text")
