// ClearLease front end: plain JS, hash routes, all data from the FastAPI JSON API.
{
const $ = s => document.querySelector(s);
const main = $("#main");
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const nice = iso => { if (!iso) return ""; const [y, m, d] = iso.split("-").map(Number); return `${MONTHS[m - 1]} ${d}`; };
const niceY = iso => { if (!iso) return ""; const [y] = iso.split("-"); return `${nice(iso)}, ${y}`; };
const cap = s => s ? s[0].toUpperCase() + s.slice(1) : "";

let S = null;            // /api/state
let role = "tenant";      // always the logged-in account's role (S.user.role)

async function api(path, opts = {}) {
  const res = await fetch(path, opts);
  const body = await res.json().catch(() => ({}));
  if (res.status === 401 && S?.user && !path.startsWith("/api/login")) { S.user = null; setTimeout(start, 0); }
  if (!res.ok) throw new Error(body.detail || `Request failed (${res.status})`);
  return body;
}
const post = (path, fields) => {
  const fd = new FormData();
  Object.entries(fields).forEach(([k, v]) => v != null && fd.append(k, v));
  return api(path, { method: "POST", body: fd });
};

let toastTimer;
function toast(msg, err = false) {
  const t = $("#toast");
  t.textContent = msg; t.className = "toast show" + (err ? " err" : "");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.className = "toast", 2600);
}

// Status wording for whoever is logged in: the manager waits on the tenant, the tenant is asked.
const statusText = key => role === "manager" && key === "awaiting_confirmation"
  ? "Awaiting tenant confirmation" : (S.labels[key] ?? key);
const pill = (key, label) => {
  const text = role === "manager" && key === "awaiting_confirmation" ? statusText(key) : (label ?? statusText(key));
  return `<span class="pill ${esc(key)}">${esc(text)}</span>`;
};
const urgencyTag = u => u === "routine" ? "" : `<span class="tag ${esc(u)}">${esc(cap(u))}</span>`;
const reqTags = r => [
  r.overdue ? `<span class="tag overdue">Overdue</span>` : "",
  r.recurred ? `<span class="tag recurred">Recurred</span>` : "",
  urgencyTag(r.urgency),
].join("");

// ---------------------------------------------------------------- nav / chrome
const NAV = {
  tenant: [["home", "Home"], ["requests", "Requests"], ["fines", "Fines"], ["lease", "Ask my lease"]],
  manager: [["home", "Home"], ["requests", "Requests"], ["fines", "Fines"], ["repeats", "Repeat issues"], ["settings", "Settings"]],
};
function renderChrome(route) {
  $("#nav").innerHTML = NAV[role].map(([k, label]) =>
    `<a href="#/${k}" class="${route === k || (route === "new" && k === "home") ? "active" : ""}">${esc(label)}${
      role === "tenant" && k === "home" && awaitingCount ? `<span class="badge">${awaitingCount}</span>` : ""}</a>`).join("");
}
let awaitingCount = 0;

// ---------------------------------------------------------------- reply forms (confirm / partial / not fixed / reopen)
const ACTION_UI = {
  confirm:         { label: "Confirm fixed", cls: "good", note: false },
  partially_fixed: { label: "Partially fixed", cls: "warn", note: "What still needs doing?" },
  not_fixed:       { label: "Not fixed", cls: "bad", note: "What's still wrong?", photo: true },
  reopen:          { label: "Reopen", cls: "ghost", note: "What's happening again?" },
  start:           { label: "Mark in progress", cls: "ghost", note: false },
  mark_completed:  { label: "Mark completed", cls: "", note: "Completion note (what was done)" },
};
function actionButtons(id, actions) {
  return `<div class="btns">${actions.map(a => `<button class="btn ${ACTION_UI[a].cls}" data-act="${a}" data-id="${esc(id)}">${esc(ACTION_UI[a].label)}</button>`).join("")}</div>
    <form class="reply" data-for="${esc(id)}" hidden></form>`;
}
function bindActions(scope, after) {
  scope.querySelectorAll("[data-act]").forEach(b => b.onclick = async () => {
    const { act, id } = b.dataset, ui = ACTION_UI[act];
    const form = scope.querySelector(`form.reply[data-for="${CSS.escape(id)}"]`);
    if (!ui.note) return run(id, act, {}, after);
    form.hidden = false;
    form.innerHTML = `
      <label class="field"><span>${esc(ui.note)}</span><textarea name="note" rows="3" required></textarea></label>
      ${ui.photo ? `<label class="field"><span>Photo (optional)</span><input type="file" name="photo" accept="image/*"></label>` : ""}
      <div class="btns"><button class="btn ${ui.cls === "ghost" ? "" : ui.cls}" type="submit">${esc(ui.label)}</button>
        <button class="btn ghost" type="button" data-cancel>Cancel</button></div>`;
    form.querySelector("textarea").focus();
    form.querySelector("[data-cancel]").onclick = () => { form.hidden = true; form.innerHTML = ""; };
    form.onsubmit = e => {
      e.preventDefault();
      const note = form.note.value.trim();
      if (!note) { toast("Add a note first.", true); return; }
      run(id, act, { note, photo: form.photo?.files[0] }, after);
    };
  });
}
async function run(id, action, extra, after) {
  try {
    const r = await post(`/api/requests/${encodeURIComponent(id)}/actions`, { action, role, ...extra });
    toast(`${id}: ${statusText(r.status)}`);
    after(); refreshAssistant();
  } catch (e) { toast(e.message, true); }
}

// ---------------------------------------------------------------- tenant: home
const CARDS = [["in_progress", "In progress", r => ["submitted", "in_progress"].includes(r.status)],
               ["awaiting_confirmation", "Awaiting your confirmation", r => r.status === "awaiting_confirmation"],
               ["partially_completed", "Partially completed", r => r.status === "partially_completed"],
               ["disputed", "Disputed", r => r.status === "disputed"],
               ["completed", "Completed", r => r.status === "completed"]];

async function tenantHome() {
  const [reqs, fines] = await Promise.all([api("/api/requests"), api("/api/fines")]);
  const waiting = reqs.filter(r => r.status === "awaiting_confirmation");
  const newFines = fines.filter(f => f.status === "issued");
  awaitingCount = waiting.length; renderChrome("home");
  const first = S.unit.tenant_name.split(" ")[0];
  const line = waiting.length ? `${waiting.length} repair${waiting.length > 1 ? "s" : ""} need${waiting.length > 1 ? "" : "s"} your confirmation.`
                              : "Nothing needs your confirmation right now.";
  main.innerHTML = `
    <div class="page-head">
      <div><h1>Hi ${esc(first)}</h1><p>${esc(line)}</p></div>
      <a class="btn" href="#/new">+ New request</a>
    </div>
    <div class="stats">${CARDS.map(([k, label, fn]) => `
      <button class="stat ${k}" data-filter="${k}"><div class="n">${reqs.filter(fn).length}</div><div class="k">${esc(label)}</div></button>`).join("")}
    </div>
    <h2 class="section-title">Needs your attention</h2>
    <div id="attn">
      ${waiting.map(r => `
        <div class="card attn">
          <div class="head">
            <div><h3>${esc(r.title)}</h3>
              <div class="meta"><code>${esc(r.id)}</code> · Marked completed on ${esc(nice(r.marked_completed?.date))} by ${esc(r.marked_completed?.by)}</div></div>
            ${pill(r.status_key, r.status_label)}
          </div>
          ${r.marked_completed?.note ? `<div class="quote">“${esc(r.marked_completed.note)}”</div>` : ""}
          <p class="small muted">If you don't answer within ${S.auto_confirm_after_days} days of the completion it is closed as
            "Auto-confirmed (no tenant response)", never as confirmed by you.</p>
          ${actionButtons(r.id, ["confirm", "partially_fixed", "not_fixed"])}
        </div>`).join("")}
      ${newFines.map(f => `
        <div class="card attn fine">
          <div class="head">
            <div><h3>New fine: $${esc(f.amount)}</h3><div class="meta">${esc(niceY(f.date))} · ${esc(f.reason)}</div></div>
            <a class="btn ghost small" href="#/fines">See why</a>
          </div>
        </div>`).join("")}
      ${!waiting.length && !newFines.length ? `<div class="empty">You're all caught up.</div>` : ""}
    </div>`;
  main.querySelectorAll("[data-filter]").forEach(b => b.onclick = () => location.hash = `#/requests?f=${b.dataset.filter}`);
  bindActions(main, tenantHome);
}

