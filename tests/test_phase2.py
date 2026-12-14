import os
import sys
import io
import random
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import pymupdf
import docx
from fastapi.testclient import TestClient

from main import app
from database import SessionLocal, init_db
from app.services.resume_parser import ResumeParserService
from app.agents.profile_agent import ProfileAgent
from app.services.knowledge_scanner import KnowledgeScanner

client = TestClient(app)

SAMPLE_RESUME_TEXT = """
Alex Morgan
alex.morgan@university.edu | +1 (555) 234-5678 | San Francisco, CA

EDUCATION
Bachelor of Technology (B.Tech) in Computer Science & Engineering
Stanford University | CGPA: 8.9/10 | 2020 - 2024

PROFESSIONAL EXPERIENCE
Software Development Engineer Intern
TechCorp Solutions | June 2022 - Present
- Built high-performance microservices using Python and FastAPI
- Implemented frontend dashboards using React and Tailwind CSS
- Architected REST APIs and optimized database queries in MongoDB
- 2 years of experience in full-stack web development

TECHNICAL SKILLS
Languages: Python, JavaScript, TypeScript, C++, SQL
Web Technologies: React, Node.js, Express, FastAPI, HTML, CSS, REST APIs, MongoDB, Cookies, Sessions
Computer Networks: OSI Model, TCP/IP, UDP, HTTP, DNS, Routing, Socket Programming
Data Structures & Algorithms: Arrays, Linked Lists, Stacks, Queues, Binary Trees, Graphs, Dynamic Programming, Sorting
Software Engineering: Agile, Scrum, SDLC, Git, GitHub, Unit Testing, CI/CD, Docker

PROJECTS
SmartInterview System: Adaptive interview platform with RAG internal knowledge retrieval.
"""


def create_in_memory_pdf(text: str) -> bytes:
    """Generates a clean PDF in memory using PyMuPDF."""
    doc = pymupdf.open()
    page = doc.new_page()
    rect = pymupdf.Rect(50, 50, 550, 800)
    page.insert_textbox(rect, text, fontsize=11, fontname="helv")
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def create_in_memory_docx(text: str) -> bytes:
    """Generates a clean DOCX in memory using python-docx."""
    doc = docx.Document()
    for line in text.strip().split("\n"):
        if line.strip():
            doc.add_paragraph(line.strip())
    doc_io = io.BytesIO()
    doc.save(doc_io)
    return doc_io.getvalue()


def test_1_resume_parsers():
    print("\n--- TEST 1: Resume Parsers (PDF, DOCX, TXT) ---")
    # 1. PDF Parser
    pdf_bytes = create_in_memory_pdf(SAMPLE_RESUME_TEXT)
    pdf_extracted = ResumeParserService.extract_text_from_pdf(pdf_bytes)
    assert "Alex Morgan" in pdf_extracted, "PDF parser failed to extract name"
    assert "alex.morgan@university.edu" in pdf_extracted, "PDF parser failed to extract email"
    assert "FastAPI" in pdf_extracted, "PDF parser failed to extract technical skills"
    print("  [PASS] PyMuPDF PDF parser extracted resume text accurately.")

    # 2. DOCX Parser
    docx_bytes = create_in_memory_docx(SAMPLE_RESUME_TEXT)
    docx_extracted = ResumeParserService.extract_text_from_docx(docx_bytes)
    assert "Alex Morgan" in docx_extracted, "DOCX parser failed to extract name"
    assert "B.Tech" in docx_extracted, "DOCX parser failed to extract education"
    print("  [PASS] python-docx parser extracted resume text accurately.")

    # 3. TXT Parser
    txt_extracted = ResumeParserService.extract_text_from_txt(SAMPLE_RESUME_TEXT.encode("utf-8"))
    assert "Alex Morgan" in txt_extracted
    print("  [PASS] TXT parser extracted resume text accurately.")


def test_2_profile_agent_analysis():
    print("\n--- TEST 2: Profile Agent Extraction & Decision Making ---")
    db = SessionLocal()
    # Sync internal subjects so agent has live domain context
    KnowledgeScanner.sync_subjects_with_db(db)

    agent = ProfileAgent(db=db)
    analysis = agent.analyze_resume(SAMPLE_RESUME_TEXT)

    profile = analysis["profile"]
    print(f"  Extracted Name: {profile['full_name']}")
    print(f"  Extracted Email: {profile['email']}")
    print(f"  Extracted Phone: {profile['phone']}")
    print(f"  Extracted Education: {profile['education']}")
    print(f"  Extracted Experience: {profile['experience_years']} years")
    print(f"  Detected Skills Count: {len(profile['skills'])}")
    print(f"  Profile Completeness Score: {analysis['completeness_score']}%")

    assert profile["full_name"] == "Alex Morgan", f"Expected 'Alex Morgan', got '{profile['full_name']}'"
    assert profile["email"] == "alex.morgan@university.edu"
    assert profile["phone"] == "+1 (555) 234-5678"
    assert "B.Tech" in profile["education"]
    assert profile["experience_years"] >= 2.0
    assert len(profile["skills"]) >= 10
    assert analysis["completeness_score"] >= 80

    # Domain Alignment Decision
    domain_alignments = analysis["domain_alignments"]
    print("\n  Internal Knowledge Base Domain Alignments:")
    aligned_codes = {d["subject_code"] for d in domain_alignments}
    for d in domain_alignments:
        print(f"    - {d['subject_name']}: Score {d['match_score']} ({d['fit_level']}) | Skills: {d['overlapping_skills']}")

    # Candidate should have high/moderate alignment with WT, CN, DAA, and SE
    for expected_domain in ["cn", "daa", "se", "wt"]:
        assert expected_domain in aligned_codes, f"Missing domain alignment for {expected_domain}"

    # Planning Directives Decision
    planning = analysis["planning_directives"]
    print(f"\n  Planning Directives for Interview Planner: {planning}")
    assert "suggested_initial_difficulty" in planning
    assert "primary_subject" in planning
    assert planning["total_detected_skills"] == len(profile["skills"])
    print("  [PASS] Profile Agent extraction, scoring, and domain alignment passed.")
    db.close()


