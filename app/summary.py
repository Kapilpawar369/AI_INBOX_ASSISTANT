"""Daily summary: new leads, pending replies, items needing attention."""
from collections import Counter
from datetime import date

from app import config
from app.crm import CRM


def build(day: date = None) -> str:
    day = day or date.today()
    crm = CRM(config.WORKBOOK_PATH)
    stamp = day.isoformat()
    todays = [e for e in crm.data["Emails"] if str(e["processed_at"]).startswith(stamp)]
    new_ids = {e["lead_id"] for e in todays if str(e["action"]).startswith("lead created")}
    leads = {l["lead_id"]: l for l in crm.data["Leads"]}
    new_leads = [leads[i] for i in sorted(new_ids) if i in leads]
    updated = [e for e in todays if str(e["action"]).startswith(("lead updated", "linked"))]
    pending = [d for d in crm.data["Drafts"] if d["status"] == "Pending approval"]
    attention = [e for e in todays if e["needs_review"] == "YES" or
                 (e["priority"] == "high" and e["category"] != "spam")]
    counts = Counter(e["category"] for e in todays)

    out = [f"# Daily Sales Inbox Summary - {stamp}", "",
           f"Emails processed today: **{len(todays)}**  |  New leads: **{len(new_leads)}**  |  "
           f"Replies pending approval: **{len(pending)}**", "",
           "## Emails by category"]
    out += [f"- {cat}: {n}" for cat, n in counts.most_common()] or ["- none"]
    out += ["", "## New leads"]
    out += [f"- {l['lead_id']} | {l['name']} ({l['company'] or 'n/a'}) | {l['service_line']} | "
            f"priority {l['priority']} | deadline {l['deadline'] or '-'}" for l in new_leads] or ["- none"]
    out += ["", "## Existing leads updated / client follow-ups"]
    out += [f"- {e['from_email']} | {e['subject']} | {e['action']}" for e in updated] or ["- none"]
    out += ["", "## Pending replies (drafts awaiting approval)"]
    out += [f"- {d['draft_id']} | to {d['to']} | {d['subject']} | {d['file']}" for d in pending] or ["- none"]
    out += ["", "## Needs attention (high priority or flagged for review)"]
    out += [f"- [{e['priority'].upper()}] {e['from_email']} | {e['subject']} | {e['category']} | "
            f"{e['review_reasons'] or 'high priority'}" for e in attention] or ["- none"]
    text = "\n".join(out) + "\n"
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (config.OUTPUT_DIR / f"daily_summary_{stamp}.md").write_text(text, encoding="utf-8")
    return text
