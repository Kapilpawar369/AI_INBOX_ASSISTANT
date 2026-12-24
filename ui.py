"""Review screen.  Run with:  streamlit run ui.py
Reuses the same modules as the CLI. Nothing here can send an email."""
from pathlib import Path

import pandas as pd
import streamlit as st

from app import classifier, config, drafts, pipeline, summary
from app.crm import CRM
from app.mail_reader import read_folder

st.set_page_config(page_title="AI Inbox Assistant", page_icon="📧", layout="wide")

PRIORITY_ICON = {"high": "🔴 high", "medium": "🟠 medium", "low": "🟢 low"}
STATUS_PENDING, STATUS_APPROVED, STATUS_REJECTED = "Pending approval", "Approved - send manually", "Rejected"


def originals() -> dict:
    """Original emails by Message-ID, so a reviewer can read them beside the draft."""
    if config.MAIL_SOURCE != "folder":
        return {}
    return {m.message_id: m for m in read_folder(config.EMAIL_FOLDER)}


def table(rows: list, columns: list) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=columns)
    if "priority" in df:
        df["priority"] = df["priority"].map(lambda p: PRIORITY_ICON.get(p, p))
    return df


# ---------------------------------------------------------------- sidebar
mode = "AI model" if classifier.llm.is_configured() else "Offline rules"
with st.sidebar:
    st.title("📧 Inbox Assistant")
    st.caption(f"Mail source: **{config.MAIL_SOURCE}**  \nAnalysis mode: **{mode}**")
    if st.button("▶ Process new emails", type="primary", use_container_width=True):
        with st.spinner("Reading and analysing emails..."):
            st.session_state["last_run"] = len(pipeline.run())
            summary.build()
    if st.button("🗑 Reset demo data", use_container_width=True):
        for path in config.OUTPUT_DIR.glob("**/*"):
            if path.is_file():
                path.unlink()
        st.session_state["last_run"] = None
        st.rerun()
    if st.session_state.get("last_run") is not None:
        st.success(f"Last run: {st.session_state['last_run']} new email(s) processed")
    st.info("Drafts are never sent. Approving only marks a draft so a person can send it from their own mail client.")

crm = CRM(config.WORKBOOK_PATH)
emails, leads, draft_rows = crm.data["Emails"], crm.data["Leads"], crm.data["Drafts"]

st.title("AI Inbox Assistant for Sales Inquiries")
if not emails:
    st.info("No emails processed yet. Click **Process new emails** in the sidebar.")
    st.stop()

pending = [d for d in draft_rows if d["status"] == STATUS_PENDING]
to_review = [e for e in emails if e["needs_review"] == "YES"]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Emails processed", len(emails))
c2.metric("Leads", len(leads))
c3.metric("Drafts awaiting approval", len(pending))
c4.metric("Need review", len(to_review))

tab_inbox, tab_leads, tab_drafts, tab_review, tab_summary = st.tabs(
    ["📥 Inbox", "👥 Leads", f"✍️ Draft approvals ({len(pending)})", f"⚠️ Needs review ({len(to_review)})", "📊 Daily summary"])

# ---------------------------------------------------------------- inbox
with tab_inbox:
    cats = st.multiselect("Filter by category", config.CATEGORIES)
    rows = [e for e in emails if not cats or e["category"] in cats]
    st.dataframe(table(rows, ["from_email", "subject", "category", "priority", "confidence",
                              "needs_review", "action"]), use_container_width=True, hide_index=True)

# ---------------------------------------------------------------- leads
with tab_leads:
    f1, f2, f3 = st.columns(3)
    services = f1.multiselect("Service line", config.SERVICE_LINES + ["Unclear"])
    prios = f2.multiselect("Priority", config.PRIORITIES)
    search = f3.text_input("Search name / company / email")
    shown = [l for l in leads
             if (not services or l["service_line"] in services)
             and (not prios or l["priority"] in prios)
             and (not search or search.lower() in f"{l['name']} {l['company']} {l['email']}".lower())]
    st.dataframe(table(shown, ["lead_id", "name", "company", "email", "phone", "country", "service_line",
                               "budget_or_volume", "deadline", "priority", "interaction_count", "last_contact"]),
                 use_container_width=True, hide_index=True)
    if config.WORKBOOK_PATH.exists():
        st.download_button("⬇ Download CRM (Excel)", config.WORKBOOK_PATH.read_bytes(),
                           file_name="crm.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# ---------------------------------------------------------------- drafts
with tab_drafts:
    sources = originals()
    if not pending:
        st.success("No drafts waiting for approval.")
    for d in pending:
        path = drafts.resolve(d["file"])
        with st.expander(f"{d['draft_id']}  →  {d['to']}   |   {d['subject']}"):
            left, right = st.columns(2)
            original = sources.get(d["message_id"])
            left.markdown("**Original email**")
            left.text(original.body if original else "(original not available for IMAP source)")
            right.markdown("**Reply draft (editable)**")
            text = right.text_area("Reply text", drafts.read_body(path), height=260,
                                   key=f"body_{d['draft_id']}", label_visibility="collapsed")
            b1, b2, b3 = right.columns(3)
            if b1.button("💾 Save edit", key=f"save_{d['draft_id']}"):
                drafts.save_body(path, text)
                st.toast("Draft saved")
            if b2.button("✅ Approve", key=f"ok_{d['draft_id']}"):
                drafts.save_body(path, text)
                crm.set_draft_status(d["draft_id"], STATUS_APPROVED)
                crm.save()
                st.rerun()
            if b3.button("❌ Reject", key=f"no_{d['draft_id']}"):
                crm.set_draft_status(d["draft_id"], STATUS_REJECTED)
                crm.save()
                st.rerun()
    done = [d for d in draft_rows if d["status"] != STATUS_PENDING]
    if done:
        st.markdown("#### Already decided")
        st.dataframe(table(done, ["draft_id", "to", "subject", "status"]), use_container_width=True, hide_index=True)

# ---------------------------------------------------------------- review
with tab_review:
    if not to_review:
        st.success("Nothing flagged. All classifications were confident.")
    for e in to_review:
        with st.container(border=True):
            st.markdown(f"**{e['subject']}**  \nFrom {e['from_email']}  |  Model said: `{e['category']}` "
                        f"(confidence {e['confidence']})  \nReason: {e['review_reasons']}")
            choice = st.selectbox("Correct category", config.CATEGORIES,
                                  index=config.CATEGORIES.index(e["category"]), key=f"cat_{e['message_id']}")
            if st.button("Save correction", key=f"fix_{e['message_id']}"):
                crm.correct_email(e["message_id"], choice)
                crm.save()
                st.rerun()

# ---------------------------------------------------------------- summary
with tab_summary:
    st.markdown(summary.build())
