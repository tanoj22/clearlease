"""Demo login, unit scoping, company isolation and per-session databases (api.py)."""
from fastapi.testclient import TestClient

import api
from tests.test_api import MANAGER, PASSWORD, TENANT, app_env, login  # noqa: F401  (fixture)

HARBOR_OTHER = "MR-48420-1"      # unit 2A, Harbor
NORTHGATE = {"MR-48100-1", "MR-48500-1"}


def fresh():
    return TestClient(api.app)


# --- login ------------------------------------------------------------------------------
def test_logged_out_sees_only_login_info(app_env):
    c = fresh()
    s = c.get("/api/state").json()
    assert s["user"] is None and s["demo_password"] == PASSWORD
    assert {a["email"] for a in s["demo_accounts"]} == {TENANT, MANAGER}
    for path in ["/api/requests", "/api/fines", "/api/lease", "/api/requests/MR-46825-1", "/api/repeats"]:
        assert c.get(path).status_code == 401, path


def test_wrong_password_and_unknown_email(app_env):
    c = fresh()
    assert c.post("/api/login", json={"email": TENANT, "password": "nope"}).status_code == 401
    assert c.post("/api/login", json={"email": "someone@northgate.demo", "password": PASSWORD}).status_code == 401
    assert c.get("/api/requests").status_code == 401


def test_logout(app_env):
    c = login(fresh(), TENANT)
    assert c.post("/api/logout").json() == {"ok": True}
    assert c.get("/api/requests").status_code == 401 and c.get("/api/state").json()["user"] is None


# --- scoping ----------------------------------------------------------------------------
def test_tenant_sees_only_their_unit(app_env):
    c = login(fresh(), TENANT)
    reqs = c.get("/api/requests").json()
    assert reqs and {r["unit_id"] for r in reqs} == {"4B"}
    assert c.get(f"/api/requests/{HARBOR_OTHER}").status_code == 404
    res = c.post(f"/api/requests/{HARBOR_OTHER}/actions", data={"action": "reopen", "note": "x"})
    assert res.status_code == 404
    assert {f["unit_id"] for f in c.get("/api/fines").json()} == {"4B"}


def test_manager_sees_all_harbor_units(app_env):
    c = login(fresh(), MANAGER)
    s = c.get("/api/state").json()
    assert [u["id"] for u in s["user"]["units"]] == ["2A", "4B", "5C"]
    units = {r["unit_id"] for r in c.get("/api/requests").json()}
    assert units == {"2A", "4B", "5C"}
    assert c.get(f"/api/requests/{HARBOR_OTHER}").json()["actions"] == ["mark_completed"]  # manager can act on any Harbor unit
    assert c.get("/api/requests/MR-48420-1").json()["unit_address"] == "Unit 2A, 22 Harbor St"


def test_northgate_never_visible_to_harbor(app_env):
    for who in (TENANT, MANAGER):
        c = login(fresh(), who)
        ids = {r["id"] for r in c.get("/api/requests").json()}
        assert not ids & NORTHGATE
        for rid in NORTHGATE:
            assert c.get(f"/api/requests/{rid}").status_code == 404
            assert c.post(f"/api/requests/{rid}/actions", data={"action": "mark_completed", "note": "x"}).status_code == 404
        fines = c.get("/api/fines").json()
        assert all(f["unit_id"] != "N-101" for f in fines) and not any("Northgate" in f["reason"] for f in fines)
        assert not {x["original_id"] for x in c.get("/api/repeats").json()} & NORTHGATE
        assert "Northgate" not in c.get("/api/state").text


def test_manager_cannot_create_requests_or_question_fines(app_env):
    c = login(fresh(), MANAGER)
    assert c.post("/api/requests", data={"description": "Leak"}).status_code == 403
    assert c.post("/api/fines/1/question", json={"note": "x"}).status_code == 403


def test_tenant_cannot_question_another_units_fine(app_env):
    c = login(fresh(), TENANT)
    northgate_fine = 2  # seeded second
    assert c.post(f"/api/fines/{northgate_fine}/question", json={"note": "x"}).status_code == 404


# --- the demo loop, headless ------------------------------------------------------------
def test_demo_loop(app_env):
    c = fresh()
    # 1. manager marks the in-progress fridge completed
    login(c, MANAGER)
    r = c.get("/api/requests/MR-46825-1").json()
    assert r["status"] == "in_progress" and r["actions"] == ["mark_completed"]
    done = c.post("/api/requests/MR-46825-1/actions", data={"action": "mark_completed", "note": "New fridge installed."})
    assert done.json()["status"] == "awaiting_confirmation"
    # 2. tenant sees it waiting and says it isn't fully fixed
    c.post("/api/logout")
    login(c, TENANT)
    waiting = [x["id"] for x in c.get("/api/requests").json() if x["status"] == "awaiting_confirmation"]
    assert "MR-46825-1" in waiting
    assert c.get("/api/requests/MR-46825-1").json()["actions"] == ["confirm", "partially_fixed", "not_fixed"]
    ans = c.post("/api/requests/MR-46825-1/actions", data={"action": "partially_fixed", "note": "Old shelves still stained."})
    assert ans.json()["status"] == "partially_completed"
    # 3. manager sees the pushback, with the tenant's note, and still can't close it
    c.post("/api/logout")
    login(c, MANAGER)
    r = c.get("/api/requests/MR-46825-1").json()
    assert r["status"] == "partially_completed" and r["events"][-1]["text"] == "Old shelves still stained."
    assert r["events"][-1]["actor_name"] == "Jordan Lee" and "confirm" not in r["actions"]


