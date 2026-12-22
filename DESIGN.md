# ClearLease: App Design Spec

Name: ClearLease. Tagline: "Make your property management easier." The tenant's AI assistant is a mascot named Leazy (a house with a face), shown only on the assistant; the brand mark is a yellow square with a check. A property management portal where fairness is built in.
The management company provides it; every tenant gets it at lease signing.

Core promise: nothing is closed, charged or answered without a traceable source.
- Repairs: completion needs tenant confirmation.
- Fines: cannot be issued without a lease clause that supports them.
- Lease answers: every answer quotes the clause.
- Repeat issues: detected and linked to the original request.

AI handles language. Code handles decisions. Process handles trust.

## Keep from the existing project
Do not delete existing modules. Reuse:
- verify.py: quote verification (number-preserving fuzzy match) for clause quotes and request matching
- rules.yaml pattern: all thresholds configurable
- llm.py: provider interface, mock mode default (LLM_PROVIDER=mock), recorded responses
- The email/portal pipeline stays as a future "Import history" feature. Not in the UI for now.

## Stack
FastAPI backend (JSON API) + custom front end in plain HTML/CSS/JS served by FastAPI (no build step).
SQLite (sqlite3, file in data/), Pydantic, existing llm.py. Live LLM provider: Groq (open-weights
models), key from an environment variable on the server; mock mode needs no key.
Seed script creates the database from sample data. App must run with no API key.

## Data model (db.py)
- units(id, address, tenant_name)
- requests(id, unit_id, title, description, room, category, urgency, status, created_at, linked_request_id)
- events(id, request_id, date, actor[tenant|manager|system], type, text, photo_file)
- fines(id, unit_id, amount, reason, date, status[issued|questioned|blocked], clause_id, clause_quote, verified, explanation)
- lease_clauses(id, number, title, text, max_fine nullable)

## Request lifecycle (code, not AI)
submitted -> in_progress -> awaiting_confirmation -> completed
                                                 -> partially_completed
                                                 -> disputed
- Manager "Mark completed" requires a completion note. Status becomes awaiting_confirmation, never completed.
- Tenant: Confirm (completed), Partially fixed (partially_completed, note required), Not fixed (disputed, note + optional photo).
- No tenant response after auto_confirm_after_days (rules.yaml, default 7): completed, labeled "Auto-confirmed (no tenant response)". Never shown as tenant-confirmed.
- A new request linked as a recurrence of a completed one: original gets a "Recurred" flag, counted in manager repeat issues.

## AI features (each with mock recordings)
1. Request intake (intake.py): free text -> room, category, urgency (emergency/urgent/routine), missing-info prompt (e.g. ask for photo). Tenant can edit before submitting.
2. Recurrence detection (recurrence.py): compare new description to the unit's past requests. AI proposes a match with a quote from the old request; verify.py checks the quote. Tenant chooses: reopen the old request or submit as new.
3. Fine check (fines.py): AI reads the clauses that share words with the reason (up to 8, plus every clause title; keyword retrieval, no vector DB) plus the fine reason, returns clause number + exact quote + whether it covers the behavior. Code verifies the quote and compares amount to max_fine. Outcomes:
   - supported: allow
   - exceeds_max: block, show max
   - no_clause: block, "No lease clause supports this fine"
   - vague: allow only if manager manually selects a clause and confirms
4. Fine explanation: AI writes 2 sentences for the tenant from the verified clause.
5. Ask my lease (lease_qa.py): AI answers from the lease with clause quotes; every quote verified. If no clause applies: "Your lease doesn't cover this. Ask your property manager." Never answers from general knowledge.

## Layout

### Top bar (always)
- Left: "ClearLease" + "Harbor Property Management"
- Center: unit "Unit 4B, 22 Harbor St" (synthetic)
- Right: role toggle, "Tenant: Jordan Lee" / "Manager: Harbor PM"
- Thin banner under it in mock mode: "Demo mode: AI responses are recorded."
- "Reset demo data" button in the sidebar footer

### Status colors (use everywhere, as pills)
- Submitted / In progress: blue
- Awaiting your confirmation: amber
- Partially completed: orange
- Disputed: red
- Completed: green
- Auto-confirmed: grey-green, distinct label

### Tenant view (sidebar nav: Home, Requests, Fines, Ask my lease)

Home
- "Hi Jordan" + one line: "2 repairs need your confirmation."
- Row of 5 status cards with counts: In progress, Awaiting your confirmation, Partially completed, Disputed, Completed. Clicking a card filters Requests.
- "Needs your attention" list: each awaiting_confirmation request as a card with title, "Marked completed on Dec 8 by Harbor PM", the manager's completion note, and three buttons: Confirm fixed / Partially fixed / Not fixed. Also new unread fines.
- Primary button: "+ New request"

New request
- One large text box: "Describe the problem in your own words." Optional photo upload.
- "Continue" -> AI preview card: Room, Category, Urgency (editable dropdowns), and a prompt if info is missing.
- If recurrence detected: amber callout "This looks like MR-48213-1 'Ceiling leaks when it rains', marked completed Dec 8." Quote shown. Buttons: "Reopen that request" / "Submit as new".
- Emergency urgency shows a red callout with the management phone number (synthetic).
- Submit -> confirmation with request ID.

