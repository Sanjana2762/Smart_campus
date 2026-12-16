"""Sends OTP codes by email, or prints them in the terminal in demo mode."""
import smtplib
from email.message import EmailMessage

import config


def send_otp(email, code, purpose):
    action = "create your account" if purpose == "register" else "reset your password"
    if not config.SMTP_HOST:
        print(f"\n  [DEMO MODE] OTP for {email} ({action}): {code}\n", flush=True)
        return
    message = EmailMessage()
    message["Subject"] = "SIGC Smart Campus verification code"
    message["From"] = config.SMTP_USER
    message["To"] = email
    message.set_content(
        f"Your code to {action} is {code}.\nIt is valid for 10 minutes.\n\n"
        "If you did not request this, ignore this email."
    )
    with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as server:
        server.starttls()
        server.login(config.SMTP_USER, config.SMTP_PASSWORD)
        server.send_message(message)
