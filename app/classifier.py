"""Combine LLM output (when configured) with rule-based backfill and validation."""
import logging

from app import config, llm, rules
from app.models import Analysis, Email

log = logging.getLogger(__name__)


def _clean_str(value) -> str:
    return str(value).strip() if value else ""


def _from_llm(email: Email, base: Analysis) -> Analysis:
    """Validate LLM JSON; fall back to rule values for anything missing or invalid."""
    data = llm.analyze_email(email)
    a = Analysis(method="llm")
    a.category = data.get("category") if data.get("category") in config.CATEGORIES else base.category
    a.priority = data.get("priority") if data.get("priority") in config.PRIORITIES else base.priority
    try:
        a.confidence = max(0.0, min(1.0, float(data.get("confidence", 0))))
    except (TypeError, ValueError):
        a.confidence = 0.0
    a.name = _clean_str(data.get("name")) or base.name
    a.company = _clean_str(data.get("company")) or base.company
    a.country = _clean_str(data.get("country")) or base.country
    a.phone = _clean_str(data.get("phone")) or base.phone
    service = data.get("service_line")
    a.service_line = service if service in config.SERVICE_LINES else base.service_line
    a.budget_or_volume = _clean_str(data.get("budget_or_volume")) or base.budget_or_volume
    a.deadline = _clean_str(data.get("deadline")) or base.deadline
    a.summary = _clean_str(data.get("summary")) or email.subject
    a.reply_body = _clean_str(data.get("reply_body"))
    return a


def analyze(email: Email) -> Analysis:
    base = rules.analyze(email)
    result = base
    if llm.is_configured():
        try:
            result = _from_llm(email, base)
        except RuntimeError as exc:
            log.error("%s - using rules for %s", exc, email.source)
            base.review_reasons.append("LLM unavailable, rules used")
    _flag_for_review(result)
    return result


def _flag_for_review(a: Analysis) -> None:
    if a.confidence < config.CONFIDENCE_THRESHOLD:
        a.review_reasons.append(f"low confidence ({a.confidence:.2f})")
    if a.category in config.LEAD_CATEGORIES and a.service_line == "Unclear":
        a.review_reasons.append("service line unclear")
    a.needs_review = bool(a.review_reasons)