Requests
- Filter pills by status. Table: ID, title, room, status pill, last update.
- Request detail: header (title, ID, status pill), vertical timeline (date, actor icon, text, photo thumbnail, "Recurred" or "Auto-confirmed" labels), action buttons valid for the current status only.

Fines
- Card per fine: amount (large), reason, date, status.
- Expand: "Why this fine" block with clause number and title, the clause quote in a bordered block, a "Verified against your lease" check badge, and the AI plain-language explanation.
- Button "Question this fine" -> text box -> status questioned, visible to manager.

Ask my lease
- Chat input with 3 example question chips ("Who pays for pest control?", "Can I keep a bike in the hallway?", "How long do repairs take?", "Is there a gym I can use?" -> not covered).
- Each answer: short text + clause blocks (number, title, quote, verified badge). Unsupported -> the fixed "doesn't cover this" reply.

### Manager view (sidebar nav: Home, Requests, Fines, Repeat issues)

Home
- KPI cards: Open, Awaiting tenant confirmation, Disputed, Repeat issues (last 90 days).
- "Disputed and partially completed" table first: these need action.

Requests
- Queue table with filters. Detail: timeline + "Mark in progress", "Mark completed" (completion note required). No "close" button exists.

Fines
- "Issue a fine" form: unit, amount, reason (free text) -> "Check against lease".
- Result panel by outcome: green supported (clause quote, max fine), red exceeds_max or no_clause with Issue button disabled and the reason, amber vague (manager must pick a clause from a dropdown and tick a confirmation box).
- List of issued, questioned and blocked fines. Blocked attempts are logged.

Repeat issues
- Table: original request, completed date, recurrence request, days between, completion note. One line on top: "Completed work that came back."

## Seed data (synthetic only, no real names or addresses)
Unit 4B, tenant Jordan Lee, Harbor Property Management. Map existing sample issues:
- Ceiling leak when it rains: completed Dec 8 by manager, tenant marked Not fixed Dec 14 -> disputed. Recurrence demo target.
- Closet rod, door lock: awaiting_confirmation. Their completions are seeded within the last
  auto_confirm_after_days (closet rod marked completed Dec 15, door lock Dec 17; demo today is
  rules.yaml as_of_date, Dec 20), so the auto-confirm rule hasn't closed them yet.
- Roaches original: marked completed Sep 5, no tenant reply -> auto-confirmed Sep 12 (shows the label).
- Roaches: completed Sep 5, recurrence request Dec 1 linked -> shows in Repeat issues.
- Fridge replacement: in_progress since Sep 6, overdue badge (stale_after_days).
- Heater: completed, tenant-confirmed.
- Mice: disputed, photo without camera date.
Lease (sample_data/lease.md, 41 numbered clauses, about 2,000 words): a toy lease whose clause topics and fine amounts follow a real Boston fixed-term lease and addendum, rewritten in plain language with fictional names. Key clauses: 1 rent $1,850 with a $100 late fee after the 3rd; 4 repairs within 30 days of a written work order, emergencies reported by phone; 11 trash and common areas (bikes and personal items banned there; fine up to $500 per trash removal); 14 smoking (fine up to $100); 17 noise (fine up to $500); 18 grills (fine up to $300); 21 pest control (tenant prepares; infestations from living conditions charged to tenant). 13 clauses carry a maximum fine. Nothing on a gym or pool (the demo's "not covered" question).
Fines: one issued trash fine $100 under clause 11 (supported, with explanation).

## Demo path (must work end to end in mock mode)
1. Tenant Home: 2 awaiting confirmation, 2 disputed.
2. Tenant New request: "Water is dripping from the living room ceiling again after the rain" -> AI detects MR-48213-1 recurrence -> Reopen.
3. Tenant Fines: trash fine with verified clause.
4. Tenant Ask my lease: "Who pays for pest control?" -> clause quote.
5. Switch to Manager. Fines: "Didn't shovel the front steps" -> blocked, no clause; $300 "smoking on the balcony" -> blocked, over the $100 maximum; "bike stored in the hallway" -> vague (clause 11 bans it, but its fine covers trash), manager must pick and confirm a clause.
6. Manager Repeat issues: roaches and leak listed.

## Tests
- Lifecycle: manager can never set completed directly; auto-confirm labeled correctly.
- Fines: all four outcomes; fabricated clause quote rejected; amount above max blocked.
- Lease Q&A: unsupported question returns fixed reply; fabricated quote rejected.
- Recurrence: leak description matches MR-48213-1; unrelated description matches nothing.
- Demo path runs headless.

## Build order (stop and show me after each)
1. db.py, seed script, lease.md, lifecycle rules + tests
2. Tenant views
3. Manager views
4. AI features with mock recordings, wired into views
5. Deploy prep: pinned requirements, Python 3.11, pathlib paths with exact filename case, .gitignore, no secrets needed
6. README: problem, demo path, AI vs code vs process split, implemented / mocked / deferred, how AI was used and checked, time spent (I fill in)

Deferred (README only): email/portal history import, MA housing law, real notifications, auth, payments, vendor portal.