# --- sessions ---------------------------------------------------------------------------
def test_sessions_do_not_share_state(app_env):
    a, b = login(fresh(), TENANT), login(fresh(), TENANT)
    assert a.cookies.get(api.COOKIE) != b.cookies.get(api.COOKIE)
    a.post("/api/requests/MR-47102-1/actions", data={"action": "confirm"})
    assert a.get("/api/requests/MR-47102-1").json()["status"] == "completed"
    assert b.get("/api/requests/MR-47102-1").json()["status"] == "awaiting_confirmation"
    # logging out of one session doesn't log out the other
    a.post("/api/logout")
    assert b.get("/api/requests").status_code == 200


def test_changes_persist_across_logins_in_one_session(app_env):
    c = login(fresh(), TENANT)
    c.post("/api/requests/MR-47102-1/actions", data={"action": "confirm"})
    c.post("/api/logout")
    login(c, MANAGER)
    assert c.get("/api/requests/MR-47102-1").json()["status"] == "completed"


def test_reset_only_resets_this_session_and_keeps_login(app_env):
    a, b = login(fresh(), TENANT), login(fresh(), TENANT)
    for c in (a, b):
        c.post("/api/requests/MR-47102-1/actions", data={"action": "confirm"})
    assert a.post("/api/reset").json() == {"ok": True}
    assert a.get("/api/requests/MR-47102-1").json()["status"] == "awaiting_confirmation"
    assert b.get("/api/requests/MR-47102-1").json()["status"] == "completed"


def test_forged_session_cookie_gets_a_fresh_session(app_env):
    c = fresh()
    c.cookies.set(api.COOKIE, "../../rules")
    res = c.get("/api/state")
    assert res.json()["user"] is None and api._SID.match(res.cookies.get(api.COOKIE))
    assert not (app_env / "rules.db").exists()


# --- ClearLease assistant --------------------------------------------------------------------
def test_assistant_notifications_for_tenant(app_env):
    c = login(fresh(), TENANT)
    notes = c.get("/api/notifications").json()
    confirm = [n for n in notes if n["kind"] == "confirm"]
    assert [n["request_id"] for n in confirm] == ["MR-48655-1", "MR-47102-1"]  # waiting repairs first, newest first
    assert confirm[0]["text"] == "Lock cylinder replaced and tested." and confirm[0]["by"] == "Harbor PM"
    assert [n["kind"] for n in notes].index("fine") > 1
    # answering from the assistant uses the normal lifecycle, and the notification goes away
    c.post("/api/requests/MR-48655-1/actions", data={"action": "not_fixed", "note": "Still sticks."})
    assert "MR-48655-1" not in {n.get("request_id") for n in c.get("/api/notifications").json()}


def test_assistant_shows_manager_updates_to_the_tenant(app_env):
    c = fresh()
    login(c, MANAGER)
    c.post("/api/requests/MR-46990-1/actions", data={"action": "start"})
    c.post("/api/logout")
    login(c, TENANT)
    upd = [n for n in c.get("/api/notifications").json() if n["kind"] == "update"]
    assert [(n["request_id"], n["label"]) for n in upd] == [("MR-46990-1", "Marked in progress")]


def test_assistant_chat_is_tenant_only(app_env):
    c = login(fresh(), TENANT)
    assert c.post("/api/assistant", data={"message": "The kitchen sink leaks under the cabinet"}).json()["kind"] == "draft"
    c.post("/api/logout"); login(c, MANAGER)
    assert c.post("/api/assistant", data={"message": "The kitchen sink leaks"}).status_code == 403


def test_manager_assistant_pops_up_tenant_activity(app_env):
    """Leazy for managers: new requests, pushback and questioned fines, and only for their units."""
    c = login(fresh(), TENANT)
    rid = c.post("/api/requests", data={"title": "Room heater not working", "description": "The bedroom heater won't turn on.",
                                        "room": "bedroom", "category": "heating", "urgency": "urgent"}).json()["id"]
    fine = next(f for f in c.get("/api/fines").json() if f["status"] == "issued")
    c.post(f"/api/fines/{fine['id']}/question", json={"note": "The bags were the neighbor's."})
    c.post("/api/logout"); login(c, MANAGER)

    notes = c.get("/api/notifications").json()
    new = [n for n in notes if n["kind"] == "new"]
    assert any(n["request_id"] == rid and n["unit"] == "4B" and n["by"] == "Jordan Lee" for n in new)
    assert {n["kind"] for n in notes} >= {"new", "pushback", "fine_question"}
    assert notes[0]["kind"] in ("new", "pushback")  # the ones waiting on the manager come first
    assert all(n.get("unit") != "N-101" for n in notes)  # Northgate never shows up for Harbor

    # the manager home lists it, and starting work clears the note
    assert any(r["id"] == rid and r["status"] == "submitted" for r in c.get("/api/requests").json())
    c.post(f"/api/requests/{rid}/actions", data={"action": "start"})
    assert not any(n["kind"] == "new" and n["request_id"] == rid for n in c.get("/api/notifications").json())


def test_notifications_need_login(app_env):
    assert fresh().get("/api/notifications").status_code == 401
