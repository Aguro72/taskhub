import email
from email.header import decode_header
from email.utils import parsedate_to_datetime
import imaplib
import os
from .models import ReceivedEmail

EMAIL_HANDLERS = []

def register_email_handler(func):
    EMAIL_HANDLERS.append(func)
    return func

def decode_mime_words(value):
    if not value:
        return ""
    parts = decode_header(value)
    return "".join(
        part.decode(enc or "utf-8", errors="replace") if isinstance(part, bytes) else part
        for part, enc in parts
    )

def extract_bodies(msg):
    text_body = ""
    html_body = ""
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            disposition = str(part.get("Content-Disposition", ""))
            if "attachment" in disposition:
                continue
            payload = part.get_payload(decode=True)
            if not payload:
                continue
            decoded = payload.decode(errors="replace")
            if content_type == "text/plain" and not text_body:
                text_body = decoded
            elif content_type == "text/html" and not html_body:
                html_body = decoded
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            decoded = payload.decode(errors="replace")
            if msg.get_content_type() == "text/html":
                html_body = decoded
            else:
                text_body = decoded
    return text_body, html_body

def sync_gmail_inbox(folder="INBOX", search_criteria="UNSEEN", limit=25):
    user = os.environ.get("GMAIL_USER")
    password = os.environ.get("GMAIL_APP_PASSWORD", "").replace(" ", "")

    mail = imaplib.IMAP4_SSL("imap.gmail.com", 993)
    mail.login(user, password)
    mail.select(folder)

    _, messages = mail.search(None, search_criteria)
    email_ids = messages[0].split()[-limit:]
    new_emails = []

    for eid in email_ids:
        _, msg_data = mail.fetch(eid, "(RFC822)")
        msg = email.message_from_bytes(msg_data[0][1])

        msg_id = msg.get("Message-ID") or f"imap-{eid.decode()}"
        if ReceivedEmail.objects.filter(message_id=msg_id).exists():
            continue

        subject = decode_mime_words(msg.get("Subject"))
        sender = decode_mime_words(msg.get("From"))
        date_str = msg.get("Date")
        email_date = parsedate_to_datetime(date_str) if date_str else None
        text_body, html_body = extract_bodies(msg)

        email_obj = ReceivedEmail.objects.create(
            message_id=msg_id,
            sender=sender,
            subject=subject,
            body_text=text_body,
            body_html=html_body,
            email_date=email_date,
        )

        for handler in EMAIL_HANDLERS:
            handler(email_obj)

        new_emails.append(email_obj)

    mail.logout()
    return new_emails

