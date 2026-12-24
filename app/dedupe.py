"""Duplicate-contact detection: exact email first, then fuzzy name + company."""
import re
from difflib import SequenceMatcher
from typing import Optional

from app.rules import FREE_MAIL


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", (text or "").lower()).strip()


def _ratio(a: str, b: str) -> float:
    return SequenceMatcher(None, _norm(a), _norm(b)).ratio()


def _domain(email: str) -> str:
    return email.split("@")[-1].lower()


def find_match(leads: list, email: str, name: str, company: str) -> Optional[tuple]:
    """Return (lead_row, reason) for the first matching existing lead, else None."""
    for lead in leads:
        if lead["email"].lower() == email.lower():
            return lead, "exact email match"
    for lead in leads:
        name_score = _ratio(lead["name"], name)
        if name_score < 0.85:
            continue
        company_score = _ratio(lead["company"], company) if lead["company"] and company else 0.0
        same_domain = _domain(lead["email"]) == _domain(email) and _domain(email) not in FREE_MAIL
        if company_score >= 0.80 or same_domain:
            return lead, f"fuzzy match (name {name_score:.2f}, company {company_score:.2f})"
    return None
