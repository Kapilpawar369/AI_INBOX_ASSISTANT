"""Run with:  python -m unittest discover -s tests -v"""
import tempfile
import unittest
from pathlib import Path

from app import config, dedupe, drafts, pipeline, rules
from app.crm import CRM
from app.mail_reader import read_folder


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        config.WORKBOOK_PATH = self.tmp / "crm.xlsx"
        config.DRAFTS_DIR = self.tmp / "drafts"
        config.EMAIL_FOLDER = config.BASE_DIR / "data/sample_emails"
        config.MAIL_SOURCE = "folder"
        config.LLM_API_KEY = ""          # force offline rules mode

    def test_classification_of_samples(self):
        expected = {
            "01_new_inquiry_chatbot.eml": "new_inquiry", "05_quote_listings_data.eml": "quote_request",
            "08_client_followup_chatbot.eml": "existing_client_followup",
            "12_job_application_ananya.eml": "job_application", "14_vendor_seo.eml": "vendor_offer",
            "16_spam_lottery.eml": "spam",
        }
        for mail in read_folder(config.EMAIL_FOLDER):
            if mail.source in expected:
                self.assertEqual(rules.analyze(mail).category, expected[mail.source], mail.source)

    def test_full_run_dedupe_drafts_and_idempotency(self):
        results = pipeline.run()
        self.assertEqual(len(results), 18)
        crm = CRM(config.WORKBOOK_PATH)
        emails = [l["email"] for l in crm.data["Leads"]]
        self.assertEqual(len(emails), len(set(emails)))             # no duplicate contacts
        self.assertEqual(len(crm.data["Leads"]), 8)                 # 11 lead emails -> 8 unique leads
        self.assertEqual(len(crm.data["Drafts"]), 12)               # drafts only for genuine inquiries
        self.assertTrue(all(d["status"] == "Pending approval" for d in crm.data["Drafts"]))
        self.assertEqual(len(pipeline.run()), 0)                    # second run processes nothing

    def test_fuzzy_dedupe(self):
        leads = [{"name": "Priya Sharma", "company": "BrightPath Retail", "email": "priya.sharma@brightpath.in"}]
        hit = dedupe.find_match(leads, "priya.s@brightpath.in", "Priya Sharma", "BrightPath Retail")
        self.assertIsNotNone(hit)
        self.assertIsNone(dedupe.find_match(leads, "x@other.com", "Peter Jones", "Other Ltd"))

    def test_no_send_capability(self):
        for module in Path(config.BASE_DIR / "app").glob("*.py"):
            text = module.read_text()
            self.assertNotIn("smtplib", text)
            self.assertNotIn(".send_message(", text)

    def test_draft_edit_roundtrip_and_review_correction(self):
        pipeline.run()
        crm = CRM(config.WORKBOOK_PATH)
        draft = crm.data["Drafts"][0]
        path = drafts.resolve(draft["file"])
        drafts.save_body(path, "Edited reply text")
        self.assertEqual(drafts.read_body(path), "Edited reply text")
        flagged = [e for e in crm.data["Emails"] if e["needs_review"] == "YES"][0]
        self.assertTrue(crm.correct_email(flagged["message_id"], "job_application"))
        self.assertEqual(flagged["needs_review"], "corrected")


if __name__ == "__main__":
    unittest.main()
