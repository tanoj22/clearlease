// In-browser demo backend for ClearLease. Replaces fetch("/api/...") with an in-memory copy of
// the seeded database and the same lifecycle rules as lifecycle.py, so the front end runs with
// no server (for example as a shared artifact). The AI steps (intake, repeat detection, fine
// check, lease answers) are simulated demo responses; every quote they return is still checked
// against the source text before it is shown as verified.
// Demo login: the two seeded accounts, password demo123, checked here in the browser (a demo,
// not security). State lives in this tab's sessionStorage: it survives reloads and logins in
// this browser session and is never shared with another visitor.
{
const SEED = window.CLEARLEASE_SEED;
const TODAY = "2026-12-20";
// Mirrors api.py EDITABLE / FIXED_RULES. The manager's overrides live in db.settings.
const EDITABLE = {
  auto_confirm_after_days: [7, 1, 30, "Auto-confirm after", 'Days a tenant has to answer "Is it fixed?" before a completed repair closes as Auto-confirmed.'],
  stale_after_days: [30, 1, 365, "Overdue after", "Days a submitted or in-progress request can go without a status change before it is flagged Overdue."],
  repeat_issue_window_days: [90, 7, 365, "Repeat-issue window", "How far back Home counts repeat issues."],
};
const FIXED_RULES = [
  "Only the tenant can confirm a repair. A manager can mark work completed, never set it to Completed.",
  'Auto-confirmed repairs are labeled "Auto-confirmed (no tenant response)", never shown as tenant-confirmed.',
  "A fine needs a lease clause, and can't exceed the clause's maximum. Code compares the amounts; the AI never does.",
  "Every lease quote is checked word for word against the lease. No verified quote, no answer.",
  "A problem that comes back is linked to the original request instead of starting from zero.",
];
const setting = k => db.settings?.[k] ?? EDITABLE[k][0];
const settingsView = () => ({
  fields: Object.entries(EDITABLE).map(([key, [def, min, max, label, help]]) => ({ key, label, help, value: setting(key), default: def, min, max })),
  fixed_rules: FIXED_RULES, lease: { name: "Sample lease (sample_data/lease.md)", clauses: db.clauses.length } });
const CO = SEED.company, MANAGER = CO.manager_name, COMPANY = CO.name, PHONE = CO.emergency_phone;
const PASSWORD = "demo123", STORE = "clearlease-demo";
const LABELS = { submitted: "Submitted", in_progress: "In progress", awaiting_confirmation: "Awaiting your confirmation",
  partially_completed: "Partially completed", disputed: "Disputed", completed: "Completed",
  auto_confirmed: "Auto-confirmed (no tenant response)" };
const EVENT_LABEL = { submitted: "Request submitted", comment: "Message", in_progress: "Marked in progress",
  marked_completed: "Marked completed", confirmed: "Confirmed fixed", partially_fixed: "Partially fixed",
  not_fixed: "Not fixed", auto_confirmed: "Auto-confirmed (no tenant response)", reopened: "Reopened",
  recurrence_linked: "Reported again" };
const ACTIONS = {
  start: ["manager", ["submitted", "disputed", "partially_completed"], "in_progress", false, "in_progress"],
  mark_completed: ["manager", ["submitted", "in_progress", "disputed", "partially_completed"], "awaiting_confirmation", true, "marked_completed"],
  confirm: ["tenant", ["awaiting_confirmation"], "completed", false, "confirmed"],
  partially_fixed: ["tenant", ["awaiting_confirmation"], "partially_completed", true, "partially_fixed"],
  not_fixed: ["tenant", ["awaiting_confirmation"], "disputed", true, "not_fixed"],
  reopen: ["tenant", ["completed", "disputed", "partially_completed"], "submitted", true, "reopened"],
};
const ROOMS = ["kitchen", "bathroom", "bedroom", "living room", "pantry", "entry", "hallway", "other"];
const CATEGORIES = ["plumbing", "water leak", "pests", "appliance", "heating", "electrical", "locks", "carpentry", "other"];
const SAMPLE_PHOTOS = ["cupboard.jpg", "fridge.jpg", "mice.png", "roach_kitchen.jpg", "thermostat.jpg"];
const CAMERA = { "cupboard.jpg": "2026-09-15", "fridge.jpg": "2026-09-04", "roach_kitchen.jpg": "2026-09-12", "thermostat.jpg": "2026-10-22" };

let db, nextEventId, uploads = {}, userEmail = null;
const reset = () => { db = JSON.parse(JSON.stringify(SEED)); nextEventId = Math.max(...db.events.map(e => e.id)) + 1; uploads = {}; };
const save = () => { try { sessionStorage.setItem(STORE, JSON.stringify({ db, nextEventId, userEmail })); } catch { /* storage off: memory only */ } };
reset();
try {
  const saved = JSON.parse(sessionStorage.getItem(STORE) || "null");
  if (saved?.db?.users) ({ db, nextEventId, userEmail } = saved);
} catch { /* start fresh */ }
const user = () => db.users.find(u => u.email === userEmail) || null;
const unitOf = id => db.units.find(u => u.id === id);
const scope = u => u.role === "tenant" ? [u.unit_id] : db.units.map(x => x.id);
const me = u => ({ email: u.email, name: u.name, role: u.role, company: CO,
  unit: u.unit_id ? unitOf(u.unit_id) : null, units: u.role === "manager" ? db.units : null });

const days = (a, b) => Math.round((Date.UTC(...b.split("-").map((n, i) => i === 1 ? n - 1 : +n)) -
                                    Date.UTC(...a.split("-").map((n, i) => i === 1 ? n - 1 : +n))) / 864e5);
const addDays = (a, n) => { const d = new Date(Date.UTC(...a.split("-").map((x, i) => i === 1 ? x - 1 : +x)) + n * 864e5); return d.toISOString().slice(0, 10); };
const norm = s => String(s).replace(/[\u2018\u2019]/g, "'").replace(/[\u201c\u201d]/g, '"').replace(/\s+/g, " ").trim().toLowerCase();
const quoteFound = (q, text) => !!q && norm(text).includes(norm(q));
class Bad extends Error { constructor(msg, code = 400) { super(msg); this.code = code; } }

const req = id => db.requests.find(r => r.id === id);
const evs = id => db.events.filter(e => e.request_id === id).sort((a, b) => a.date < b.date ? -1 : a.date > b.date ? 1 : a.id - b.id);
const addEvent = (request_id, date, actor, type, text = null, photo_file = null) =>
  db.events.push({ id: nextEventId++, request_id, date, actor, type, text, photo_file });
const last = (list, type) => [...list].reverse().find(e => e.type === type);

function autoConfirm() {
  for (const r of db.requests.filter(r => r.status === "awaiting_confirmation")) {
    const m = last(evs(r.id), "marked_completed");
    const AUTO_DAYS = setting("auto_confirm_after_days");
    if (m && days(m.date, TODAY) > AUTO_DAYS) {
      r.status = "completed";
      addEvent(r.id, addDays(m.date, AUTO_DAYS), "system", "auto_confirmed", `No tenant response ${AUTO_DAYS} days after it was marked completed.`);
    }
  }
}
function displayStatus(r) {
  if (r.status !== "completed") return r.status;
  const l = [...evs(r.id)].reverse().find(e => e.type === "confirmed" || e.type === "auto_confirmed");
  return l?.type === "auto_confirmed" ? "auto_confirmed" : "completed";
}
function overdue(r) {
  if (!["submitted", "in_progress"].includes(r.status)) return false;
  const ch = evs(r.id).filter(e => ["submitted", "in_progress", "reopened"].includes(e.type));
  return days(ch.length ? ch.at(-1).date : r.created_at, TODAY) > setting("stale_after_days");
}
function repeats() {
  const rows = [];
  const row = (orig, m, rid, rdate) => ({ original_id: orig.id, original_title: orig.title, completed_date: m.date,
    completion_note: m.text, recurrence_id: rid, recurrence_date: rdate, days_between: days(m.date, rdate),
    recurrence_title: req(rid).title });
  for (const r of db.requests) {
    if (r.linked_request_id) {
      const o = req(r.linked_request_id), m = last(evs(o.id).filter(e => e.date <= r.created_at), "marked_completed");
      if (m) rows.push(row(o, m, r.id, r.created_at));
    }
    const list = evs(r.id);
    list.forEach((e, i) => { if (e.type === "reopened") { const m = last(list.slice(0, i), "marked_completed"); if (m) rows.push(row(r, m, r.id, e.date)); } });
  }
  return rows.sort((a, b) => a.recurrence_date < b.recurrence_date ? -1 : 1);
}
const photo = name => name ? { file: name, url: uploads[name] || `photos/${name}`, camera_date: CAMERA[name] || null,
  trust: CAMERA[name] ? "Camera date (EXIF)" : "No camera date (unverified)" } : null;
function summary(r) {
  const list = evs(r.id), l = list.at(-1), m = last(list, "marked_completed"), key = displayStatus(r);
  return { id: r.id, unit_id: r.unit_id, unit_address: unitOf(r.unit_id)?.address, title: r.title, description: r.description, room: r.room, category: r.category, urgency: r.urgency,
    status: r.status, status_key: key, status_label: LABELS[key], created_at: r.created_at, linked_request_id: r.linked_request_id,
    last_update: l ? l.date : r.created_at, last_event: l ? EVENT_LABEL[l.type] : null, overdue: overdue(r),
    recurred: repeats().some(x => x.original_id === r.id),
    marked_completed: m ? { date: m.date, note: m.text, by: MANAGER } : null };
}
const clauseById = id => db.clauses.find(c => c.id === id);
const fineOut = f => { const c = clauseById(f.clause_id); return { ...f, verified: !!f.verified,
  clause: c ? { number: c.number, title: c.title, max_fine: c.max_fine } : null }; };
const makeTitle = d => { const f = d.trim().split(/(?<=[.!?])\s/)[0].replace(/[.!?]$/, ""); return f.length <= 60 ? f : f.slice(0, 57).replace(/\s\S*$/, "") + "…"; };

// --- simulated AI (demo responses) ---------------------------------------------------
const KEYS = { leak: ["leak", "drip", "ceiling", "water"], roach: ["roach"], mice: ["mice", "mouse", "rodent", "dropping"],
  fridge: ["fridge", "refrigerator"], lock: ["lock", "key", "door lock"], heat: ["heat", "heater", "radiator", "cold"],
  closet: ["closet", "rod"], cupboard: ["cupboard", "cabinet", "hinge"] };
const topics = t => Object.entries(KEYS).filter(([, ws]) => ws.some(w => norm(t).includes(w))).map(([k]) => k);
function intake(description, hasPhoto, unitId) {
  const t = norm(description), tp = topics(t);
  const room = ROOMS.find(r => t.includes(r)) || (tp.includes("fridge") || tp.includes("cupboard") ? "kitchen" : tp.includes("lock") ? "entry" : "");
  const category = /sink|toilet|drain|pipe|tap|faucet/.test(t) ? "plumbing" : tp.includes("leak") ? "water leak" : tp.includes("roach") || tp.includes("mice") || /pest|bug/.test(t) ? "pests" : tp.includes("fridge") ? "appliance"
    : tp.includes("lock") ? "locks" : tp.includes("heat") ? "heating" : tp.includes("closet") || tp.includes("cupboard") ? "carpentry"
    : /toilet|sink|drain|pipe|tap|faucet/.test(t) ? "plumbing" : /outlet|light|power|switch/.test(t) ? "electrical" : "";
  const urgency = /no heat|gas|flood|no water|can't lock|cannot lock|won't lock|sparks|smoke/.test(t) ? "emergency"
    : (tp.includes("leak") || tp.includes("roach") || tp.includes("mice") || tp.includes("lock")) ? "urgent" : "routine";
  const missing = hasPhoto ? null : category === "water leak" ? "A photo would help. Show where the water comes through, so the repair can be checked later."
    : "A photo would help the repair team see the problem.";
  let recurrence = null;
  for (const r of [...db.requests].reverse().filter(x => x.unit_id === unitId)) {
    const shared = topics(r.description + " " + r.title).filter(x => tp.includes(x));
    const m = last(evs(r.id), "marked_completed");
    if (shared.length && m && (!room || !r.room || r.room === room) && !r.linked_request_id && ["completed", "disputed", "partially_completed"].includes(r.status)) {
      recurrence = { id: r.id, title: r.title, completed_date: m.date, status: r.status, quote: r.description, verified: quoteFound(r.description, r.description) };
      break;
    }
  }
  return { title: makeTitle(description), room, category, urgency, missing_info: missing, recurrence, simulated: true };
}
// [pattern, clause, outcome when the clause names the behavior but sets no fine for it]
const FINE_TOPICS = [
  [/detector|alarm/, 12], [/trash|garbage|bag|rubbish/, 11], [/smok|cigar|vape/, 14], [/noise|loud|party|music/, 17], [/grill|barbecue|bbq/, 18],
  [/roof/, 13], [/led strip|led light/, 8], [/shower curtain/, 9],
  [/bike|bicycle|stroller|furniture/, 11, "vague"],
];
const EXPLAIN = {
  11: "Your lease says hallways and other common areas must be kept free of trash. Clause 11 allows a fine of up to $500 each time Management has to remove trash from a common area.",
  14: "Your lease doesn't allow smoking in the apartment or anywhere in the building. Clause 14 allows a fine of up to $100 each time.",
  17: "Your lease doesn't allow noise that disturbs neighbors or brings complaints or a police visit. Clause 17 allows a fine of up to $500 for each incident.",
  18: "Your lease doesn't allow grills or open flames on roofs, balconies, fire escapes or decks. Clause 18 allows a fine of up to $300 each time.",
  13: "Your lease doesn't allow tenants or guests on the roof. Clause 13 allows a fine of up to $500 each time.",
  8: "Your lease doesn't allow LED strip lights on walls or ceilings. Clause 8 allows a fine of up to $500 for each room that has them.",
  9: "Your lease requires a shower curtain. Clause 9 allows a fine of up to $250 for each inspection that finds none.",
  12: "Your lease says smoke and carbon monoxide detectors may not be tampered with. Clause 12 allows a fine of up to $150 for each incident.",
};
const FINE_QUOTE = {
  11: "Management may charge a fine of up to $500 for each removal of trash from a common area.",
  14: "Smoking is not permitted in the apartment or anywhere in the building. Management may charge a fine of up to $100 for each occurrence.",
  17: "Tenant and guests may not make disturbing noise or cause complaints from neighbors or a police visit.",
  18: "Management may charge a fine of up to $300 for each occurrence.",
  13: "Management may charge a fine of up to $500 each time Tenant or a guest is found on the roof.",
  8: "Management may charge a fine of up to $500 for each room with LED strip lights.",
  9: "Management may charge a fine of up to $250 for each inspection that finds no shower curtain installed.",
  12: "Management may charge a fine of up to $150 for each incident of tampering.",
};
const VAGUE_QUOTE = { 11: "Bikes, furniture and other personal items are not allowed in any common area, such as the basement, yards or stairways, and Management may remove them without notice." };
function checkFine(amount, reason) {
  const t = norm(reason), hit = FINE_TOPICS.find(([re]) => re.test(t));
  if (!hit) return { outcome: "no_clause", message: "No lease clause supports this fine.",
    detail: "The lease was checked for what this reason describes. No clause covers it, so a fine can't be issued.",
    closest: /snow|shovel|ice/.test(t) ? "Clause 27, Parking and Storage (says Management doesn't clear parking spaces; it puts no snow duty on the tenant)." : null };
  const c = db.clauses.find(x => x.number === hit[1]);
  if (hit[2] === "vague") {
    const quote = VAGUE_QUOTE[c.number];
    return { clause: { id: c.id, number: c.number, title: c.title, max_fine: c.max_fine }, clause_quote: quote, verified: quoteFound(quote, c.text),
      outcome: "vague", message: "The lease forbids this, but its fine only covers something else.",
      detail: `Clause ${c.number} bans this in common areas, but its fine is for removing trash. Pick the clause you're relying on and confirm it applies before issuing.` };
  }
  const quote = FINE_QUOTE[c.number];
  const base = { clause: { id: c.id, number: c.number, title: c.title, max_fine: c.max_fine }, clause_quote: quote, verified: quoteFound(quote, c.text) };
  if (c.max_fine == null) return { ...base, outcome: "vague", message: "The lease mentions this, but it doesn't set a fine.",
    detail: "Pick the clause you're relying on and confirm it applies before issuing." };
  if (amount > c.max_fine) return { ...base, outcome: "exceeds_max", message: `Over the lease maximum of $${c.max_fine}.`,
    detail: `Clause ${c.number} allows up to $${c.max_fine}. Lower the amount to issue it.` };
  return { ...base, outcome: "supported", message: `Supported by clause ${c.number}.`, detail: `Up to $${c.max_fine} allowed.`, explanation: EXPLAIN[c.number] };
}
const LEASE_QA = [
  [/pest|roach|mice|mouse|bug|exterminat|rodent/, "Management arranges extermination, but you have to prepare the unit when you're told it's coming. If the infestation is caused by living conditions like open food or trash left inside, the cost can be charged to you.",
    [[21, "Tenant must prepare the unit for any extermination service when reasonably notified."],
     [21, "If an infestation is caused by Tenant's living conditions, such as open food or trash left inside, the extermination cost is charged to Tenant."]]],
  [/bike|bicycle|scooter|stroller|hallway|common area/, "Not in the hallway. Bikes and other personal items aren't allowed in any common area, and management can remove them without notice. Electric scooters can't be stored or charged inside at all.",
    [[11, "Bikes, furniture and other personal items are not allowed in any common area, such as the basement, yards or stairways, and Management may remove them without notice."],
     [20, "Tenant may not store or charge lithium battery devices such as electric scooters or hoverboards inside the property, because of the fire risk."]]],
  [/how long|repair|fix|maintenance|emergenc/, "Management has 30 days to finish a repair after a written work order is created. For an emergency, leak or broken system, call management right away.",
    [[4, "Management will complete repairs within 30 days after a written work order is created."],
     [4, "Tenant must report any emergency, accident, leak, running toilet or broken system to Management right away by phone."]]],
  [/rent|late|due/, "Rent is $1,850, due on the 1st through the online portal. If it isn't paid by the 3rd, a $100 late fee is added.",
    [[1, "Rent is $1,850 per month, due on the first day of each month and paid through the online portal."], [1, "If rent is not paid by the third day of the month, a late fee of $100 is added."]]],
  [/deposit/, "Your deposit comes back within 30 days after the lease ends, minus deductions for damage beyond normal wear and tear, with an itemized list.",
    [[2, "Management will return the deposit, less any deductions for damage beyond normal wear and tear, within 30 days after the lease ends."]]],
  [/quiet|noise|loud|party/, "Your lease has no set quiet hours, but you and your guests can't make noise that disturbs neighbors or brings complaints or the police. Fines go up to $500 per incident.",
    [[17, "Tenant and guests may not make disturbing noise or cause complaints from neighbors or a police visit."]]],
  [/smok|vape/, "No smoking in the apartment or anywhere in the building. Fines go up to $100 each time.",
    [[14, "Smoking is not permitted in the apartment or anywhere in the building."]]],
  [/enter|entry|notice before|inspect/, "Management can enter between 9 AM and 9 PM with 24 hours of notice, or without notice in an emergency.",
    [[29, "Management may enter the unit between 9 AM and 9 PM with 24 hours of notice for showings, inspections, maintenance and repairs, and without notice in an emergency."]]],
  [/paint|wall|picture|nail/, "You can't paint or change the decor. Damage to walls, including holes from pictures and marks from tape, is your responsibility, and repainting can cost $600 per room.",
    [[7, "Tenant may not paint, wallpaper or change the decor in any way."]]],
  [/pet|dog|cat/, "Not without the landlord's written consent. An unapproved pet can be fined up to $100 per day.",
    [[16, "No pets of any kind and no water-filled furniture without the Landlord's written consent."]]],
];
function askLease(q) {
  const t = norm(q);
  const hit = LEASE_QA.find(([re]) => re.test(t));
  if (!hit) return { covered: false, answer: "Your lease doesn't cover this. Ask your property manager.", clauses: [], simulated: true };
  const clauses = hit[2].map(([n, quote]) => { const c = db.clauses.find(x => x.number === n); return { number: n, title: c.title, quote, verified: quoteFound(quote, c.text) }; })
    .filter(c => c.verified);
  return clauses.length ? { covered: true, answer: hit[1], clauses, simulated: true }
    : { covered: false, answer: "Your lease doesn't cover this. Ask your property manager.", clauses: [], simulated: true };
}

// --- routes ---------------------------------------------------------------------------
async function form(body) {
  const out = {};
  if (body instanceof FormData) {
    for (const [k, v] of body.entries()) {
      if (v instanceof File) { if (v.size) { const name = `upload-${Date.now()}-${v.name.replace(/[^\w.]/g, "")}`; uploads[name] = URL.createObjectURL(v); out[k] = name; } }
      else out[k] = v;
    }
  } else if (typeof body === "string" && body) Object.assign(out, JSON.parse(body));
  return out;
}
async function handle(method, path, body) {
  autoConfirm();
  const [p, qs] = path.split("?"), q = new URLSearchParams(qs || ""), f = await form(body);
  let m;
  const u = user();
  if (method === "GET" && p === "/api/state") {
    const unit = u?.unit_id ? unitOf(u.unit_id) : null;
    return { user: u ? me(u) : null, demo_accounts: db.users.map(x => ({ email: x.email, role: x.role, name: x.name })), demo_password: PASSWORD,
      unit, company: u ? COMPANY : null, manager_name: u ? MANAGER : null, emergency_phone: u ? PHONE : null, today: TODAY, mock: true,
      rooms: ROOMS, categories: CATEGORIES, urgencies: ["emergency", "urgent", "routine"], labels: LABELS,
      auto_confirm_after_days: setting("auto_confirm_after_days"), stale_after_days: setting("stale_after_days"), repeat_issue_window_days: setting("repeat_issue_window_days"), demo_backend: true };
  }
  if (method === "POST" && p === "/api/login") {
    const x = db.users.find(y => y.email.toLowerCase() === String(f.email || "").trim().toLowerCase());
    if (!x || f.password !== PASSWORD) throw new Bad("That email and password don't match a demo account.", 401);
    userEmail = x.email; return me(x);
  }
  if (method === "POST" && p === "/api/logout") { userEmail = null; return { ok: true }; }
  if (!u) throw new Bad("Log in first.", 401);
  const role = u.role, units = scope(u);
  const visible = id => { const r = req(id); if (!r || !units.includes(r.unit_id)) throw new Bad(`Request ${id} not found.`, 404); return r; };
  const only = who => { if (role !== who) throw new Bad(`Only the ${who} can do that.`, 403); };
  if (method === "POST" && p === "/api/reset") { const keep = userEmail; reset(); userEmail = keep; return { ok: true }; }
  if (method === "GET" && p === "/api/requests") return db.requests.filter(r => units.includes(r.unit_id)).map(summary)
    .sort((a, b) => (b.last_update + b.id).localeCompare(a.last_update + a.id));
  if (method === "GET" && (m = p.match(/^\/api\/requests\/([^/]+)$/))) {
    const r = visible(decodeURIComponent(m[1])), out = summary(r), tenant = unitOf(r.unit_id).tenant_name;
    out.events = evs(r.id).map(e => ({ date: e.date, actor: e.actor, actor_name: { tenant, manager: MANAGER, system: "ClearLease" }[e.actor],
      type: e.type, label: EVENT_LABEL[e.type] || e.type, text: e.text, photo: photo(e.photo_file) }));
    out.actions = Object.entries(ACTIONS).filter(([, a]) => a[0] === role && a[1].includes(r.status)).map(([k]) => k);
    out.recurrences = repeats().filter(x => x.original_id === r.id);
    if (r.linked_request_id) { const o = req(r.linked_request_id); out.linked = { id: o.id, title: o.title }; }
    return out;
  }
  if (method === "GET" && p === "/api/notifications" && u?.role === "manager") {
    // Manager: new or reopened requests, tenant pushback, recent confirmations, questioned fines.
    const units = scope(u), out = [];
    for (const r of db.requests.filter(x => units.includes(x.unit_id))) {
      const list = evs(r.id), by = unitOf(r.unit_id).tenant_name;
      const base = { request_id: r.id, title: r.title, unit: r.unit_id, by };
      if (r.status === "submitted") {
        const e = [...list].reverse().find(x => ["submitted", "reopened"].includes(x.type));
        out.push({ ...base, key: `n:${r.id}:${e.id}`, kind: "new", date: e.date, label: e.type === "reopened" ? "Reopened" : "New request", text: e.text || r.description });
      } else if (["disputed", "partially_completed"].includes(r.status)) {
        const e = [...list].reverse().find(x => ["not_fixed", "partially_fixed"].includes(x.type));
        out.push({ ...base, key: `p:${e.id}`, kind: "pushback", date: e.date, label: EVENT_LABEL[e.type], text: e.text });
      }
      for (const e of list) if (e.type === "confirmed" && days(e.date, TODAY) <= 30)
        out.push({ ...base, key: `e:${e.id}`, kind: "update", date: e.date, label: EVENT_LABEL.confirmed, text: e.text });
    }
    for (const x of db.fines.filter(y => units.includes(y.unit_id) && y.status === "questioned"))
      out.push({ key: `q:${x.id}`, kind: "fine_question", fine_id: x.id, amount: x.amount, reason: x.reason, text: x.tenant_note,
                 date: x.date, unit: x.unit_id, by: unitOf(x.unit_id).tenant_name });
    out.sort((a, b) => b.date.localeCompare(a.date));
    return out.sort((a, b) => !["new", "pushback"].includes(a.kind) - !["new", "pushback"].includes(b.kind));
  }
  if (method === "GET" && p === "/api/notifications") {
    only("tenant");
    const out = [];
    for (const r of db.requests.filter(x => x.unit_id === u.unit_id)) {
      const list = evs(r.id);
      if (r.status === "awaiting_confirmation") {
        const mk = last(list, "marked_completed");
        out.push({ key: `c:${r.id}:${mk.id}`, kind: "confirm", request_id: r.id, title: r.title, date: mk.date, text: mk.text, by: MANAGER });
      }
      for (const e of list) if (e.actor === "manager" && ["comment", "in_progress"].includes(e.type) && days(e.date, TODAY) <= 30)
        out.push({ key: `e:${e.id}`, kind: "update", request_id: r.id, title: r.title, date: e.date, label: EVENT_LABEL[e.type], text: e.text, by: MANAGER });
    }
    for (const x of db.fines.filter(y => y.unit_id === u.unit_id && y.status === "issued"))
      out.push({ key: `f:${x.id}`, kind: "fine", fine_id: x.id, amount: x.amount, reason: x.reason, date: x.date, by: MANAGER });
    out.sort((a, b) => b.date.localeCompare(a.date));
    return out.sort((a, b) => (a.kind !== "confirm") - (b.kind !== "confirm"));
  }
  if (method === "POST" && p === "/api/assistant") {
    // Simulated AI: a question goes to the lease, a problem becomes a request draft. The real
    // assistant (step 4) classifies with the LLM; code still checks quotes and decides status.
    only("tenant");
    const msg = String(f.message || "").trim(), t = norm(msg);
    if (!msg) throw new Bad("Say something first.");
    if (/^(hi|hello|hey|yo|thanks|thank you|ok|okay)\b[!. ]*$/.test(t) || t.split(" ").length < 3)
      return { kind: "reply", simulated: true,
        text: "Tell me what's wrong in your own words and I'll write up the request, or ask me anything about your lease." };
    const question = /\?$/.test(msg) || /^(can|could|who|what|when|where|why|how|is|are|am|do|does|will|should|may)\b/.test(t);
    if (question) return { kind: "lease", ...askLease(msg) };
    return { kind: "draft", ...intake(msg, f.has_photo === "1", u.unit_id), description: msg };
  }
  if (method === "POST" && p === "/api/intake") { only("tenant"); if (!f.description?.trim()) throw new Bad("Describe the problem first."); return intake(f.description, f.has_photo === "1", u.unit_id); }
  if (method === "POST" && p === "/api/requests") {
    only("tenant");
    if (!f.description?.trim()) throw new Bad("Describe the problem before submitting.");
    if (f.linked_request_id && req(f.linked_request_id)?.unit_id !== u.unit_id) throw new Bad(`Linked request ${f.linked_request_id} does not exist.`);
    const id = `MR-${Math.max(...db.requests.map(r => +r.id.split("-")[1])) + 1}-1`;
    db.requests.push({ id, unit_id: u.unit_id, title: f.title?.trim() || makeTitle(f.description), description: f.description.trim(),
      room: f.room || null, category: f.category || null, urgency: f.urgency || "routine", status: "submitted", created_at: TODAY,
      linked_request_id: f.linked_request_id || null });
    addEvent(id, TODAY, "tenant", "submitted", f.description.trim(), f.photo || null);
    if (f.linked_request_id) addEvent(f.linked_request_id, TODAY, "system", "recurrence_linked", `Reported again as ${id}.`);
    return { id };
  }
  if (method === "POST" && (m = p.match(/^\/api\/requests\/([^/]+)\/actions$/))) {
    const r = visible(decodeURIComponent(m[1])), a = ACTIONS[f.action];
    if (!a) throw new Bad(`Unknown action ${f.action}.`);
    if (role !== a[0]) throw new Bad(`Only the ${a[0]} can ${f.action.replace(/_/g, " ")}.`);
    if (!a[1].includes(r.status)) throw new Bad(`Can't ${f.action.replace(/_/g, " ")} a request that is ${LABELS[r.status].toLowerCase()}.`);
    if (a[3] && !f.note?.trim()) throw new Bad(`A note is required to ${f.action.replace(/_/g, " ")}.`);
    r.status = a[2]; addEvent(r.id, TODAY, role, a[4], f.note?.trim() || null, f.photo || null);
    return { status: r.status };
  }
  if (method === "GET" && p === "/api/repeats") {
    const all = repeats().filter(x => units.includes(req(x.original_id).unit_id)); return q.get("window") ? all.filter(x => days(x.recurrence_date, TODAY) <= setting("repeat_issue_window_days")) : all;
  }
  if (method === "GET" && p === "/api/fines") return db.fines.filter(x => units.includes(x.unit_id) && (role === "manager" || x.status !== "blocked")).map(fineOut).reverse();
  if (method === "POST" && (m = p.match(/^\/api\/fines\/(\d+)\/question$/))) {
    only("tenant");
    const x = db.fines.find(y => y.id === +m[1] && y.unit_id === u.unit_id && y.status !== "blocked");
    if (!x) throw new Bad("Fine not found.", 404);
    if (!f.note?.trim()) throw new Bad("Say what you'd like to question about this fine.");
    if (x.status === "questioned") throw new Bad("You've already questioned this fine.");
    x.status = "questioned"; x.tenant_note = f.note.trim(); return fineOut(x);
  }
  const fineUnit = () => { only("manager"); const id = f.unit || u.unit_id || units[0]; if (!units.includes(id)) throw new Bad("Unknown unit."); return id; };
  if (method === "POST" && p === "/api/fines/check") {
    const unitId = fineUnit();
    const amount = Math.round(+String(f.amount).replace(/[$,\s]/g, ""));
    if (!amount || amount < 1) throw new Bad("Enter an amount in dollars.");
    if (!f.reason?.trim()) throw new Bad("Describe what happened.");
    const r = checkFine(amount, f.reason);
    if (r.outcome === "no_clause" || r.outcome === "exceeds_max")
      db.fines.push({ id: Math.max(0, ...db.fines.map(x => x.id)) + 1, unit_id: unitId, amount, reason: f.reason.trim(), date: TODAY,
        status: "blocked", outcome: r.outcome, clause_id: r.clause?.id ?? null, clause_quote: r.clause_quote ?? null, verified: r.verified ? 1 : 0,
        explanation: null, tenant_note: null });
    return { ...r, amount, simulated: true };
  }
  if (method === "POST" && p === "/api/fines") {
    const unitId = fineUnit();
    const amount = Math.round(+String(f.amount).replace(/[$,\s]/g, "")), r = checkFine(amount, f.reason || "");
    if (r.outcome === "no_clause" || r.outcome === "exceeds_max") throw new Bad(r.message);
    if (r.outcome === "vague" && (f.confirm !== "1" || !f.clause_number)) throw new Bad("Pick a clause and confirm it applies first.");
    const c = r.outcome === "vague" ? db.clauses.find(x => x.number === +f.clause_number) : clauseById(r.clause.id);
    const fine = { id: Math.max(0, ...db.fines.map(x => x.id)) + 1, unit_id: unitId, amount, reason: f.reason.trim(), date: TODAY,
      status: "issued", outcome: r.outcome, clause_id: c.id, clause_quote: r.outcome === "vague" ? c.text.split(/(?<=\.)\s/)[0] : r.clause_quote,
      verified: 1, explanation: r.explanation || `Your property manager relied on clause ${c.number}, ${c.title}, for this fine.`, tenant_note: null };
    db.fines.push(fine); return fineOut(fine);
  }
  if (method === "GET" && p === "/api/settings") { only("manager"); return settingsView(); }
  if (method === "PUT" && p === "/api/settings") {
    only("manager");
    if (f.reset) { db.settings = {}; return settingsView(); }
    const next = {};
    for (const [k, v] of Object.entries(f)) {
      if (!EDITABLE[k]) throw new Bad(`${k} can't be changed.`);
      const [, min, max, label] = EDITABLE[k];
      if (!Number.isInteger(v) || v < min || v > max) throw new Bad(`${label} must be a whole number from ${min} to ${max}.`);
      next[k] = v;
    }
    db.settings = { ...(db.settings || {}), ...next }; autoConfirm(); return settingsView();
  }
  if (method === "GET" && p === "/api/lease") return db.clauses;
  if (method === "POST" && p === "/api/lease/ask") { if (!f.question?.trim()) throw new Bad("Ask a question first."); return askLease(f.question); }
  throw new Bad(`No demo route for ${method} ${p}`, 404);
}

const realFetch = window.fetch.bind(window);
window.fetch = async (input, opts = {}) => {
  const url = typeof input === "string" ? input : input.url;
  if (!url.startsWith("/api/")) return realFetch(input, opts);
  try {
    const method = (opts.method || "GET").toUpperCase(), out = await handle(method, url, opts.body);
    if (method !== "GET") save();
    return new Response(JSON.stringify(out), { status: 200, headers: { "Content-Type": "application/json" } });
  } catch (e) {
    return new Response(JSON.stringify({ detail: e.message }), { status: e.code || 500, headers: { "Content-Type": "application/json" } });
  }
};
}
