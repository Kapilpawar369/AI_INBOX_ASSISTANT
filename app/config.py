"""Central configuration and constants."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"
DRAFTS_DIR = OUTPUT_DIR / "drafts"
WORKBOOK_PATH = OUTPUT_DIR / "crm.xlsx"

MAIL_SOURCE = os.getenv("MAIL_SOURCE", "folder")
EMAIL_FOLDER = BASE_DIR / os.getenv("EMAIL_FOLDER", "data/sample_emails")
IMAP_HOST = os.getenv("IMAP_HOST", "imap.gmail.com")
IMAP_USER = os.getenv("IMAP_USER", "")
IMAP_PASSWORD = os.getenv("IMAP_PASSWORD", "")

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")

COMPANY_NAME = os.getenv("COMPANY_NAME", "Eminenture")
SENDER_NAME = os.getenv("SENDER_NAME", "Eminenture Sales Team")
CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.70"))

CATEGORIES = [
    "new_inquiry",
    "quote_request",
    "existing_client_followup",
    "job_application",
    "vendor_offer",
    "spam",
]
# Categories that get a reply draft (genuine business inquiries only).
DRAFT_CATEGORIES = {"new_inquiry", "quote_request", "existing_client_followup"}
# Categories that create or update a lead record.
LEAD_CATEGORIES = {"new_inquiry", "quote_request"}

PRIORITIES = ["high", "medium", "low"]

SERVICE_LINES = [
    "Intelligent Business Services",
    "AI Strategy & Transformation Consulting",
    "Data Engineering & Analytics",
    "Generative & Agentic AI Solutions",
    "Digital & Technology Engineering",
    "AI Data, Research & Intelligence Services",
]
