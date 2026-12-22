# ClearLease: explanation

**Live app:** <https://clearlease-0q2c.onrender.com> · **Code:** <https://github.com/tanoj22/clearlease>
· Demo logins on the login page (password `demo123`).

## 1. The problem

In most property management portals the manager owns the record. The manager writes the
status, closes the ticket and decides what "completed" means. The tenant has no structured way
to say "it isn't fixed". Three other gaps follow from the same imbalance:

- **Fines** are issued as an amount and a reason, with no link to the lease clause that allows them.
- **Lease questions** are answered from memory, by whoever picks up the phone.
- **Problems that come back** get a new ticket, so the clock resets and the history is lost.

## 2. The decision

I first built a tenant-side tool, the Renter Evidence Ledger. It rebuilt the repair record
after the fact from landlord emails, a portal page and photos, and checked the landlord's
claims against it. It worked, but it only helps once a dispute has already started, and it
depends on the tenant having kept everything.

So I moved the fix to where the record is created. **ClearLease** is a portal the management
company provides to every tenant, with the checks built in:

| Promise | How it is enforced |
|---|---|
| Repairs need the tenant's confirmation | A manager can only mark work completed. The status becomes *Awaiting tenant confirmation*; only the tenant can confirm it or push back. No answer for 7 days closes it as *Auto-confirmed (no tenant response)*, never shown as tenant-confirmed. |
| Fines need a lease clause | The fine is checked against the lease before it can be issued. No clause, or an amount over the clause's maximum, blocks it. |
| Lease answers quote the lease | Every quote is checked word for word. No verified quote means "Your lease doesn't cover this." |
| Repeat problems are linked | A new request that matches an earlier one is linked to it, and the tenant can reopen the original. |

The rule behind all four: **AI handles language. Code handles decisions.** The model drafts
text and finds clauses. Code verifies every quote, does all arithmetic and decides every status.

**Leazy**, the assistant, makes this usable from one place. It pops up what needs attention
(for tenants: repairs to confirm, manager updates, fines; for managers: new requests, tenant
pushback, questioned fines) and lets tenants confirm a repair, file a request or ask the lease
from a chat.

## 3. How it is built

```
Browser (plain HTML/CSS/JS, no build step)
   │  JSON
FastAPI (api.py) ── auth, per-browser session, roles, company isolation
   ├─ lifecycle.py   request states and transitions        (pure code)
   ├─ rules.yaml     7-day auto-confirm, 30-day overdue, 90-day repeat window
   ├─ ai.py          intake, repeat detection, lease answers, fine check, Leazy routing
   │     └─ llm.py   one interface: mock (default) | Groq
   ├─ verify.py      quote verification (exact, then typo-tolerant but never a different number)
   └─ db.py          SQLite; each browser gets its own copy of the seeded demo database
```

**Choices and why**

- **FastAPI with a custom front end, not Streamlit.** Two roles, real page routes and an
  assistant that floats over every page are awkward in Streamlit's rerun model. Plain
  JavaScript keeps it to three files with no build step.
- **Open-weights models on Groq.** Reviewers try the app on their own machines, so a local
  model was out. Groq serves open models over an OpenAI-compatible API with a free tier. The
  client uses only the Python standard library.
- **Mock mode by default.** With no key, rule-based stand-ins return the same shapes through
  the same checks. The app runs anywhere, and the tests are repeatable.
- **One database copy per browser.** Visitors to the public demo never see each other's
  changes, and Reset demo restores the seed.
- **Keyword retrieval, not embeddings.** For a 41-clause lease, code picks up to 8 clauses that
  share words with the question (with a small synonym list) and sends them plus every clause
  title. That cut the prompt from about 12,700 to about 4,800 characters, which mattered for
  Groq's free-tier limits, and it is tested on 30 example questions.
- **Rate limits handled in code.** Identical prompts are answered from a cache; a busy model
  falls back to the next one (gpt-oss-120b, then gpt-oss-20b); a short wait is retried once.