def test_3_api_resume_upload_and_profile_flow():
    print("\n--- TEST 3: Candidate Resume Upload & Profile API ---")
    init_db()
    rand_id = random.randint(10000, 99999)
    email = f"candidate_{rand_id}@example.com"
    password = "SecurePassword@123"

    # 1. Register candidate
    reg_res = client.post(
        "/auth/register",
        json={"name": "Morgan Alex", "email": email, "password": password},
    )
    assert reg_res.status_code == 201, f"Register failed: {reg_res.text}"
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print("  [PASS] Candidate registered successfully.")

    # 2. Upload PDF resume
    pdf_bytes = create_in_memory_pdf(SAMPLE_RESUME_TEXT)
    upload_res = client.post(
        "/profile/upload-resume",
        headers=headers,
        files={"file": ("alex_resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload_res.status_code == 200, f"Upload failed: {upload_res.text}"
    upload_data = upload_res.json()
    assert upload_data["completeness_score"] >= 80
    assert len(upload_data["domain_alignments"]) >= 4
    assert len(upload_data["profile"]["skills"]) >= 10
    print(f"  [PASS] POST /profile/upload-resume analyzed resume. Score: {upload_data['completeness_score']}%")

    # 3. Get candidate profile
    me_res = client.get("/profile/me", headers=headers)
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert me_data["full_name"] == "Alex Morgan"
    assert me_data["email"] == "alex.morgan@university.edu"
    print("  [PASS] GET /profile/me returned verified candidate profile.")

    # 4. Get dynamic domain analysis
    analysis_res = client.get("/profile/me/analysis", headers=headers)
    assert analysis_res.status_code == 200
    analysis_data = analysis_res.json()
    assert len(analysis_data["domain_alignments"]) >= 4
    assert "primary_subject" in analysis_data["planning_directives"]
    print(f"  [PASS] GET /profile/me/analysis formulated directives: {analysis_data['planning_directives']}")

    # 5. Candidate updates profile manually
    update_res = client.put(
        "/profile/me",
        headers=headers,
        json={"phone": "+1 (555) 999-8888", "experience_years": 3.0},
    )
    assert update_res.status_code == 200
    updated_data = update_res.json()
    assert updated_data["phone"] == "+1 (555) 999-8888"
    assert updated_data["experience_years"] == 3.0
    print("  [PASS] PUT /profile/me updated profile attributes.")

    # 6. Upload DOCX resume
    docx_bytes = create_in_memory_docx(SAMPLE_RESUME_TEXT)
    docx_res = client.post(
        "/profile/upload-resume",
        headers=headers,
        files={"file": ("alex_resume.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert docx_res.status_code == 200
    print("  [PASS] POST /profile/upload-resume parsed DOCX resume.")


def test_4_edge_cases_and_security():
    print("\n--- TEST 4: Edge Cases & Security Rules ---")
    rand_id = random.randint(10000, 99999)
    email = f"candidate_{rand_id}@example.com"
    reg_res = client.post(
        "/auth/register",
        json={"name": "Tester", "email": email, "password": "Password123!"},
    )
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Reject forbidden file extension (.exe)
    bad_file = client.post(
        "/profile/upload-resume",
        headers=headers,
        files={"file": ("malicious.exe", b"binary content", "application/octet-stream")},
    )
    assert bad_file.status_code == 400
    print("  [PASS] Rejected non-resume executable file with 400 Bad Request.")

    # 2. Reject empty file
    empty_file = client.post(
        "/profile/upload-resume",
        headers=headers,
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty_file.status_code == 400
    print("  [PASS] Rejected empty file with 400 Bad Request.")

    # 3. Reject unauthenticated request
    unauth = client.post(
        "/profile/upload-resume",
        files={"file": ("resume.pdf", b"test", "application/pdf")},
    )
    assert unauth.status_code == 401
    print("  [PASS] Rejected unauthenticated upload with 401 Unauthorized.")


if __name__ == "__main__":
    print("Running SmartInterview Phase 2 Test Suite (Profile Agent & Resume Parser)...")
    test_1_resume_parsers()
    test_2_profile_agent_analysis()
    test_3_api_resume_upload_and_profile_flow()
    test_4_edge_cases_and_security()
    print("\n=======================================================")
    print("ALL PHASE 2 TESTS PASSED SUCCESSFULLY! (4/4 PASSED)")
    print("=======================================================")
