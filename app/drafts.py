"""Create reply drafts as .eml files. This module has NO send capability by design."""
import re
from email import message_from_bytes, policy
from email.message import EmailMessage
from pathlib import Path

from app import config
from app.models import Analysis, Email


def _first_name(name: str) -> str:
    return (name.split() or ["there"])[0]


def _template(email: Email, a: Analysis) -> str:
    greeting = f"Dear {_first_name(a.name)},"
    sign = f"Warm regards,\n{config.SENDER_NAME}"
    if a.category == "existing_client_followup":
        return (f"{greeting}\n\nThank you for your message. I have shared it with your account "
                f"manager, who will review it and respond within one business day.\n\n{sign}")
    topic = a.service_line if a.service_line != "Unclear" else "your requirements"
    extra = f" We have noted your timeline ({a.deadline})." if a.deadline else ""
    ask = ("Could you share the scope, expected volume and timeline so we can prepare an accurate quote?"
           if a.category == "quote_request"
           else "Could you tell us a little more about your goals so we can suggest the right approach?")
    return (f"{greeting}\n\nThank you for contacting {config.COMPANY_NAME} about {topic}.{extra} "
            f"{ask}\n\nA member of our team will get back to you within one business day.\n\n{sign}")


def create_draft(email: Email, a: Analysis, folder: Path = None) -> Path:
    folder = folder or config.DRAFTS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    msg = EmailMessage()
    msg["From"] = f"{config.SENDER_NAME} <sales@example.com>"
    msg["To"] = email.sender_email
    msg["Subject"] = email.subject if email.subject.lower().startswith("re:") else f"Re: {email.subject}"
    msg["In-Reply-To"] = f"<{email.message_id}>"
    msg["X-Draft-Status"] = "pending-approval"
    msg.set_content(a.reply_body or _template(email, a))
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", email.source.rsplit(".", 1)[0])[:60]
    path = folder / f"draft_{safe}.eml"
    path.write_bytes(bytes(msg))
    return path


def resolve(file: str) -> Path:
    """Draft paths are stored relative to the project folder when possible."""
    path = Path(file)
    return path if path.is_absolute() else config.BASE_DIR / path


def read_body(path: Path) -> str:
    msg = message_from_bytes(path.read_bytes(), policy=policy.default)
    part = msg.get_body(preferencelist=("plain",))
    return part.get_content().strip() if part else ""


def save_body(path: Path, text: str) -> None:
    """Replace the draft text (used when a reviewer edits a draft). Still a file, never sent."""
    msg = message_from_bytes(path.read_bytes(), policy=policy.default)
    msg.clear_content()
    msg.set_content(text.strip() + "\n")
    path.write_bytes(bytes(msg))
