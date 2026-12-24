"""Read emails from a folder of .eml files or from a test IMAP mailbox."""
import email
import imaplib
import logging
from email import policy
from email.utils import parseaddr, parsedate_to_datetime
from pathlib import Path
from typing import Iterator

from app import config
from app.models import Email

log = logging.getLogger(__name__)


def _to_model(msg, source: str) -> Email:
    name, addr = parseaddr(str(msg.get("From", "")))
    body_part = msg.get_body(preferencelist=("plain", "html"))
    body = body_part.get_content() if body_part else ""
    try:
        received = parsedate_to_datetime(str(msg.get("Date")))
    except (TypeError, ValueError):
        received = None
    return Email(
        message_id=str(msg.get("Message-ID") or source).strip("<> "),
        sender_name=name.strip(),
        sender_email=addr.strip().lower(),
        subject=str(msg.get("Subject", "(no subject)")).strip(),
        body=body.strip(),
        received=received,
        source=source,
    )


def read_folder(folder: Path) -> Iterator[Email]:
    for path in sorted(folder.glob("*.eml")):
        with open(path, "rb") as fh:
            msg = email.message_from_binary_file(fh, policy=policy.default)
        yield _to_model(msg, path.name)


def read_imap() -> Iterator[Email]:
    """Fetch UNSEEN mails from a TEST mailbox. BODY.PEEK keeps them unread."""
    if not (config.IMAP_USER and config.IMAP_PASSWORD):
        raise RuntimeError("IMAP_USER / IMAP_PASSWORD are not set in .env")
    with imaplib.IMAP4_SSL(config.IMAP_HOST) as box:
        box.login(config.IMAP_USER, config.IMAP_PASSWORD)
        box.select("INBOX", readonly=True)
        _, data = box.search(None, "UNSEEN")
        for num in data[0].split():
            _, parts = box.fetch(num, "(BODY.PEEK[])")
            msg = email.message_from_bytes(parts[0][1], policy=policy.default)
            yield _to_model(msg, f"imap:{num.decode()}")


def read_emails() -> Iterator[Email]:
    if config.MAIL_SOURCE == "imap":
        return read_imap()
    return read_folder(config.EMAIL_FOLDER)