- **Settings without weakening the rules.** A manager can change the three numbers within set
  limits. The rules themselves, such as "the manager can never set Completed", are not settings.

## 4. Where AI is used, and how its output is checked

| Feature | The model does | Code checks |
|---|---|---|
| Request intake | Drafts title, room, category, urgency, a missing-info prompt | Values outside the allowed lists are dropped; the tenant edits before submitting |
| Repeat detection | Proposes an earlier request and a quote from it | Must be one of this unit's requests, and the quote must be found in it |
| Ask my lease | Answers with clause quotes | Every quote is matched against the clause; no verified quote means "not covered" |
| Fine check | Names the clause and quotes it | The quote must be in the lease and the quoted sentence must itself set a fine. The model never sees the amount; code compares it with the clause's maximum |
| Fine explanation | Two plain sentences for the tenant | Any dollar amount not in the clause swaps it for a fixed template |
| Leazy chat | Decides: problem, lease question or small talk | Routes to the features above, with the same checks |

**How I checked it**

- **271 automated tests.** They cover every lifecycle transition, all four fine outcomes,
  fabricated quotes being rejected, company isolation, the 30 retrieval questions, and the
  Groq client's retry, cache and fallback. A scripted fake model stands in; tests never call Groq.
- **Live runs on Groq.** Lease answers (rent, pests, entry, pets, subletting; gym and pool
  correctly "not covered"), seven fine cases, and repeat detection.
- **One live run found a real bug.** A $50 fine for a bike in the hallway came back
  "supported" by clause 11. That clause bans bikes there, but its fine is for trash removal.
  The fix is a code rule: a fine is supported only if the quoted sentence itself sets a fine.
  Otherwise it is *vague* and the manager must pick and confirm a clause. A test now pins it.
- **The browser demo was walked through** after each change, at desktop and phone widths.

## 5. How I used AI to build it, and what I reused

I built it with an AI coding assistant. I made the product decisions (the pivot, the four
promises, the AI/code split, the stack, the open-model choice) and reviewed the output through
the tests, browser walkthroughs and live runs above.

Reused from the Ledger prototype: `verify.py` (quote checking), the `llm.py` provider interface (extended
with Groq), the `rules.yaml` pattern, and its synthetic photos and repair history, mapped into
the seed data. The toy lease follows the clause topics and fine limits of a real Boston lease,
rewritten with fictional names and no personal details. No other code was copied in.

## 6. Implemented, mocked, deferred

- **Implemented:** tenant and manager views; the full lifecycle with confirmation,
  auto-confirm, overdue and reopen; lease-checked fines (blocked attempts are logged for the
  manager only; tenants can question a fine); Ask my lease; repeat issues; Leazy for both
  roles; manager Settings; demo login with hashed passwords; company isolation; live AI with
  verification, fallback, caching and retry; public deployment.
- **Mocked:** AI answers when no key is set; the demo date is fixed at 2026-12-20.
- **Deferred:** lease upload, real accounts and sign-up, email or SMS notifications,
  embedding retrieval, local housing law checks, and "Import history" from landlord emails
  (the prototype's pipeline, which still runs and is tested).

## 7. What I would investigate next

1. **Repeat detection recall:** live, it linked 3 of 4 rewordings of the same leak. Measure
   recall and false links on real rewordings before adding embeddings or a second check.
2. **Lease upload:** PDF to numbered clauses, code extracts each maximum fine, the manager confirms.
3. **Local law:** check fines, entry notices and repair times against state rules, not only the lease.
4. **Auto-confirm in practice:** response rates within 7 days, and whether a reminder helps.
5. **Model choice:** compare open models on the fine and lease checks for accuracy, speed and
   rate-limit headroom.

## 8. Time spent

Problem statement decision 30 min · Backend 2 hr · Front-end design and deployment 1 hr 30 min ·
Final checks 15 min.