// ---------------------------------------------------------------- requests list
const FILTERS = [["all", "All"], ...CARDS.map(([k, l]) => [k, k === "awaiting_confirmation" ? "Awaiting confirmation" : l])];
async function requestsList(params) {
  const reqs = await api("/api/requests");
  const f = params.get("f") || "all";
  const match = f === "all" ? () => true : CARDS.find(c => c[0] === f)?.[2] ?? (() => true);
  const rows = reqs.filter(match);
  main.innerHTML = `
    <div class="page-head"><div><h1>Requests</h1><p>${reqs.length} for ${esc(role === "tenant" ? S.unit.address : `${S.user.units.length} units, ${S.company}`)}</p></div>
      ${role === "tenant" ? `<a class="btn" href="#/new">+ New request</a>` : ""}</div>
    <div class="filters">${FILTERS.map(([k, l]) => `<button class="${k === f ? "on" : ""}" data-f="${k}">${esc(l)}</button>`).join("")}</div>
    ${rows.length ? `<div class="table"><table>
      <thead><tr><th>ID</th><th>Request</th>${role === "manager" ? `<th>Unit</th>` : ""}<th class="hide-sm">Room</th><th>Status</th><th class="hide-sm">Last update</th></tr></thead>
      <tbody>${rows.map(r => `<tr data-id="${esc(r.id)}">
        <td><code>${esc(r.id)}</code></td>
        <td><div class="t">${esc(r.title)}</div><div class="tags">${reqTags(r)}</div></td>
        ${role === "manager" ? `<td>${esc(r.unit_id)}</td>` : ""}
        <td class="hide-sm">${esc(cap(r.room))}</td>
        <td>${pill(r.status_key, r.status_label)}</td>
        <td class="hide-sm"><div>${esc(nice(r.last_update))}</div><div class="small muted">${esc(r.last_event)}</div></td>
      </tr>`).join("")}</tbody></table></div>` : `<div class="empty">No requests with this status.</div>`}`;
  main.querySelectorAll("[data-f]").forEach(b => b.onclick = () => location.hash = b.dataset.f === "all" ? "#/requests" : `#/requests?f=${b.dataset.f}`);
  main.querySelectorAll("tbody tr").forEach(tr => tr.onclick = () => location.hash = `#/requests/${tr.dataset.id}`);
}

// ---------------------------------------------------------------- request detail
const INITIALS = { tenant: e => e.actor_name.split(" ").map(w => w[0]).join(""), manager: () => "PM", system: () => "CL" };
async function requestDetail(id) {
  let r;
  try { r = await api(`/api/requests/${encodeURIComponent(id)}`); }
  catch (e) { main.innerHTML = `<a class="back" href="#/requests">← All requests</a><div class="empty">${esc(e.message)}</div>`; return; }
  const ev = e => `
    <li class="ev-${esc(e.type === "auto_confirmed" ? "auto" : e.type)}">
      <span class="av ${esc(e.actor)}">${esc(INITIALS[e.actor](e))}</span>
      <div class="h"><b>${esc(e.label)}</b><span class="d">${esc(niceY(e.date))}</span></div>
      <div class="who">${esc(e.actor_name)}</div>
      ${e.text ? `<p>${esc(e.text)}</p>` : ""}
      ${e.photo ? `<a class="thumb" href="${esc(e.photo.url)}" target="_blank" rel="noopener">
          <img src="${esc(e.photo.url)}" alt="Photo ${esc(e.photo.file)}" loading="lazy">
          <span><b class="small">${esc(e.photo.file)}</b><small>${esc(e.photo.camera_date ? `Camera date ${niceY(e.photo.camera_date)}` : e.photo.trust)}</small></span></a>` : ""}
    </li>`;
  const recur = r.recurrences.map(x => `<div class="callout amber"><b>Recurred ${esc(x.days_between)} days after it was marked completed</b>
      ${x.recurrence_id === r.id ? `Reopened on ${esc(niceY(x.recurrence_date))}.`
        : `Reported again as <a href="#/requests/${esc(x.recurrence_id)}">${esc(x.recurrence_id)}</a> on ${esc(niceY(x.recurrence_date))}.`}</div>`).join("");
  main.innerHTML = `
    <a class="back" href="#/requests">← All requests</a>
    <div class="detail-head">
      <div><div class="btns" style="align-items:center"><code>${esc(r.id)}</code>${pill(r.status_key, r.status_label)}${reqTags(r)}</div>
        <h1>${esc(r.title)}</h1>${role === "manager" ? `<p class="muted" style="margin:4px 0 0">${esc(r.unit_address)}</p>` : ""}</div>
    </div>
    ${r.linked ? `<div class="callout blue"><b>Repeat of an earlier request</b>Linked to
      <a href="#/requests/${esc(r.linked.id)}">${esc(r.linked.id)} “${esc(r.linked.title)}”</a>.</div>` : ""}
    ${recur}
    ${r.overdue ? `<div class="callout red"><b>Overdue</b>No status change for more than ${esc(S.stale_after_days)} days.</div>` : ""}
    <div class="detail-grid">
      <div class="card"><h2 class="section-title" style="margin-top:0">Timeline</h2><ol class="tl">${r.events.map(ev).join("")}</ol></div>
      <div>
        <div class="card"><dl class="facts">
          <dt>Room</dt><dd>${esc(cap(r.room) || "Not set")}</dd>
          <dt>Category</dt><dd>${esc(cap(r.category) || "Not set")}</dd>
          <dt>Urgency</dt><dd>${esc(cap(r.urgency))}</dd>
          <dt>Submitted</dt><dd>${esc(niceY(r.created_at))}</dd>
          <dt>Last update</dt><dd>${esc(niceY(r.last_update))}</dd>
        </dl></div>
        ${r.actions.length ? `<div class="card"><h3 style="margin-bottom:12px">${role === "tenant" ? "Your answer" : "Actions"}</h3>
          ${actionButtons(r.id, r.actions)}</div>` : ""}
      </div>
    </div>`;
  bindActions(main, () => requestDetail(id));
}

