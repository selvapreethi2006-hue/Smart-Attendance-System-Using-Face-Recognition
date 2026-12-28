"""Optional email notification. Does nothing unless SMTP settings are present."""
import logging
import os
import smtplib
import threading
from email.message import EmailMessage


def is_configured():
    return all(os.getenv(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD"))


def send(to, subject, body):
    """Send one email now. Return True if it was accepted."""
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = os.environ["SMTP_USER"]
        msg["To"] = to
        msg.set_content(body)
        with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=15) as s:
            s.starttls()
            s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            s.send_message(msg)
        return True
    except Exception:
        logging.exception("Could not send email")
        return False


def _background(to, subject, body):
    """Send without freezing the camera or the page."""
    if is_configured() and to:
        threading.Thread(target=send, args=(to, subject, body)).start()


def notify(person):
    _background(person.get("email"), "Attendance marked",
                f"Hi {person['name']},\n\nYour attendance has been recorded.\n")


def welcome(name, email):
    _background(email, "Registration successful",
                f"Hi {name},\n\nYou are registered in the attendance system.\n")


def warn_absent(persons, day):
    """Return (number sent, names that could not be emailed)."""
    sent, failed = 0, []
    for p in persons:
        ok = bool(p.get("email")) and send(
            p["email"], f"Absent on {day}",
            f"Hi {p['name']},\n\nYou were marked absent on {day}. "
            "If this is a mistake, please contact your teacher.\n")
        if ok:
            sent += 1
        else:
            failed.append(p["name"])
    return sent, failed
