"""ClearLease backend: FastAPI JSON API over SQLite, serving the plain HTML front end in web/.

    .venv\\Scripts\\uvicorn api:app --reload        # http://localhost:8000

Demo login: two seeded accounts (tenant@clearlease.demo, manager@clearlease.demo, password demo123).
Every browser session gets its own copy of the seeded database (data/sessions/<id>.db), so a
visitor's actions persist across logins in that session but never reach another visitor.
The logged-in user lives in that copy (session_meta), so the role always comes from the
account, never from the client. A tenant sees only their unit; a manager sees their company's units.

Every status change goes through lifecycle.py. The demo "today" is rules.yaml as_of_date,
so the seeded story reads the same on any day.
"""
import datetime as dt
import os
import re
import secrets
import shutil
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import json

import bcrypt
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel

import llm

# Settings such as LLM_PROVIDER and GROQ_API_KEY can live in a .env file next to this one
# (copy .env.example). Real environment variables win. Tests set CLEARLEASE_IGNORE_ENV_FILE so a
# developer's real key is never used by the test suite.
if not os.getenv("CLEARLEASE_IGNORE_ENV_FILE"):
    llm.load_env_file(Path(__file__).resolve().parent / ".env")

import ai
import db
import lifecycle as lc
from scripts.seed_db import DEMO_PASSWORD, USERS, seed
from verify import _exif_date

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
DATA_DIR = ROOT / "data"
PHOTO_DIRS = [ROOT / "data" / "uploads", ROOT / "sample_data" / "photos"]
UPLOADS = PHOTO_DIRS[0]
MAX_PHOTO_BYTES = 8 * 1024 * 1024  # public demo: keep uploads small
COOKIE = "cl_session"
SESSION_MAX_AGE_S = 24 * 3600     # session copies older than this are deleted
_SID = re.compile(r"^[A-Za-z0-9_-]{32,64}$")
EVENT_LABEL = {
    "submitted": "Request submitted", "comment": "Message", "in_progress": "Marked in progress",
    "marked_completed": "Marked completed", "confirmed": "Confirmed fixed", "partially_fixed": "Partially fixed",
    "not_fixed": "Not fixed", "auto_confirmed": "Auto-confirmed (no tenant response)", "reopened": "Reopened",
    "recurrence_linked": "Reported again",
}
ROOMS = ["kitchen", "bathroom", "bedroom", "living room", "pantry", "entry", "hallway", "other"]
CATEGORIES = ["plumbing", "water leak", "pests", "appliance", "heating", "electrical", "locks", "carpentry", "other"]

app = FastAPI(title="ClearLease")


# --- sessions: one database copy per browser session ---------------------------------------
_template_built: set[str] = set()


def template_path() -> Path:
    """The seeded database every session starts from, rebuilt once per process."""
    path = DATA_DIR / "template.db"
    if str(path) not in _template_built or not path.exists():
        seed(path).close()
        _template_built.add(str(path))
    return path


def session_path(sid: str) -> Path:
    return DATA_DIR / "sessions" / f"{sid}.db"


def _sweep_old_sessions() -> None:
    cutoff = time.time() - SESSION_MAX_AGE_S
    for f in (DATA_DIR / "sessions").glob("*.db"):
        try:
            if f.stat().st_mtime < cutoff:
                f.unlink()
        except OSError:  # in use or already gone
            pass


def new_session_db(sid: str) -> Path:
    path = session_path(sid)
    path.parent.mkdir(parents=True, exist_ok=True)
    _sweep_old_sessions()
    shutil.copyfile(template_path(), path)
    return path


@app.middleware("http")
async def session_cookie(request: Request, call_next):
    sid = request.cookies.get(COOKIE, "")
    fresh = not _SID.match(sid)
    if fresh:
        sid = secrets.token_urlsafe(32)
    request.state.sid = sid
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        # The browser re-checks the page and its scripts on every load (a quick 304 when
        # unchanged), so an updated app.js or app.css shows up on a normal refresh.
        response.headers["Cache-Control"] = "no-cache"
    if fresh:  # no max-age: a browser-session cookie, gone when the browser closes
        response.set_cookie(COOKIE, sid, httponly=True, samesite="lax", path="/")
    return response