// ---------------------------------------------------------------- new request
let draft = { description: "", photo: null, title: "", room: "", category: "", urgency: "routine" };
function newRequest() {
  main.innerHTML = `
    <a class="back" href="#/home">← Home</a>
    <div class="page-head"><div><h1>New request</h1><p>Describe the problem in your own words.</p></div></div>
    <form class="card" id="nr1">
      <label class="field"><span>What's wrong?</span>
        <textarea class="big-input" name="description" id="nr-desc" placeholder="For example: water is dripping from the bathroom ceiling when the upstairs shower runs." required>${esc(draft.description)}</textarea></label>
      <label class="field"><span>Photo (optional)</span><input type="file" name="photo" id="nr-photo" accept="image/*"></label>
      <button class="btn" type="submit">Continue</button>
    </form>`;
  $("#nr1").onsubmit = async e => {
    e.preventDefault();
    draft.description = $("#nr-desc").value.trim();
    if (!draft.description) { toast("Describe the problem first.", true); return; }
    draft.photo = $("#nr-photo").files[0] || draft.photo;
    const btn = $("#nr1 [type=submit]"); btn.disabled = true; btn.textContent = "Reading your description…";
    draft.ai = null;
    try {
      const ai = await post("/api/intake", { description: draft.description, has_photo: draft.photo ? "1" : "0" });
      draft.ai = ai;
      Object.assign(draft, { title: ai.title || draft.title, room: ai.room || draft.room, category: ai.category || draft.category, urgency: ai.urgency || draft.urgency });
    } catch { /* AI unavailable: manual entry */ }
    if (!draft.title) draft.title = draft.description.split(/(?<=[.!?])\s/)[0].replace(/[.!?]$/, "").slice(0, 60);
    newRequestPreview();
  };
}
function newRequestPreview() {
  const opt = (list, cur, blank) => (blank ? `<option value="">${blank}</option>` : "") +
    list.map(v => `<option value="${esc(v)}" ${v === cur ? "selected" : ""}>${esc(cap(v))}</option>`).join("");
  main.innerHTML = `
    <a class="back" href="#/new" id="nr-back">← Edit description</a>
    <div class="page-head"><div><h1>Check the details</h1><p>Change anything that's wrong before you submit.</p></div></div>
    <form class="card" id="nr2">
      <div class="quote">${esc(draft.description)}</div>
      ${draft.photo ? `<p class="small muted">Photo attached: ${esc(draft.photo.name)}</p>` : ""}
      <label class="field"><span>Title</span><input type="text" name="title" value="${esc(draft.title)}" maxlength="80"></label>
      <div class="preview">
        <label class="field"><span>Room</span><select name="room">${opt(S.rooms, draft.room, "Choose a room")}</select></label>
        <label class="field"><span>Category</span><select name="category">${opt(S.categories, draft.category, "Choose a category")}</select></label>
        <label class="field"><span>Urgency</span><select name="urgency" id="nr-urg">${opt(S.urgencies, draft.urgency)}</select></label>
      </div>
      <div id="nr-emergency"></div>
      ${draft.ai ? `<p class="small ai-note"><span class="ai-dot"></span>Suggested by AI from your words. You decide.${draft.ai.simulated ? " (Demo response.)" : ""}</p>` : ""}
      ${draft.ai?.missing_info && !draft.photo ? `<div class="callout blue"><b>One more thing</b>${esc(draft.ai.missing_info)}
          <label class="field" style="margin-top:8px"><span>Add a photo</span><input type="file" id="nr-photo2" accept="image/*"></label></div>` : ""}
      ${draft.ai?.recurrence ? (x => `<div class="callout amber" id="nr-recur"><b>This looks like ${esc(x.id)} “${esc(x.title)}”, marked completed ${esc(nice(x.completed_date))}.</b>
          <div class="clause" style="margin:10px 0"><div class="ch"><span>Your original report</span>${x.verified ? `<span class="tag verified">Verified quote</span>` : ""}</div>“${esc(x.quote)}”</div>
          If it's the same problem coming back, reopen that request so the history stays together.
          <div class="btns" style="margin-top:10px"><button class="btn warn" type="button" id="nr-reopen">Reopen ${esc(x.id)}</button>
            <span class="small muted" style="align-self:center">or submit it as a new request below.</span></div></div>`)(draft.ai.recurrence) : ""}
      <div class="btns"><button class="btn" type="submit">${draft.ai?.recurrence ? "Submit as new" : "Submit request"}</button></div>
    </form>`;
  const f = $("#nr2");
  const emergency = () => $("#nr-emergency").innerHTML = f.urgency.value === "emergency"
    ? `<div class="callout red"><b>Emergency? Call management now: ${esc(S.emergency_phone)}</b>
        Your lease asks you to report any emergency, leak or broken system to management right away by phone. Submit this request too, so there's a written record.</div>` : "";
  f.urgency.onchange = emergency; emergency();
  const p2 = $("#nr-photo2"); if (p2) p2.onchange = () => { draft.photo = p2.files[0] || null; };
  const ro = $("#nr-reopen");
  if (ro) ro.onclick = async () => {
    const x = draft.ai.recurrence; ro.disabled = true;
    try {
      await post(`/api/requests/${encodeURIComponent(x.id)}/actions`, { action: "reopen", role: "tenant", note: draft.description, photo: draft.photo });
      draft = { description: "", photo: null, title: "", room: "", category: "", urgency: "routine" };
      toast(`${x.id} reopened.`); location.hash = `#/requests/${x.id}`;
    } catch (err) { toast(err.message, true); ro.disabled = false; }
  };
  $("#nr-back").onclick = e => { e.preventDefault(); Object.assign(draft, { title: f.title.value, room: f.room.value, category: f.category.value, urgency: f.urgency.value }); newRequest(); };
  f.onsubmit = async e => {
    e.preventDefault();
    const btn = f.querySelector("[type=submit]"); btn.disabled = true;
    try {
      const { id } = await post("/api/requests", { description: draft.description, title: f.title.value, room: f.room.value,
        category: f.category.value, urgency: f.urgency.value, photo: draft.photo, linked_request_id: null });
      draft = { description: "", photo: null, title: "", room: "", category: "", urgency: "routine" };
      main.innerHTML = `<div class="card done"><h1>Request submitted</h1>
        <p class="muted">Your request number is</p><p><span class="id">${esc(id)}</span></p>
        <p class="muted">${esc(S.manager_name)} will see it right away. You'll be asked to confirm once it's marked completed.</p>
        <div class="btns" style="justify-content:center"><a class="btn" href="#/requests/${esc(id)}">View request</a><a class="btn ghost" href="#/home">Home</a></div></div>`;
    } catch (err) { toast(err.message, true); btn.disabled = false; }
  };
}

// ---------------------------------------------------------------- fines
async function finesView() {
  const fines = await api("/api/fines");
  main.innerHTML = `
    <div class="page-head"><div><h1>Fines</h1><p>Every fine must point to a clause in your lease.</p></div></div>
    ${fines.length ? fines.map(f => `
      <div class="card fine">
        <div class="top-row">
          <div><div class="amount">$${esc(f.amount)}</div><p style="margin:8px 0 0">${esc(f.reason)}</p>
            <p class="small muted" style="margin:2px 0 0">Issued ${esc(niceY(f.date))}</p></div>
          <span class="fstatus ${esc(f.status)}">${esc(cap(f.status))}</span>
        </div>
        <details ${f.status === "issued" ? "open" : ""}>
          <summary>Why this fine</summary>
          ${f.clause ? `<div class="clause"><div class="ch"><span>Clause ${esc(f.clause.number)}: ${esc(f.clause.title)}</span>
              ${f.verified ? `<span class="tag verified">Verified against your lease</span>` : ""}</div>
              “${esc(f.clause_quote)}”</div>` : ""}
          ${f.explanation ? `<p>${esc(f.explanation)}</p>` : ""}
          ${f.status === "questioned" ? `<div class="callout amber"><b>You questioned this fine</b>${esc(f.tenant_note)}<br>
              <span class="small">${esc(S.manager_name)} can see your note.</span></div>`
            : `<form class="reply" data-fine="${esc(f.id)}">
                <button class="btn ghost" type="button" data-q>Question this fine</button>
              </form>`}
        </details>
      </div>`).join("") : `<div class="empty">No fines.</div>`}`;
  main.querySelectorAll("[data-q]").forEach(b => b.onclick = () => {
    const form = b.closest("form");
    form.innerHTML = `<label class="field"><span>What would you like to question?</span><textarea name="note" rows="3"></textarea></label>
      <div class="btns"><button class="btn" type="submit">Send to ${esc(S.manager_name)}</button><button class="btn ghost" type="button" data-cancel>Cancel</button></div>`;
    form.note.focus();
    form.querySelector("[data-cancel]").onclick = finesView;
    form.onsubmit = async e => {
      e.preventDefault();
      try {
        await api(`/api/fines/${form.dataset.fine}/question`, { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ note: form.note.value }) });
        toast("Sent. The fine is now marked as questioned."); finesView();
      } catch (err) { toast(err.message, true); }
    };
  });
}

// ---------------------------------------------------------------- ask my lease
const EXAMPLES = ["Who pays for pest control?", "Can I keep a bike in the hallway?", "How long do repairs take?", "Is there a gym I can use?"];
let chat = [];
async function leaseView() {
  const clauses = await api("/api/lease");
  main.innerHTML = `
    <div class="page-head"><div><h1>Ask my lease</h1><p>Answers quote your lease. If it doesn't cover something, it says so.</p></div></div>
    <div class="card">
      <form class="ask" id="ask"><input type="text" id="q" placeholder="Ask a question about your lease" aria-label="Question"><button class="btn" type="submit">Ask</button></form>
      <div class="chips">${EXAMPLES.map(q => `<button type="button" data-q="${esc(q)}">${esc(q)}</button>`).join("")}</div>
      <div class="msgs" id="msgs"></div>
    </div>
    <h2 class="section-title">Your lease</h2>
    ${clauses.map(c => `<details class="card"><summary><b>${esc(c.number)}. ${esc(c.title)}</b>${c.max_fine ? ` <span class="tag">Fine up to $${esc(c.max_fine)}</span>` : ""}</summary>
      <p>${esc(c.text)}</p></details>`).join("")}`;
  const bot = m => `<div class="msg bot ${m.covered === false ? "nocover" : ""}"><p style="margin:0">${esc(m.text)}</p>
    ${(m.clauses || []).map(c => `<div class="clause"><div class="ch"><span>Clause ${esc(c.number)}: ${esc(c.title)}</span>
      ${c.verified ? `<span class="tag verified">Verified against your lease</span>` : ""}</div>“${esc(c.quote)}”</div>`).join("")}
    ${m.simulated ? `<div class="small muted" style="margin-top:6px">Demo response</div>` : ""}</div>`;
  const draw = () => $("#msgs").innerHTML = chat.map(m => m.me ? `<div class="msg me">${esc(m.text)}</div>` : bot(m)).join("");
  const ask = async q => {
    if (!q.trim()) return;
    chat.push({ me: true, text: q }); chat.push({ text: "Checking your lease…" }); draw();
    try { const a = await post("/api/lease/ask", { question: q }); chat[chat.length - 1] = { text: a.answer, clauses: a.clauses, covered: a.covered, simulated: a.simulated }; }
    catch (e) { chat[chat.length - 1] = { text: e.message }; }
    draw();
  };
  draw();
  $("#ask").onsubmit = e => { e.preventDefault(); ask($("#q").value); $("#q").value = ""; };
  main.querySelectorAll("[data-q]").forEach(b => b.onclick = () => ask(b.dataset.q));
}

