import os
import smtplib
from email.message import EmailMessage
from urllib.request import Request, urlopen
import json
import base64
from urllib.parse import urlencode
from pathlib import Path

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")


def whatsapp_provider_status():
    provider = os.getenv("WHATSAPP_PROVIDER", "").strip().lower()
    if provider == "twilio":
        missing = [
            name
            for name in (
                "TWILIO_ACCOUNT_SID",
                "TWILIO_AUTH_TOKEN",
                "TWILIO_WHATSAPP_FROM",
            )
            if not os.getenv(name)
        ]
        return (
            not missing,
            "Twilio WhatsApp",
            missing,
        )
    if provider == "meta":
        missing = [
            name
            for name in (
                "WHATSAPP_ACCESS_TOKEN",
                "WHATSAPP_PHONE_NUMBER_ID",
            )
            if not os.getenv(name)
        ]
        return (
            not missing,
            "Meta WhatsApp",
            missing,
        )

    missing = [
        name
        for name in ("WHATSAPP_API_URL", "WHATSAPP_API_TOKEN")
        if not os.getenv(name)
    ]
    if not missing:
        return True, "Custom WhatsApp API", []
    return False, "Custom WhatsApp API", missing


def sms_provider_status():
    provider = os.getenv("SMS_PROVIDER", "").strip().lower()
    if provider == "twilio":
        missing = [
            name
            for name in (
                "TWILIO_ACCOUNT_SID",
                "TWILIO_AUTH_TOKEN",
                "TWILIO_FROM_PHONE",
            )
            if not os.getenv(name)
        ]
        return not missing, "Twilio SMS", missing

    missing = [
        name
        for name in ("SMS_API_URL", "SMS_API_KEY")
        if not os.getenv(name)
    ]
    if not missing:
        return True, "Custom SMS API", []
    return False, "Custom SMS API", missing


def send_email(to_email, subject, body):
    host = os.getenv("SMTP_HOST")
    port = int(os.getenv("SMTP_PORT", "587"))
    username = os.getenv("SMTP_USERNAME")
    password = os.getenv("SMTP_PASSWORD")
    sender = os.getenv("SMTP_FROM", username)

    if not host or not username or not password or not sender:
        return False, "Email provider is not configured."

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = to_email
    message.set_content(body)

    with smtplib.SMTP(host, port, timeout=10) as server:
        server.starttls()
        server.login(username, password)
        server.send_message(message)
    return True, "Email sent."


def send_sms(to_phone, body):
    provider = os.getenv("SMS_PROVIDER", "").strip().lower()

    if provider == "twilio":
        account_sid = os.getenv("TWILIO_ACCOUNT_SID")
        auth_token = os.getenv("TWILIO_AUTH_TOKEN")
        from_phone = os.getenv("TWILIO_FROM_PHONE")
        if not account_sid or not auth_token or not from_phone:
            return False, "Twilio SMS provider is not configured."

        base_url = (
            f"https://api.twilio.com/2010-04-01/Accounts/"
            f"{account_sid}/Messages.json"
        )
        form = urlencode({
            "From": from_phone,
            "To": to_phone,
            "Body": body,
        }).encode("utf-8")
        credentials = base64.b64encode(
            f"{account_sid}:{auth_token}".encode("utf-8")
        ).decode("ascii")
        request = Request(
            base_url,
            data=form,
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Authorization": f"Basic {credentials}",
            },
            method="POST",
        )
        with urlopen(request, timeout=15):
            return True, "SMS sent."

    base_url = os.getenv("SMS_API_URL")
    api_key = os.getenv("SMS_API_KEY")
    sender = os.getenv("SMS_SENDER", "BIAI")
    if not base_url or not api_key:
        return False, "SMS provider is not configured."

    payload = json.dumps({
        "api_key": api_key,
        "from": sender,
        "to": to_phone,
        "message": body,
    }).encode("utf-8")
    request = Request(
        base_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=10):
        return True, "SMS sent."


def send_whatsapp(to_phone, body):
    provider = os.getenv("WHATSAPP_PROVIDER", "").strip().lower()

    if provider == "twilio":
        account_sid = os.getenv("TWILIO_ACCOUNT_SID")
        auth_token = os.getenv("TWILIO_AUTH_TOKEN")
        from_whatsapp = os.getenv("TWILIO_WHATSAPP_FROM")
        if not account_sid or not auth_token or not from_whatsapp:
            return False, "Twilio WhatsApp provider is not configured."

        recipient = (
            to_phone
            if to_phone.startswith("whatsapp:")
            else f"whatsapp:{to_phone}"
        )
        sender = (
            from_whatsapp
            if from_whatsapp.startswith("whatsapp:")
            else f"whatsapp:{from_whatsapp}"
        )
        base_url = (
            f"https://api.twilio.com/2010-04-01/Accounts/"
            f"{account_sid}/Messages.json"
        )
        form = urlencode({
            "From": sender,
            "To": recipient,
            "Body": body,
        }).encode("utf-8")
        credentials = base64.b64encode(
            f"{account_sid}:{auth_token}".encode("utf-8")
        ).decode("ascii")
        request = Request(
            base_url,
            data=form,
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Authorization": f"Basic {credentials}",
            },
            method="POST",
        )
        with urlopen(request, timeout=15):
            return True, "WhatsApp message sent."

    if provider == "meta":
        access_token = os.getenv("WHATSAPP_ACCESS_TOKEN")
        phone_number_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID")
        if not access_token or not phone_number_id:
            return False, "Meta WhatsApp provider is not configured."

        base_url = (
            f"https://graph.facebook.com/v21.0/"
            f"{phone_number_id}/messages"
        )
        payload = json.dumps({
            "messaging_product": "whatsapp",
            "to": to_phone,
            "type": "text",
            "text": {"body": body},
        }).encode("utf-8")
        request = Request(
            base_url,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {access_token}",
            },
            method="POST",
        )
        with urlopen(request, timeout=15):
            return True, "WhatsApp message sent."

    base_url = os.getenv("WHATSAPP_API_URL")
    token = os.getenv("WHATSAPP_API_TOKEN")
    if not base_url or not token:
        return False, "WhatsApp provider is not configured."

    payload = json.dumps({
        "token": token,
        "to": to_phone,
        "message": body,
    }).encode("utf-8")
    request = Request(
        base_url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        },
        method="POST",
    )
    with urlopen(request, timeout=10):
        return True, "WhatsApp message sent."