@contextmanager
def conn(request: Request):
    """One connection per API call on this session's copy: commit on success, roll back on
    error, always close (an open handle would stop Reset from replacing the file on Windows)."""
    path = session_path(request.state.sid)
    if not path.exists():
        new_session_db(request.state.sid)
    c = db.connect(path)
    try:
        s = settings_for(c)
        lc.auto_confirm(c, s["as_of_date"], s["auto_confirm_after_days"])
        yield c
        c.commit()
    except BaseException:
        c.rollback()
        raise
    finally:
        c.close()


def current_user(c):
    return db.get_user(c, db.get_meta(c, "user_id"))


def require_user(c, role: str | None = None):
    user = current_user(c)
    if user is None:
        raise HTTPException(401, "Log in first.")
    if role and user["role"] != role:
        raise HTTPException(403, f"Only the {role} can do that.")
    return user


def visible_units(c, user) -> list[str]:
    """A tenant sees their own unit; a manager sees every unit of their company."""
    if user["role"] == "tenant":
        return [user["unit_id"]]
    return [u["id"] for u in db.company_units(c, user["company_id"])]


def visible_request(c, user, request_id: str):
    r = db.get_request(c, request_id)
    if r is None or r["unit_id"] not in visible_units(c, user):
        raise HTTPException(404, f"Request {request_id} not found.")  # same answer as missing: no probing
    return r


def company(c, company_id: str) -> dict:
    return dict(c.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone())


def me(c, user) -> dict:
    unit = c.execute("SELECT * FROM units WHERE id = ?", (user["unit_id"],)).fetchone() if user["unit_id"] else None
    return {"email": user["email"], "name": user["name"], "role": user["role"], "company": company(c, user["company_id"]),
            "unit": dict(unit) if unit else None,
            "units": [dict(u) for u in db.company_units(c, user["company_id"])] if user["role"] == "manager" else None}


def today() -> str:
    return lc.load_settings()["as_of_date"].isoformat()


def photo_info(name: str | None) -> dict | None:
    if not name:
        return None
    path = next((d / name for d in PHOTO_DIRS if (d / name).is_file()), None)
    camera = None
    if path:
        try:
            with Image.open(path) as img:
                camera = _exif_date(img)
        except Exception:  # unreadable image: shown as no camera date
            camera = None
    return {"file": name, "url": f"/photos/{name}", "camera_date": camera.isoformat() if camera else None,
            "trust": "Camera date (EXIF)" if camera else "No camera date (unverified)"}


def names(c, r) -> dict:
    """Display names for a request's actors: its unit's tenant and its company's manager."""
    row = c.execute("""SELECT u.tenant_name, u.address, co.manager_name FROM units u
                       JOIN companies co ON co.id = u.company_id WHERE u.id = ?""", (r["unit_id"],)).fetchone()
    return {"tenant": row["tenant_name"], "manager": row["manager_name"], "system": "ClearLease", "address": row["address"]}


def request_summary(c, r) -> dict:
    s = settings_for(c)
    who = names(c, r)
    evs = db.events(c, r["id"])
    last = evs[-1] if evs else None
    marked = next((e for e in reversed(evs) if e["type"] == "marked_completed"), None)
    key = lc.display_status(c, r)
    return {
        "id": r["id"], "unit_id": r["unit_id"], "unit_address": who["address"], "title": r["title"], "description": r["description"], "room": r["room"],
        "category": r["category"], "urgency": r["urgency"], "status": r["status"], "status_key": key,
        "status_label": lc.LABELS[key], "created_at": r["created_at"], "linked_request_id": r["linked_request_id"],
        "last_update": last["date"] if last else r["created_at"],
        "last_event": EVENT_LABEL.get(last["type"], last["type"]) if last else None,
        "overdue": lc.is_overdue(c, r, s["as_of_date"], s["stale_after_days"]),
        "recurred": lc.recurred(c, r["id"]),
        "marked_completed": {"date": marked["date"], "note": marked["text"], "by": who["manager"]} if marked else None,
    }