// ---------------------------------------------------------------- manager: home
async function managerHome() {
  const [reqs, reps] = await Promise.all([api("/api/requests"), api("/api/repeats?window=1")]);
  const open = reqs.filter(r => ["submitted", "in_progress"].includes(r.status));
  const fresh = reqs.filter(r => r.status === "submitted").sort((a, b) => b.last_update.localeCompare(a.last_update));
  const overdue = reqs.filter(r => r.overdue);
  const awaiting = reqs.filter(r => r.status === "awaiting_confirmation");
  const pushback = reqs.filter(r => ["disputed", "partially_completed"].includes(r.status));
  const details = await Promise.all(pushback.map(r => api(`/api/requests/${encodeURIComponent(r.id)}`)));
  const lastNote = d => [...d.events].reverse().find(e => e.actor === "tenant" && e.text);
  const kpi = (cls, n, k, sub, href) => `<a class="stat ${cls}" href="${href}"><div class="n">${n}</div><div class="k">${esc(k)}</div>${sub ? `<div class="small muted" style="margin-top:4px">${esc(sub)}</div>` : ""}</a>`;
  main.innerHTML = `
    <div class="page-head"><div><h1>${esc(S.company)}</h1><p>${S.user.units.length} units · what needs you today.</p></div></div>
    <div class="stats">
      ${kpi("in_progress", open.length, "Open", overdue.length ? `${overdue.length} overdue` : "", "#/requests?f=in_progress")}
      ${kpi("awaiting_confirmation", awaiting.length, "Awaiting tenant confirmation", "", "#/requests?f=awaiting_confirmation")}
      ${kpi("disputed", reqs.filter(r => r.status === "disputed").length, "Disputed", "", "#/requests?f=disputed")}
      ${kpi("partially_completed", reps.length, `Repeat issues, last ${S.repeat_issue_window_days ?? 90} days`, "", "#/repeats")}
    </div>
    <h2 class="section-title">New requests</h2>
    ${fresh.length ? `<div class="table"><table>
      <thead><tr><th>ID</th><th>Request</th><th>Unit</th><th class="hide-sm">Reported</th><th></th></tr></thead>
      <tbody>${fresh.map(r => `<tr data-id="${esc(r.id)}">
        <td><code>${esc(r.id)}</code></td><td><div class="t">${esc(r.title)}</div><div class="tags">${reqTags(r)}</div></td><td>${esc(r.unit_id)}</td>
        <td class="hide-sm"><div>${esc(niceY(r.last_update))}</div><div class="small muted">${esc(r.last_event)}</div></td>
        <td><button class="btn small" data-start="${esc(r.id)}">Start work</button></td></tr>`).join("")}</tbody></table></div>`
      : `<div class="empty">No new requests. Everything reported is being worked on.</div>`}
    <h2 class="section-title">Tenant pushed back</h2>
    ${pushback.length ? `<div class="table"><table>
      <thead><tr><th>ID</th><th>Request</th><th>Unit</th><th>Status</th><th class="hide-sm">Tenant's last note</th></tr></thead>
      <tbody>${details.map(d => { const n = lastNote(d); return `<tr data-id="${esc(d.id)}">
        <td><code>${esc(d.id)}</code></td><td><div class="t">${esc(d.title)}</div><div class="tags">${reqTags(d)}</div></td><td>${esc(d.unit_id)}</td>
        <td>${pill(d.status_key, d.status_label)}</td>
        <td class="hide-sm">${n ? `<div>“${esc(n.text)}”</div><div class="small muted">${esc(niceY(n.date))}</div>` : ""}</td></tr>`; }).join("")}</tbody></table></div>`
      : `<div class="empty">No disputed or partially completed requests.</div>`}
    <h2 class="section-title">Overdue</h2>
    ${overdue.length ? `<div class="table"><table>
      <thead><tr><th>ID</th><th>Request</th><th>Status</th><th class="hide-sm">Last update</th></tr></thead>
      <tbody>${overdue.map(r => `<tr data-id="${esc(r.id)}"><td><code>${esc(r.id)}</code></td>
        <td><div class="t">${esc(r.title)}</div><div class="tags">${reqTags(r)}</div></td><td>${pill(r.status_key, r.status_label)}</td>
        <td class="hide-sm"><div>${esc(niceY(r.last_update))}</div><div class="small muted">${esc(r.last_event)}</div></td></tr>`).join("")}</tbody></table></div>
      <p class="small muted">Overdue means no status change for more than ${esc(S.stale_after_days)} days.</p>`
      : `<div class="empty">Nothing overdue.</div>`}`;
  main.querySelectorAll("tbody tr").forEach(tr => tr.onclick = () => location.hash = `#/requests/${tr.dataset.id}`);
  main.querySelectorAll("[data-start]").forEach(b => b.onclick = async e => {
    e.stopPropagation();
    try { await post(`/api/requests/${encodeURIComponent(b.dataset.start)}/actions`, { action: "start" }); toast(`${b.dataset.start}: In progress`); route(); refreshAssistant(); }
    catch (err) { toast(err.message, true); }
  });
}

