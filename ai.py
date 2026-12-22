"""ClearLease's AI features: request intake (with repeat detection), the assistant chat, lease
answers, fine checks and fine explanations.

AI handles language. Code handles decisions:
- The model suggests; Pydantic validates the shape and drops values outside the allowed lists.
- Every quote the model returns must be found in its source by verify.match_quote, or it is
  dropped. A fine whose quote isn't found is blocked. A lease answer with no verified quote
  becomes the fixed "doesn't cover this" reply.
- The model never sees the fine amount and never compares numbers: code compares the amount
  with the clause's max_fine, which was parsed from the lease text.
- The model never changes a status. Intake and the assistant only return drafts.

LLM_PROVIDER=mock (the default) needs no key: each feature then uses a small rule-based
stand-in that returns the same raw shape, and the answer goes through the same checks.
Results carry simulated=True so the UI can label them.
"""
import logging
import re
import sqlite3

from pydantic import BaseModel, ValidationError

import db
import llm as llm_mod
from verify import match_quote

ROOMS = ["kitchen", "bathroom", "bedroom", "living room", "pantry", "entry", "hallway", "other"]
CATEGORIES = ["plumbing", "water leak", "pests", "appliance", "heating", "electrical", "locks", "carpentry", "other"]
URGENCIES = ["emergency", "urgent", "routine"]
NOT_COVERED = "Your lease doesn't cover this. Ask your property manager."
HELP = "Tell me what's wrong in your own words and I'll write up the request, or ask me anything about your lease."


class AIError(RuntimeError):
    """The AI step failed (provider down, bad output). The caller shows a plain message."""


# --- raw model outputs (validated, never trusted) -----------------------------------------
class RecurrenceOut(BaseModel):
    request_id: str
    quote: str


class IntakeOut(BaseModel):
    title: str
    room: str = ""
    category: str = ""
    urgency: str = "routine"
    missing_info: str | None = None
    recurrence: RecurrenceOut | None = None


class QuoteOut(BaseModel):
    clause_number: int
    quote: str


class LeaseOut(BaseModel):
    covered: bool
    answer: str
    quotes: list[QuoteOut] = []


class FineOut(BaseModel):
    clause_number: int | None = None
    quote: str = ""
    covers: str = "no"            # yes | partly | no
    closest_clause_number: int | None = None


class ExplainOut(BaseModel):
    explanation: str


class RouteOut(BaseModel):
    intent: str                   # new_problem | lease_question | other
    reply: str = ""


def _schema(model: type[BaseModel]) -> dict:
    return model.model_json_schema()


def _ask(task: str, system: str, user: str, out: type[BaseModel], mock) -> tuple[BaseModel, bool]:
    """One model call -> validated output. Returns (output, simulated)."""
    try:
        model = llm_mod.get_llm()
    except llm_mod.LLMError as e:
        raise AIError(str(e)) from e
    if model.name == "mock":
        return out.model_validate(mock()), True
    try:
        raw = model.complete_json(task, system, user, _schema(out))
        return out.model_validate(raw), False
    except llm_mod.LLMError as e:
        raise AIError(str(e)) from e
    except ValidationError as e:
        raise AIError(f"The AI answer for {task} didn't have the expected shape.") from e


def _clauses_text(clauses) -> str:
    return "\n\n".join(f"Clause {c['number']}. {c['title']}\n{c['text']}" for c in clauses)


# --- choosing which clauses to send ---------------------------------------------------------
# The whole lease is ~3,500 tokens, which a free-tier rate limit allows only a few times a minute.
# So the model gets the full list of clause titles plus the full text of the clauses that share
# words with the question. Missing the right clause can only make the answer "not covered" (no
# quote, no answer); it can never let an unverified quote through.
LEASE_CLAUSES_SENT = 8

_STOP = set("""the and for are can you your with what who how does did when where why which there this that from have has
not any may must will about into than then them they their our out all its it's would could should shall just also
been being was were get got let lets use used using allowed allow ok okay lease tenant tenants unit apartment
please tell know need want like make made one per each""".split())

