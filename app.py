"""Renter Evidence Ledger: Streamlit UI.

    streamlit run app.py

Mock LLM by default (LLM_PROVIDER=mock): replays recorded responses, no API key.
The UI only collects inputs and displays results; every decision is made by
pipeline.py (parse -> portal -> extract -> verify -> photos -> rules).
"""
import datetime as dt
import json
import os
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from draft import followup_email
from export import PACKET_FILE, TRUST_LABEL, combined_packet, issue_section
from extract import ExtractionError
from llm import LLMError
from parse import ThreadParseError
from pipeline import SAMPLE, run_pipeline
from portal import PortalParseError

BADGE = {
    "conflict": "🔴 conflict",
    "conflict_unverified": "🟠 conflict_unverified",
    "promise_outstanding": "🟡 promise_outstanding",
    "no_response": "⚪ no_response",
    "completed_unconfirmed": "🔵 completed_unconfirmed",
    "open": "⚫ open",
    "resolved": "🟢 resolved",
}
INPUT_ERRORS = (ThreadParseError, PortalParseError, LLMError, ExtractionError, UnicodeDecodeError)

st.set_page_config(page_title="Renter Evidence Ledger", page_icon="🧾", layout="wide")
state = st.session_state
state.setdefault("thread_text", "")
state.setdefault("portal_text", "")
state.setdefault("saved_photos", [])  # [{name, data, issue_id, user_date}] from sample / edge buttons
state.setdefault("ledger", None)
state.setdefault("error", None)


# --- callbacks ---------------------------------------------------------------
def load_sample() -> None:
    state.thread_text = (SAMPLE / "thread.txt").read_text(encoding="utf-8")
    state.portal_text = (SAMPLE / "portal_page.txt").read_text(encoding="utf-8")
    tags = json.loads((SAMPLE / "photo_tags.json").read_text(encoding="utf-8"))
    state.saved_photos = [
        {"name": t["file"], "data": (SAMPLE / "photos" / t["file"]).read_bytes(),
         "issue_id": t["issue_id"], "user_date": t["user_entered_date"]}
        for t in tags
    ]
    build(state.thread_text, state.portal_text, state.saved_photos)


def add_edge_photos() -> None:
    edge = SAMPLE / "edge_cases"
    tags = json.loads((edge / "photo_tags.json").read_text(encoding="utf-8"))
    names = {p["name"] for p in state.saved_photos}
    state.saved_photos += [
        {"name": t["file"], "data": (edge / t["file"]).read_bytes(),
         "issue_id": t["issue_id"], "user_date": t["user_entered_date"]}
        for t in tags if t["file"] not in names
    ]
    if state.thread_text.strip():
        build(state.thread_text, state.portal_text, state.saved_photos)


def clear_all() -> None:
    state.thread_text, state.portal_text, state.saved_photos = "", "", []
    state.ledger, state.error = None, None


# --- pipeline ----------------------------------------------------------------
def build(thread_text: str, portal_text: str, photos: list[dict]) -> None:
    state.ledger, state.error = None, None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            tags = []
            for p in photos:
                (tmp / p["name"]).write_bytes(p["data"])
                tags.append({"file": p["name"], "issue_id": p["issue_id"], "user_entered_date": p["user_date"]})
            tags_file = None
            if tags:
                tags_file = tmp / "photo_tags.json"
                tags_file.write_text(json.dumps(tags), encoding="utf-8")
            state.ledger = run_pipeline(thread_text, portal_text, tags_file, tmp)
    except INPUT_ERRORS as e:
        state.error = str(e)


# --- sidebar: inputs -----------------------------------------------------------
with st.sidebar:
    st.header("Inputs")
    st.button("Load sample data", on_click=load_sample, type="primary", width="stretch",
              help="Fills the inputs with the sample thread, portal page and photos, and builds the ledger.")
    st.button("Clear", on_click=clear_all, width="stretch")

    st.subheader("1. Email thread")
    eml = st.file_uploader("Upload .eml or .txt", type=["eml", "txt"])
    st.text_area("…or paste the thread", key="thread_text", height=160,
                 placeholder="From: …\nDate: …\nSubject: …\n\nbody\n\n----------\n\nFrom: …")

    st.subheader("2. Portal page")
    st.text_area("Paste the maintenance requests page (optional)", key="portal_text", height=120,
                 placeholder="Requested by You on 11/16/26\nMaintenance Request #48213-1\n"
                             "This request was completed on 12/08/2026")

    st.subheader("3. Photos")
    issue_ids = [i.id for i in state.ledger.issues] if state.ledger else []
    uploads = st.file_uploader("Upload photos", type=["jpg", "jpeg", "png"], accept_multiple_files=True)
    new_photos = []
    for n, up in enumerate(uploads or []):
        with st.container(border=True):
            st.caption(up.name)
            if issue_ids:
                issue = st.selectbox("Issue", issue_ids, key=f"tag_{n}")
            else:
                issue = st.text_input("Issue ID (build the ledger first to pick from a list)", key=f"tag_{n}")
            date = st.date_input("Date taken, if known (used only without camera EXIF)",
                                 value=None, key=f"date_{n}", format="YYYY-MM-DD")
        new_photos.append({"name": up.name, "data": up.getvalue(), "issue_id": issue.strip() if issue else "",
                           "user_date": date.isoformat() if date else None})
    if state.saved_photos:
        st.caption("Loaded photos: " + ", ".join(f"{p['name']} → {p['issue_id']}" for p in state.saved_photos))
    st.button("Add edge-case photos (corrupt, future-dated, too old)", on_click=add_edge_photos,
              width="stretch")

    if st.button("Build ledger", type="primary", width="stretch"):
        thread = state.thread_text
        if eml is not None:
            thread = eml.getvalue().decode("utf-8", errors="replace")
        untagged = [p["name"] for p in new_photos if not p["issue_id"]]
        if untagged:
            state.ledger, state.error = None, f"Tag each photo with an issue ID: {', '.join(untagged)}"
        else:
            build(thread, state.portal_text, state.saved_photos + new_photos)