// ---------------------------------------------------------------- manager: fines
let fineDraft = { amount: "", reason: "" };
async function managerFines() {
  const [fines, clauses] = await Promise.all([api("/api/fines"), api("/api/lease")]);
  main.innerHTML = `
    <div class="page-head"><div><h1>Fines</h1><p>Every fine is checked against the lease before it can be issued.</p></div></div>
    <form class="card" id="fine-form">
      <h3 style="margin-bottom:12px">Issue a fine</h3>
      <div class="preview">
        <label class="field"><span>Unit</span><select name="unit">${S.user.units.map(u => `<option value="${esc(u.id)}" ${u.id === fineDraft.unit ? "selected" : ""}>${esc(u.address)}</option>`).join("")}</select></label>
        <label class="field"><span>Amount ($)</span><input type="text" name="amount" inputmode="numeric" value="${esc(fineDraft.amount)}" placeholder="100" required></label>
      </div>
      <label class="field"><span>What happened?</span><textarea name="reason" rows="2" placeholder="For example: trash bags left in the hallway overnight." required>${esc(fineDraft.reason)}</textarea></label>
      <div class="chips" style="margin:4px 0 12px">
        ${["Trash bags left in the hallway", "Smoking on the balcony", "Bike stored in the hallway", "Didn't shovel the front steps"].map(x =>
          `<button type="button" data-ex="${esc(x)}">${esc(x)}</button>`).join("")}
      </div>
      <button class="btn" type="submit">Check against lease</button>
      <div id="fine-result"></div>
    </form>
    <h2 class="section-title">All fines and attempts</h2>
    ${fines.length ? fines.map(x => `
      <div class="card fine">
        <div class="top-row">
          <div><div class="amount">$${esc(x.amount)}</div><p style="margin:8px 0 0">${esc(x.reason)}</p>
            <p class="small muted" style="margin:2px 0 0">Unit ${esc(x.unit_id)} · ${esc(niceY(x.date))}${x.clause ? ` · Clause ${esc(x.clause.number)}: ${esc(x.clause.title)}` : ""}</p></div>
          <span class="fstatus ${esc(x.status)}">${esc(x.status === "blocked" ? "Blocked" : cap(x.status))}</span>
        </div>
        ${x.status === "questioned" ? `<div class="callout amber"><b>Tenant questioned this fine</b>${esc(x.tenant_note)}</div>` : ""}
        ${x.status === "blocked" ? `<p class="small muted">${esc(x.outcome === "exceeds_max" ? "Blocked: over the lease maximum." : "Blocked: no lease clause supports it.")} The attempt stays on record.</p>` : ""}
      </div>`).join("") : `<div class="empty">No fines yet.</div>`}`;
  const f = $("#fine-form"), out = $("#fine-result");
  main.querySelectorAll("[data-ex]").forEach(b => b.onclick = () => { f.reason.value = b.dataset.ex; if (!f.amount.value) f.amount.value = "100"; });
  f.onsubmit = async e => {
    e.preventDefault();
    fineDraft = { unit: f.unit.value, amount: f.amount.value, reason: f.reason.value };
    const btn = f.querySelector("[type=submit]"); btn.disabled = true; btn.textContent = "Checking the lease…";
    let r;
    try { r = await post("/api/fines/check", { unit: f.unit.value, amount: f.amount.value, reason: f.reason.value }); }
    catch (err) { toast(err.message, true); btn.disabled = false; btn.textContent = "Check against lease"; return; }
    btn.disabled = false; btn.textContent = "Check again";
    const quote = r.clause ? `<div class="clause"><div class="ch"><span>Clause ${esc(r.clause.number)}: ${esc(r.clause.title)}</span>
      ${r.verified ? `<span class="tag verified">Verified against the lease</span>` : ""}</div>“${esc(r.clause_quote)}”</div>` : "";
    const demo = r.simulated ? `<p class="small muted">Demo response.</p>` : "";
    if (r.outcome === "supported") {
      out.innerHTML = `<div class="callout green"><b>${esc(r.message)}</b>${esc(r.detail)}</div>${quote}
        <p class="small"><b>The tenant will see:</b> ${esc(r.explanation)}</p>${demo}
        <button class="btn" type="button" id="issue">Issue $${esc(r.amount)} fine</button>`;
    } else if (r.outcome === "vague") {
      out.innerHTML = `<div class="callout amber"><b>${esc(r.message)}</b>${esc(r.detail)}</div>${quote}
        <label class="field"><span>Clause you're relying on</span><select id="v-clause">${clauses.map(c =>
          `<option value="${c.number}" ${c.number === r.clause.number ? "selected" : ""}>${c.number}. ${esc(c.title)}</option>`).join("")}</select></label>
        <label class="check"><input type="checkbox" id="v-ok"> I confirm this clause applies to what happened.</label>${demo}
        <button class="btn warn" type="button" id="issue" disabled>Issue $${esc(r.amount)} fine</button>`;
      $("#v-ok").onchange = () => $("#issue").disabled = !$("#v-ok").checked;
    } else {
      out.innerHTML = `<div class="callout red"><b>${esc(r.message)}</b>${esc(r.detail)}
        ${r.closest ? `<br><span class="small">Closest clause found: ${esc(r.closest)}</span>` : ""}</div>${quote}
        <p class="small muted">This attempt is logged.</p>${demo}
        <button class="btn" type="button" disabled>Can't issue this fine</button>`;
      setTimeout(managerFinesList, 0);
    }
    const issue = $("#issue");
    if (issue) issue.onclick = async () => {
      issue.disabled = true;
      try {
        await post("/api/fines", { check_id: r.check_id, unit: f.unit.value, amount: f.amount.value, reason: f.reason.value,
          ...(r.outcome === "vague" ? { confirm: "1", clause_number: $("#v-clause").value } : {}) });
        fineDraft = { amount: "", reason: "" }; toast("Fine issued. The tenant can see why."); managerFines();
      } catch (err) { toast(err.message, true); issue.disabled = false; }
    };
  };
}
// Refresh only the list after a blocked attempt, keeping the result panel on screen.
async function managerFinesList() {
  const ff = $("#fine-form"), panel = $("#fine-result")?.innerHTML, form = { unit: ff?.unit.value, amount: ff?.amount.value, reason: ff?.reason.value };
  await managerFines();
  const f = $("#fine-form"); if (!f) return;
  f.unit.value = form.unit; f.amount.value = form.amount; f.reason.value = form.reason; $("#fine-result").innerHTML = panel;
  f.querySelector("[type=submit]").textContent = "Check again";
}

// ---------------------------------------------------------------- manager: repeat issues
async function repeatsView() {
  const reps = await api("/api/repeats");
  main.innerHTML = `
    <div class="page-head"><div><h1>Repeat issues</h1><p>Completed work that came back.</p></div></div>
    ${reps.length ? `<div class="table"><table>
      <thead><tr><th>Original</th><th class="hide-sm">Marked completed</th><th>Came back</th><th>Days later</th></tr></thead>
      <tbody>${reps.map(x => `<tr data-id="${esc(x.original_id)}">
        <td><code>${esc(x.original_id)}</code><div class="t">${esc(x.original_title)}</div></td>
        <td class="hide-sm"><div>${esc(niceY(x.completed_date))}</div>${x.completion_note ? `<div class="small muted">“${esc(x.completion_note)}”</div>` : ""}</td>
        <td><div>${esc(niceY(x.recurrence_date))}</div><div class="small muted">${x.recurrence_id === x.original_id ? "Reopened by tenant" : `New request ${esc(x.recurrence_id)}`}</div></td>
        <td><div class="amount" style="font-size:22px">${esc(x.days_between)}</div></td></tr>`).join("")}</tbody></table></div>
      <p class="small muted">A repeat is a tenant reopening a completed request, or a new request linked to one.</p>`
      : `<div class="empty">No repeat issues.</div>`}`;
  main.querySelectorAll("tbody tr").forEach(tr => tr.onclick = () => location.hash = `#/requests/${tr.dataset.id}`);
}

