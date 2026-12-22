"""Create the demo database, replaying every step through lifecycle.py so the seeded history
obeys the same rules as the live app.

Two companies. Harbor Property Management has three units and the only two logins
(tenant@clearlease.demo for Jordan Lee in 4B, manager@clearlease.demo for Harbor PM).
Northgate Residential has no logins: it exists so tests can prove one company never sees another.
All names and addresses are synthetic.

    python scripts/seed_db.py          # (re)creates data/clearlease.db
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import bcrypt  # noqa: E402

import db  # noqa: E402
import lifecycle as lc  # noqa: E402
from verify import match_quote  # noqa: E402

LEASE_FILE = ROOT / "sample_data" / "lease.md"
DEMO_PASSWORD = "demo123"
COMPANIES = [
    {"id": "harbor", "name": "Harbor Property Management", "manager_name": "Harbor PM", "emergency_phone": "(555) 010-4477"},
    {"id": "northgate", "name": "Northgate Residential", "manager_name": "Northgate Office", "emergency_phone": "(555) 010-9120"},
]
UNIT = {"id": "4B", "address": "Unit 4B, 22 Harbor St", "tenant_name": "Jordan Lee", "company_id": "harbor"}
UNITS = [
    UNIT,
    {"id": "2A", "address": "Unit 2A, 22 Harbor St", "tenant_name": "Sam Rivera", "company_id": "harbor"},
    {"id": "5C", "address": "Unit 5C, 22 Harbor St", "tenant_name": "Alex Kim", "company_id": "harbor"},
    {"id": "N-101", "address": "Unit 101, 9 Northgate Ave", "tenant_name": "Casey Morgan", "company_id": "northgate"},
]
USERS = [
    {"email": "tenant@clearlease.demo", "name": "Jordan Lee", "role": "tenant", "company_id": "harbor", "unit_id": "4B"},
    {"email": "manager@clearlease.demo", "name": "Harbor PM", "role": "manager", "company_id": "harbor", "unit_id": None},
]

T, M = "tenant", "manager"

# Each request: fields, then its history as (date, actor, action-or-"comment", note, photo).
REQUESTS = [
    dict(id="MR-46810-1", title="Roaches in kitchen", room="kitchen", category="pests", urgency="urgent",
         date="2026-09-03",
         description="I'm seeing roaches in the kitchen, mostly under the sink and behind the stove.",
         history=[("2026-09-05", M, "mark_completed", "The extermination was completed this morning in your kitchen.", None)]),
    dict(id="MR-46825-1", title="Fridge stains", room="kitchen", category="appliance", urgency="routine",
         date="2026-09-04",
         description="The fridge has dark stains on the inside shelves and around the door seal that don't come off with cleaning.",
         photo="fridge.jpg",
         history=[("2026-09-06", M, "start", "We will replace the fridge.", None),
                  ("2026-12-01", T, "comment", "Still waiting on the new fridge.", None)]),
    dict(id="MR-46990-1", title="Loose cupboard door", room="kitchen", category="carpentry", urgency="routine",
         date="2026-09-15",
         description="The cupboard door to the left of the kitchen sink is loose and hangs off its top hinge.",
         photo="cupboard.jpg", history=[]),
    dict(id="MR-47102-1", title="Closet rod fell down", room="bedroom", category="carpentry", urgency="routine",
         date="2026-10-05", description="The closet rod in the bedroom fell down.",
         history=[("2026-12-15", M, "mark_completed", "Closet rod re-mounted with new brackets.", None)]),
    dict(id="MR-47350-1", title="Heater not working", room="living room", category="heating", urgency="emergency",
         date="2026-10-20", description="The heater in the living room is not working.",
         history=[("2026-10-21", M, "comment", "Can you send us a photo of the thermostat display?", None),
                  ("2026-10-22", T, "comment", "Here is the thermostat display.", "thermostat.jpg"),
                  ("2026-10-28", M, "mark_completed", "Our technician fixed it today.", None),
                  ("2026-10-30", T, "confirm", "I confirmed the heater is working now.", None)]),
    dict(id="MR-47700-1", title="Mice in pantry", room="pantry", category="pests", urgency="urgent",
         date="2026-11-02", description="There are mice in the pantry.",
         history=[("2026-11-05", M, "mark_completed",
                   "Traps have been placed in the pantry, so the mouse issue has been taken care of.", None),
                  ("2026-11-09", T, "not_fixed", "Still finding droppings in the pantry every morning.", "mice.png")]),
    dict(id="MR-48213-1", title="Ceiling leaks when it rains", room="living room", category="water leak",
         urgency="urgent", date="2026-11-16",
         description="The living room ceiling leaks when it rains. Water drips from the light fixture onto the floor.",
         history=[("2026-11-18", M, "start", "Roofer scheduled to inspect the flashing above the living room.", None),
                  ("2026-12-08", M, "mark_completed", "Roof flashing resealed above the living room.", None),
                  ("2026-12-14", T, "not_fixed",
                   "The living room ceiling leak is back. It leaked again during last night's rain.", None)]),
    dict(id="MR-48600-1", title="Roaches back under the sink", room="kitchen", category="pests", urgency="urgent",
         date="2026-12-01", description="Also the roaches are back under the sink.",
         photo="roach_kitchen.jpg", linked="MR-46810-1", history=[]),
    dict(id="MR-48655-1", title="Front door lock sticks", room="entry", category="locks", urgency="urgent",
         date="2026-12-02",
         description="The front door lock sticks and the key is hard to turn. Sometimes I can't lock the door from outside.",
         history=[("2026-12-17", M, "mark_completed", "Lock cylinder replaced and tested.", None)]),
]

for _r in REQUESTS:
    _r["unit"] = "4B"

# Other units: enough for the manager to see a building, and for isolation tests.
REQUESTS += [
    dict(unit="2A", id="MR-47410-1", title="Bathroom tap drips", room="bathroom", category="plumbing", urgency="routine",
         date="2026-10-24", description="The bathroom tap drips all night even when it's turned off hard.",
         history=[("2026-10-27", M, "mark_completed", "Washer replaced in the bathroom tap.", None),
                  ("2026-10-29", T, "confirm", None, None)]),
    dict(unit="2A", id="MR-48420-1", title="Hallway light flickers", room="hallway", category="electrical", urgency="routine",
         date="2026-11-28", description="The light in my hallway flickers and buzzes.",
         history=[("2026-12-03", M, "start", "Electrician booked for next week.", None)]),
    dict(unit="5C", id="MR-48390-1", title="Window won't latch", room="bedroom", category="carpentry", urgency="urgent",
         date="2026-11-20", description="The bedroom window won't latch closed, so it rattles and lets cold air in.",
         history=[("2026-11-25", M, "mark_completed", "Latch adjusted.", None),
                  ("2026-11-27", T, "partially_fixed", "It latches now but there is still a gap at the top.", None)]),
    dict(unit="N-101", id="MR-48100-1", title="Dishwasher leaks", room="kitchen", category="appliance", urgency="urgent",
         date="2026-11-08", description="The dishwasher leaks onto the kitchen floor every cycle.",
         history=[("2026-11-12", M, "mark_completed", "Dishwasher door seal replaced.", None)]),
    dict(unit="N-101", id="MR-48500-1", title="Mold on bathroom ceiling", room="bathroom", category="other", urgency="routine",
         date="2026-11-30", description="There is black mold spreading on the bathroom ceiling above the shower.", history=[]),
]

NORTHGATE_FINE = {"unit": "N-101", "amount": 50, "date": "2026-12-05", "reason": "Northgate-only fine: noise complaint."}

TRASH_FINE = {
    "amount": 100, "date": "2026-11-10", "clause_number": 11,
    "reason": "Two trash bags left in the hallway outside unit 4B overnight.",
    "clause_quote": "Management may charge a fine of up to $500 for each removal of trash from a common area.",
    "explanation": ("Your lease says hallways and other common areas must be kept free of trash. "
                    "Clause 11 allows a fine of up to $500 each time Management has to remove trash from a common area."),
}


def seed(path: Path | str | None = None) -> "db.sqlite3.Connection":
    path = Path(path) if path else db.DB_PATH
    if str(path) != ":memory:" and path.exists():
        path.unlink()
    conn = db.connect(path)
    settings = lc.load_settings()
    days = settings["auto_confirm_after_days"]
    with conn:
        conn.executemany("INSERT INTO companies (id, name, manager_name, emergency_phone) "
                         "VALUES (:id, :name, :manager_name, :emergency_phone)", COMPANIES)
        conn.executemany("INSERT INTO units (id, address, tenant_name, company_id) "
                         "VALUES (:id, :address, :tenant_name, :company_id)", UNITS)
        pw = bcrypt.hashpw(DEMO_PASSWORD.encode(), bcrypt.gensalt(rounds=10)).decode()
        conn.executemany("INSERT INTO users (email, password_hash, name, role, company_id, unit_id) "
                         "VALUES (:email, :pw, :name, :role, :company_id, :unit_id)", [{**u, "pw": pw} for u in USERS])
        db.load_lease(conn, LEASE_FILE.read_text(encoding="utf-8"))

        # Replay in date order so auto-confirm and recurrence see history as it happened.
        steps = []
        for r in REQUESTS:
            steps.append((r["date"], 0, "create", r))
            steps += [(h[0], 1, "step", (r["id"], h)) for h in r["history"]]
        for date, _, kind, payload in sorted(steps, key=lambda s: (s[0], s[1])):
            lc.auto_confirm(conn, date, days)
            if kind == "create":
                r = payload
                lc.create_request(conn, unit_id=r["unit"], request_id=r["id"], title=r["title"],
                                  description=r["description"], date=r["date"], urgency=r["urgency"],
                                  room=r["room"], category=r["category"], photo_file=r.get("photo"),
                                  linked_request_id=r.get("linked"))
            else:
                rid, (d, actor, action, note, photo) = payload
                if action == "comment":
                    lc.comment(conn, rid, actor, d, note, photo)
                else:
                    lc.apply(conn, rid, action, actor, d, note, photo)
        lc.auto_confirm(conn, settings["as_of_date"], days)

        clause = conn.execute("SELECT * FROM lease_clauses WHERE number = ?", (TRASH_FINE["clause_number"],)).fetchone()
        verified = match_quote(TRASH_FINE["clause_quote"], clause["text"]) is not None
        conn.execute("""INSERT INTO fines (unit_id, amount, reason, date, status, outcome, clause_id, clause_quote,
                        verified, explanation) VALUES (?, ?, ?, ?, 'issued', 'supported', ?, ?, ?, ?)""",
                     (UNIT["id"], TRASH_FINE["amount"], TRASH_FINE["reason"], TRASH_FINE["date"], clause["id"],
                      TRASH_FINE["clause_quote"], int(verified), TRASH_FINE["explanation"]))
        conn.execute("INSERT INTO fines (unit_id, amount, reason, date, status) VALUES (?, ?, ?, ?, 'issued')",
                     (NORTHGATE_FINE["unit"], NORTHGATE_FINE["amount"], NORTHGATE_FINE["reason"], NORTHGATE_FINE["date"]))
    return conn


def main() -> None:
    conn = seed()
    for r in db.list_requests(conn):
        print(f"{r['unit_id']:6} {r['id']:11} {lc.display_status(conn, r):22} {r['title']}")
    print(f"{len(db.clauses(conn))} lease clauses, {len(db.fines(conn))} fine(s) -> {db.DB_PATH}")


if __name__ == "__main__":
    main()
