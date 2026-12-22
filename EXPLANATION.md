# ClearLease: explanation

**Live app:** <https://clearlease-0q2c.onrender.com> · **Code:** <https://github.com/tanoj22/clearlease>
· Demo logins on the login page (password `demo123`).

## 1. Three problems I would like to solve

**A. Rental portals that don't keep a trustworthy record (chosen).** *Where:* my own housing.
In my previous house, everything went through email or phone, with long waits for a reply and
longer waits for the repair. My current house uses a portal. It is better, but honestly, it is
not smart: it lets me raise a maintenance request, and that is about all. There is no dashboard
showing what is in progress, no alert when a fine is issued and no warning before one is.

Two days ago, I opened the portal and saw one of my maintenance requests marked completed.
Nothing had been fixed. So I raised it again, and when I followed up, management told me they
had never received it. The only record either of us had was the portal, and it said the job
was done.

The second problem is everyday. Sometimes I have several requests open at once, and there is no
single place that shows which one is actually being worked on. I keep getting notifications
that a technician has been scheduled, but they never say for which request, so I can't tell
what is being fixed or when. And it is boring to use: it feels like a form, not something
made for the people who live there.

*Who:* renters, and the property managers who answer their calls and emails. *If unsolved:*
problems stay unfixed while the record says "completed", requests get lost, fines arrive with
no explanation, and every disagreement turns into one person's word against another's.

**B. Mistakes in financial documents that nobody checks number by number.** *Where:* an idea
I explored for this case study, since MiraFlores works in tax. *Who:* accountants and tax
reviewers who work from invoices, bank statements and annual reports. *If unsolved:* a wrong
total, or a number that doesn't match the same number elsewhere in the document, ends up in a
tax return. The idea: upload a financial PDF, and the tool checks every number and marks each
one verified, flagged or rejected, with the page and the reason. The AI only reads the document
and writes the explanations; plain code decides every verdict.

**C. Slow early research in drug discovery.** *Where:* another idea I explored. *Who:* scientists
on small biotech teams, especially for rare diseases or when a team moves into a disease it
doesn't know. *If unsolved:* before any lab work starts, they spend weeks searching databases
and reading papers just to decide where to begin. The idea: type in a disease, and a team of AI
agents searches public research databases, checks each other's findings, and returns a ranked
starting point with the evidence behind it.

## 2. Why this one

I explored B and C as well. C felt unrelated to this role, and far too time-consuming to build
properly at this moment. B fits the role, but I wanted a problem that was personal. A is the one
I am living with right now, and I could study a real example: my own management company's portal. Anyone
who rents deals with repairs, and when the record is wrong the cost lands on the person with the
least power, the tenant. And a small change to the record (who is allowed to say "done") changes
the outcome without a big system.

| What I have observed (my own portals) | What I am assuming |
|---|---|
| A request marked completed when nothing was fixed | Other tenants and other portals have the same gaps |
| A re-raised request management says it never got | Managers would accept a portal where only the tenant can confirm a repair |
| Technician notifications that don't say which request | Tenants will answer "Is it fixed?" within about a week |
| No dashboard of open work, no fine alerts or warnings | Tying fines to lease clauses is what tenants want most from fines |
| Email-and-phone maintenance with long waits (previous house) | An AI model can find the right lease clause reliably (tested on one toy lease only) |

## 3. How it is handled today, and a better outcome

Today, tenants email or call, or fill in a portal form that the manager closes when they decide
the job is done. Tenants keep their own screenshots and emails as proof; fines arrive as an
amount and a reason; lease questions are answered from memory. A better outcome is **one
record both sides trust**: nothing is closed, charged or answered without a source.

## 4. Direction and the smallest useful first step

**Direction:** ClearLease, a portal the management company gives every tenant, with the checks
built into the workflow. **The rule: AI handles language. Code handles decisions.**

**Smallest useful first step: who can say a repair is done.** The manager can only mark work
completed; the status becomes *Awaiting tenant confirmation*, and only the tenant can confirm
it or push back with a note and photo. No answer in 7 days closes it as *Auto-confirmed (no
tenant response)*, never shown as tenant-confirmed. This alone would have prevented my
incident. Around it, the prototype adds a dashboard of every request by status, alerts that
name the request they are about (Leazy, the assistant), and links between a problem that comes
back and its first report.

**How it connects to the bigger opportunity:** once the repair record is shared and trusted,
the same record can carry fines (only with a supporting lease clause, checked before issue),
lease answers (quoted word for word), repeat-issue reports for managers, move-out deposit
disputes, and vendor performance.

**Alternative I considered: a tenant-side evidence tool.** The Renter Evidence Ledger rebuilds
the repair record after the fact from landlord emails, a portal page and photos, checks the
landlord's claims against it, and exports a dispute packet. I did not choose it because it only
helps once a dispute has started, and it depends on the tenant having kept everything. Fixing
the record where it is created helps both sides earlier. (Parts of it carried over; section 8.)
I also set aside a "Next Action" AI agent that would suggest the tenant's next step: in the
portal, the next step comes from rules in code, and Leazy only surfaces it.

## 5. Where AI, software and process change help

- **Process change:** only the tenant confirms a repair; auto-confirm is labeled as such; a
  fine needs a lease clause. These are policies a management company adopts.
- **Conventional software:** statuses, deadlines, overdue flags, amounts, and checking every
  quote word for word against its source (a small typo is forgiven, a different number never is).
- **AI (open-source models, hosted on Groq):** language only, and code checks every output.

