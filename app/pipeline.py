"""Orchestrates one run: read -> analyse -> CRM -> draft -> log."""
import logging

from app import classifier, config, drafts
from app.crm import CRM
from app.mail_reader import read_emails

log = logging.getLogger(__name__)


def run() -> list:
    crm = CRM(config.WORKBOOK_PATH)
    results = []
    for email in read_emails():
        if crm.is_processed(email.message_id):
            log.info("Skipping already processed: %s", email.source)
            continue
        a = classifier.analyze(email)

        lead_id, action = "", "logged only"
        if a.category in config.LEAD_CATEGORIES:
            lead_id, action = crm.upsert_lead(email, a)
        elif a.category == "existing_client_followup":
            lead_id, action = crm.touch_lead(email, a)

        if a.category in config.DRAFT_CATEGORIES:
            path = drafts.create_draft(email, a)
            shown = path.relative_to(config.BASE_DIR) if path.is_relative_to(config.BASE_DIR) else path
            draft_id = crm.add_draft(email.message_id, email.sender_email, f"Re: {email.subject}", str(shown))
            action += f"; draft {draft_id}"

        crm.log_email(email, a, lead_id, action)
        results.append((email, a, lead_id, action))
    crm.save()
    return results
