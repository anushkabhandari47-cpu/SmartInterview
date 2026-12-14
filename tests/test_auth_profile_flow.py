import os
import sys
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import pytest
from fastapi.testclient import TestClient

from main import app
from database import init_db
from app.services.auth_service import AuthService
from app.core.database import SessionLocal
from app.models.user import User
from app.models.candidate import CandidateProfile
from app.models.subject import Subject
from app.services.interview_service import InterviewService
from app.agents.profile_agent import ProfileAgent

client = TestClient(app)


def setup_module():
    """Ensure database schema is initialized and migrated."""
    init_db()


def test_registration_and_welcome_email(monkeypatch):
    """Test candidate registration generates token and triggers welcome email."""
    import random
    from app.services.email_service import EmailService

    welcome_emails = []
    monkeypatch.setattr(
        EmailService,
        "send_welcome_email",
        lambda email, name: welcome_emails.append((email, name)) or True,
    )
    rand = random.randint(10000, 99999)
    email = f"candidate_reg_{rand}@example.com"
    name = f"Alice Morgan {rand}"
    password = "StrongPassword@123"

    res = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password, "role": "candidate"}
    )
    assert res.status_code == 201, f"Registration failed: {res.text}"
    data = res.json()
    assert "access_token" in data
    assert data["user"]["email"] == email
    assert data["user"]["name"] == name
    assert welcome_emails == [(email, name)]

    # Verify profile created automatically in DB
    db = SessionLocal()
    try:
        user = AuthService.get_user_by_email(db, email)
        assert user is not None
        assert user.candidate_profile is not None
        assert user.candidate_profile.full_name == name
    finally:
        db.close()


def test_login_errors_email_vs_password():
    """
    Test login page error distinction:
    - Non-existent email -> 'No account found. Don't have an account? Create one.'
    - Existing email with wrong password -> 'Incorrect password'
    """
    import random
    rand = random.randint(10000, 99999)
    email = f"candidate_login_{rand}@example.com"
    name = f"Bob Smith {rand}"
    password = "CorrectPassword@123"

    # 1. Attempt login with non-existent email
    non_existent = client.post(
        "/auth/login",
        json={"email": "nonexistent_email_12345@domain.com", "password": "AnyPassword"}
    )
    assert non_existent.status_code == 404
    assert "No account found" in non_existent.json()["detail"]
    assert "Wrong password" not in non_existent.json()["detail"]

    # 2. Register user
    client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password}
    )

    # 3. Attempt login with wrong password for existing user
    wrong_pwd = client.post(
        "/auth/login",
        json={"email": email, "password": "WrongPassword123"}
    )
    assert wrong_pwd.status_code == 401
    assert "Incorrect password" in wrong_pwd.json()["detail"]

    # 4. Successful login
    success = client.post(
        "/auth/login",
        json={"email": email, "password": password}
    )
    assert success.status_code == 200
    assert "access_token" in success.json()


