import os
from email import message_from_string

from app.core.config import _load_dotenv
from app.services import email_service
from app.services.email_service import EmailService


def test_email_is_not_reported_sent_without_smtp_configuration(monkeypatch):
    monkeypatch.setattr(email_service, "SMTP_HOST", "")
    monkeypatch.setattr(email_service, "SMTP_USER", "")
    monkeypatch.setattr(email_service, "SMTP_PASSWORD", "")
    monkeypatch.setattr(email_service, "SMTP_FROM_EMAIL", "")

    assert not EmailService.is_configured()
    assert not EmailService.send_welcome_email("candidate@example.test", "Candidate")


def test_dotenv_loader_reads_quoted_values_without_overriding_environment(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        'TEST_SMARTINTERVIEW_SMTP="mail host"\n'
        "TEST_SMARTINTERVIEW_PASSWORD='secret # value'\n"
        "TEST_SMARTINTERVIEW_KEEP=file-value\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("TEST_SMARTINTERVIEW_KEEP", "process-value")

    _load_dotenv(env_file)

    assert os.environ["TEST_SMARTINTERVIEW_SMTP"] == "mail host"
    assert os.environ["TEST_SMARTINTERVIEW_PASSWORD"] == "secret # value"
    assert os.environ["TEST_SMARTINTERVIEW_KEEP"] == "process-value"


def test_welcome_and_reset_emails_use_configured_starttls_smtp(monkeypatch):
    sent = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            sent.update(host=host, port=port, timeout=timeout)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self, context=None):
            sent["starttls"] = context is not None

        def login(self, username, password):
            sent["login"] = (username, password)

        def sendmail(self, sender, recipients, message):
            sent.update(sender=sender, recipients=recipients, message=message)

    monkeypatch.setattr(email_service, "SMTP_HOST", "smtp.example.test")
    monkeypatch.setattr(email_service, "SMTP_PORT", 587)
    monkeypatch.setattr(email_service, "SMTP_USER", "smtp-user")
    monkeypatch.setattr(email_service, "SMTP_PASSWORD", "smtp-password")
    monkeypatch.setattr(email_service, "SMTP_FROM_EMAIL", "verified@example.test")
    monkeypatch.setattr(email_service, "SMTP_TLS", True)
    monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSMTP)

    assert EmailService.send_welcome_email("candidate@example.test", "Candidate")
    assert sent["starttls"] is True
    assert sent["login"] == ("smtp-user", "smtp-password")
    assert sent["recipients"] == ["candidate@example.test"]
    message = message_from_string(sent["message"])
    text = "\n".join(
        part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8")
        for part in message.walk()
        if part.get_content_type() == "text/plain"
    )
    assert "Your account is ready" in text

    assert EmailService.send_password_reset_code("candidate@example.test", "Candidate", "123456")
    assert "123456" in sent["message"]


def test_smtp_port_465_uses_implicit_tls(monkeypatch):
    sent = {}

    class FakeSMTPSSL:
        def __init__(self, host, port, timeout, context):
            sent.update(host=host, port=port, encrypted=context is not None)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def sendmail(self, sender, recipients, message):
            sent["recipient"] = recipients[0]

    monkeypatch.setattr(email_service, "SMTP_HOST", "smtp.example.test")
    monkeypatch.setattr(email_service, "SMTP_PORT", 465)
    monkeypatch.setattr(email_service, "SMTP_USER", "")
    monkeypatch.setattr(email_service, "SMTP_PASSWORD", "")
    monkeypatch.setattr(email_service, "SMTP_FROM_EMAIL", "verified@example.test")
    monkeypatch.setattr(email_service, "SMTP_TLS", True)
    monkeypatch.setattr(email_service.smtplib, "SMTP_SSL", FakeSMTPSSL)

    assert EmailService.send_welcome_email("candidate@example.test", "Candidate")
    assert sent == {
        "host": "smtp.example.test",
        "port": 465,
        "encrypted": True,
        "recipient": "candidate@example.test",
    }
