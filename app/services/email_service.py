import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import logging
from typing import Optional

from app.core.config import (
    SMTP_HOST,
    SMTP_PORT,
    SMTP_USER,
    SMTP_PASSWORD,
    SMTP_FROM_EMAIL,
    SMTP_TLS,
    FRONTEND_URL,
)

logger = logging.getLogger("smartinterview.email")


class EmailService:
    """
    Email notification service for SmartInterview.
    Uses environment-variable-based SMTP configuration.
    Supports real SMTP delivery and developer console preview when SMTP is unconfigured.
    """

    @staticmethod
    def is_configured() -> bool:
        return bool(SMTP_HOST and SMTP_FROM_EMAIL and (bool(SMTP_USER) == bool(SMTP_PASSWORD)))

    @staticmethod
    def _send_email(to_email: str, subject: str, text_content: str, html_content: Optional[str] = None) -> bool:
        if not EmailService.is_configured():
            logger.info(
                "\n============================================================\n"
                "[DEV MODE / LOCAL EMAIL SIMULATION]\n"
                "To: %s\n"
                "Subject: %s\n"
                "------------------------------------------------------------\n"
                "%s\n"
                "============================================================\n",
                to_email,
                subject,
                text_content,
            )
            safe_subject = subject.encode("ascii", errors="replace").decode("ascii")
            safe_text = text_content.encode("ascii", errors="replace").decode("ascii")
            print(
                f"\n[EMAIL DISPATCH - LOCAL DEV MODE] To: {to_email} | Subject: {safe_subject}\n"
                f"------------------------------------------------------------\n"
                f"{safe_text}\n"
                f"------------------------------------------------------------\n"
            )
            return False

        try:
            from email.header import Header
            from email.utils import formataddr

            msg = MIMEMultipart("alternative")
            msg["Subject"] = Header(subject, "utf-8").encode()
            from_addr = (SMTP_FROM_EMAIL or "noreply@smartinterview.ai").strip()
            msg["From"] = formataddr((str(Header("SmartInterview Team", "utf-8")), from_addr))
            msg["To"] = to_email.strip()

            safe_text_content = text_content.encode("ascii", errors="replace").decode("ascii")
            part1 = MIMEText(safe_text_content, "plain", "ascii")
            msg.attach(part1)

            if html_content:
                safe_html_content = html_content.encode("ascii", errors="replace").decode("ascii")
                part2 = MIMEText(safe_html_content, "html", "ascii")
                msg.attach(part2)

            password = (SMTP_PASSWORD or "").strip()
            if "gmail.com" in SMTP_HOST.lower() and password:
                password = password.replace(" ", "")

            if SMTP_PORT == 465:
                connection = smtplib.SMTP_SSL(
                    SMTP_HOST, SMTP_PORT, timeout=15, context=ssl.create_default_context()
                )
            else:
                connection = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15)

            with connection as server:
                if SMTP_TLS and SMTP_PORT != 465:
                    server.starttls(context=ssl.create_default_context())
                if SMTP_USER:
                    server.login(SMTP_USER.strip(), password)
                server.sendmail(msg["From"], [to_email.strip()], msg.as_string())
            logger.info("Successfully dispatched email via SMTP to %s", to_email)
            return True
        except Exception as e:
            logger.error("Failed to send email via SMTP: %s", e)
            safe_sub = subject.encode("ascii", errors="replace").decode("ascii")
            safe_txt = text_content.encode("ascii", errors="replace").decode("ascii")
            print(
                f"\n[EMAIL DISPATCH - LOCAL CONSOLE LOG] To: {to_email} | Subject: {safe_sub}\n"
                f"------------------------------------------------------------\n"
                f"{safe_txt}\n"
                f"------------------------------------------------------------\n"
            )
            return False

    @staticmethod
    def send_registration_code(to_email: str, name: str, code: str) -> bool:
        """Send a 6-digit verification code to confirm a new candidate registration."""
        subject = "SmartInterview — Email Verification Code"
        text_content = (
            f"Hi {name},\n\n"
            f"Thank you for registering with SmartInterview!\n\n"
            f"Your 6-digit verification code is: {code}\n\n"
            "This code is valid for 10 minutes. Please enter it on the registration screen "
            "to verify your email address and activate your account.\n\n"
            "If you did not request this registration, please disregard this email.\n\n"
            "Warm regards,\n"
            "The SmartInterview Team"
        )
        html_content = f"""
        <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 24px; color: #1e293b; background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px;">
            <div style="text-align: center; margin-bottom: 24px;">
                <h1 style="color: #0284c7; font-size: 24px; margin: 0;">SmartInterview</h1>
                <p style="color: #64748b; font-size: 14px; margin-top: 4px;">AI-Powered Adaptive Technical Interview System</p>
            </div>
            <div style="background: linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%); border-radius: 10px; padding: 24px; text-align: center; margin-bottom: 24px;">
                <h2 style="color: #0369a1; font-size: 20px; margin-top: 0;">Verify Your Email Address</h2>
                <p style="color: #334155; font-size: 15px; line-height: 1.5;">Hi <strong>{name}</strong>, thank you for joining us! Please use the verification code below to complete your registration:</p>
                <div style="display: inline-block; background-color: #ffffff; border: 2px dashed #0284c7; border-radius: 8px; padding: 12px 28px; margin: 16px 0;">
                    <span style="font-size: 32px; font-weight: 800; letter-spacing: 8px; color: #0284c7; font-family: monospace;">{code}</span>
                </div>
                <p style="font-size: 13px; color: #64748b; margin: 0;">⏱️ This code will expire in <strong>10 minutes</strong>.</p>
            </div>
            <p style="font-size: 13px; color: #94a3b8; text-align: center; margin-top: 24px;">If you didn't create an account with SmartInterview, you can safely ignore this email.</p>
            <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 20px 0;" />
            <p style="font-size: 12px; color: #94a3b8; text-align: center; margin: 0;">© 2026 SmartInterview. All rights reserved.</p>
        </div>
        """
        return EmailService._send_email(to_email, subject, text_content, html_content)

    @staticmethod
    def send_welcome_email(to_email: str, name: str) -> bool:
        """Send a warm, welcoming email from SmartInterview Team once the user account is verified."""
        subject = f"Welcome to SmartInterview, {name}!"
        text_content = (
            f"Hi {name},\n\n"
            f"Welcome to SmartInterview! We are absolutely thrilled to have you here! 🎉\n\n"
            "Your account is ready and fully verified. SmartInterview is your personal AI companion "
            "engineered to help you excel in technical interviews with confidence.\n\n"
            "Here is how you can jump right in:\n"
            "• Upload your resume for automated profile mapping & skill extraction.\n"
            "• Experience real-time adaptive interviews tailored specifically to your level.\n"
            "• Receive detailed, transparent multi-dimensional feedback and rubric breakdowns.\n"
            "• Master your core domains with dynamic knowledge graphs and customized study recommendations.\n"
            "• Download comprehensive PDF reports after completing your interview.\n\n"
            f"Start your first session today:\n{FRONTEND_URL}\n\n"
            "We are wishing you the very best on your journey to ace your upcoming interviews!\n\n"
            "Warm regards,\n"
            "The SmartInterview Team"
        )
        html_content = f"""
        <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 28px; color: #1e293b; background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 16px;">
            <div style="text-align: center; margin-bottom: 24px;">
                <div style="display: inline-block; width: 48px; height: 48px; background: #0284c7; border-radius: 12px; line-height: 48px; color: white; font-size: 24px; margin-bottom: 8px;">🧠</div>
                <h1 style="color: #0f172a; font-size: 24px; margin: 0;">Welcome to SmartInterview!</h1>
                <p style="color: #64748b; font-size: 14px; margin-top: 4px;">Your AI-Powered Technical Interview Mastery Platform</p>
            </div>
            
            <div style="background: linear-gradient(135deg, #f0fdf4 0%, #dcfce7 100%); border: 1px solid #bbf7d0; border-radius: 12px; padding: 20px; margin-bottom: 24px;">
                <h3 style="color: #166534; margin: 0 0 8px 0; font-size: 18px;">Hi {name}, Welcome Aboard! 🎉</h3>
                <p style="color: #15803d; margin: 0; font-size: 14px; line-height: 1.6;">
                    We're so excited to have you join SmartInterview! Whether you're preparing for your next big career milestone or sharpening your technical fundamentals, we're here to help you succeed every step of the way.
                </p>
            </div>

            <h4 style="color: #0f172a; margin: 16px 0 12px 0;">Here is what you can do right now:</h4>
            <div style="background-color: #f8fafc; border-radius: 10px; padding: 16px; margin-bottom: 24px;">
                <p style="margin: 0 0 10px 0; font-size: 14px; color: #334155;">📄 <strong>Upload Resume:</strong> Auto-extract skills and target domains for tailored questions.</p>
                <p style="margin: 0 0 10px 0; font-size: 14px; color: #334155;">🎯 <strong>Adaptive Interviewing:</strong> Questions evolve with your answers in real time.</p>
                <p style="margin: 0 0 10px 0; font-size: 14px; color: #334155;">📊 <strong>Transparent Rubrics:</strong> Instant multi-dimensional scoring (semantic match, concepts, clarity).</p>
                <p style="margin: 0; font-size: 14px; color: #334155;">📈 <strong>Learner Mastery:</strong> Track topic-wise mastery and follow targeted study recommendations.</p>
            </div>

            <div style="text-align: center; margin: 28px 0;">
                <a href="{FRONTEND_URL}" style="display: inline-block; background-color: #0284c7; color: #ffffff; padding: 12px 28px; text-decoration: none; border-radius: 8px; font-weight: bold; font-size: 15px; box-shadow: 0 4px 6px -1px rgba(2, 132, 199, 0.3);">
                    Go to Your Dashboard →
                </a>
            </div>

            <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 24px 0;" />
            <p style="font-size: 12px; color: #94a3b8; text-align: center; margin: 0;">
                Wishing you tremendous success on your interview journey!<br />
                © 2026 SmartInterview. All rights reserved.
            </p>
        </div>
        """
        return EmailService._send_email(to_email, subject, text_content, html_content)

    @staticmethod
    def send_welcome_email_async(to_email: str, name: str):
        """Asynchronously dispatch welcome email in a detached daemon thread."""
        import threading
        thread = threading.Thread(
            target=EmailService.send_welcome_email,
            args=(to_email, name),
            daemon=True,
            name="welcome-email-thread"
        )
        thread.start()

    @staticmethod
    def send_password_reset_code(to_email: str, name: str, code: str) -> bool:
        """Send a 6-digit password reset verification code."""
        subject = "SmartInterview — Password Reset Request"
        text_content = (
            f"Hi {name},\n\n"
            "We received a request to reset the password for your SmartInterview account.\n\n"
            f"Your 6-digit verification code is: {code}\n\n"
            "This code expires in 10 minutes. Enter it in SmartInterview to choose a new password.\n\n"
            "If you did not request this password reset, please ignore this email.\n\n"
            "Best regards,\n"
            "The SmartInterview Team"
        )
        html_content = f"""
        <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 24px; color: #1e293b; background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px;">
            <div style="text-align: center; margin-bottom: 24px;">
                <h1 style="color: #0284c7; font-size: 24px; margin: 0;">SmartInterview</h1>
                <p style="color: #64748b; font-size: 14px; margin-top: 4px;">Password Reset Request</p>
            </div>
            <div style="background-color: #f8fafc; border-left: 4px solid #0284c7; border-radius: 6px; padding: 20px; margin-bottom: 20px;">
                <p style="color: #334155; font-size: 15px; margin: 0 0 12px 0;">Hi <strong>{name}</strong>,</p>
                <p style="color: #334155; font-size: 14px; margin: 0 0 16px 0;">Enter this 6-digit verification code in SmartInterview to reset your password:</p>
                <div style="background-color: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 12px 24px; display: inline-block;">
                    <span style="font-size: 28px; font-weight: 800; letter-spacing: 6px; color: #0f172a; font-family: monospace;">{code}</span>
                </div>
            </div>
            <p style="font-size: 13px; color: #64748b;">⏱️ This code expires in <strong>10 minutes</strong>. If you did not request a password reset, you can safely ignore this email.</p>
            <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 20px 0;" />
            <p style="font-size: 12px; color: #94a3b8; text-align: center; margin: 0;">© 2026 SmartInterview. All rights reserved.</p>
        </div>
        """
        return EmailService._send_email(to_email, subject, text_content, html_content)
