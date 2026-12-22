"""Write web/demo-data.js: Harbor Property Management's units, requests and fines from a freshly
seeded database, for the in-browser demo backend (web/demo-api.js) used by the live artifact.
Northgate (the isolation-test company) and password hashes are left out.

    python scripts/export_demo_data.py
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.seed_db import COMPANIES, UNIT, USERS, seed  # noqa: E402

COMPANY = "harbor"


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        conn = seed(Path(tmp) / "demo.db")
        rows = lambda sql, *a: [dict(r) for r in conn.execute(sql, a)]  # noqa: E731
        units = rows("SELECT id, address, tenant_name FROM units WHERE company_id = ? ORDER BY id", COMPANY)
        ids = [u["id"] for u in units]
        marks = ",".join("?" * len(ids))
        data = {
            "company": next(c for c in COMPANIES if c["id"] == COMPANY),
            "unit": {k: UNIT[k] for k in ("id", "address", "tenant_name")},
            "units": units,
            "users": [{k: u[k] for k in ("email", "name", "role", "unit_id")} for u in USERS if u["company_id"] == COMPANY],
            "requests": rows(f"SELECT * FROM requests WHERE unit_id IN ({marks}) ORDER BY created_at, id", *ids),
            "events": rows(f"""SELECT e.* FROM events e JOIN requests r ON r.id = e.request_id
                               WHERE r.unit_id IN ({marks}) ORDER BY e.date, e.id""", *ids),
            "fines": rows(f"SELECT * FROM fines WHERE unit_id IN ({marks}) ORDER BY date, id", *ids),
            "clauses": rows("SELECT * FROM lease_clauses ORDER BY number"),
        }
        conn.close()
    out = ROOT / "web" / "demo-data.js"
    out.write_text("window.CLEARLEASE_SEED = " + json.dumps(data, indent=1, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"wrote {out}: {len(units)} units, {len(data['requests'])} requests, {len(data['clauses'])} clauses")


if __name__ == "__main__":
    main()
