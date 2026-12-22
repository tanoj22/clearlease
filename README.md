# ClearLease

*Make your property management easier.*

A property management portal where nothing is closed, charged or answered without a source.
Tenants and managers share one record:

- **Repairs need the tenant's confirmation.** A manager can mark work completed, but only the
  tenant can confirm it, or push back with a note and a photo.
- **Lease answers quote the lease.** Every quote is checked word for word against the lease.
  If no clause applies, the answer is "Your lease doesn't cover this."
- **Fines need a lease clause.** No clause, or an amount over the clause's limit, and the fine
  can't be issued.
- **Repeat problems are linked** to the original request instead of starting from zero.

**Leazy**, the AI assistant (the house mascot in the corner), pops up updates for both sides,
lets tenants confirm or push back on repairs and file new requests from a chat, and answers
lease questions.

> **AI handles language. Code handles decisions.** The model drafts text and finds clauses.
> Code verifies every quote, does all arithmetic, and decides every status.

**Try it live:** <https://clearlease-0q2c.onrender.com> (live AI on Groq; logins and things to try are in
[How to try the demo](#how-to-try-the-demo)). It runs on Render's free plan, so the first visit after a quiet spell can take up to
a minute to wake up.

**Explanation** (decisions, AI checks, next steps; 4 pages): [EXPLANATION.md](EXPLANATION.md),
also as [ClearLease_Explanation.pdf](ClearLease_Explanation.pdf).

---

## How to try the demo

Open the live link (or your local server). The login page looks like this:

> **Log in** · Pick a demo account to look around.
> **[Log in as Tenant]** **[Log in as Manager]** · or use the form: Email, Password

Click **Log in as Tenant** or **Log in as Manager**, or type one of these into the form.
The password is `demo123` for both:

| Account | Who | Sees |
|---|---|---|
| `tenant@clearlease.demo` | Jordan Lee, Unit 4B | Their own unit only |
| `manager@clearlease.demo` | Harbor Property Management | All 3 Harbor units (4B, 2A, 5C) |

**See both sides.** ClearLease is one shared record seen from two sides. Do something as one
role, click **Log out** in the top bar, log in as the other role, and you will see the result
there. Your changes stay while the browser is open, across logins. Each browser gets its own
copy of the demo data, so other visitors never see your changes. **Reset demo** in the top bar
puts everything back. The tenant pages use a black top bar; the manager pages are green.

### As the tenant (Jordan Lee)

| Page | What it does | Try this |
|---|---|---|
| Home | Requests waiting for your answer, open requests, recent updates | Note the badge: two repairs are waiting for you to confirm |
| Requests | Every request for unit 4B, with its full history | Open **Front door lock sticks** (marked completed by the manager) and choose **Confirm fixed**, **Partially fixed** or **Not fixed** (with a note and a photo) |
| Requests | Reopen a finished repair | Open **Roaches in kitchen** (completed) and click **Reopen** with a note |
| **+ New request** (on Home) | Report a problem with a photo; the AI drafts the title, room and urgency | Type "Water is dripping from the living room ceiling again after the rain". It spots that **MR-48213-1** is back and offers Reopen instead of a new request |
| Fines | Each fine shows the lease clause behind it, checked word for word | Open the $100 trash fine, read **Why this fine**, then **Question this fine** |
| Ask my lease | Answers that quote the lease, or say the lease doesn't cover it | Ask "Who pays for pest control?" (clause 21, Verified) and "Is there a gym I can use?" (not covered) |
| Leazy (mascot, bottom right) | Pops up manager updates; confirm repairs, file requests and ask lease questions from one chat | Tell it "my bathroom fan is broken" and it drafts a request |

### As the manager (Harbor PM)

| Page | What it does | Try this |
|---|---|---|
| Home | New requests, tenant pushback, overdue requests, questioned fines | See **Ceiling leaks when it rains** and **Mice in pantry** under Tenant pushed back, with the tenant's notes |
| Requests | All requests across the 3 units | **Start work** on **Loose cupboard door**, then open **Fridge stains** and **Mark completed** with a note. It becomes **Awaiting tenant confirmation**, never Completed: only the tenant can close it |
| Fines | Issue a fine; code checks it against the lease first | Try $100 "Trash bags left in the hallway" (**Supported**, clause 11), $300 "Smoking on the balcony" (**Blocked**, over the clause 14 limit) and $75 "Didn't shovel the front steps" (**Blocked**, no clause) |
| Repeat issues | Problems that came back, linked to the original request | See **Roaches back under the sink** linked to **Roaches in kitchen** |
| Settings | Change the auto-confirm, overdue and repeat-window days within set limits | Set overdue to 14 days and watch more requests show as overdue on Home; **Back to defaults** undoes it |
| Leazy | Pops up new requests, tenant pushback and questioned fines; answers lease questions | Open it after the tenant has pushed back on a repair |

**One full loop to try:** as the manager, mark **Fridge stains** completed. Log out, log in as
the tenant: Leazy asks whether it's fixed. Answer **Not fixed** with a note. Log back in as the
manager: Home shows it under **Tenant pushed back**.

---

## Setup

Requires **Python 3.11**.

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

macOS / Linux: `python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt`.

## Run

```powershell
.venv\Scripts\uvicorn api:app --port 8000
```

Open <http://127.0.0.1:8000>. No API key needed: by default AI answers are simulated
(`LLM_PROVIDER=mock`), and a yellow banner says so.

Log in with the one-click buttons or the demo accounts in
[How to try the demo](#how-to-try-the-demo).

### Live AI (optional)

Live AI runs on [Groq](https://console.groq.com) (hosted open-weights models). A free Groq
account is enough; no paid service is needed. Copy `.env.example` to `.env` and put your key in it:

```
LLM_PROVIDER=groq
GROQ_API_KEY=your-key
# optional, tried in order: LLM_MODEL=openai/gpt-oss-120b,openai/gpt-oss-20b
```

The server reads `.env` at startup (real environment variables win). `.env` is in
`.gitignore`, and the key never reaches the browser.

### Tests

```powershell
.venv\Scripts\python -m pytest -q
```

271 tests. They never read `.env` and never call Groq: a scripted fake model stands in.

### Deploy (Render)

`render.yaml` describes the service. In Render choose **New > Blueprint**, pick this repository,
and enter `GROQ_API_KEY` when asked (it is stored by Render, not in the code). Render installs
`requirements.txt` and starts `uvicorn api:app --host 0.0.0.0 --port $PORT`. The free plan
sleeps when idle, so the first visit after a while takes up to a minute. Demo data is rebuilt
on every start.

## Dependencies

FastAPI, uvicorn, python-multipart, Pydantic v2, bcrypt, rapidfuzz, PyYAML, Pillow, piexif,
pytest, httpx (see `requirements.txt`). The front end is plain HTML, CSS and JavaScript with
no build step. The Groq client uses only the Python standard library.

## Sample data

All synthetic. Seeded by `scripts/seed_db.py` when the server starts.

- **Harbor Property Management**, 3 units (4B Jordan Lee, 2A Sam Rivera, 5C Alex Kim), 12
  requests across every status, events, photos and fines.
- **Northgate Residential**, a second company with no login, used only to test that one
  company's data never leaks into another's.
- **Lease** (`sample_data/lease.md`): a 41-clause toy lease. Its clause topics and fine
  limits follow a real Boston lease, rewritten in plain language with fictional names. 13
  clauses set a maximum fine. Nothing covers a gym or pool.
- Demo "today" is **2026-12-20** (`rules.yaml`), so dates and overdue flags are stable.

## Example: input and expected output

The **Try this** box on the login page walks through the main loop:

1. **Manager:** open "Fridge stains" (in progress) and mark it completed with a note.
   → Status becomes **Awaiting tenant confirmation**, never Completed.
2. **Tenant:** Leazy pops up "Harbor PM marked 'Fridge stains' completed. Is it fixed?"
   Answer **Not fixed** with a note. → Status becomes **Disputed**.
3. **Manager:** Home shows it under **Tenant pushed back**, with the tenant's note. Only the
   tenant can close it.

More inputs and what they produce. Mock mode always gives these results; live mode gave the
same answers on the lease and fine examples, but the AI may word or link repeats differently.

| Where | Input | Expected output |
|---|---|---|
| Ask my lease | "Who pays for pest control?" | Answer quoting clause 21, marked Verified |
| Ask my lease | "Is there a gym I can use?" | "Your lease doesn't cover this. Ask your property manager." |
| New request | "Water is dripping from the living room ceiling again after the rain" | Draft (living room, water leak, urgent) plus "Looks like MR-48213-1 is back", with Reopen |
| Manager fine | $100, "Trash bags left in the hallway" | **Supported** by clause 11 (up to $500), with a tenant explanation |
| Manager fine | $300, "Smoking on the balcony" | **Blocked**: over the $100 maximum in clause 14 |
| Manager fine | $50, "Bike stored in the hallway" | **Vague**: clause 11 bans it but sets no fine for it; the manager must confirm a clause |
| Manager fine | $75, "Didn't shovel the front steps" | **Blocked**: no lease clause supports this fine |

## Rules (`rules.yaml`, no hard-coded thresholds)

- **Auto-confirm:** a request marked completed closes as "Auto-confirmed (no tenant
  response)" after **7 days** without an answer. It is never shown as tenant-confirmed.
- **Overdue:** a submitted or in-progress request with no status change for more than
  **30 days**.
- **Repeat issues:** recurrences reported in the last **90 days** count on the manager's Home.
- The manager can never set a request to completed.

The three numbers are defaults. A manager can change them on the **Settings** page (within set
limits) for their copy of the demo; the page also lists the rules that never change.

## How AI is used, and how its output is checked

![How ClearLease works: browser, API, rules and database, with the five-step AI pipeline](docs/architecture.svg)

Plain actions go straight to the rules in `lifecycle.py` (no AI). Language tasks run through
the pipeline above: code retrieves only what the model needs, the model (Groq `gpt-oss-120b`,
falling back to `gpt-oss-20b`, or the mock) returns JSON, and code validates, verifies and decides.

| Feature | The model does | Code checks |
|---|---|---|
| Request intake | Drafts title, room, category, urgency, and a missing-info prompt | Values outside the allowed lists are dropped; the tenant edits before submitting |
| Repeat detection | Proposes an earlier request and a quote from it | The request must be one of this unit's past requests, and the quote must be found in it |
| Ask my lease | Answers with clause quotes | Every quote is matched against the clause text; no verified quote means "not covered" |
| Fine check | Names the clause and quotes it | The quote must be in the lease, and the quoted sentence must itself set a fine. The model never sees the amount: code compares it with the clause's maximum |
| Fine explanation | Writes two sentences for the tenant | Any dollar amount not in the clause replaces it with a fixed template |
| Leazy chat | Decides whether a message is a problem, a lease question or small talk | It routes to the features above, with the same checks |

- **Quote checking** (`verify.py`): exact match after normalizing whitespace and quote
  marks, plus a fuzzy match that forgives word typos but never a different number.
- **Retrieval:** for lease and fine questions, code picks up to 8 clauses that share words
  with the question (with a small synonym list) and sends those plus every clause title.
  Keyword retrieval, no embeddings: enough for one 41-clause lease, and it is tested against
  30 example questions.
- **Rate limits:** Groq's free tier is small, so identical prompts are answered from memory,
  a busy model falls back to the next one in `LLM_MODEL`, and a short wait is retried once.
- **Mock mode** uses rule-based stand-ins that return the same shapes, through the same checks.

**Building the project:** written with Claude Code, for both the
backend and the front end. Each feature went through the same loop: I wrote the spec, Claude
Code built one step, ran the tests and checked it in a browser, and I reviewed it before the
next step. Its output was checked by the test suite, by walking the demo in a browser after each change, and by live
Groq runs of the lease, intake and fine features. One of those live runs caught a wrong
"supported" fine (the bike case above), which led to the rule that the quoted sentence must
itself set a fine.

**Prior work reused:**
- From this project's first version, the Renter Evidence Ledger prototype (see below):
  `verify.py` (quote checking) is reused for lease and request quotes; `llm.py` (one provider interface with a mock
  default) was extended with Groq; the `rules.yaml` pattern (every threshold in one file) was
  kept; its synthetic photos and repair history were mapped into the portal's seed data.
- The toy lease follows the clause topics and fine limits of a real Boston lease, rewritten in
  plain language with fictional names. None of the real lease's personal details are included.
- Open-source libraries listed under Dependencies. No other code was copied in.

## Implemented, mocked, deferred

**Implemented**
- Tenant and manager views: Home, requests with timelines, new request with photo, fines,
  Ask my lease, the manager's Repeat issues and Settings pages.
- The full request lifecycle with tenant confirmation, auto-confirm, overdue and reopen.
- Lease-checked fines with all four outcomes; blocked attempts are logged for the manager and
  never shown to the tenant; tenants can question a fine.
- Leazy for tenants (updates, confirm or push back, new requests, lease questions) and for
  managers (new requests, pushback, questioned fines, lease questions, Start work).
- Demo login with bcrypt hashes, a per-browser database, Reset demo, and company isolation.
- Live AI on Groq with quote verification, model fallback, caching and retry.

**Mocked**
- AI answers when no key is set (`LLM_PROVIDER=mock`).
- Demo "today" is fixed at 2026-12-20.

**Deferred**
- Lease upload. The Settings page shows the sample lease; it can't be replaced yet.
- Real accounts and sign-up (only the two demo logins exist).
- Notifications outside the app (email, SMS).
- Embedding-based retrieval, for many or long leases.
- Pinned dependency versions for deployment.
- "Import history" from landlord emails and portal pages (the original prototype below).

## The original prototype

This project started as **Renter Evidence Ledger** (spec in `PROTOTYPE_SPEC.md`): a tenant-side tool
that rebuilds the repair record from landlord emails, a portal page and photos, verifies every
quote, and exports a dispute packet. It then grew into the two-sided portal above
(`DESIGN.md`). The ledger code still works and is tested, and is meant to come back as an
"Import history" feature. To export its dispute packets from the sample data:

```powershell
.venv\Scripts\python export.py
```

Its modules: `parse.py`, `portal.py`, `extract.py`, `rules.py`, `verify.py`, `export.py`,
`draft.py`, `pipeline.py`, with sample inputs in `sample_data/`.
The prototype spec also planned a Next Action agent; it was designed but not built.

## Project layout

```
api.py              FastAPI backend: auth, per-browser sessions, JSON API, serves web/
ai.py               AI features: intake, repeat detection, lease answers, fines, Leazy routing
llm.py              Provider interface: mock (default), Groq, plus .env loading
verify.py           Quote verification
db.py               SQLite schema and queries
lifecycle.py        Request lifecycle rules (pure code, no AI)
rules.yaml          All thresholds and the demo date
web/                Front end: index.html, app.js, app.css; demo-api.js for the browser demo
scripts/            seed_db.py (demo data), build_demo.py (static demo in demo/)
sample_data/        Lease, photos, and the prototype's sample emails and portal page
tests/              pytest suite
DESIGN.md           Portal design spec
PROTOTYPE_SPEC.md   Original prototype spec
```

## What I would investigate next

1. **Repeat detection recall.** Live, it linked 3 of 4 rewordings of the same leak. Next: a
   set of real-world rewordings, measured recall and false links, then decide whether to add
   embeddings or a second check.
2. **Lease upload.** Turn a PDF lease into numbered clauses, have code find each maximum fine,
   and ask the manager to confirm them before fines can use the lease.
3. **Local law.** Check fines, entry notices and repair times against state rules (for
   example Massachusetts), not only against the lease.
4. **Auto-confirm in practice.** How often tenants answer within 7 days, whether a reminder
   before closing changes that, and whether managers try to game the window.
5. **Model choice.** Compare the two open models (and others on Groq) on the fine and lease
   checks for accuracy, speed and rate-limit headroom, using the 30 example questions as a start.
6. **Import history.** Bring back the prototype's pipeline so a tenant can start from existing
   landlord emails and portal pages.

## Time spent

| Part | Time |
|---|---|
| Problem statement decision | 30 min |
| Backend | 2 hr |
| Front-end design and deployment | 1 hr 30 min |
| Final checks | 15 min |
