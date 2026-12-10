import logging
import smtplib
from email.message import EmailMessage
from urllib.parse import urlencode

from app.core.config import settings


logger = logging.getLogger(__name__)


class EmailDeliveryError(Exception):
    pass


def send_password_reset_email(email: str, token: str) -> None:
    reset_url = (
        f"{settings.frontend_url.rstrip('/')}/reset-password?"
        f"{urlencode({'token': token})}"
    )
    smtp_host = (settings.smtp_host or "").strip()
    if not smtp_host:
        logger.warning(
            "SMTP_HOST is blank; password reset link for %s: %s",
            email,
            reset_url,
        )
        return

    from_address = settings.smtp_from or settings.smtp_from_email
    if not from_address:
        raise EmailDeliveryError("SMTP_FROM is required when SMTP_HOST is configured.")

    message = EmailMessage()
    message["Subject"] = "Reset your Aspen password"
    message["From"] = from_address
    message["To"] = email
    message.set_content(
        "We received a request to reset the password for your Aspen account.\n\n"
        f"Use this link within {settings.password_reset_expire_minutes} minutes "
        f"to choose a new password:\n{reset_url}\n\n"
        "If you did not request this, you can ignore this email."
    )

    try:
        with smtplib.SMTP(smtp_host, settings.smtp_port, timeout=10) as server:
            if settings.smtp_use_tls:
                server.starttls()
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password or "")
            server.send_message(message)
    except (OSError, smtplib.SMTPException) as error:
        raise EmailDeliveryError("Password reset email could not be sent.") from error