# --- auth -------------------------------------------------------------------------------
class Login(BaseModel):
    email: str
    password: str


@app.get("/api/state")
def state(request: Request):
    with conn(request) as c:
        s = settings_for(c)
        user = current_user(c)
        out = {"user": me(c, user) if user else None,
               "demo_accounts": [{"email": u["email"], "role": u["role"], "name": u["name"]} for u in USERS],
               "demo_password": DEMO_PASSWORD}
    co, unit = (out["user"]["company"], out["user"]["unit"]) if user else ({}, None)
    out.update({"unit": unit, "company": co.get("name"), "manager_name": co.get("manager_name"),
                "emergency_phone": co.get("emergency_phone"), "today": today(),
                "mock": (os.getenv("LLM_PROVIDER") or "mock").lower() == "mock",
                "rooms": ROOMS, "categories": CATEGORIES, "urgencies": list(lc.URGENCIES), "labels": lc.LABELS,
                "auto_confirm_after_days": s["auto_confirm_after_days"], "stale_after_days": s["stale_after_days"],
                "repeat_issue_window_days": s.get("repeat_issue_window_days", 90)})
    return out


@app.post("/api/login")
def login(request: Request, body: Login):
    with conn(request) as c:
        user = db.user_by_email(c, body.email)
        if user is None or not bcrypt.checkpw(body.password.encode(), user["password_hash"].encode()):
            raise HTTPException(401, "That email and password don't match a demo account.")
        db.set_meta(c, "user_id", str(user["id"]))
        return me(c, user)


@app.post("/api/logout")
def logout(request: Request):
    with conn(request) as c:
        db.set_meta(c, "user_id", None)  # the session's data stays for the next login
    return {"ok": True}


@app.post("/api/reset")
def reset(request: Request):
    """Back to the seeded story for this browser session only; you stay logged in."""
    with conn(request) as c:
        user_id = db.get_meta(c, "user_id")
    new_session_db(request.state.sid)
    with conn(request) as c:
        db.set_meta(c, "user_id", user_id)
    return {"ok": True}


# --- requests ---------------------------------------------------------------------------
@app.get("/api/requests")
def list_requests(request: Request):
    with conn(request) as c:
        user = require_user(c)
        rows = [request_summary(c, r) for r in db.list_requests(c, visible_units(c, user))]
    return sorted(rows, key=lambda r: (r["last_update"], r["id"]), reverse=True)


@app.get("/api/requests/{request_id}")
def get_request(request: Request, request_id: str):
    with conn(request) as c:
        user = require_user(c)
        r = visible_request(c, user, request_id)
        who = names(c, r)
        out = request_summary(c, r)
        out["events"] = [{"date": e["date"], "actor": e["actor"], "actor_name": who[e["actor"]],
                          "type": e["type"], "label": EVENT_LABEL.get(e["type"], e["type"]), "text": e["text"],
                          "photo": photo_info(e["photo_file"])} for e in db.events(c, request_id)]
        out["actions"] = lc.allowed_actions(r["status"], user["role"])
        out["recurrences"] = [x for x in lc.repeat_issues(c) if x["original_id"] == request_id]
        if r["linked_request_id"]:
            orig = db.get_request(c, r["linked_request_id"])
            out["linked"] = {"id": orig["id"], "title": orig["title"]}
    return out


@app.get("/api/repeats")
def repeats(request: Request, window: int = 0):
    with conn(request) as c:
        s = settings_for(c)
        user = require_user(c)
        ids = {r["id"] for r in db.list_requests(c, visible_units(c, user))}
        rows = (lc.repeat_issues(c, s["as_of_date"], s.get("repeat_issue_window_days", 90)) if window
                else lc.repeat_issues(c))
        out = [x for x in rows if x["original_id"] in ids]
        for x in out:
            x["recurrence_title"] = db.get_request(c, x["recurrence_id"])["title"]
    return out


