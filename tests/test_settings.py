"""Manager Settings: the three editable numbers, their limits, and what they change."""
import pytest
from fastapi.testclient import TestClient

import api

TENANT, MANAGER, PASSWORD = "tenant@clearlease.demo", "manager@clearlease.demo", "demo123"


@pytest.fixture
def app_env(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "DATA_DIR", tmp_path / "data")
    monkeypatch.delenv("LLM_PROVIDER", raising=False)


def client_as(email):
    c = TestClient(api.app)
    assert c.post("/api/login", json={"email": email, "password": PASSWORD}).status_code == 200
    return c


@pytest.fixture
def manager(app_env):
    return client_as(MANAGER)


def put(c, body):
    return c.put("/api/settings", json=body)


def req(c, rid):
    return c.get(f"/api/requests/{rid}").json()


def test_manager_sees_defaults_fixed_rules_and_lease(manager):
    s = manager.get("/api/settings").json()
    fields = {f["key"]: f for f in s["fields"]}
    assert {k: f["value"] for k, f in fields.items()} == {
        "auto_confirm_after_days": 7, "stale_after_days": 30, "repeat_issue_window_days": 90}
    assert all(f["value"] == f["default"] for f in fields.values())
    assert any("never set it to Completed" in r for r in s["fixed_rules"])
    assert s["lease"]["clauses"] == 41


def test_tenant_and_logged_out_cannot_use_settings(app_env):
    tenant = client_as(TENANT)
    assert tenant.get("/api/settings").status_code == 403
    assert put(tenant, {"stale_after_days": 5}).status_code == 403
    assert TestClient(api.app).get("/api/settings").status_code == 401


@pytest.mark.parametrize("body", [
    {"auto_confirm_after_days": 0}, {"auto_confirm_after_days": 31}, {"stale_after_days": 366},
    {"repeat_issue_window_days": 6}, {"stale_after_days": 2.5}, {"stale_after_days": "10"},
    {"stale_after_days": True}, {"as_of_date": "2027-01-01"}, {"manager_can_complete": 1},
])
def test_out_of_range_or_fixed_values_are_refused(manager, body):
    res = put(manager, body)
    assert res.status_code == 400
    assert manager.get("/api/state").json()["stale_after_days"] == 30   # nothing saved


def test_shorter_overdue_window_flags_more_requests(manager):
    assert not req(manager, "MR-48420-1")["overdue"]          # no change for 17 days
    assert put(manager, {"stale_after_days": 14}).status_code == 200
    assert req(manager, "MR-48420-1")["overdue"]
    assert manager.get("/api/state").json()["stale_after_days"] == 14


def test_shorter_auto_confirm_closes_waiting_repairs_now(manager):
    put(manager, {"auto_confirm_after_days": 3})
    closed, waiting = req(manager, "MR-47102-1"), req(manager, "MR-48655-1")   # marked 5 and 3 days ago
    assert closed["status"] == "completed" and closed["status_key"] == "auto_confirmed"
    assert waiting["status"] == "awaiting_confirmation"
    put(manager, {"auto_confirm_after_days": 30})                 # longer never reopens
    assert req(manager, "MR-47102-1")["status"] == "completed"


def test_back_to_defaults_and_reset_demo(manager):
    put(manager, {"stale_after_days": 14, "repeat_issue_window_days": 30})
    s = put(manager, {"reset": True}).json()
    assert {f["key"]: f["value"] for f in s["fields"]}["stale_after_days"] == 30
    put(manager, {"stale_after_days": 14})
    assert manager.post("/api/reset").status_code == 200
    assert manager.get("/api/state").json()["stale_after_days"] == 30


def test_settings_stay_in_one_browser(app_env):
    a, b = client_as(MANAGER), client_as(MANAGER)
    put(a, {"stale_after_days": 14})
    assert b.get("/api/state").json()["stale_after_days"] == 30