# question words -> words the lease uses
_SYNONYMS = {
    "landlord": "management", "manager": "management", "owner": "management",
    "enter": "entry", "come": "entry", "inspection": "entry", "access": "entry", "visit": "entry",
    "dog": "pet", "cat": "pet", "animal": "pet", "puppy": "pet",
    "bicycle": "bike", "hallway": "hallways", "hall": "hallways", "corridor": "hallways", "stairs": "stairways",
    "fix": "repair", "broken": "repair", "maintenance": "repair", "long": "repair",
    "roach": "pest", "roaches": "pest", "cockroach": "pest", "mice": "pest", "mouse": "pest", "rat": "pest",
    "rodent": "pest", "bug": "pest", "bugs": "pest", "bedbug": "pest", "exterminator": "extermination",
    "party": "noise", "loud": "noise", "music": "noise", "quiet": "noise", "neighbor": "noise",
    "cigarette": "smoking", "cigar": "smoking", "vape": "smoking", "vaping": "smoking", "smoke": "smoking",
    "weed": "cannabis", "marijuana": "cannabis",
    "bbq": "grill", "barbecue": "grill", "grilling": "grill", "fire": "flames",
    "airbnb": "short-term", "vrbo": "short-term", "sublet": "subletting", "sublease": "subletting",
    "roommate": "roommates", "guest": "guests",
    "heater": "heat", "heating": "heat", "cold": "heat", "thermostat": "heat",
    "washer": "laundry", "dryer": "laundry", "fridge": "appliances", "refrigerator": "appliances",
    "key": "keys", "lock": "locks", "locked": "lockout",
    "garbage": "trash", "rubbish": "trash", "bag": "trash", "bags": "trash",
    "detector": "detectors", "alarm": "alarms", "battery": "batteries",
    "nail": "walls", "nails": "walls", "picture": "walls", "hole": "walls", "wallpaper": "paint", "painting": "paint",
    "late": "rent", "pay": "rent", "payment": "rent", "due": "rent",
    "move": "move-out", "moving": "move-out", "leave": "move-out", "break": "early", "terminate": "early",
    "renew": "renewal", "extend": "renewal",
    "car": "parking", "park": "parking", "snow": "snow", "shovel": "snow", "ice": "snow",
    "storage": "storage", "store": "storage", "scooter": "scooters", "ebike": "scooters", "hoverboard": "hoverboards",
    "toilet": "toilets", "sink": "sinks", "drain": "drains", "clog": "clogged", "clogged": "clogged",
    "insurance": "insurance", "stolen": "theft",
}


def _stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: -len(suf)]
            break
    return w[:6]


