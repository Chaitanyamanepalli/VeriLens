"""Optional SMTP mailer with honest development-mode logging fallback (never fakes email delivery)."""

import asyncio
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage

from app.core.config import get_settings
from app.core.logging import logger


@dataclass
class MailDeliveryResult:
    email_sent: bool
    delivery_mode: str  # "smtp" | "development_log" | "smtp_failed"
    message: str


async def send_auth_email(
    recipient_email: str,
    subject: str,
    body_text: str,
    dev_action_url: str | None = None,
) -> MailDeliveryResult:
    settings = get_settings()
    if not settings.SMTP_HOST.strip():
        if settings.APP_ENV != "production" and dev_action_url:
            logger.info(
                "[DEV EMAIL NOT CONFIGURED] To=%s | Subject=%s | ActionURL=%s",
                recipient_email,
                subject,
                dev_action_url,
            )
        else:
            logger.warning(
                "SMTP not configured; email could not be dispatched for subject=%s", subject
            )
        return MailDeliveryResult(
            email_sent=False,
            delivery_mode="development_log",
            message="Email provider (SMTP) is not configured; action link logged on server in development mode.",
        )

    def _send_sync() -> None:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.SMTP_FROM
        msg["To"] = recipient_email
        msg.set_content(body_text)

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USER.strip():
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)

    try:
        await asyncio.to_thread(_send_sync)
        return MailDeliveryResult(
            email_sent=True,
            delivery_mode="smtp",
            message="Email sent.",
        )
    except Exception as exc:
        logger.error("SMTP delivery failed (%s)", type(exc).__name__)
        return MailDeliveryResult(
            email_sent=False,
            delivery_mode="smtp_failed",
            message="Email delivery failed due to SMTP configuration or network error.",
        )
