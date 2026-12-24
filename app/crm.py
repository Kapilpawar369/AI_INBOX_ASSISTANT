"""Excel-backed CRM: Leads, Emails (processing log) and Drafts sheets."""
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

from app import dedupe
from app.models import Analysis, Email

SHEETS = {
    "Leads": ["lead_id", "name", "company", "email", "phone", "country", "service_line",
              "budget_or_volume", "deadline", "category", "priority", "first_seen",
              "last_contact", "interaction_count", "last_subject"],
    "Emails": ["message_id", "received", "from_email", "subject", "category", "priority",
               "confidence", "method", "needs_review", "review_reasons", "lead_id", "action",
               "processed_at"],
    "Drafts": ["draft_id", "message_id", "to", "subject", "file", "status", "created_at"],
}
PRIORITY_RANK = {"low": 0, "medium": 1, "high": 2}


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class CRM:
    def __init__(self, path: Path):
        self.path = path
        self.data = {name: [] for name in SHEETS}
        if path.exists():
            self._load()

    # ---- persistence -------------------------------------------------
    def _load(self) -> None:
        wb = load_workbook(self.path)
        for name, cols in SHEETS.items():
            if name in wb.sheetnames:
                rows = wb[name].iter_rows(min_row=2, values_only=True)
                self.data[name] = [dict(zip(cols, ["" if v is None else v for v in r])) for r in rows if any(r)]

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        wb = Workbook()
        wb.remove(wb.active)
        for name, cols in SHEETS.items():
            ws = wb.create_sheet(name)
            ws.append(cols)
            for cell in ws[1]:
                cell.font = Font(bold=True)
            for row in self.data[name]:
                ws.append([row.get(c, "") for c in cols])
            for i, col in enumerate(cols, start=1):
                ws.column_dimensions[ws.cell(1, i).column_letter].width = max(14, min(40, len(col) + 6))
            ws.freeze_panes = "A2"
        wb.save(self.path)

    # ---- queries -----------------------------------------------------
    def is_processed(self, message_id: str) -> bool:
        return any(r["message_id"] == message_id for r in self.data["Emails"])

    # ---- leads -------------------------------------------------------
    def upsert_lead(self, email: Email, a: Analysis) -> tuple:
        """Create a lead or merge into an existing one. Returns (lead_id, action)."""
        received = (email.received or datetime.now()).date().isoformat()
        match = dedupe.find_match(self.data["Leads"], email.sender_email, a.name, a.company)
        if match:
            lead, reason = match
            self._merge(lead, email, a, received)
            return lead["lead_id"], f"lead updated ({reason})"
        lead = {
            "lead_id": f"L{len(self.data['Leads']) + 1:04d}",
            "name": a.name, "company": a.company, "email": email.sender_email,
            "phone": a.phone, "country": a.country, "service_line": a.service_line,
            "budget_or_volume": a.budget_or_volume, "deadline": a.deadline,
            "category": a.category, "priority": a.priority,
            "first_seen": received, "last_contact": received,
            "interaction_count": 1, "last_subject": email.subject,
        }
        self.data["Leads"].append(lead)
        return lead["lead_id"], "lead created"

    def touch_lead(self, email: Email, a: Analysis) -> tuple:
        """Existing-client follow-up: link to a known lead if there is one, never create."""
        match = dedupe.find_match(self.data["Leads"], email.sender_email, a.name, a.company)
        if not match:
            return "", "logged (sender not in leads)"
        lead, reason = match
        received = (email.received or datetime.now()).date().isoformat()
        lead["last_contact"], lead["last_subject"] = received, email.subject
        lead["interaction_count"] = int(lead["interaction_count"] or 0) + 1
        return lead["lead_id"], f"linked to existing lead ({reason})"

    @staticmethod
    def _merge(lead: dict, email: Email, a: Analysis, received: str) -> None:
        for field, value in (("name", a.name), ("company", a.company), ("phone", a.phone),
                             ("country", a.country), ("budget_or_volume", a.budget_or_volume),
                             ("deadline", a.deadline)):
            if value and not lead[field]:
                lead[field] = value
        if a.service_line != "Unclear":
            lead["service_line"] = a.service_line
        if PRIORITY_RANK[a.priority] > PRIORITY_RANK.get(lead["priority"], 0):
            lead["priority"] = a.priority
        lead["category"] = a.category
        lead["last_contact"], lead["last_subject"] = received, email.subject
        lead["interaction_count"] = int(lead["interaction_count"] or 0) + 1

    # ---- emails log --------------------------------------------------
    def log_email(self, email: Email, a: Analysis, lead_id: str, action: str) -> None:
        self.data["Emails"].append({
            "message_id": email.message_id,
            "received": email.received.isoformat(timespec="minutes") if email.received else "",
            "from_email": email.sender_email, "subject": email.subject,
            "category": a.category, "priority": a.priority,
            "confidence": round(a.confidence, 2), "method": a.method,
            "needs_review": "YES" if a.needs_review else "no",
            "review_reasons": "; ".join(a.review_reasons),
            "lead_id": lead_id, "action": action, "processed_at": _now(),
        })

    # ---- drafts ------------------------------------------------------
    def add_draft(self, message_id: str, to: str, subject: str, file: str) -> str:
        draft_id = f"D{len(self.data['Drafts']) + 1:04d}"
        self.data["Drafts"].append({
            "draft_id": draft_id, "message_id": message_id, "to": to, "subject": subject,
            "file": file, "status": "Pending approval", "created_at": _now(),
        })
        return draft_id

    def set_draft_status(self, draft_id: str, status: str) -> bool:
        for d in self.data["Drafts"]:
            if d["draft_id"].lower() == draft_id.lower():
                d["status"] = status
                return True
        return False

    # ---- human review ------------------------------------------------
    def correct_email(self, message_id: str, new_category: str) -> bool:
        """Reviewer fixes a category. The change is logged on the email row."""
        for row in self.data["Emails"]:
            if row["message_id"] == message_id:
                old = row["category"]
                row["category"] = new_category
                row["needs_review"] = "corrected"
                row["review_reasons"] = f"{row['review_reasons']}; corrected by reviewer: {old} -> {new_category}".strip("; ")
                return True
        return False
