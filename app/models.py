"""Plain data containers shared by all modules."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Email:
    message_id: str
    sender_name: str
    sender_email: str
    subject: str
    body: str
    received: Optional[datetime] = None
    source: str = ""


@dataclass
class Analysis:
    category: str = "new_inquiry"
    priority: str = "medium"
    confidence: float = 0.0
    name: str = ""
    company: str = ""
    country: str = ""
    phone: str = ""
    service_line: str = "Unclear"
    budget_or_volume: str = ""
    deadline: str = ""
    summary: str = ""
    reply_body: str = ""
    method: str = "rules"          # "llm" or "rules"
    needs_review: bool = False
    review_reasons: list = field(default_factory=list)