def test_forgot_and_reset_password_flow(monkeypatch):
    """
    Test complete Forgot Password flow:
    1. Request reset code
    2. Verify code before the password can be changed
    3. Old password fails, new password succeeds
    4. Verified code cannot be reused
    """
    from datetime import datetime, timedelta, timezone
    from app.services.email_service import EmailService

    sent_codes = []
    monkeypatch.setattr(
        EmailService,
        "send_password_reset_code",
        lambda email, name, code: sent_codes.append((email, name, code)) or True,
    )
    import random
    rand = random.randint(10000, 99999)
    email = f"candidate_reset_{rand}@example.com"
    name = f"Charlie Reset {rand}"
    old_password = "InitialPassword@123"
    new_password = "BrandNewPassword@456"

    # Register
    client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": old_password}
    )

    # 1. Request forgot-password
    forgot_res = client.post(
        "/auth/forgot-password",
        json={"email": email}
    )
    assert forgot_res.status_code == 200
    assert "sent" in forgot_res.json()["message"].lower()

    assert len(sent_codes) == 1
    code = sent_codes[0][2]

    # A password cannot be changed before the code is verified.
    premature_reset = client.post(
        "/auth/reset-password",
        json={"email": email, "new_password": new_password}
    )
    assert premature_reset.status_code == 400

    # Incorrect code is rejected, then the emailed code verifies successfully.
    bad_code = client.post(
        "/auth/verify-reset-code",
        json={"email": email, "code": "000000" if code != "000000" else "000001"}
    )
    assert bad_code.status_code == 400
    verified = client.post(
        "/auth/verify-reset-code",
        json={"email": email, "code": code}
    )
    assert verified.status_code == 200

    # Expired codes cannot authorize password changes.
    db = SessionLocal()
    try:
        user = AuthService.get_user_by_email(db, email)
        assert user.reset_token is not None
        assert user.reset_token_expires_at is not None
        user.reset_token_expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()

    expired_reset = client.post(
        "/auth/reset-password",
        json={"email": email, "new_password": new_password}
    )
    assert expired_reset.status_code == 400

    # Request a fresh code and verify it.
    client.post("/auth/forgot-password", json={"email": email})
    code = sent_codes[-1][2]
    client.post("/auth/verify-reset-code", json={"email": email, "code": code})

    # Reset password after code verification.
    reset_res = client.post(
        "/auth/reset-password",
        json={"email": email, "new_password": new_password}
    )
    assert reset_res.status_code == 200
    assert "success" in reset_res.json()["message"].lower()

    # 3. Verify old password fails
    old_login = client.post(
        "/auth/login",
        json={"email": email, "password": old_password}
    )
    assert old_login.status_code == 401

    # 4. Verify new password succeeds
    new_login = client.post(
        "/auth/login",
        json={"email": email, "password": new_password}
    )
    assert new_login.status_code == 200
    assert "access_token" in new_login.json()

    # The code cannot be reused after reset.
    reused_reset = client.post(
        "/auth/reset-password",
        json={"email": email, "new_password": "YetAnotherPassword@789"}
    )
    assert reused_reset.status_code == 400


def test_forgot_password_reports_unavailable_smtp(monkeypatch):
    import random
    from app.services.email_service import EmailService

    email = f"candidate_no_smtp_{random.randint(10000, 99999)}@example.com"
    client.post(
        "/auth/register",
        json={"name": "SMTP Not Configured", "email": email, "password": "Password@123"}
    )
    monkeypatch.setattr(EmailService, "send_password_reset_code", lambda *args: False)

    response = client.post("/auth/forgot-password", json={"email": email})
    assert response.status_code == 503
    assert "configure smtp" in response.json()["detail"].lower()

    db = SessionLocal()
    try:
        user = AuthService.get_user_by_email(db, email)
        assert user.reset_token is None
        assert user.reset_token_expires_at is None
        assert user.reset_code_verified is False
    finally:
        db.close()


