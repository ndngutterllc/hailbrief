"""Send email over SMTP (works with Brevo's free SMTP relay or any SMTP host).

Settings come from environment variables (GitHub Actions secrets):
  SMTP_HOST, SMTP_PORT (default 587), SMTP_USER, SMTP_PASS, MAIL_FROM
"""
from __future__ import annotations

import os
import smtplib
import ssl
from email.message import EmailMessage


def build(to: str, subject: str, text: str, html: str, sender: str) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = to
    msg["Subject"] = subject
    msg["List-Unsubscribe"] = "<mailto:" + sender.split("<")[-1].rstrip(">") + "?subject=cancel>"
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    return msg


def send_all(messages: list[EmailMessage]) -> int:
    host = os.environ["SMTP_HOST"]
    port = int(os.environ.get("SMTP_PORT", "587"))
    ctx = ssl.create_default_context()
    sent = 0
    with smtplib.SMTP(host, port, timeout=60) as s:
        s.starttls(context=ctx)
        s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASS"])
        for m in messages:
            s.send_message(m)
            sent += 1
    return sent
