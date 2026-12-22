"""ClearLease API (api.py) for the tenant views, logged in as the demo tenant, fresh data per test."""
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import api


TENANT, MANAGER, PASSWORD = "tenant@clearlease.demo", "manager@clearlease.demo", "demo123"


@pytest.fixture
def app_env(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(api, "UPLOADS", tmp_path / "uploads")
    monkeypatch.setattr(api, "PHOTO_DIRS", [tmp_path / "uploads", api.ROOT / "sample_data" / "photos"])
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    return tmp_path


def login(client, email):
    res = client.post("/api/login", json={"email": email, "password": PASSWORD})
    assert res.status_code == 200, res.text
    return client


@pytest.fixture
def client(app_env):
    return login(TestClient(api.app), TENANT)


def png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), "red").save(buf, "PNG")
    return buf.getvalue()


def test_state_mock_banner(client):
    s = client.get("/api/state").json()
    assert s["mock"] is True and s["unit"]["tenant_name"] == "Jordan Lee" and s["today"] == "2026-12-20"
    assert s["user"]["role"] == "tenant" and s["company"] == "Harbor Property Management"


def test_home_counts(client):
    reqs = client.get("/api/requests").json()
    status = [r["status"] for r in reqs]
    assert status.count("awaiting_confirmation") == 2 and status.count("disputed") == 2
    awaiting = {r["id"]: r for r in reqs if r["status"] == "awaiting_confirmation"}
    assert awaiting["MR-47102-1"]["marked_completed"] == {
        "date": "2026-12-15", "note": "Closet rod re-mounted with new brackets.", "by": "Harbor PM"}


def test_labels_and_flags(client):
    reqs = {r["id"]: r for r in client.get("/api/requests").json()}
    assert reqs["MR-46810-1"]["status_label"] == "Auto-confirmed (no tenant response)"
    assert reqs["MR-46810-1"]["recurred"] is True
    assert reqs["MR-47350-1"]["status_label"] == "Completed"
    assert reqs["MR-46825-1"]["overdue"] is True


def test_detail_timeline_and_tenant_actions(client):
    r = client.get("/api/requests/MR-47102-1").json()
    assert [e["type"] for e in r["events"]] == ["submitted", "marked_completed"]
    assert r["actions"] == ["confirm", "partially_fixed", "not_fixed"]
    mice = client.get("/api/requests/MR-47700-1").json()
    photo = mice["events"][-1]["photo"]
    assert photo["file"] == "mice.png" and photo["camera_date"] is None
    assert client.get(photo["url"]).status_code == 200


def test_confirm_from_home(client):
    res = client.post("/api/requests/MR-47102-1/actions", data={"action": "confirm"})
    assert res.json()["status"] == "completed"
    r = client.get("/api/requests/MR-47102-1").json()
    assert r["status_label"] == "Completed" and r["events"][-1]["actor"] == "tenant"


def test_not_fixed_needs_note_and_takes_photo(client):
    bad = client.post("/api/requests/MR-48655-1/actions", data={"action": "not_fixed"})
    assert bad.status_code == 400 and "note is required" in bad.json()["detail"]
    ok = client.post("/api/requests/MR-48655-1/actions", data={"action": "not_fixed", "note": "Still sticks."},
                     files={"photo": ("lock.png", png(), "image/png")})
    assert ok.json()["status"] == "disputed"
    last = client.get("/api/requests/MR-48655-1").json()["events"][-1]
    assert last["photo"]["file"].endswith(".png")


def test_tenant_cannot_mark_completed(client):
    res = client.post("/api/requests/MR-46990-1/actions", data={"action": "mark_completed", "note": "x"})
    assert res.status_code == 400 and "Only the manager" in res.json()["detail"]
    # the role comes from the account: a client claiming to be the manager changes nothing
    res = client.post("/api/requests/MR-46990-1/actions", data={"action": "mark_completed", "role": "manager", "note": "x"})
    assert res.status_code == 400 and "Only the manager" in res.json()["detail"]


def test_new_request(client):
    res = client.post("/api/requests", data={"description": "The bathroom fan is very loud. It rattles.",
                                             "room": "bathroom", "category": "electrical", "urgency": "routine"})
    rid = res.json()["id"]
    r = client.get(f"/api/requests/{rid}").json()
    assert rid == "MR-48656-1" and r["title"] == "The bathroom fan is very loud" and r["status"] == "submitted"


def test_new_request_rejects_empty_and_corrupt_photo(client):
    assert client.post("/api/requests", data={"description": "   "}).status_code == 400
    bad = client.post("/api/requests", data={"description": "Leak"}, files={"photo": ("x.jpg", b"not an image", "image/jpeg")})
    assert bad.status_code == 400 and "couldn't be read" in bad.json()["detail"]


def test_new_request_rejects_a_huge_photo(client):
    big = b"\x89PNG" + b"0" * (8 * 1024 * 1024)
    res = client.post("/api/requests", data={"description": "Leak"}, files={"photo": ("big.png", big, "image/png")})
    assert res.status_code == 413 and "8 MB" in res.json()["detail"]


def test_fines_and_question(client):
    [fine] = client.get("/api/fines").json()
    assert fine["amount"] == 100 and fine["verified"] and fine["clause"]["number"] == 11
    assert client.post(f"/api/fines/{fine['id']}/question", json={"note": " "}).status_code == 400
    q = client.post(f"/api/fines/{fine['id']}/question", json={"note": "The bags weren't mine."}).json()
    assert q["status"] == "questioned" and q["tenant_note"] == "The bags weren't mine."
    assert client.post(f"/api/fines/{fine['id']}/question", json={"note": "again"}).status_code == 400


def test_reset_restores_seed(client):
    client.post("/api/requests/MR-47102-1/actions", data={"action": "confirm"})
    assert client.post("/api/reset").json() == {"ok": True}
    assert client.get("/api/requests/MR-47102-1").json()["status"] == "awaiting_confirmation"


def test_front_end_served(client):
    assert "ClearLease" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/photos/..%2Frules.yaml").status_code == 404


def test_page_and_scripts_are_rechecked_on_every_load(client):
    for path in ("/", "/static/app.js", "/static/app.css"):
        assert client.get(path).headers["cache-control"] == "no-cache"