def test_persistent_resume_and_profile_flow():
    """
    Test persistent resume & profile flow:
    1. Candidate registers & logs in
    2. Uploads resume -> skills, projects, summary, certifications extracted & saved
    3. Candidate logs in again later -> profile is automatically loaded from DB
    4. Candidate updates resume -> profile is updated and refreshed
    """
    import random
    rand = random.randint(10000, 99999)
    email = f"candidate_profile_{rand}@example.com"
    name = f"David Developer {rand}"
    password = "ProfilePassword@123"

    reg_res = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password}
    )
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Initial profile fetch before resume upload
    init_profile = client.get("/profile", headers=headers)
    assert init_profile.status_code == 200
    p_data = init_profile.json()
    assert p_data["resume_status"] == "not_uploaded"

    # Create a realistic technical resume content
    resume_text = f"""
    {name}
    Email: {email}
    Phone: +1-555-0199

    PROFESSIONAL SUMMARY:
    Experienced Software Engineer specializing in Python, FastAPI, React, and Distributed Systems.
    Proven track record of building resilient web applications, REST APIs, and microservices architectures.

    EDUCATION:
    B.Tech in Computer Science and Engineering (Score: 8.9/10) - Class of 2023

    SKILLS:
    Python, JavaScript, TypeScript, React, Node.js, FastAPI, Docker, SQL, Git, TCP/IP, Routing, Algorithms, Data Structures

    PROJECTS:
    Distributed Cache Engine: High-performance in-memory caching system with LRU eviction and replication.
    Adaptive Learning Platform: Agentic interview assistant utilizing FastAPI, PyTorch, and Vector RAG.

    CERTIFICATIONS:
    AWS Certified Solutions Architect
    Certified Kubernetes Administrator
    """

    # Upload resume
    upload_res = client.post(
        "/profile/upload-resume",
        headers=headers,
        files={"file": ("my_resume.txt", resume_text.encode("utf-8"), "text/plain")}
    )
    assert upload_res.status_code == 200, f"Upload failed: {upload_res.text}"
    analysis = upload_res.json()
    assert analysis["profile"]["resume_status"] == "uploaded"
    assert len(analysis["profile"]["skills"]) >= 5
    assert len(analysis["domain_alignments"]) > 0

    # Simulate subsequent login / new session -> load profile
    loaded_profile = client.get("/profile/me", headers=headers)
    assert loaded_profile.status_code == 200
    loaded_data = loaded_profile.json()
    assert loaded_data["resume_status"] == "uploaded"
    assert loaded_data["full_name"] == name
    assert len(loaded_data["skills"]) >= 5
    assert len(loaded_data["projects"]) >= 1
    assert "AWS Certified Solutions Architect" in loaded_data["certifications"]
    assert loaded_data["summary"] is not None
    assert len(loaded_data["summary"]) > 20

    # Test Update Resume option (replacing stored resume)
    updated_resume_text = f"""
    {name}
    Senior Full Stack Engineer with 4 years of experience in Golang, Rust, React, and Kubernetes.
    EDUCATION:
    M.S. in Computer Science - Class of 2025
    SKILLS:
    Golang, Rust, React, Docker, Kubernetes, GraphQL, Computer Networks, Dynamic Programming
    PROJECTS:
    Cloud Orchestrator: Multi-cloud orchestration platform with automated failover.
    CERTIFICATIONS:
    Google Cloud Certified
    """
    update_res = client.post(
        "/profile/resume",
        headers=headers,
        files={"file": ("updated_resume.txt", updated_resume_text.encode("utf-8"), "text/plain")}
    )
    assert update_res.status_code == 200
    refreshed = update_res.json()["profile"]
    assert "Rust" in refreshed["skills"] or "Golang" in refreshed["skills"]
    assert "M.S." in refreshed["education"]