def _words(text: str, expand: bool = False) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z][a-z'-]*", text.lower().replace("\u2019", "'")):
        w = w.strip("'-")
        if len(w) < 3 or w in _STOP:
            continue
        out.add(_stem(w))
        if expand and w in _SYNONYMS:
            out.update(_stem(s) for s in re.findall(r"[a-z-]+", _SYNONYMS[w]))
    return out


def _relevant_clauses(clauses, question: str, k: int = LEASE_CLAUSES_SENT) -> list:
    """Up to k clauses that share words with the question, best first, returned in lease order."""
    q = _words(question, expand=True)
    scored = []
    for c in clauses:
        title, text = _words(c["title"]), _words(c["text"])
        score = 3 * len(q & title) + len(q & text)
        if score:
            scored.append((score, c["number"], c))
    keep = {n for _, n, _ in sorted(scored, key=lambda s: (-s[0], s[1]))[:k]}
    return [c for c in clauses if c["number"] in keep]


def _lease_for(clauses, question: str) -> str:
    sent = _relevant_clauses(clauses, question)
    titles = "; ".join(f"{c['number']}. {c['title']}" for c in clauses)
    body = _clauses_text(sent) if sent else "(no clause shares words with this question)"
    return (f"ALL CLAUSE TITLES: {titles}\n\n"
            f"FULL TEXT OF THE CLAUSES THAT MAY APPLY (quote only from these):\n{body}")


def _verified(quote: str, text: str) -> str | None:
    """The quote as it appears in the source, or None if it isn't there."""
    if not quote or not quote.strip():
        return None
    m = match_quote(quote, text)
    return m[1] if m else None


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\u2019", "'")).strip().lower()


# --- 1. intake: description -> request draft, plus repeat detection ------------------------
INTAKE_SYSTEM = """You help a tenant file a repair request. From their description, suggest:
- title: a short title, at most 8 words, in the tenant's own terms
- room: one of {rooms}, or "" if unclear
- category: one of {categories}, or "" if unclear
- urgency: "emergency" only for no heat, no water, gas smell, flooding, sparks or smoke, or a door that won't lock;
  "urgent" for active leaks, pests or broken locks; otherwise "routine"
- missing_info: one short sentence asking for the single most useful missing detail (often a photo), or null
- recurrence: if the description is the same problem as one of the EARLIER REQUESTS coming back, give its
  request_id and an exact quote copied word for word from that request's description that shows it is the same
  problem. Otherwise null. Never paraphrase the quote.
These are suggestions; the tenant edits them before submitting.""".format(rooms=", ".join(ROOMS), categories=", ".join(CATEGORIES))


def _recurrence_candidates(conn: sqlite3.Connection, unit_id: str) -> list[dict]:
    """Earlier requests in this unit that were marked completed and could come back."""
    out = []
    for r in db.list_requests(conn, unit_id):
        if r["status"] not in ("completed", "disputed", "partially_completed") or r["linked_request_id"]:
            continue
        marked = [e for e in db.events(conn, r["id"]) if e["type"] == "marked_completed"]
        if marked:
            out.append({"id": r["id"], "title": r["title"], "description": r["description"], "status": r["status"], "room": r["room"],
                        "completed_date": marked[-1]["date"]})
    return out


_TOPICS = {"leak": ["leak", "drip", "ceiling", "water"], "roach": ["roach"], "mice": ["mice", "mouse", "rodent", "dropping"],
           "fridge": ["fridge", "refrigerator"], "lock": ["lock", "key"], "heat": ["heat", "heater", "radiator", "cold"],
           "closet": ["closet", "rod"], "cupboard": ["cupboard", "cabinet door", "hinge"]}


def _topics(text: str) -> set[str]:
    t = _norm(text)
    return {k for k, words in _TOPICS.items() if any(w in t for w in words)}


def _mock_intake(description: str, has_photo: bool, candidates: list[dict]) -> dict:
    t, tp = _norm(description), _topics(description)
    room = next((r for r in ROOMS if r in t), "") or ("kitchen" if tp & {"fridge", "cupboard"} else "entry" if "lock" in tp else "")
    category = ("plumbing" if re.search(r"sink|toilet|drain|pipe|tap|faucet", t) else "water leak" if "leak" in tp
                else "pests" if tp & {"roach", "mice"} or re.search(r"pest|bug", t) else "appliance" if "fridge" in tp
                else "locks" if "lock" in tp else "heating" if "heat" in tp else "carpentry" if tp & {"closet", "cupboard"}
                else "electrical" if re.search(r"outlet|light|power|switch", t) else "")
    urgency = ("emergency" if re.search(r"no heat|gas|flood|no water|can't lock|cannot lock|won't lock|sparks|smoke", t)
               else "urgent" if tp & {"leak", "roach", "mice", "lock"} else "routine")
    first = re.split(r"(?<=[.!?])\s", description.strip(), maxsplit=1)[0].rstrip(".!?")
    rec = next(({"request_id": c["id"], "quote": c["description"]} for c in reversed(candidates)
                if _topics(c["title"] + " " + c["description"]) & tp and (not room or not c["room"] or c["room"] == room)), None)
    return {"title": first if len(first) <= 60 else first[:57].rsplit(" ", 1)[0] + "…", "room": room, "category": category,
            "urgency": urgency, "recurrence": rec,
            "missing_info": None if has_photo else "A photo would help the repair team see the problem."}


def intake(conn: sqlite3.Connection, unit_id: str, description: str, has_photo: bool = False) -> dict:
    description = description.strip()
    if not description:
        raise AIError("Describe the problem first.")
    candidates = _recurrence_candidates(conn, unit_id)
    user = ("TENANT DESCRIPTION:\n" + description + f"\nPhoto attached: {'yes' if has_photo else 'no'}\n\nEARLIER REQUESTS:\n"
            + ("\n".join(f"- {c['id']} | {c['title']} | {c['room'] or 'room not set'} | marked completed {c['completed_date']} | {c['description']}"
                         for c in candidates) or "(none)"))
    out, simulated = _ask("intake", INTAKE_SYSTEM, user, IntakeOut, lambda: _mock_intake(description, has_photo, candidates))
    recurrence = None
    if out.recurrence:
        c = next((c for c in candidates if c["id"] == out.recurrence.request_id), None)  # only this unit's history
        quote = _verified(out.recurrence.quote, c["description"]) if c else None
        if not quote:  # logged so a missed repeat can be told apart from a dropped one
            logging.getLogger("clearlease.ai").warning(
                "intake: dropped repeat link to %s (%s)", out.recurrence.request_id,
                "quote not found in that request" if c else "not one of this unit's earlier requests")
        if c and quote:
            recurrence = {"id": c["id"], "title": c["title"], "completed_date": c["completed_date"], "status": c["status"],
                          "quote": quote, "verified": True}
    title = " ".join(out.title.split())[:80] or description[:60]
    return {"title": title, "room": out.room if out.room in ROOMS else "",
            "category": out.category if out.category in CATEGORIES else "",
            "urgency": out.urgency if out.urgency in URGENCIES else "routine",
            "missing_info": (out.missing_info or None) if not has_photo else None,
            "recurrence": recurrence, "simulated": simulated}


# --- 2. lease answers ---------------------------------------------------------------------
LEASE_SYSTEM = """You answer a tenant's question using ONLY the lease below. Never use general knowledge or law.
If the lease does not address the question, set covered to false.
Otherwise write a plain 1-2 sentence answer, and give the supporting quotes: each one copied word for word from
a single clause, with that clause's number. Quote whole sentences. Do not paraphrase inside a quote."""

_LEASE_QA = [
    (r"pest|roach|mice|mouse|bug|exterminat|rodent", "Management arranges extermination, but you have to prepare the unit "
     "when you're told it's coming. If the infestation is caused by living conditions like open food or trash left inside, "
     "the cost can be charged to you.",
     [(21, "Tenant must prepare the unit for any extermination service when reasonably notified."),
      (21, "If an infestation is caused by Tenant's living conditions, such as open food or trash left inside, "
           "the extermination cost is charged to Tenant.")]),
    (r"bike|bicycle|scooter|stroller|hallway|common area", "Not in the hallway. Bikes and other personal items aren't allowed "
     "in any common area, and management can remove them without notice. Electric scooters can't be stored or charged inside.",
     [(11, "Bikes, furniture and other personal items are not allowed in any common area, such as the basement, yards or "
           "stairways, and Management may remove them without notice."),
      (20, "Tenant may not store or charge lithium battery devices such as electric scooters or hoverboards inside the "
           "property, because of the fire risk.")]),
    (r"how long|repair|fix|maintenance|emergenc", "Management has 30 days to finish a repair after a written work order is "
     "created. For an emergency, leak or broken system, call management right away.",
     [(4, "Management will complete repairs within 30 days after a written work order is created."),
      (4, "Tenant must report any emergency, accident, leak, running toilet or broken system to Management right away by phone.")]),
    (r"rent|late|due", "Rent is $1,850, due on the 1st through the online portal. If it isn't paid by the 3rd, a $100 late fee is added.",
     [(1, "Rent is $1,850 per month, due on the first day of each month and paid through the online portal."),
      (1, "If rent is not paid by the third day of the month, a late fee of $100 is added.")]),
    (r"deposit", "Your deposit comes back within 30 days after the lease ends, minus deductions for damage beyond normal wear and tear.",
     [(2, "Management will return the deposit, less any deductions for damage beyond normal wear and tear, within 30 days "
          "after the lease ends.")]),
    (r"quiet|noise|loud|party", "There are no set quiet hours, but you and your guests can't make noise that disturbs "
     "neighbors or brings complaints or the police. Fines go up to $500 per incident.",
     [(17, "Tenant and guests may not make disturbing noise or cause complaints from neighbors or a police visit.")]),
    (r"smok|vape", "No smoking in the apartment or anywhere in the building. Fines go up to $100 each time.",
     [(14, "Smoking is not permitted in the apartment or anywhere in the building.")]),
    (r"enter|entry|notice before|inspect", "Management can enter between 9 AM and 9 PM with 24 hours of notice, or without "
     "notice in an emergency.",
     [(29, "Management may enter the unit between 9 AM and 9 PM with 24 hours of notice for showings, inspections, "
           "maintenance and repairs, and without notice in an emergency.")]),
    (r"paint|wall|picture|nail", "You can't paint or change the decor, and damage to walls from pictures or tape is your "
     "responsibility.", [(7, "Tenant may not paint, wallpaper or change the decor in any way.")]),
    (r"\bpets?\b|dog|cat", "Not without the landlord's written consent. An unapproved pet can be fined up to $100 per day.",
     [(16, "No pets of any kind and no water-filled furniture without the Landlord's written consent.")]),
]


def _mock_lease(question: str) -> dict:
    t = _norm(question)
    for pattern, answer, quotes in _LEASE_QA:
        if re.search(pattern, t):
            return {"covered": True, "answer": answer, "quotes": [{"clause_number": n, "quote": q} for n, q in quotes]}
    return {"covered": False, "answer": NOT_COVERED, "quotes": []}


def ask_lease(conn: sqlite3.Connection, question: str) -> dict:
    question = question.strip()
    if not question:
        raise AIError("Ask a question first.")
    clauses = db.clauses(conn)
    user = f"LEASE:\n{_lease_for(clauses, question)}\n\nQUESTION:\n{question}"
    out, simulated = _ask("lease_qa", LEASE_SYSTEM, user, LeaseOut, lambda: _mock_lease(question))
    by_num = {c["number"]: c for c in clauses}
    kept = []
    for q in out.quotes:
        c = by_num.get(q.clause_number)
        quote = _verified(q.quote, c["text"]) if c else None
        if quote:
            kept.append({"number": c["number"], "title": c["title"], "quote": quote, "verified": True})
    if not out.covered or not kept:  # no verified quote, no answer
        return {"covered": False, "answer": NOT_COVERED, "clauses": [], "simulated": simulated}
    return {"covered": True, "answer": out.answer.strip(), "clauses": kept, "simulated": simulated}


# --- 3. fine check + 4. explanation --------------------------------------------------------
FINE_SYSTEM = """A property manager wants to fine a tenant. Using ONLY the lease below, decide whether a clause
supports a fine for what happened.
- clause_number: the clause that addresses this behavior, or null
- quote: the sentence from that clause, copied word for word, that sets the fine or forbids the behavior
- covers: "yes" if the clause sets a fine for exactly this behavior; "partly" if the clause forbids the behavior but
  its fine is for something else or no fine is set; "no" if no clause addresses it
- closest_clause_number: when covers is "no", the most related clause, or null
Do not judge the amount. Do not invent clauses."""

_FINE_TOPICS = [
    (r"detector|alarm", 12, "yes", "Management may charge a fine of up to $150 for each incident of tampering."),
    (r"trash|garbage|bag|rubbish", 11, "yes", "Management may charge a fine of up to $500 for each removal of trash from a common area."),
    (r"smok|cigar|vape", 14, "yes", "Management may charge a fine of up to $100 for each occurrence."),
    (r"noise|loud|party|music", 17, "yes", "Management may charge a fine of up to $500 for each incident."),
    (r"grill|barbecue|bbq", 18, "yes", "Management may charge a fine of up to $300 for each occurrence."),
    (r"roof", 13, "yes", "Management may charge a fine of up to $500 each time Tenant or a guest is found on the roof."),
    (r"led strip|led light", 8, "yes", "Management may charge a fine of up to $500 for each room with LED strip lights."),
    (r"shower curtain", 9, "yes", "Management may charge a fine of up to $250 for each inspection that finds no shower curtain installed."),
    (r"bike|bicycle|stroller|furniture", 11, "partly", "Bikes, furniture and other personal items are not allowed in any "
     "common area, such as the basement, yards or stairways, and Management may remove them without notice."),
]


def _mock_fine(reason: str) -> dict:
    t = _norm(reason)
    for pattern, number, covers, quote in _FINE_TOPICS:
        if re.search(pattern, t):
            return {"clause_number": number, "quote": quote, "covers": covers}
    return {"clause_number": None, "quote": "", "covers": "no",
            "closest_clause_number": 27 if re.search(r"snow|shovel|ice", t) else None}


EXPLAIN_SYSTEM = """Write a plain-language explanation of a fine for the tenant, in exactly 2 short sentences:
what the lease says, and what fine it allows. Use only the clause given. No legal language, no threats."""


def _amounts(text: str) -> set[str]:
    return {m.replace(",", "") for m in re.findall(r"\$\s?([\d,]+)", text)}


def explain_fine(clause, quote: str, reason: str) -> tuple[str, bool]:
    fallback = (f"Your lease's clause {clause['number']}, {clause['title']}, covers this. "
                + (f"It allows a fine of up to ${clause['max_fine']}." if clause["max_fine"] else "It doesn't set a fine amount."))
    user = f"CLAUSE {clause['number']}. {clause['title']}\n{clause['text']}\n\nQUOTED SENTENCE:\n{quote}\n\nWHAT HAPPENED:\n{reason}"
    try:
        out, simulated = _ask("fine_explain", EXPLAIN_SYSTEM, user, ExplainOut, lambda: {"explanation": fallback})
    except AIError:
        return fallback, False
    text = " ".join(out.explanation.split())
    # numbers are facts: any dollar amount must come from the clause itself
    if not text or not _amounts(text) <= _amounts(clause["text"]):
        return fallback, simulated
    return text, simulated


def check_fine(conn: sqlite3.Connection, amount: int, reason: str) -> dict:
    """The model finds the clause; code verifies the quote and compares the amount."""
    reason = reason.strip()
    clauses = db.clauses(conn)
    by_num = {c["number"]: c for c in clauses}
    user = f"LEASE:\n{_lease_for(clauses, reason)}\n\nWHAT HAPPENED:\n{reason}"  # the amount is not sent
    out, simulated = _ask("fine_check", FINE_SYSTEM, user, FineOut, lambda: _mock_fine(reason))
    c = by_num.get(out.clause_number) if out.clause_number is not None else None
    quote = _verified(out.quote, c["text"]) if c else None
    closest = by_num.get(out.closest_clause_number) if out.closest_clause_number is not None else None
    base = {"amount": amount, "simulated": simulated}
    if out.covers not in ("yes", "partly") or c is None:
        return {**base, "outcome": "no_clause", "message": "No lease clause supports this fine.",
                "detail": "The lease was checked for what this reason describes. No clause covers it, so a fine can't be issued.",
                "closest": f"Clause {closest['number']}, {closest['title']}." if closest else None,
                "clause": None, "clause_quote": None, "verified": False}
    clause_out = {"id": c["id"], "number": c["number"], "title": c["title"], "max_fine": c["max_fine"]}
    if quote is None:  # the model cited text that isn't in the lease
        return {**base, "outcome": "no_clause", "message": "No lease clause supports this fine.",
                "detail": f"The quote given for clause {c['number']} isn't in your lease, so it was rejected.",
                "closest": None, "clause": clause_out, "clause_quote": None, "verified": False}
    common = {**base, "clause": clause_out, "clause_quote": quote, "verified": True}
    # "Supported" needs the quoted sentence itself to set a fine. A clause can forbid one thing and
    # fine another (clause 11 bans bikes in hallways but fines trash removal), so the model saying
    # "yes" over a sentence that only forbids is treated as vague and left to the manager.
    sets_fine = bool(re.search(r"\bfines?\b", quote, re.I) and _amounts(quote))
    if out.covers == "partly" or c["max_fine"] is None or not sets_fine:
        return {**common, "outcome": "vague", "message": "The lease mentions this, but it doesn't set a fine for it.",
                "detail": "Pick the clause you're relying on and confirm it applies before issuing."}
    if amount > c["max_fine"]:
        return {**common, "outcome": "exceeds_max", "message": f"Over the lease maximum of ${c['max_fine']}.",
                "detail": f"Clause {c['number']} allows up to ${c['max_fine']}. Lower the amount to issue it."}
    explanation, _ = explain_fine(c, quote, reason)
    return {**common, "outcome": "supported", "message": f"Supported by clause {c['number']}.",
            "detail": f"Up to ${c['max_fine']} allowed.", "explanation": explanation}


# --- 5. assistant chat --------------------------------------------------------------------
ROUTE_SYSTEM = """You are Leazy, the ClearLease assistant for tenants in a property management app. Classify the tenant's message:
- "new_problem": they describe something broken, leaking, dirty, pests, noise from equipment, or anything that needs a repair
- "lease_question": they ask what their lease allows, requires or says
- "other": greetings, thanks, or anything else. For "other", put one short friendly sentence in reply that says you can
  file a repair request from their description or answer lease questions. Never give legal advice."""


def _mock_route(message: str) -> dict:
    t = _norm(message)
    if re.fullmatch(r"(hi|hello|hey|yo|thanks|thank you|ok|okay)[!. ]*", t) or len(t.split()) < 3:
        return {"intent": "other", "reply": HELP}
    if message.strip().endswith("?") or re.match(r"(can|could|who|what|when|where|why|how|is|are|am|do|does|will|should|may)\b", t):
        return {"intent": "lease_question"}
    return {"intent": "new_problem"}


def assistant(conn: sqlite3.Connection, unit_id: str, message: str, has_photo: bool = False) -> dict:
    message = message.strip()
    if not message:
        raise AIError("Say something first.")
    out, simulated = _ask("assistant_route", ROUTE_SYSTEM, message, RouteOut, lambda: _mock_route(message))
    if out.intent == "new_problem":
        return {"kind": "draft", "description": message, **intake(conn, unit_id, message, has_photo)}
    if out.intent == "lease_question":
        return {"kind": "lease", **ask_lease(conn, message)}
    reply = " ".join(out.reply.split())[:300] or HELP
    return {"kind": "reply", "text": reply, "simulated": simulated}
