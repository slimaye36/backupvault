from email.message import EmailMessage
import smtplib
import ssl

from app.config.settings import settings



def _send(message: EmailMessage) -> None:
    try:
        if settings.smtp_use_ssl:
            with smtplib.SMTP_SSL(
                settings.smtp_host,
                settings.smtp_port,
                timeout=20,
                context=ssl.create_default_context(),
            ) as smtp:
                if settings.smtp_username:
                    smtp.login(settings.smtp_username, settings.smtp_password)
                smtp.send_message(message)
            return

        with smtplib.SMTP(
            settings.smtp_host,
            settings.smtp_port,
            timeout=20,
        ) as smtp:
            smtp.ehlo()
            if settings.smtp_use_tls:
                smtp.starttls(context=ssl.create_default_context())
                smtp.ehlo()
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(message)

    except Exception as exc:
        print(
            f"SMTP send failed: {type(exc).__name__}: {exc}",
            flush=True,
        )
        raise
"""
def _send(message: EmailMessage) -> None:
    if settings.smtp_use_ssl:
        with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=20, context=ssl.create_default_context()) as smtp:
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(message)
        return

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
        smtp.ehlo()
        if settings.smtp_use_tls:
            smtp.starttls(context=ssl.create_default_context())
            smtp.ehlo()
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)
"""

def send_verification_email(email: str, token: str) -> None:
    url = f"{settings.email_verification_url}?token={token}"
    message = EmailMessage()
    message["Subject"] = "Verify your BackupVault email"
    message["From"] = settings.smtp_from_email
    message["To"] = email
    message.set_content(
        "Verify your BackupVault email address by opening this link:\n\n"
        f"{url}\n\n"
        f"This link expires in {settings.email_verification_expire_minutes} minutes.\n"
        "If you did not create this account, you can ignore this email."
    )
    _send(message)


def send_password_reset_email(email: str, token: str) -> None:
    url = f"{settings.password_reset_url}?token={token}"
    message = EmailMessage()
    message["Subject"] = "Reset your BackupVault password"
    message["From"] = settings.smtp_from_email
    message["To"] = email
    message.set_content(
        "A BackupVault password reset was requested for this email address.\n\n"
        f"Reset your password here:\n{url}\n\n"
        f"This link expires in {settings.password_reset_expire_minutes} minutes and can only be used once.\n"
        "If you did not request this, you can ignore this email."
    )
    _send(message)