# --- settings (manager) ------------------------------------------------------------------
# The numbers a manager may change, with their allowed range. Everything else in rules.yaml,
# and every rule below, is fixed in code.
EDITABLE = {
    "auto_confirm_after_days": (1, 30, "Auto-confirm after",
                                "Days a tenant has to answer \"Is it fixed?\" before a completed repair closes as Auto-confirmed."),
    "stale_after_days": (1, 365, "Overdue after",
                         "Days a submitted or in-progress request can go without a status change before it is flagged Overdue."),
    "repeat_issue_window_days": (7, 365, "Repeat-issue window",
                                 "How far back Home counts repeat issues."),
}
FIXED_RULES = [
    "Only the tenant can confirm a repair. A manager can mark work completed, never set it to Completed.",
    "Auto-confirmed repairs are labeled \"Auto-confirmed (no tenant response)\", never shown as tenant-confirmed.",
    "A fine needs a lease clause, and can't exceed the clause's maximum. Code compares the amounts; the AI never does.",
    "Every lease quote is checked word for word against the lease. No verified quote, no answer.",
    "A problem that comes back is linked to the original request instead of starting from zero.",
]


def settings_for(c) -> dict:
    """rules.yaml, with this demo copy's manager overrides on top."""
    s = lc.load_settings()
    s.update({k: v for k, v in db.setting_overrides(c).items() if k in EDITABLE})
    return s


def settings_view(c) -> dict:
    s, base = settings_for(c), lc.load_settings()
    n = c.execute("SELECT COUNT(*) FROM lease_clauses").fetchone()[0]
    return {"fields": [{"key": k, "label": label, "help": help_, "value": s[k], "default": base[k], "min": lo, "max": hi}
                       for k, (lo, hi, label, help_) in EDITABLE.items()],
            "fixed_rules": FIXED_RULES, "lease": {"name": "Sample lease (sample_data/lease.md)", "clauses": n}}


@app.get("/api/settings")
def get_settings(request: Request):
    with conn(request) as c:
        require_user(c, "manager")
        return settings_view(c)


@app.put("/api/settings")
def put_settings(request: Request, body: dict[str, Any]):
    with conn(request) as c:
        require_user(c, "manager")
        if body.get("reset"):
            db.clear_settings(c)
            return settings_view(c)
        values = {}
        for k, v in body.items():
            if k not in EDITABLE:
                raise HTTPException(400, f"{k} can't be changed.")
            lo, hi, label, _ = EDITABLE[k]
            if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
                raise HTTPException(400, f"{label} must be a whole number from {lo} to {hi}.")
            values[k] = v
        db.save_settings(c, values)
        s = settings_for(c)
        lc.auto_confirm(c, s["as_of_date"], s["auto_confirm_after_days"])  # a shorter window applies now
        return settings_view(c)


# --- assistant: notifications (plain code) and chat (AI, step 4) ------------------------
NOTIFY_DAYS = 30   # manager updates older than this aren't shown as notifications


@app.get("/api/notifications")
def notifications(request: Request):
    """What Leazy pops up. Built from the record; the client remembers which ones were dismissed.
    Tenant: repairs waiting for their answer, recent manager updates, and fines.
    Manager: new or reopened requests, tenant pushback, recent confirmations, and questioned fines."""
    t = lc.load_settings()["as_of_date"]
    with conn(request) as c:
        user = current_user(c)
        if user is None:
            raise HTTPException(401, "Log in first.")
        out = manager_notes(c, user, t) if user["role"] == "manager" else tenant_notes(c, user, t)
    out.sort(key=lambda n: n["date"], reverse=True)               # newest first,
    return sorted(out, key=lambda n: n["kind"] not in STICKY_NOTES)  # the ones waiting on an answer on top


STICKY_NOTES = {"confirm", "new", "pushback"}  # stay until the request moves on, not until dismissed


def recent(t, date: str) -> bool:
    return (t - dt.date.fromisoformat(date)).days <= NOTIFY_DAYS


