"""Rule-based analysis: used as the offline fallback and to backfill LLM output."""
import re
from email.utils import parseaddr

from app import config
from app.models import Analysis, Email

FREE_MAIL = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "proton.me", "icloud.com"}

KEYWORDS = {
    "spam": ["you have won", "lottery", "claim your prize", "verify your password",
             "account has been suspended", "bitcoin", "crypto giveaway", "wire transfer", "click here to verify"],
    "job_application": ["resume", "curriculum vitae", "my cv", "cv attached", "job application",
                        "applying for", "apply for the", "internship", "open position"],
    "existing_client_followup": ["existing client", "following up on", "as discussed", "our ongoing",
                                 "our contract", "previous project", "status update", "our last call",
                                 "our current project"],
    "vendor_offer": ["our services", "we offer", "we specialise", "we specialize", "partnership opportunity",
                     "special discount", "white-label", "we can help you grow", "seo package", "our team provides"],
    "quote_request": ["quote", "quotation", "pricing", "price list", "proposal", "estimate", "how much", "cost of"],
    "new_inquiry": ["interested in", "inquiry", "enquiry", "looking for", "would like to know",
                    "can you help", "your services", "explore", "demo", "learn more"],
}
CHECK_ORDER = ["spam", "job_application", "existing_client_followup", "vendor_offer",
               "quote_request", "new_inquiry"]

SERVICE_KEYWORDS = {
    "Intelligent Business Services": ["business process", "bpo", "back-office", "back office", "data entry",
                                      "document processing", "invoice processing"],
    "AI Strategy & Transformation Consulting": ["ai strategy", "roadmap", "transformation", "ai readiness",
                                                "consulting"],
    "Data Engineering & Analytics": ["data pipeline", "data engineering", "analytics", "dashboard",
                                     "data warehouse", "etl", "power bi"],
    "Generative & Agentic AI Solutions": ["chatbot", "generative", "gen ai", "llm", "ai agent", "agentic",
                                          "copilot", "rag "],
    "Digital & Technology Engineering": ["website", "web app", "mobile app", "software development",
                                         "cloud migration", "erp", "portal"],
    "AI Data, Research & Intelligence Services": ["data collection", "lead list", "business listings",
                                                  "market research", "data annotation", "labelling",
                                                  "labeling", "b2b data", "data enrichment"],
}

PHONE_PREFIX_COUNTRY = {"+971": "UAE", "+91": "India", "+44": "United Kingdom", "+61": "Australia",
                        "+49": "Germany", "+65": "Singapore", "+33": "France", "+1": "United States"}
COUNTRY_NAMES = {"india": "India", "united kingdom": "United Kingdom", "uk": "United Kingdom",
                 "usa": "United States", "united states": "United States", "uae": "UAE", "dubai": "UAE",
                 "australia": "Australia", "germany": "Germany", "singapore": "Singapore",
                 "canada": "Canada", "france": "France"}

PHONE_RE = re.compile(r"(\+\d[\d\s\-().]{8,}\d)")
MONEY = r"(?:USD|INR|Rs\.?|₹|\$|£|€)\s?[\d,.]+\s?(?:k|K|lakhs?|million|M)?"
BUDGET_RES = [
    re.compile(r"(?:budget|approx\.?|around|up to)[^.\n]{0,40}?(" + MONEY + ")", re.I),
    re.compile(r"([\d,]{3,}\s+(?:\w+\s+){0,2}(?:records|listings|documents|pages|invoices|leads|images))", re.I),
]
DEADLINE_RE = re.compile(
    r"(?i:deadline(?: is| of)?|by|before|within|no later than)\s+"
    r"(\d{1,2}(?:st|nd|rd|th)?\s+[A-Z][a-z]+(?:\s+\d{4})?"
    r"|[A-Z][a-z]+\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?"
    r"|\d+\s+(?:days|weeks|months)|end of [A-Za-z]+|next [A-Za-z]+)")


def _text(email: Email) -> str:
    return f"{email.subject}\n{email.body}".lower()


def classify(email: Email):
    text = _text(email)
    for cat in CHECK_ORDER:
        if any(k in text for k in KEYWORDS[cat]):
            return cat, 0.85
    return "new_inquiry", 0.40   # nothing matched: low confidence, goes to review


def match_service(text: str) -> str:
    scores = {s: sum(k in text for k in kws) for s, kws in SERVICE_KEYWORDS.items()}
    best, score = max(scores.items(), key=lambda kv: kv[1])
    return best if score else "Unclear"


def find_phone(body: str) -> str:
    m = PHONE_RE.search(body)
    if m and len(re.sub(r"\D", "", m.group(1))) >= 9:
        return re.sub(r"\s+", " ", m.group(1)).strip()
    return ""


def find_country(body: str, phone: str) -> str:
    for prefix in sorted(PHONE_PREFIX_COUNTRY, key=len, reverse=True):
        if phone.startswith(prefix):
            return PHONE_PREFIX_COUNTRY[prefix]
    for key, value in COUNTRY_NAMES.items():
        if re.search(rf"\b{re.escape(key)}\b", body, re.I):
            return value
    return ""


CLOSING_RE = re.compile(r"^(best|kind|warm|regards|thanks|thank you|sincerely|cheers|yours)", re.I)


def find_company(email: Email) -> str:
    all_lines = [l.strip() for l in email.body.splitlines() if l.strip()]
    closing = [i for i, l in enumerate(all_lines) if CLOSING_RE.match(l)]
    lines = all_lines[closing[-1] + 1:] if closing else all_lines[-4:]
    for line in lines:
        if line.lower().startswith("company:"):
            return line.split(":", 1)[1].strip()
    for line in lines:
        if "@" in line or re.search(r"\d{4,}", line):
            continue
        for sep in (", ", " at "):
            if sep in line and len(line) < 70:
                return line.rsplit(sep, 1)[1].strip()
    domain = email.sender_email.split("@")[-1]
    if domain and domain not in FREE_MAIL:
        return domain.split(".")[0].title()
    return ""


def find_name(email: Email) -> str:
    if email.sender_name:
        return email.sender_name
    local = parseaddr(email.sender_email)[1].split("@")[0]
    return re.sub(r"[._\-]+", " ", local).title()


def find_budget(body: str) -> str:
    found = []
    for rx in BUDGET_RES:
        m = rx.search(body)
        if m:
            found.append(m.group(1).strip().rstrip(".,"))
    return "; ".join(found)


def find_deadline(body: str) -> str:
    m = DEADLINE_RE.search(body)
    return m.group(1).strip() if m else ""


def priority_for(category: str, text: str, budget: str, deadline: str) -> str:
    if category in ("spam", "vendor_offer", "job_application"):
        return "low"
    urgent = any(w in text for w in ("urgent", "asap", "immediately", "complaint", "escalat"))
    if urgent or (category == "quote_request" and (budget or deadline)):
        return "high"
    return "medium"


def analyze(email: Email) -> Analysis:
    text = _text(email)
    category, confidence = classify(email)
    phone = find_phone(email.body)
    budget, deadline = find_budget(email.body), find_deadline(email.body)
    return Analysis(
        category=category,
        priority=priority_for(category, text, budget, deadline),
        confidence=confidence,
        name=find_name(email),
        company=find_company(email),
        country=find_country(email.body, phone),
        phone=phone,
        service_line=match_service(text),
        budget_or_volume=budget,
        deadline=deadline,
        summary=email.subject,
        method="rules",
    )