# --- main --------------------------------------------------------------------
st.title("Renter Evidence Ledger")
st.caption("Tenant-side verifier: every row traced to an exact quote in an email or portal entry.")

provider = (os.getenv("LLM_PROVIDER") or "mock").lower()
if provider == "mock":
    st.info("Mock LLM: recorded responses. Only the sample data has a recording; "
            "set LLM_PROVIDER=groq and GROQ_API_KEY to run a hosted open-weights model on your own thread.", icon="ℹ️")
else:
    st.info(f"LLM provider: {provider}. Extraction calls a live model; status and dates are still computed by code.")

if state.error:
    st.error(state.error)
ledger = state.ledger
if ledger is None:
    if not state.error:
        st.write("Paste a thread and a portal page, or then click **Build ledger**. Or click **Load sample data** to see the sample.")
    st.stop()

if ledger.warnings:
    st.warning(f"{len(ledger.warnings)} photo warning(s). See the Verification tab.")

tab_ledger, tab_verify, tab_export = st.tabs(["Ledger", "Verification", "Downloads"])

with tab_ledger:
    counts = pd.Series([i.status for i in ledger.issues]).value_counts()
    st.markdown(" · ".join(f"{BADGE[s]} **{n}**" for s, n in counts.items()))

    rows = []
    for i in ledger.issues:
        types = sorted({i.report_source.source_type, *(c.source.source_type for c in i.claims),
                        *(f.source.source_type for f in i.tenant_followups)})
        rows.append({"Status": BADGE[i.status], "ID": i.id, "Title": i.title,
                     "Sources": " + ".join(types), "Days since report": i.days_since_report})
    st.caption(f"As of {ledger.as_of_date}. Click a row to open its packet.")
    event = st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                         on_select="rerun", selection_mode="single-row", key="ledger_table")
    clicked = event.selection.rows[0] if event.selection.rows else 0
    ids = [i.id for i in ledger.issues]
    pick = st.selectbox("Open packet for", ids, index=clicked, key=f"pick_{clicked}",
                        format_func=lambda x: f"{x}: {ledger.issues[ids.index(x)].title}")
    issue = ledger.issues[ids.index(pick)]
    with st.container(border=True):
        st.markdown("\n".join(issue_section(issue, ledger, level=3)))
        mine = [r for r in ledger.rejected if r.issue_id == issue.id]
        if mine:
            st.markdown("#### Excluded facts")
            for r in mine:
                st.markdown(f"- `{r.field}` citing `{r.message_id}`: rejected: {r.reason}")

with tab_verify:
    methods = pd.Series([c.method for c in ledger.checks]).value_counts()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Quotes verified", len(ledger.checks))
    c2.metric("Exact", int(methods.get("exact", 0)))
    c3.metric("Normalized / fuzzy", int(methods.get("normalized", 0) + methods.get("fuzzy", 0)))
    c4.metric("Rejected", len(ledger.rejected))

    st.subheader("Rejected")
    if ledger.rejected:
        st.dataframe(pd.DataFrame([
            {"Issue": r.issue_id, "Field": r.field, "Cited": r.message_id,
             "Result": f"rejected: {r.reason}", "Quote as extracted": r.quote}
            for r in ledger.rejected]), hide_index=True, width="stretch")
        st.caption("Rejected facts never reach the ledger, the rules, the packet or the email.")
    else:
        st.write("None.")

    st.subheader("Photo date warnings")
    if ledger.warnings:
        for w in ledger.warnings:
            st.warning(w)
    else:
        st.write("None.")
    photos = [e for i in ledger.issues for e in i.evidence]
    if photos:
        st.dataframe(pd.DataFrame([
            {"File": e.file, "Issue": e.issue_id, "Date": e.date, "Trust": TRUST_LABEL[e.date_trust],
             "Note": e.date_note or ""} for e in photos]), hide_index=True, width="stretch")

    st.subheader("Quotes verified")
    st.dataframe(pd.DataFrame([
        {"Issue": c.issue_id, "Field": c.field, "Source": f"{c.source_type} {c.message_id}",
         "Method": c.method, "Score": c.score} for c in ledger.checks]),
        hide_index=True, width="stretch")

with tab_export:
    packet = combined_packet(ledger)
    email = followup_email(ledger, PACKET_FILE)
    c1, c2 = st.columns(2)
    c1.download_button("Download dispute packet (.md)", packet, file_name=PACKET_FILE,
                       mime="text/markdown", type="primary", width="stretch")
    c2.download_button("Download follow-up email (.txt)", email or "No issues need a landlord response.\n",
                       file_name="followup_email.txt", mime="text/plain", width="stretch")
    st.caption("The email is a draft. Nothing is sent from this app.")
    with st.expander("Preview: dispute packet"):
        st.markdown(packet)
    with st.expander("Preview: follow-up email"):
        st.code(email or "No issues need a landlord response.", language=None)