def tenant_notes(c, user, t) -> list[dict]:
    who = names(c, {"unit_id": user["unit_id"]})
    out = []
    for r in db.list_requests(c, user["unit_id"]):
        evs = db.events(c, r["id"])
        if r["status"] == "awaiting_confirmation":
            m = next(e for e in reversed(evs) if e["type"] == "marked_completed")
            out.append({"key": f"c:{r['id']}:{m['id']}", "kind": "confirm", "request_id": r["id"], "title": r["title"],
                        "date": m["date"], "text": m["text"], "by": who["manager"]})
        for e in evs:
            if e["actor"] == "manager" and e["type"] in ("comment", "in_progress") and recent(t, e["date"]):
                out.append({"key": f"e:{e['id']}", "kind": "update", "request_id": r["id"], "title": r["title"],
                            "date": e["date"], "label": EVENT_LABEL.get(e["type"], e["type"]), "text": e["text"],
                            "by": who["manager"]})
    for f in db.fines(c, user["unit_id"]):
        if f["status"] == "issued":
            out.append({"key": f"f:{f['id']}", "kind": "fine", "fine_id": f["id"], "amount": f["amount"],
                        "reason": f["reason"], "date": f["date"], "by": who["manager"]})
    return out


def manager_notes(c, user, t) -> list[dict]:
    units = visible_units(c, user)
    out = []
    for r in db.list_requests(c, units):
        evs = db.events(c, r["id"])
        tenant = names(c, {"unit_id": r["unit_id"]})["tenant"]
        base = {"request_id": r["id"], "title": r["title"], "unit": r["unit_id"], "by": tenant}
        if r["status"] == "submitted":  # new, or reopened by the tenant: waiting for the manager to start
            e = next(e for e in reversed(evs) if e["type"] in ("submitted", "reopened"))
            out.append({**base, "key": f"n:{r['id']}:{e['id']}", "kind": "new", "date": e["date"],
                        "label": "Reopened" if e["type"] == "reopened" else "New request",
                        "text": e["text"] or r["description"]})
        elif r["status"] in ("disputed", "partially_completed"):
            e = next(e for e in reversed(evs) if e["type"] in ("not_fixed", "partially_fixed"))
            out.append({**base, "key": f"p:{e['id']}", "kind": "pushback", "date": e["date"],
                        "label": EVENT_LABEL[e["type"]], "text": e["text"]})
        for e in evs:
            if e["type"] == "confirmed" and recent(t, e["date"]):
                out.append({**base, "key": f"e:{e['id']}", "kind": "update", "date": e["date"],
                            "label": EVENT_LABEL["confirmed"], "text": e["text"]})
    for f in db.fines(c, units):
        if f["status"] == "questioned":
            out.append({"key": f"q:{f['id']}", "kind": "fine_question", "fine_id": f["id"], "amount": f["amount"],
                        "reason": f["reason"], "text": f["tenant_note"], "date": f["date"], "unit": f["unit_id"],
                        "by": names(c, {"unit_id": f["unit_id"]})["tenant"]})
    return out


def ai_call(fn, *args):
    """Run an AI feature; a provider failure becomes a clear 502 instead of a crash."""
    try:
        return fn(*args)
    except ai.AIError as e:
        raise HTTPException(502, str(e))


@app.post("/api/assistant")
def assistant(request: Request, message: str = Form(""), has_photo: str = Form("0")):
    with conn(request) as c:
        user = require_user(c, "tenant")
        return ai_call(ai.assistant, c, user["unit_id"], message, has_photo == "1")


def save_upload(photo: UploadFile | None) -> str | None:
    if photo is None or not photo.filename:
        return None
    data = photo.file.read(MAX_PHOTO_BYTES + 1)
    if not data:
        return None
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(413, "Photos must be under 8 MB.")
    ext = Path(photo.filename).suffix.lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        raise HTTPException(400, "Photos must be JPG, PNG or WebP.")
    UPLOADS.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex[:10]}{ext}"
    path = UPLOADS / name
    path.write_bytes(data)
    try:
        with Image.open(path) as img:
            img.verify()
    except Exception:
        path.unlink()
        raise HTTPException(400, "That photo couldn't be read. Try a different file.")
    return name


def make_title(description: str) -> str:
    first = re.split(r"(?<=[.!?])\s", description.strip(), maxsplit=1)[0].rstrip(".!?")
    return first if len(first) <= 60 else first[:57].rsplit(" ", 1)[0] + "…"


