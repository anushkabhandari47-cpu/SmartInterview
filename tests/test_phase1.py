import os
import sys
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import sqlite3
from fastapi.testclient import TestClient

from main import app
from database import engine, Base, init_db
from app.core.security import hash_password, verify_password, decode_access_token
from app.services.knowledge_scanner import KnowledgeScanner

client = TestClient(app)

REQUIRED_TABLES = [
    "users",
    "candidate_profiles",
    "subjects",
    "knowledge_documents",
    "knowledge_chunks",
    "questions",
    "interview_sessions",
    "interview_interactions",
    "learner_topic_masteries",
    "recommendations",
]


def test_1_database_schema():
    print("\n--- TEST 1: Database Schema & Core Tables ---")
    init_db()
    
    # Inspect sqlite database tables
    con = sqlite3.connect(BASE_DIR / "smartinterview.db")
    cur = con.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
    existing_tables = [row[0] for row in cur.fetchall()]
    con.close()
    
    print(f"Existing tables in DB: {existing_tables}")
    for tbl in REQUIRED_TABLES:
        assert tbl in existing_tables, f"Missing required table: {tbl}"
        print(f"  [PASS] Table '{tbl}' verified.")
    print("Database schema test passed successfully!")


def test_2_password_hashing():
    print("\n--- TEST 2: Password Hashing with Bcrypt ---")
    raw_password = "SecretPassword123!"
    hashed = hash_password(raw_password)
    
    assert hashed != raw_password, "Hashed password must not equal raw password"
    assert hashed.startswith("$2b$") or hashed.startswith("$2a$"), "Must be a valid bcrypt hash"
    assert verify_password(raw_password, hashed) is True, "Valid password verification failed"
    assert verify_password("WrongPassword!", hashed) is False, "Invalid password incorrectly accepted"
    print("  [PASS] Bcrypt password hashing & verification verified.")


def test_3_knowledge_scanner():
    print("\n--- TEST 3: Dynamic Knowledge Scanner ---")
    detected = KnowledgeScanner.scan_subject_folders()
    print(f"Detected subjects: {[d['name'] for d in detected]}")
    
    detected_names = {d["name"] for d in detected}
    # Should detect at least CN, DAA, SE, WT
    for exp in ["CN", "DAA", "SE", "WT"]:
        assert exp in detected_names, f"Expected subject folder '{exp}' not detected"
        print(f"  [PASS] Detected internal subject domain '{exp}'")

    for d in detected:
        print(f"    - {d['name']} ({d['code']}): {d['file_count']} files at {d['folder_path']}")
        assert d["file_count"] > 0, f"Subject {d['name']} has 0 files"


def test_4_auth_flow():
    print("\n--- TEST 4: Authentication Flow (Register, Login, Me) ---")
    import random
    rand_id = random.randint(1000, 9999)
    test_email = f"candidate_{rand_id}@example.com"
    test_password = "SecurePassword@123"
    test_name = f"Test Candidate {rand_id}"

    # 1. Registration
    reg_response = client.post(
        "/auth/register",
        json={
            "name": test_name,
            "email": test_email,
            "password": test_password,
            "role": "candidate",
        },
    )
    assert reg_response.status_code == 201, f"Register failed: {reg_response.text}"
    reg_data = reg_response.json()
    assert "access_token" in reg_data, "access_token missing from register response"
    assert reg_data["user"]["email"] == test_email
    token = reg_data["access_token"]
    print("  [PASS] User registration succeeded with 201 Created and valid JWT token.")

    # 2. Duplicate Registration Rejection
    dup_response = client.post(
        "/auth/register",
        json={
            "name": test_name,
            "email": test_email,
            "password": test_password,
        },
    )
    assert dup_response.status_code == 400, "Duplicate email registration was not rejected"
    print("  [PASS] Duplicate registration rejected with 400 Bad Request.")

    # 3. Successful Login (JSON)
    login_response = client.post(
        "/auth/login",
        json={"email": test_email, "password": test_password},
    )
    assert login_response.status_code == 200, f"Login failed: {login_response.text}"
    login_data = login_response.json()
    assert "access_token" in login_data
    token = login_data["access_token"]
    print("  [PASS] User login succeeded with 200 OK.")

    # 4. Failed Login (Wrong Password)
    bad_login = client.post(
        "/auth/login",
        json={"email": test_email, "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401, "Invalid credentials were not rejected with 401"
    print("  [PASS] Invalid password rejected with 401 Unauthorized.")

    # 5. Access Protected Endpoint /auth/me with Token
    me_response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_response.status_code == 200, f"Protected endpoint failed: {me_response.text}"
    me_data = me_response.json()
    assert me_data["email"] == test_email
    assert me_data["name"] == test_name
    print("  [PASS] Protected /auth/me returned user profile.")

    # 6. Unauthorized access without Token
    unauth_response = client.get("/auth/me")
    assert unauth_response.status_code == 401, "Unauthorized request was not rejected"
    print("  [PASS] Missing token rejected with 401 Unauthorized.")


def test_5_system_endpoints():
    print("\n--- TEST 5: System & Knowledge Endpoints ---")
    
    # 1. Health check
    health_res = client.get("/system/health")
    assert health_res.status_code == 200, f"Health check failed: {health_res.text}"
    health_data = health_res.json()
    assert health_data["status"] == "healthy"
    assert health_data["database"] == "connected"
    assert health_data["detected_subjects_count"] >= 4
    print(f"  [PASS] System health check verified ({health_data['detected_subjects_count']} subjects detected).")

    # 2. Sync knowledge subjects to DB
    sync_res = client.post("/system/sync-knowledge")
    assert sync_res.status_code == 200, f"Knowledge sync failed: {sync_res.text}"
    sync_data = sync_res.json()
    assert len(sync_data) >= 4
    for item in sync_data:
        assert item["is_synced"] is True
    print(f"  [PASS] Dynamically synced {len(sync_data)} internal subjects into database.")


if __name__ == "__main__":
    print("Running SmartInterview Phase 1 Test Suite...")
    test_1_database_schema()
    test_2_password_hashing()
    test_3_knowledge_scanner()
    test_4_auth_flow()
    test_5_system_endpoints()
    print("\n=======================================================")
    print("ALL PHASE 1 TESTS PASSED SUCCESSFULLY! (5/5 PASSED)")
    print("=======================================================")
