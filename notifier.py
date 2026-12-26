"""Optional email notification. Does nothing unless SMTP settings are present."""
import logging
import os
import smtplib
import threading
from email.message import EmailMessage


def is_configured():
    return all(os.getenv(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD"))


def _send(to, name):
    try:
        msg = EmailMessage()
        msg["Subject"] = "Attendance marked"
        msg["From"] = os.environ["SMTP_USER"]
        msg["To"] = to
        msg.set_content(f"Hi {name},\n\nYour attendance has been recorded.\n")
        with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=15) as s:
            s.starttls()
            s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            s.send_message(msg)
    except Exception:
        logging.exception("Could not send attendance email")


def notify(person):
    """Send in the background so the camera does not freeze."""
    if is_configured() and person.get("email"):
        threading.Thread(target=_send, args=(person["email"], person["name"])).start()