@app.post("/api/requests")
def create_request(request: Request, description: str = Form(...), title: str = Form(""), room: str = Form(""),
                   category: str = Form(""), urgency: str = Form("routine"),
                   linked_request_id: str = Form(""), photo: UploadFile | None = File(None)):
    if not description.strip():
        raise HTTPException(400, "Describe the problem before submitting.")
    with conn(request) as c:
        user = require_user(c, "tenant")
        name = save_upload(photo)
        try:
            rid = lc.create_request(c, unit_id=user["unit_id"], title=title.strip() or make_title(description),
                                    description=description.strip(), date=today(), urgency=urgency,
                                    room=room or None, category=category or None, photo_file=name,
                                    linked_request_id=linked_request_id or None)
        except lc.LifecycleError as e:
            raise HTTPException(400, str(e))
    return {"id": rid}


@app.post("/api/requests/{request_id}/actions")
def act(request: Request, request_id: str, action: str = Form(...), note: str = Form(""),
        photo: UploadFile | None = File(None)):
    with conn(request) as c:
        user = require_user(c)
        visible_request(c, user, request_id)
        name = save_upload(photo)
        try:  # the actor is the logged-in account's role, never a value the client sends
            status = lc.apply(c, request_id, action, user["role"], today(), note or None, name)
        except lc.LifecycleError as e:
            raise HTTPException(400, str(e))
    return {"status": status}


# --- fines ------------------------------------------------------------------------------
class Question(BaseModel):
    note: str


def fine_out(c, f) -> dict:
    clause = c.execute("SELECT * FROM lease_clauses WHERE id = ?", (f["clause_id"],)).fetchone() if f["clause_id"] else None
    return {"id": f["id"], "amount": f["amount"], "reason": f["reason"], "date": f["date"], "status": f["status"],
            "unit_id": f["unit_id"], "outcome": f["outcome"], "verified": bool(f["verified"]), "clause_quote": f["clause_quote"],
            "explanation": f["explanation"], "tenant_note": f["tenant_note"],
            "clause": {"number": clause["number"], "title": clause["title"], "max_fine": clause["max_fine"]} if clause else None}


@app.get("/api/fines")
def list_fines(request: Request):
    with conn(request) as c:
        user = require_user(c)
        rows = db.fines(c, visible_units(c, user))
        if user["role"] == "tenant":  # blocked attempts are the manager's record, not a fine
            rows = [f for f in rows if f["status"] != "blocked"]
        return [fine_out(c, f) for f in reversed(rows)]


def parse_amount(text: str) -> int:
    try:
        amount = round(float(re.sub(r"[$,\s]", "", text)))
    except ValueError:
        amount = 0
    if amount < 1:
        raise HTTPException(400, "Enter an amount in dollars.")
    return amount


@app.post("/api/fines/check")
def check_fine(request: Request, unit: str = Form(""), amount: str = Form(""), reason: str = Form("")):
    """AI finds the clause, code decides. Blocked attempts are logged; a passing check is kept
    server-side so issuing can't skip it or swap in a different clause."""
    amt = parse_amount(amount)
    if not reason.strip():
        raise HTTPException(400, "Describe what happened.")
    with conn(request) as c:
        user = require_user(c, "manager")
        if unit not in visible_units(c, user):
            raise HTTPException(400, "Pick one of your units.")
        result = ai_call(ai.check_fine, c, amt, reason)
        clause_id = result["clause"]["id"] if result["clause"] else None
        if result["outcome"] in ("no_clause", "exceeds_max"):
            c.execute("""INSERT INTO fines (unit_id, amount, reason, date, status, outcome, clause_id, clause_quote, verified)
                         VALUES (?, ?, ?, ?, 'blocked', ?, ?, ?, ?)""",
                      (unit, amt, reason.strip(), today(), result["outcome"], clause_id, result["clause_quote"],
                       int(result["verified"])))
        else:
            result["check_id"] = secrets.token_urlsafe(12)
            db.set_meta(c, f"fine_check:{result['check_id']}", json.dumps(
                {"unit": unit, "amount": amt, "reason": reason.strip(), "outcome": result["outcome"], "clause_id": clause_id,
                 "clause_quote": result["clause_quote"], "explanation": result.get("explanation")}))
    return result