def test_resume_file_is_persisted_per_authenticated_user_and_replacement_clears_stale_fields(monkeypatch, tmp_path):
    import random
    from app.routers import profile as profile_router

    monkeypatch.setattr(profile_router, "RESUME_STORAGE_DIR", tmp_path / "resumes")
    suffix = random.randint(10000, 99999)
    first_email = f"resume_owner_{suffix}@example.com"
    second_email = f"resume_other_{suffix}@example.com"
    first = client.post("/auth/register", json={"name": "Resume Owner", "email": first_email, "password": "Password@123"})
    second = client.post("/auth/register", json={"name": "Other User", "email": second_email, "password": "Password@123"})
    first_headers = {"Authorization": f"Bearer {first.json()['access_token']}"}
    second_headers = {"Authorization": f"Bearer {second.json()['access_token']}"}

    original_text = b"Resume Owner\nSUMMARY: Software engineer with Python and FastAPI experience building secure web applications.\nSKILLS: Python, FastAPI, SQL\nPROJECTS:\nResume Indexer: Built a secure Python resume indexing service for users.\nCERTIFICATIONS: AWS Certified Solutions Architect"
    uploaded = client.post("/profile/upload-resume", headers=first_headers, files={"file": ("first.txt", original_text, "text/plain")})
    assert uploaded.status_code == 200, uploaded.text
    original_profile = uploaded.json()["profile"]
    assert original_profile["resume_filename"] == "first.txt"
    assert original_profile["resume_uploaded_at"]
    stored_files = list((tmp_path / "resumes" / str(first.json()["user"]["id"])).glob("*"))
    assert len(stored_files) == 1 and stored_files[0].read_bytes() == original_text

    download = client.get("/profile/resume-file", headers=first_headers)
    assert download.status_code == 200
    assert download.content == original_text
    assert client.get("/profile/resume-file", headers=second_headers).status_code == 404

    replacement_text = b"Resume Owner\nSoftware engineer focused on Go and distributed systems with production experience.\nSKILLS: Go, Kubernetes, Distributed Systems"
    replaced = client.post("/profile/resume", headers=first_headers, files={"file": ("replacement.txt", replacement_text, "text/plain")})
    assert replaced.status_code == 200, replaced.text
    refreshed = replaced.json()["profile"]
    assert refreshed["resume_filename"] == "replacement.txt"
    assert refreshed["projects"] == []
    assert refreshed["certifications"] == []
    assert refreshed["resume_uploaded_at"]
    assert len(list((tmp_path / "resumes" / str(first.json()["user"]["id"])).glob("*"))) == 2


def test_resume_practice_requires_the_signed_in_users_saved_resume():
    import random
    email = f"resume_practice_{random.randint(10000, 99999)}@example.com"
    register = client.post(
        "/auth/register",
        json={"name": "Resume Practice Candidate", "email": email, "password": "ProfilePassword@123"},
    )
    assert register.status_code == 201
    headers = {"Authorization": f"Bearer {register.json()['access_token']}"}

    response = client.post("/interviews", headers=headers, json={"resume_practice": True, "subject": "ALL"})
    assert response.status_code == 409
    assert "Upload a resume" in response.json()["detail"]


def test_resume_practice_generates_questions_from_saved_resume(monkeypatch):
    import random
    email = f"resume_question_{random.randint(10000, 99999)}@example.com"
    register = client.post(
        "/auth/register",
        json={"name": "Project Candidate", "email": email, "password": "ProfilePassword@123"},
    )
    assert register.status_code == 201
    headers = {"Authorization": f"Bearer {register.json()['access_token']}"}
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).one()
        profile = user.candidate_profile
        profile.resume_status = "uploaded"
        profile.raw_resume_text = "Built a cache visualizer with Java and React."
        profile.projects = [{"title": "Cache Visualizer", "description": "A Java cache simulator"}]
        subject = Subject(name=f"Resume Practice Test {user.id}", code=f"RP{user.id}", is_active=True)
        db.add(subject)
        db.commit()
        db.refresh(subject)
    finally:
        db.close()

    monkeypatch.setattr(InterviewService, "_subjects", lambda self: [subject])
    monkeypatch.setattr(InterviewService, "_choose_topic", lambda self, *args, **kwargs: "Cache Eviction")
    monkeypatch.setattr(InterviewService, "_context", lambda self, *args, **kwargs: "Cache eviction reference notes")
    monkeypatch.setattr(InterviewService, "_topic_from_context", lambda self, _subject, _context, fallback: fallback)

    response = client.post(
        "/interviews",
        headers=headers,
        json={"subject": subject.code, "resume_practice": True, "include_intro": False},
    )
    assert response.status_code == 201, response.text
    question = response.json()["question"]
    assert question["question_type"] == "resume_based"
    assert "Cache Visualizer" in question["question_text"]


def test_resume_project_parser_keeps_inline_project_heading():
    projects = ProfileAgent().extract_projects(
        "PROJECTS:\nCacheFlow Engine: Built a Java LRU cache service with TTL eviction and metrics.\n"
        "The project uses a hash map and doubly linked list for constant-time reads."
    )
    assert projects[0]["title"] == "CacheFlow Engine"
    assert "TTL eviction" in projects[0]["description"]
