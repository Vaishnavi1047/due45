"""Sends messages to the outside world.

WHY A SEPARATE FILE: the rest of the app only calls deliver(). Whether that means
WhatsApp, email or "just record it" is decided here and nowhere else.
In demo mode NOTHING leaves your computer; the message is only stored.
"""
import smtplib
from email.message import EmailMessage

import httpx

from . import config


def deliver(channel: str, buyer, message: str) -> tuple[str, str]:
    """Returns (status, note)."""
    if config.DEMO_MODE:
        return "sent", "Demo: recorded here, not actually sent"
    results = []
    for one in channel.split("+"):
        try:
            _whatsapp(buyer.phone, message) if one == "whatsapp" else _email(buyer.email, message)
            results.append((True, f"{one}: sent"))
        except Exception as problem:             # one broken channel must not stop the others
            results.append((False, f"{one}: {type(problem).__name__}: {problem}"[:200]))
    ok = any(r[0] for r in results)
    return ("sent" if ok else "failed"), "; ".join(r[1] for r in results)


def _whatsapp(phone: str, message: str):
    """WhatsApp Cloud API. A business may only START a chat with a template that Meta
    approved, so create one called 'dues45_followup' whose body is a single {{1}}-style value."""
    if not (config.WHATSAPP_TOKEN and config.WHATSAPP_PHONE_ID and phone):
        raise ValueError("WhatsApp is not set up or the buyer has no phone number")
    url = f"https://graph.facebook.com/{config.WHATSAPP_API_VERSION}/{config.WHATSAPP_PHONE_ID}/messages"
    reply = httpx.post(url, timeout=15, headers={"Authorization": f"Bearer {config.WHATSAPP_TOKEN}"}, json={
        "messaging_product": "whatsapp",
        "to": "".join(ch for ch in phone if ch.isdigit()),
        "type": "template",
        "template": {
            "name": "dues45_followup", "language": {"code": "en"},
            # template values may not contain line breaks
            "components": [{"type": "body", "parameters": [{"type": "text", "text": " ".join(message.split())}]}],
        },
    })
    reply.raise_for_status()


def _email(address: str, message: str):
    if not (config.SMTP_HOST and address):
        raise ValueError("Email is not set up or the buyer has no email address")
    mail = EmailMessage()
    mail["Subject"], mail["From"], mail["To"] = "Your invoice", config.SMTP_USER, address
    mail.set_content(message)
    with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=15) as server:
        server.starttls()
        server.login(config.SMTP_USER, config.SMTP_PASSWORD)
        server.send_message(mail)