// ---------------------------------------------------------------- manager: settings
async function settingsView(data) {
  const st = data || await api("/api/settings");
  const changed = st.fields.some(f => f.value !== f.default);
  main.innerHTML = `
    <div class="page-head"><div><h1>Settings</h1><p>The numbers behind the rules. The rules themselves are fixed.</p></div></div>
    <form class="card settings" id="settings-form" novalidate>
      ${st.fields.map(f => `<label class="field setting">
        <span>${esc(f.label)}</span>
        <small class="muted">${esc(f.help)}</small>
        <span class="days"><input type="number" name="${esc(f.key)}" value="${esc(f.value)}" min="${f.min}" max="${f.max}" step="1" inputmode="numeric" required> days</span>
        <small class="muted">${f.value === f.default ? `Default` : `Default is ${esc(f.default)}`} · ${f.min} to ${f.max}</small>
      </label>`).join("")}
      <div class="settings-actions">
        <button class="btn" type="submit">Save</button>
        ${changed ? `<button class="btn ghost" type="button" id="settings-reset">Back to defaults</button>` : ""}
      </div>
      <p class="small muted">Changes apply to this demo right away. A shorter auto-confirm window closes waiting repairs that are past it; a longer one doesn't reopen anything.</p>
    </form>
    <h2 class="section-title">Rules that never change</h2>
    <div class="card"><ul class="fixed-rules">${st.fixed_rules.map(r => `<li>${esc(r)}</li>`).join("")}</ul></div>
    <h2 class="section-title">Lease</h2>
    <div class="card"><b>${esc(st.lease.name)}</b><div class="small muted">${esc(st.lease.clauses)} clauses. Lease answers and fine checks quote it. Uploading your own lease isn't part of this demo.</div></div>`;
  const form = $("#settings-form");
  form.onsubmit = async e => {
    e.preventDefault();
    const body = {};
    for (const f of st.fields) {
      const v = Number(form[f.key].value);
      if (!Number.isInteger(v) || v < f.min || v > f.max) { toast(`${f.label} must be a whole number from ${f.min} to ${f.max}.`, true); form[f.key].focus(); return; }
      body[f.key] = v;
    }
    try { await saveSettings(body); toast("Settings saved."); } catch (err) { toast(err.message, true); }
  };
  const reset = $("#settings-reset");
  if (reset) reset.onclick = async () => { try { await saveSettings({ reset: true }); toast("Back to defaults."); } catch (err) { toast(err.message, true); } };
}
async function saveSettings(body) {
  const st = await api("/api/settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  st.fields.forEach(f => { S[f.key] = f.value; });
  await settingsView(st);
  refreshAssistant();
}

// ---------------------------------------------------------------- router
async function route() {
  const raw = location.hash.replace(/^#\/?/, "") || "home";
  const [path, query] = raw.split("?");
  const [page, id] = path.split("/");
  const params = new URLSearchParams(query || "");
  renderChrome(page);
  window.scrollTo(0, 0);
  refreshAssistant();
  try {
    if (role === "manager") {
      if (page === "requests" && id) return await requestDetail(decodeURIComponent(id));
      if (page === "requests") return await requestsList(params);
      if (page === "home") return await managerHome();
      if (page === "fines") return await managerFines();
      if (page === "repeats") return await repeatsView();
      if (page === "settings") return await settingsView();
      location.hash = "#/home"; return;
    }
    if (page === "home") return await tenantHome();
    if (page === "new") return newRequest();
    if (page === "requests" && id) return await requestDetail(decodeURIComponent(id));
    if (page === "requests") return await requestsList(params);
    if (page === "fines") return await finesView();
    if (page === "lease") return await leaseView();
    location.hash = "#/home";
  } catch (e) {
    main.innerHTML = `<div class="callout red"><b>Something went wrong</b>${esc(e.message)}</div>`;
  }
}

// ---------------------------------------------------------------- ClearLease assistant (tenant only)
// A small mascot in the corner. It pops up what the manager did (repairs to confirm, updates,
// fines), lets the tenant confirm or push back right there, and turns a description into a
// request draft. The chat's language understanding is AI (simulated in the demo backend);
// every status change still goes through the same lifecycle endpoints as the rest of the app.
// Leazy, the assistant's mascot (assistant only; the ClearLease brand mark is the yellow check).
const MASCOT = (cls = "") => `<svg class="mascot-svg ${cls}" viewBox="0 0 64 64" aria-hidden="true">
  <rect x="42" y="9" width="7" height="13" rx="2" fill="#12131a"/>
  <path d="M32 5.5 58.5 28.2c1.6 1.4.6 3.8-1.5 3.8H7c-2.1 0-3.1-2.4-1.5-3.8Z" fill="#2343d9" stroke="#12131a" stroke-width="2.5" stroke-linejoin="round"/>
  <rect x="11" y="27" width="42" height="31" rx="8" fill="#ffd84a" stroke="#12131a" stroke-width="2.5"/>
  <g class="eyes"><ellipse cx="24" cy="40" rx="3.3" ry="4.1" fill="#12131a"/><ellipse cx="40" cy="40" rx="3.3" ry="4.1" fill="#12131a"/>
    <circle cx="25.1" cy="38.5" r="1.15" fill="#fff"/><circle cx="41.1" cy="38.5" r="1.15" fill="#fff"/></g>
  <circle cx="17.5" cy="47.5" r="2.7" fill="#ff8fa3" opacity=".85"/><circle cx="46.5" cy="47.5" r="2.7" fill="#ff8fa3" opacity=".85"/>
  <path d="M27 48.2q5 5 10 0" fill="none" stroke="#12131a" stroke-width="2.4" stroke-linecap="round"/>
</svg>`;
const store = {
  get: (k, d) => { try { return JSON.parse(sessionStorage.getItem(k)) ?? d; } catch { return d; } },
  set: (k, v) => { try { sessionStorage.setItem(k, JSON.stringify(v)); } catch { /* storage off */ } },
};
const asst = { open: false, notes: [], msgs: [], seen: new Set(store.get("cl-seen", [])), popped: new Set(store.get("cl-popped", [])), photo: null };
// Notes waiting on an answer stay until the request moves on; the rest go once seen.
const STICKY = new Set(["confirm", "new", "pushback"]);
const unread = () => asst.notes.filter(n => STICKY.has(n.kind) || !asst.seen.has(n.key));
const markSeen = key => { asst.seen.add(key); store.set("cl-seen", [...asst.seen]); };

function mountAssistant() {
  if (!S.user) return unmountAssistant();
  if (!$("#asst")) {
    const root = document.createElement("div");
    root.id = "asst"; root.className = "asst";
    root.innerHTML = `
      <div class="asst-bubble" id="asst-bubble" role="status" aria-live="polite" hidden></div>
      <section class="asst-panel" id="asst-panel" role="dialog" aria-label="ClearLease assistant" hidden></section>
      <button class="mascot" id="asst-btn" aria-label="Open Leazy, your assistant" aria-expanded="false">${MASCOT()}<span class="asst-count" id="asst-count" hidden></span></button>`;
    document.body.appendChild(root);
    $("#asst-btn").onclick = () => toggleAssistant();
    if (!asst.msgs.length) asst.msgs.push({ bot: true, text: role === "manager"
      ? "Hi, I'm Leazy, your ClearLease assistant. I'll pop up new requests, tenant pushback and questioned fines here. You can also ask me anything about the lease."
      : `Hi ${S.user.name.split(" ")[0]}, I'm Leazy, your ClearLease assistant. Tell me what's wrong and I'll write up a repair request, or ask me anything about your lease.` });
  }
  refreshAssistant();
}
function unmountAssistant() { $("#asst")?.remove(); asst.open = false; asst.msgs = []; }

async function refreshAssistant() {
  if (!$("#asst")) return;
  try { asst.notes = await api("/api/notifications"); } catch { return; }
  const u = unread(), count = $("#asst-count");
  count.hidden = !u.length; count.textContent = u.length;
  if (asst.open) return drawPanel();
  const fresh = u.find(n => !asst.popped.has(n.key));
  if (fresh) { asst.popped.add(fresh.key); store.set("cl-popped", [...asst.popped]); showBubble(fresh); }
}

const noteLine = n => n.kind === "confirm" ? `${n.by} marked “${n.title}” completed. Is it fixed?`
  : n.kind === "fine" ? `${n.by} issued a $${n.amount} fine: ${n.reason}`
  : n.kind === "new" ? `${n.by} (${n.unit}) ${n.label === "Reopened" ? "reopened" : "reported"} “${n.title}”.`
  : n.kind === "pushback" ? `${n.by} (${n.unit}) says “${n.title}” is ${n.label === "Not fixed" ? "not fixed" : "only partly fixed"}.`
  : n.kind === "fine_question" ? `${n.by} (${n.unit}) questioned the $${n.amount} fine.`
  : role === "manager" ? `${n.by} (${n.unit}): ${n.label.toLowerCase()} on “${n.title}”.`
  : `${n.by}: ${n.label.toLowerCase()} on “${n.title}”.`;
const startable = n => n.kind === "new" || n.kind === "pushback";
function showBubble(n) {
  const b = $("#asst-bubble");
  b.innerHTML = `<button class="x" aria-label="Dismiss" data-close>×</button>
    <p>${esc(noteLine(n))}</p>${n.text && n.kind !== "fine" ? `<p class="q">“${esc(n.text)}”</p>` : ""}
    <div class="btns">${n.kind === "confirm"
      ? `<button class="btn good small" data-yes>Yes, it's fixed</button><button class="btn ghost small" data-open>Not yet</button>`
      : startable(n) ? `<button class="btn small" data-start>Start work</button><button class="btn ghost small" data-open>Open</button>`
      : `<button class="btn small" data-open>${n.kind === "fine" ? "See why" : n.kind === "fine_question" ? "See fine" : "Open"}</button>`}</div>`;
  b.hidden = false; b.classList.remove("pop"); void b.offsetWidth; b.classList.add("pop");
  b.querySelector("[data-close]").onclick = () => { b.hidden = true; };
  b.querySelector("[data-open]").onclick = () => {
    b.hidden = true;
    if (n.kind === "fine" || n.kind === "fine_question") { markSeen(n.key); location.hash = "#/fines"; return refreshAssistant(); }
    toggleAssistant(true, STICKY.has(n.kind) ? n.key : null);
  };
  const go = b.querySelector("[data-start]");
  if (go) go.onclick = () => { b.hidden = true; startWork(n); };
  const yes = b.querySelector("[data-yes]");
  if (yes) yes.onclick = () => { b.hidden = true; answer(n, "confirm"); };
}

function toggleAssistant(force, focusKey) {
  asst.open = force ?? !asst.open;
  $("#asst-panel").hidden = !asst.open;
  $("#asst-bubble").hidden = true;
  $("#asst-btn").setAttribute("aria-expanded", asst.open);
  if (asst.open) { drawPanel(focusKey); $("#asst-msg")?.focus(); }
}

// --- panel ---------------------------------------------------------------------------------
const opt = (list, cur, blank) => (blank ? `<option value="">${blank}</option>` : "") +
  list.map(v => `<option value="${esc(v)}" ${v === cur ? "selected" : ""}>${esc(cap(v))}</option>`).join("");
function noteCard(n) {
  if (startable(n)) return `
    <div class="anote ${esc(n.kind)}" data-key="${esc(n.key)}">
      <div class="h"><b>${esc(n.title)}</b><span>${esc(nice(n.date))}</span></div>
      <p>${esc(noteLine(n))}${n.text ? ` “${esc(n.text)}”` : ""}</p>
      <div class="btns"><button class="btn small" data-start>Start work</button>
        <a class="btn ghost small" href="#/requests/${esc(n.request_id)}">View request</a></div>
    </div>`;
  if (n.kind === "fine_question") return `
    <div class="anote fine" data-key="${esc(n.key)}">
      <div class="h"><b>Fine questioned: $${esc(n.amount)}</b><span>${esc(nice(n.date))}</span></div>
      <p>${esc(n.by)} (${esc(n.unit)}) on “${esc(n.reason)}”${n.text ? `: “${esc(n.text)}”` : "."}</p>
      <div class="btns"><a class="btn ghost small" href="#/fines" data-seen>See fine</a><button class="btn ghost small" data-seen>Got it</button></div>
    </div>`;
  if (n.kind === "confirm") return `
    <div class="anote confirm" data-key="${esc(n.key)}">
      <div class="h"><b>${esc(n.title)}</b><span>${esc(nice(n.date))}</span></div>
      <p>${esc(n.by)} marked it completed${n.text ? `: “${esc(n.text)}”` : "."} Is it fixed?</p>
      <div class="btns"><button class="btn good small" data-ans="confirm">Yes, fixed</button>
        <button class="btn warn small" data-ans="partially_fixed">Partly</button>
        <button class="btn bad small" data-ans="not_fixed">Not fixed</button></div>
      <form class="push" hidden></form>
    </div>`;
  return `
    <div class="anote ${esc(n.kind)}" data-key="${esc(n.key)}">
      <div class="h"><b>${esc(n.kind === "fine" ? `New fine: $${n.amount}` : n.title)}</b><span>${esc(nice(n.date))}</span></div>
      <p>${esc(n.kind === "fine" ? n.reason : `${n.label}${n.text ? `: “${n.text}”` : ""}`)}</p>
      <div class="btns"><a class="btn ghost small" href="${n.kind === "fine" ? "#/fines" : `#/requests/${esc(n.request_id)}`}" data-seen>${n.kind === "fine" ? "See why" : "View request"}</a>
        <button class="btn ghost small" data-seen>Got it</button></div>
    </div>`;
}
function draftCard(d, i) {
  const x = d.recurrence;
  return `<form class="adraft" data-i="${i}">
    <div class="small muted">Request draft · suggested from your words, you decide${d.simulated ? " · demo response" : ""}</div>
    <label class="field"><span>Title</span><input type="text" name="title" value="${esc(d.title)}" maxlength="80"></label>
    <div class="row3">
      <label class="field"><span>Room</span><select name="room">${opt(S.rooms, d.room, "Room")}</select></label>
      <label class="field"><span>Category</span><select name="category">${opt(S.categories, d.category, "Category")}</select></label>
      <label class="field"><span>Urgency</span><select name="urgency">${opt(S.urgencies, d.urgency)}</select></label>
    </div>
    ${d.urgency === "emergency" ? `<div class="callout red small"><b>Emergency? Call ${esc(S.emergency_phone)} now.</b>Submit this too, so there's a written record.</div>` : ""}
    ${x ? `<div class="callout amber small"><b>This looks like ${esc(x.id)} “${esc(x.title)}”, marked completed ${esc(nice(x.completed_date))}.</b>
        If it's the same problem coming back, reopen it so the history stays together.</div>` : ""}
    ${d.missing_info && !asst.photo && !d.done ? `<p class="small muted">${esc(d.missing_info)} Use the camera button below to add one.</p>` : ""}
    ${d.done ? `<p class="small"><b>${esc(d.done)}</b></p>` : `<div class="btns">
      ${x ? `<button class="btn warn small" type="button" data-reopen>Reopen ${esc(x.id)}</button>` : ""}
      <button class="btn small" type="submit">${x ? "Submit as new" : "Submit request"}</button>
      <button class="btn ghost small" type="button" data-full>Open full form</button></div>`}
  </form>`;
}
function bot(m, i) {
  if (m.draft) return `<div class="amsg bot wide">${draftCard(m.draft, i)}</div>`;
  return `<div class="amsg ${m.bot ? "bot" : "me"}">${esc(m.text)}
    ${(m.clauses || []).map(c => `<div class="clause small"><div class="ch"><span>Clause ${esc(c.number)}: ${esc(c.title)}</span>
      ${c.verified ? `<span class="tag verified">Verified</span>` : ""}</div>“${esc(c.quote)}”</div>`).join("")}
    ${m.link ? `<a class="btn ghost small" href="${esc(m.link[0])}">${esc(m.link[1])}</a>` : ""}
    ${m.simulated ? `<div class="small muted">Demo response</div>` : ""}</div>`;
}
function drawPanel(focusKey) {
  const p = $("#asst-panel"), u = unread();
  p.innerHTML = `
    <header><span class="mini">${MASCOT()}</span><div><b>Leazy</b><span>Your ClearLease assistant</span></div>
      <button class="x" aria-label="Close" data-close>×</button></header>
    <div class="abody" id="asst-body">
      ${u.length ? `<div class="alabel">${role === "manager" ? "From your tenants" : `Updates from ${esc(S.manager_name)}`}</div>${u.map(noteCard).join("")}` : ""}
      <div class="alabel">Chat</div>
      ${asst.msgs.map(bot).join("")}
    </div>
    <form class="ainput" id="asst-form">
      ${role === "manager" ? "" : `<label class="cam" title="Attach a photo"><input type="file" accept="image/*" id="asst-photo" hidden>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h3l2-3h6l2 3h3v11H4z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><circle cx="12" cy="13" r="3.5" fill="none" stroke="currentColor" stroke-width="2"/></svg>
        <span class="sr">Attach a photo</span></label>`}
      <input type="text" id="asst-msg" placeholder="${role === "manager" ? "Ask about the lease" : asst.photo ? `Photo: ${esc(asst.photo.name)}. Now describe it` : "Describe a problem or ask about your lease"}" autocomplete="off" aria-label="Message Leazy">
      <button class="btn small" type="submit">Send</button>
    </form>`;
  p.querySelector("[data-close]").onclick = () => toggleAssistant(false);
  p.querySelectorAll(".anote").forEach(card => {
    const n = asst.notes.find(x => x.key === card.dataset.key);
    card.querySelectorAll("[data-ans]").forEach(b => b.onclick = () => answer(n, b.dataset.ans, card));
    card.querySelector("[data-start]")?.addEventListener("click", () => startWork(n));
    card.querySelectorAll("[data-seen]").forEach(b => b.addEventListener("click", () => { markSeen(n.key); refreshAssistant(); }));
  });
  p.querySelectorAll(".adraft").forEach(bindDraft);
  if ($("#asst-photo")) $("#asst-photo").onchange = e => { asst.photo = e.target.files[0] || null; drawPanel(); $("#asst-msg").focus(); };
  $("#asst-form").onsubmit = e => { e.preventDefault(); send($("#asst-msg").value); };
  const body = $("#asst-body");
  const focus = focusKey && body.querySelector(`.anote[data-key="${CSS.escape(focusKey)}"]`);
  if (focus) { focus.scrollIntoView({ block: "nearest" }); focus.classList.add("flash"); } else body.scrollTop = body.scrollHeight;
}

// --- confirm / push back -------------------------------------------------------------------
async function answer(n, action, card) {
  const ui = ACTION_UI[action];
  if (ui.note && card) {
    const form = card.querySelector("form.push");
    form.hidden = false;
    form.innerHTML = `<label class="field"><span>${esc(ui.note)}</span><textarea name="note" rows="2" required></textarea></label>
      ${ui.photo ? `<label class="field"><span>Photo (optional)</span><input type="file" name="photo" accept="image/*"></label>` : ""}
      <div class="btns"><button class="btn small ${ui.cls}" type="submit">Send to ${esc(n.by)}</button><button class="btn ghost small" type="button" data-cancel>Cancel</button></div>`;
    form.note.focus();
    form.querySelector("[data-cancel]").onclick = () => { form.hidden = true; form.innerHTML = ""; };
    form.onsubmit = e => {
      e.preventDefault();
      if (!form.note.value.trim()) return toast("Add a note first.", true);
      submitAnswer(n, action, { note: form.note.value.trim(), photo: form.photo?.files[0] });
    };
    return;
  }
  submitAnswer(n, action, {});
}
async function submitAnswer(n, action, extra) {
  try {
    const r = await post(`/api/requests/${encodeURIComponent(n.request_id)}/actions`, { action, ...extra });
    const label = S.labels[r.status] ?? r.status;
    asst.msgs.push({ bot: true, text: action === "confirm" ? `Great, “${n.title}” is closed as confirmed by you.`
      : `Sent to ${n.by}. “${n.title}” is now ${label.toLowerCase()}, and only you can close it.`, link: [`#/requests/${n.request_id}`, "View request"] });
    toast(`${n.request_id}: ${label}`);
    await refreshAssistant(); route();
  } catch (e) { toast(e.message, true); }
}

