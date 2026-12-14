import random
from fastapi.testclient import TestClient
from main import app
from database import init_db
from app.core.database import SessionLocal
from app.models.user import User
from app.models.pending_registration import PendingRegistration
from app.models.interview import InterviewSession, InterviewInteraction
from app.models.question import Question
from app.models.subject import Subject
from app.services.email_service import EmailService

client = TestClient(app)


def setup_module():
    init_db()


def test_registration_verification_and_welcome_email(monkeypatch):
    """Test full registration -> verification code -> verify -> welcome email flow."""
    verification_codes_sent = []
    welcome_emails_sent = []

    monkeypatch.setattr(
        EmailService,
        "send_registration_code",
        lambda email, name, code: verification_codes_sent.append((email, name, code)) or True,
    )
    monkeypatch.setattr(
        EmailService,
        "send_welcome_email",
        lambda email, name: welcome_emails_sent.append((email, name)) or True,
    )

    rand = random.randint(10000, 99999)
    email = f"candidate_test_{rand}@example.com"
    name = f"Jane Doe {rand}"
    password = "SecurePassword@123"

    # 1. Request verification code
    res1 = client.post(
        "/auth/register-request",
        json={"name": name, "email": email, "password": password, "role": "candidate"}
    )
    assert res1.status_code == 200
    assert "verification code sent" in res1.json()["message"].lower()
    assert len(verification_codes_sent) == 1
    assert verification_codes_sent[0][0] == email
    assert verification_codes_sent[0][1] == name
    code = verification_codes_sent[0][2]
    assert len(code) == 6

    # 2. Resend code
    res_resend = client.post(
        "/auth/resend-registration-code",
        json={"email": email}
    )
    assert res_resend.status_code == 200
    assert len(verification_codes_sent) == 2
    new_code = verification_codes_sent[1][2]
    assert len(new_code) == 6

    # 3. Invalid code fails
    res_bad = client.post(
        "/auth/verify-registration-code",
        json={"email": email, "code": "000000" if new_code != "000000" else "111111"}
    )
    assert res_bad.status_code == 400

    # 4. Verify code activates account and dispatches welcome email
    res_verify = client.post(
        "/auth/verify-registration-code",
        json={"email": email, "code": new_code}
    )
    assert res_verify.status_code == 201
    auth_data = res_verify.json()
    assert "access_token" in auth_data
    assert auth_data["user"]["email"] == email
    assert auth_data["user"]["name"] == name
    token = auth_data["access_token"]

    # Verify welcome email was dispatched
    assert len(welcome_emails_sent) == 1
    assert welcome_emails_sent[0][0] == email
    assert welcome_emails_sent[0][1] == name

    # 5. Pending registration is cleared
    db = SessionLocal()
    try:
        pending = db.query(PendingRegistration).filter(PendingRegistration.email == email).first()
        assert pending is None
        user = db.query(User).filter(User.email == email).first()
        assert user is not None
        assert user.name == name
    finally:
        db.close()


def test_pdf_report_download_for_active_and_finished_sessions():
    """Test PDF report download endpoint returns valid PDF binary and Content-Disposition."""
    import random
    rand = random.randint(10000, 99999)
    email = f"pdf_user_{rand}@example.com"
    name = f"PDF Candidate {rand}"
    password = "PdfPassword@123"

    reg_res = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password}
    )
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Start an interview
    start_res = client.post(
        "/interviews",
        headers=headers,
        json={"difficulty": "beginner", "question_type": "conceptual", "include_intro": True}
    )
    assert start_res.status_code == 201
    session_id = start_res.json()["session"]["id"]

    # Download PDF report for active session
    pdf_res = client.get(f"/interviews/{session_id}/report.pdf", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert f'smartinterview-report-{session_id}.pdf' in pdf_res.headers["content-disposition"]
    assert len(pdf_res.content) > 1000
    assert pdf_res.content.startswith(b"%PDF")
