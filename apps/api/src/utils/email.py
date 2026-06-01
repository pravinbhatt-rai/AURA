from __future__ import annotations

import structlog
from aiosmtplib import SMTP, SMTPConnectError, SMTPException

from src.core.config import get_settings

logger = structlog.get_logger(__name__)
_settings = get_settings()


class EmailService:
    """
    Async email service.

    In development (DEBUG=True or no SMTP_USER configured), emails are
    logged instead of sent. In production, they are sent via SMTP.
    """

    def __init__(self) -> None:
        self._is_dev_mode = (
            _settings.is_development
            or not _settings.SMTP_USER
            or not _settings.SMTP_PASSWORD
        )

    async def _send(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        text_body: str | None = None,
    ) -> bool:
        """Internal send method."""
        if self._is_dev_mode:
            logger.info(
                "Email (dev mode — not sent)",
                to=to_email,
                subject=subject,
                preview=text_body[:200] if text_body else html_body[:200],
            )
            return True

        try:
            from email.mime.multipart import MIMEMultipart
            from email.mime.text import MIMEText

            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = f"{_settings.SMTP_FROM_NAME} <{_settings.SMTP_FROM_EMAIL}>"
            msg["To"] = to_email

            if text_body:
                msg.attach(MIMEText(text_body, "plain"))
            msg.attach(MIMEText(html_body, "html"))

            smtp = SMTP(
                hostname=_settings.SMTP_HOST,
                port=_settings.SMTP_PORT,
                use_tls=_settings.SMTP_SSL,
                start_tls=_settings.SMTP_TLS,
            )

            async with smtp:
                await smtp.login(_settings.SMTP_USER, _settings.SMTP_PASSWORD)
                await smtp.send_message(msg)

            logger.info("Email sent successfully", to=to_email, subject=subject)
            return True

        except SMTPConnectError as exc:
            logger.error("SMTP connection failed", to=to_email, error=str(exc))
            return False
        except SMTPException as exc:
            logger.error("Failed to send email", to=to_email, subject=subject, error=str(exc))
            return False
        except Exception as exc:
            logger.error("Unexpected email error", to=to_email, error=str(exc))
            return False

    async def send_verification_email(self, email: str, token: str) -> bool:
        """Send email verification link."""
        verify_url = f"{_settings.FRONTEND_URL}/verify-email?token={token}"

        subject = f"Verify your {_settings.APP_NAME} account"
        html_body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
            <h2>Welcome to {_settings.APP_NAME}!</h2>
            <p>Please verify your email address to activate your account.</p>
            <p>
                <a href="{verify_url}"
                   style="display: inline-block; padding: 12px 24px; background-color: #6366f1;
                          color: white; text-decoration: none; border-radius: 6px;">
                    Verify Email Address
                </a>
            </p>
            <p>Or copy this link: <a href="{verify_url}">{verify_url}</a></p>
            <p style="color: #666;">This link expires in 24 hours.</p>
            <p style="color: #666;">If you didn't create an account, you can ignore this email.</p>
        </body>
        </html>
        """
        text_body = (
            f"Welcome to {_settings.APP_NAME}!\n\n"
            f"Please verify your email address by visiting:\n{verify_url}\n\n"
            f"This link expires in 24 hours.\n\n"
            f"If you didn't create an account, you can ignore this email."
        )

        return await self._send(
            to_email=email,
            subject=subject,
            html_body=html_body,
            text_body=text_body,
        )

    async def send_password_reset_email(self, email: str, token: str) -> bool:
        """Send password reset link."""
        reset_url = f"{_settings.FRONTEND_URL}/reset-password?token={token}"

        subject = f"Reset your {_settings.APP_NAME} password"
        html_body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
            <h2>Password Reset Request</h2>
            <p>We received a request to reset your password for your {_settings.APP_NAME} account.</p>
            <p>
                <a href="{reset_url}"
                   style="display: inline-block; padding: 12px 24px; background-color: #6366f1;
                          color: white; text-decoration: none; border-radius: 6px;">
                    Reset Password
                </a>
            </p>
            <p>Or copy this link: <a href="{reset_url}">{reset_url}</a></p>
            <p style="color: #666;">This link expires in 1 hour.</p>
            <p style="color: #666;">If you didn't request a password reset, please ignore this email.
               Your password will not be changed.</p>
        </body>
        </html>
        """
        text_body = (
            f"Password Reset Request\n\n"
            f"We received a request to reset your password for your {_settings.APP_NAME} account.\n\n"
            f"Reset your password by visiting:\n{reset_url}\n\n"
            f"This link expires in 1 hour.\n\n"
            f"If you didn't request a password reset, please ignore this email."
        )

        return await self._send(
            to_email=email,
            subject=subject,
            html_body=html_body,
            text_body=text_body,
        )

    async def send_welcome_email(self, email: str, name: str) -> bool:
        """Send welcome email after email verification."""
        dashboard_url = f"{_settings.FRONTEND_URL}/dashboard"

        subject = f"Welcome to {_settings.APP_NAME}, {name}!"
        html_body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
            <h2>Welcome aboard, {name}!</h2>
            <p>Your account has been verified and you're all set to start building AI agents with
               {_settings.APP_NAME}.</p>
            <p>
                <a href="{dashboard_url}"
                   style="display: inline-block; padding: 12px 24px; background-color: #6366f1;
                          color: white; text-decoration: none; border-radius: 6px;">
                    Go to Dashboard
                </a>
            </p>
            <p style="color: #666;">Need help? Check out our documentation or contact support.</p>
        </body>
        </html>
        """
        text_body = (
            f"Welcome aboard, {name}!\n\n"
            f"Your account has been verified and you're all set to start building AI agents with "
            f"{_settings.APP_NAME}.\n\n"
            f"Go to your dashboard: {dashboard_url}\n\n"
            f"Need help? Check out our documentation or contact support."
        )

        return await self._send(
            to_email=email,
            subject=subject,
            html_body=html_body,
            text_body=text_body,
        )


# Singleton instance
email_service = EmailService()