// --- manager: start work from a note -------------------------------------------------------
async function startWork(n) {
  try {
    const r = await post(`/api/requests/${encodeURIComponent(n.request_id)}/actions`, { action: "start" });
    asst.msgs.push({ bot: true, text: `“${n.title}” is in progress. ${n.by} can see it now.`, link: [`#/requests/${n.request_id}`, "View request"] });
    toast(`${n.request_id}: ${statusText(r.status)}`);
    await refreshAssistant(); route();
  } catch (e) { toast(e.message, true); }
}
// --- chat ----------------------------------------------------------------------------------
async function send(text) {
  text = text.trim();
  if (!text) return;
  asst.msgs.push({ text }); asst.msgs.push({ bot: true, text: "…" }); drawPanel();
  let reply;
  try {
    const r = role === "manager"  // managers ask the lease; tenants also file requests from chat
      ? { kind: "lease", ...await post("/api/lease/ask", { question: text }) }
      : await post("/api/assistant", { message: text, has_photo: asst.photo ? "1" : "0" });
    if (r.kind === "draft") reply = { bot: true, draft: { ...r, photo: asst.photo } };
    else if (r.kind === "lease") reply = { bot: true, text: r.answer, clauses: r.clauses, simulated: r.simulated };
    else reply = { bot: true, text: r.text, simulated: r.simulated };
  } catch (e) {
    reply = { bot: true, text: `Sorry, I couldn't do that just now. ${e.message} You can still answer repair updates here, or use the full form.`, link: ["#/new", "New request"] };
  }
  asst.msgs[asst.msgs.length - 1] = reply;
  drawPanel();
}
function bindDraft(form) {
  const m = asst.msgs[+form.dataset.i], d = m.draft;
  if (d.done) return;
  const fields = () => ({ title: form.title.value, room: form.room.value, category: form.category.value, urgency: form.urgency.value });
  form.urgency.onchange = () => { Object.assign(d, fields()); drawPanel(); };
  form.onsubmit = async e => {
    e.preventDefault();
    try {
      const { id } = await post("/api/requests", { description: d.description, ...fields(), photo: d.photo || asst.photo });
      Object.assign(d, fields(), { done: `Submitted as ${id}. ${S.manager_name} can see it now.` });
      asst.photo = null; toast(`Request ${id} submitted.`); drawPanel(); route();
    } catch (err) { toast(err.message, true); }
  };
  form.querySelector("[data-full]").onclick = () => {
    Object.assign(draft, { description: d.description, photo: d.photo || asst.photo, ai: d, ...fields() });
    toggleAssistant(false); location.hash = "#/new"; setTimeout(newRequestPreview, 0);
  };
  const ro = form.querySelector("[data-reopen]");
  if (ro) ro.onclick = async () => {
    try {
      await post(`/api/requests/${encodeURIComponent(d.recurrence.id)}/actions`, { action: "reopen", note: d.description, photo: d.photo || asst.photo });
      d.done = `Reopened ${d.recurrence.id}. ${S.manager_name} will see it came back.`;
      asst.photo = null; toast(`${d.recurrence.id} reopened.`); drawPanel(); route();
    } catch (err) { toast(err.message, true); }
  };
}