@app.post("/api/fines")
def issue_fine(request: Request, check_id: str = Form(""), confirm: str = Form(""), clause_number: str = Form("")):
    with conn(request) as c:
        require_user(c, "manager")
        raw = db.get_meta(c, f"fine_check:{check_id}") if check_id else None
        if not raw:
            raise HTTPException(400, "Check this fine against the lease first.")
        chk = json.loads(raw)
        clause_id, quote, explanation = chk["clause_id"], chk["clause_quote"], chk["explanation"]
        if chk["outcome"] == "vague":
            if confirm != "1" or not clause_number.isdigit():
                raise HTTPException(400, "Pick the clause you're relying on and confirm it applies first.")
            cl = c.execute("SELECT * FROM lease_clauses WHERE number = ?", (int(clause_number),)).fetchone()
            if cl is None:
                raise HTTPException(400, "That clause isn't in the lease.")
            if cl["id"] != clause_id:  # the manager chose a different clause: quote its first sentence
                quote = re.split(r"(?<=\.)\s", cl["text"], maxsplit=1)[0]
            if cl["max_fine"] is not None and chk["amount"] > cl["max_fine"]:
                raise HTTPException(400, f"Clause {cl['number']} allows up to ${cl['max_fine']}.")
            clause_id = cl["id"]
            explanation = (f"{lc_name(c)} relied on clause {cl['number']}, {cl['title']}, for this fine, "
                           "and confirmed it applies.")
        cur = c.execute("""INSERT INTO fines (unit_id, amount, reason, date, status, outcome, clause_id, clause_quote,
                           verified, explanation) VALUES (?, ?, ?, ?, 'issued', ?, ?, ?, 1, ?)""",
                        (chk["unit"], chk["amount"], chk["reason"], today(), chk["outcome"], clause_id, quote, explanation))
        db.set_meta(c, f"fine_check:{check_id}", None)  # one check, one fine
        return fine_out(c, c.execute("SELECT * FROM fines WHERE id = ?", (cur.lastrowid,)).fetchone())


def lc_name(c) -> str:
    user = current_user(c)
    return company(c, user["company_id"])["manager_name"]


@app.post("/api/intake")
def intake(request: Request, description: str = Form(""), has_photo: str = Form("0")):
    with conn(request) as c:
        user = require_user(c, "tenant")
        return ai_call(ai.intake, c, user["unit_id"], description, has_photo == "1")


@app.post("/api/fines/{fine_id}/question")
def question_fine(request: Request, fine_id: int, body: Question):
    if not body.note.strip():
        raise HTTPException(400, "Say what you'd like to question about this fine.")
    with conn(request) as c:
        user = require_user(c, "tenant")
        f = c.execute("SELECT * FROM fines WHERE id = ? AND unit_id = ? AND status != 'blocked'",
                      (fine_id, user["unit_id"])).fetchone()
        if f is None:
            raise HTTPException(404, "Fine not found.")
        if f["status"] == "questioned":
            raise HTTPException(400, "You've already questioned this fine.")
        c.execute("UPDATE fines SET status = 'questioned', tenant_note = ? WHERE id = ?", (body.note.strip(), fine_id))
        return fine_out(c, c.execute("SELECT * FROM fines WHERE id = ?", (fine_id,)).fetchone())


# --- lease ------------------------------------------------------------------------------
@app.get("/api/lease")
def lease(request: Request):
    with conn(request) as c:
        require_user(c)
        return [dict(r) for r in db.clauses(c)]


@app.post("/api/lease/ask")
def ask_lease(request: Request, question: str = Form("")):
    with conn(request) as c:
        require_user(c)
        return ai_call(ai.ask_lease, c, question)


# --- files ------------------------------------------------------------------------------
@app.get("/photos/{name}")
def photo(name: str):
    if "/" in name or "\\" in name or name.startswith("."):
        raise HTTPException(404)
    path = next((d / name for d in PHOTO_DIRS if (d / name).is_file()), None)
    if path is None:
        raise HTTPException(404)
    return FileResponse(path)


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