| Feature | The model does | Code checks |
|---|---|---|
| Request intake | Drafts title, room, category, urgency | Values outside the allowed lists are dropped; the tenant edits before submitting |
| Repeat detection | Proposes an earlier request and a quote from it | Must be this unit's request, and the quote must be found in it |
| Ask my lease | Answers with clause quotes | Every quote matched against the lease; none verified means "Your lease doesn't cover this" |
| Fine check | Names and quotes the clause | The quoted sentence must itself set a fine. The model never sees the amount; code compares it with the clause's maximum |

## 6. What I would need to learn, and when I would stop

**Learn:** whether managers accept giving tenants the final word on repairs; how often tenants
answer within a week; how often repairs really come back; how well clause-finding works on real
leases; and which local rules (for example in Massachusetts) apply to fines and repair times.

**I would decide it is not worth solving if** managers won't adopt it and tenants can't bring it
on their own; if most tenants ignore the confirmation, so auto-confirm decides everything; or
if most disputes turn out not to be about the record at all.

## 7. The prototype and how it works

![ClearLease architecture: browser, API, rules and database, with the five-step AI pipeline](docs/architecture.svg)

**How it works.** The browser talks to one FastAPI app. Plain actions (start work, mark
completed, confirm, push back, change settings) go straight to the rules in `lifecycle.py`,
which set every status using the numbers in `rules.yaml`; no AI is involved. Language tasks go
through one pipeline in `ai.py`. First, code picks only what the model needs (lease clauses
that share words with the question, or this unit's past requests). The model returns JSON,
Pydantic checks its shape, `verify.py` checks every quote against its source, and code makes
the decision. Any step can reject the model's output: the answer becomes "Your lease doesn't
cover this", the fine is blocked, or the request stays a draft the tenant edits.

**Models.** Open-weights `gpt-oss-120b` on Groq, falling back to `gpt-oss-20b` when the first is
busy or fails. JSON mode, temperature 0, identical prompts answered from a cache, and one short
retry on rate limits. With no API key, a rule-based mock returns the same shapes through the
same checks. All calls go through one interface (`llm.py`), so changing provider is a setting.

**Stack.** FastAPI, a plain HTML/JS front end (no build step) and SQLite. Every visitor gets
their own copy of a **synthetic** demo database. It is deployed on Render's free plan.

**Representative case (core workflow):** the manager marks "Fridge stains" completed with a
note → its status becomes *Awaiting tenant confirmation*, not Completed → Leazy pops up for
the tenant: "Is it fixed?" → the tenant answers *Not fixed* with a note → the request is
*Disputed*, and the manager's Home shows it under "Tenant pushed back". A tenant typing "Water
is dripping from the living room ceiling again after the rain" gets a drafted request linked to
the earlier ceiling-leak request, with a button to reopen it.

**Difficult and invalid inputs:** a $300 smoking fine is blocked (the clause's maximum is $100);
"didn't shovel the steps" is blocked (no clause); "bike in the hallway" is *vague* (the clause
bans bikes but sets no fine for them), so the manager must pick and confirm a clause; "Is there
a gym?" gets "Your lease doesn't cover this"; a fabricated quote is rejected; and empty text,
corrupt or oversized photos and out-of-range settings get clear errors.

**How I checked it:** 271 automated tests with a scripted fake model (they never call Groq);
live Groq runs of lease answers, seven fine cases and repeat detection; and browser
walkthroughs at desktop and phone widths. One live run found a real bug: the bike fine came back
"supported". The fix is the code rule above, now pinned by a test.

## 8. How I used Claude Code, reuse, and what is implemented, mocked or deferred

I used **Claude Code** to write the code. I made the product
decisions: the problem, the four promises, the AI/code split, the stack and the open-model
choice. The pipeline was the same for every feature:

**I write the spec** (what to build, the rules, the edge cases) → **Claude Code builds one
step** → **it runs the tests and checks the result in a browser** → **I review it and ask for
changes** → **the next step starts only after that**.

- **Backend:** the FastAPI API, the SQLite schema and seed data, the repair lifecycle rules, the
  AI features with their mock versions, the Groq client (retry, cache, model fallback), and the
  tests. It also debugged the live problems: Groq rate limits, a model that was no longer
  available on my key, and the bike-fine bug.
- **Frontend:** the tenant and manager pages from my layout spec, Leazy, the login page and
  intro animation, the separate manager color, and the Settings page. Design changes were my
  calls (for example the logo, and keeping the mascot only for the assistant); Claude Code made
  them, then clicked through the flows at desktop and phone widths and checked for errors.
- **Deployment:** the Render configuration, a production start test, and the push to GitHub.

**Reused** from the Ledger prototype: `verify.py`,
the `llm.py` provider interface (extended with Groq), the `rules.yaml` pattern, and its synthetic
photos and repair history. The toy lease follows the clause topics and fine limits of a real
Boston lease, rewritten with fictional names and no personal details.

- **Implemented:** tenant and manager views, the full repair lifecycle, lease-checked fines,
  Ask my lease, repeat issues, Leazy for both roles, manager Settings, demo login, public deploy.
- **Mocked:** AI answers when no key is set; the demo date is fixed at 2026-12-20.
- **Deferred:** lease upload, real accounts, email/SMS notifications, embedding retrieval,
  local-law checks, importing history from landlord emails.

## 9. What I would investigate next

Repeat-detection recall (live, it linked 3 of 4 rewordings of the same leak); turning a real
PDF lease into clauses with code-extracted fine limits; local-law checks; real confirmation
rates and whether a reminder helps; and comparing open models on accuracy, speed and rate limits.

## 10. Time spent

Problem statement decision 30 min · Backend 2 hr · Front-end design and deployment 1 hr 30 min ·
Final checks 15 min.