// ---------------------------------------------------------------- login
// What the login page says ClearLease does. Every line matches a working feature and the rule numbers in rules.yaml.
const LOGIN_FEATURES = [
  ["Repair requests", "Report a problem with a photo. Leazy drafts the title, room and urgency, and spots when an old problem is back."],
  ["Tenant-confirmed repairs", "Managers mark work completed. Tenants confirm it or push back. No answer in 7 days auto-confirms it."],
  ["Nothing goes quiet", "Requests with no update in 30 days are flagged overdue, and repeat problems are grouped for the manager."],
  ["Ask your lease", "Answers quote the lease word for word, or say plainly that it doesn't cover the question."],
  ["Lease-checked fines", "A fine needs a lease clause and has to stay under its limit. Tenants see the clause and can question it."],
  ["Leazy, the AI assistant", "Manager updates, confirming a repair and new requests, all from one chat."],
];
const TRY_THIS = [
  ["Log in as Manager", "Open “Fridge stains” (in progress) and mark it completed with a short note."],
  ["Log in as Tenant", "It's waiting on your Home page. Answer Not fixed or Partially fixed, and say what's still wrong."],
  ["Log in as Manager again", "Home shows it under “Tenant pushed back”. Nothing closes until the tenant says so."],
];
function loginView(err = "") {
  document.body.classList.add("logged-out");
  const acct = S.demo_accounts;
  const first = !loginView.shown; loginView.shown = true;  // the entrance plays once, not after a wrong password
  main.innerHTML = `
    <div class="login ${first ? "enter" : ""}">
      <section class="login-hero">
        <div class="hero-brand"><span class="logo big" aria-hidden="true"></span><div><b>ClearLease</b><span>Make your property management easier.</span></div></div>
        <h1>One clear record for tenants and managers.</h1>
        <ul class="points">
          ${LOGIN_FEATURES.map(([h, t]) => `<li><span class="pt" aria-hidden="true"></span><div><b>${esc(h)}</b><span>${esc(t)}</span></div></li>`).join("")}
        </ul>
      </section>
      <section class="card login-card">
        <h2>Log in</h2>
        <p class="muted">Pick a demo account to look around.</p>
        <div class="btns quick">
          ${acct.map(a => `<button class="btn ${a.role === "manager" ? "dark" : ""}" data-login="${esc(a.email)}">Log in as ${esc(cap(a.role))}</button>`).join("")}
        </div>
        <div class="or"><span>or use the form</span></div>
        <form id="login-form">
          <label class="field"><span>Email</span><input type="email" name="email" autocomplete="username" required></label>
          <label class="field"><span>Password</span><input type="password" name="password" autocomplete="current-password" required></label>
          ${err ? `<div class="callout red" role="alert">${esc(err)}</div>` : ""}
          <button class="btn wide" type="submit">Log in</button>
        </form>
        <div class="creds">
          <b>Demo accounts</b> (password <code>${esc(S.demo_password)}</code>)
          <table>${acct.map(a => `<tr><td><code>${esc(a.email)}</code></td><td>${esc(a.name)}${a.role === "tenant" ? ", Harbor Unit 4B" : ", all Harbor units"}</td></tr>`).join("")}</table>
        </div>
      </section>
      <aside class="try">
        <h2>Try this</h2>
        <ol>${TRY_THIS.map(([h, t]) => `<li><b>${esc(h)}</b><span>${esc(t)}</span></li>`).join("")}</ol>
        <p class="small muted">Your changes stay while this browser is open, across logins. Other visitors never see them. Reset demo puts everything back.</p>
      </aside>
    </div>`;
  const go = async (email, password) => {
    try {
      await api("/api/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email, password }) });
      location.hash = "#/home"; await start();
    } catch (e) { loginView(e.message); }
  };
  main.querySelectorAll("[data-login]").forEach(b => b.onclick = () => go(b.dataset.login, S.demo_password));
  $("#login-form").onsubmit = e => { e.preventDefault(); go(e.target.email.value, e.target.password.value); };
}

async function start() {
  S = await api("/api/state");
  $("#demo").hidden = !S.mock;
  if (!S.user) {
    document.body.classList.remove("role-manager");
    $("#account").hidden = true; $("#company").textContent = ""; $("#unit").textContent = "";
    unmountAssistant();
    return loginView();
  }
  document.body.classList.remove("logged-out");
  role = S.user.role;
  document.body.classList.toggle("role-manager", role === "manager");  // managers get their own accent color
  $("#company").textContent = S.company;
  $("#unit").textContent = role === "tenant" ? S.unit.address : `${S.user.units.length} units`;
  $("#who").textContent = `${S.user.name} · ${cap(role)}`;
  $("#account").hidden = false;
  $("#today").textContent = `Demo date: ${niceY(S.today)}`;
  route();
  mountAssistant();
}

async function boot() {
  $("#reset").onclick = async () => {
    try { await api("/api/reset", { method: "POST" }); chat = []; draft = { description: "", photo: null, title: "", room: "", category: "", urgency: "routine" }; toast("Demo data reset."); route(); }
    catch (e) { toast(e.message, true); }
  };
  $("#logout").onclick = async () => {
    try { await api("/api/logout", { method: "POST" }); } catch { /* already logged out */ }
    chat = []; S.user = null; history.replaceState(null, "", location.pathname); start();
  };
  addEventListener("hashchange", () => S?.user && route());
  await start();
}
boot().catch(e => { main.innerHTML = `<div class="callout red"><b>Can't reach the ClearLease server</b>${esc(e.message)}</div>`; });
}
