import random
import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from main import app
from app.core.database import SessionLocal
from app.models.question import Question
from app.rag.retriever import MetadataAwareRetriever

client = TestClient(app)


def test_1_frontend_build_artifacts_and_fastapi_mount():
    dist_dir = BASE_DIR / "frontend" / "dist"
    index_html = dist_dir / "index.html"

    assert dist_dir.exists(), "frontend/dist directory does not exist"
    assert index_html.exists(), "frontend/dist/index.html does not exist"
    assert index_html.stat().st_size > 200, "frontend/dist/index.html is unexpectedly small"

    # Verify FastAPI serves the static UI
    res = client.get("/ui/")
    assert res.status_code == 200
    assert "SmartInterview" in res.text or "<div id=\"root\">" in res.text

    # Verify root endpoint points to /ui
    root_res = client.get("/")
    assert root_res.status_code == 200
    assert root_res.json()["ui_url"] == "/ui"


def test_2_full_system_integration_all_phases(monkeypatch):
    # Mock RAG retriever for fast deterministic execution
    monkeypatch.setattr(
        MetadataAwareRetriever,
        "retrieve_context_string",
        lambda self, query, subject, top_k=3, topic=None: (
            f"--- [Reference 1] Source: internal_doc.pdf | Topic: {topic or 'general'} ---\n"
            "Official internal technical documentation on protocol layers and algorithms."
        ),
    )
    monkeypatch.setattr(
        MetadataAwareRetriever,
        "retrieve",
        lambda self, query, subject, top_k=3, topic=None: [
            {
                "score": 0.89,
                "content": f"Detailed reference guidelines for {topic or 'networking'}.",
                "topic": topic or "Transport Layer",
                "source": "knowledge_base/cn/CN_Unit_4.pdf",
                "chunk_id": 401,
            }
        ],
    )

    # 1. Candidate Authentication
    rand = random.randint(100000, 999999)
    email = f"phase10_{rand}@example.com"
    reg_res = client.post(
        "/auth/register",
        json={"name": "Alex FullStack", "email": email, "password": "Password123!"},
    )
    assert reg_res.status_code == 201
    auth_headers = {"Authorization": f"Bearer {reg_res.json()['access_token']}"}

    # 2. Candidate Profile & Resume
    profile_res = client.put(
        "/profile",
        headers=auth_headers,
        json={
            "phone": "+1 (555) 987-6543",
            "education": "B.Tech in Computer Science",
            "experience_years": 2.5,
            "target_role": "Backend Engineer",
            "skills": ["Python", "FastAPI", "TCP/IP", "OSI Model", "Algorithms", "React"],
        },
    )
    assert profile_res.status_code == 200
    p_data = profile_res.json()
    assert p_data["experience_years"] == 2.5
    analysis_res = client.get("/profile/me/analysis", headers=auth_headers)
    assert analysis_res.status_code == 200
    assert len(analysis_res.json()["domain_alignments"]) > 0


    # 3. Adaptive Interview Session Start (Phase 4/7)
    start_res = client.post(
        "/interviews",
        headers=auth_headers,
        json={
            "subject": "CN",
            "difficulty": "beginner",
            "question_type": "conceptual",
            "total_questions": 2,
        },
    )
    assert start_res.status_code == 201
    start_data = start_res.json()
    session_id = start_data["session"]["id"]
    q1_interaction_id = start_data["question"]["interaction_id"]
    question_id = start_data["question"]["question_id"]
    db = SessionLocal()
    try:
        source_answer = db.query(Question).filter(Question.id == question_id).one().reference_answer
    finally:
        db.close()
    assert start_data["question"]["adaptive_explanation"] is not None

    # 4. Submit Answer for Q1 (Phase 5 evaluation & Phase 6 learner update)
    ans1_res = client.post(
        f"/interviews/{session_id}/interactions/{q1_interaction_id}/answer",
        headers=auth_headers,
        json={
            "answer": source_answer,
            "duration_seconds": 35,
        },
    )
    assert ans1_res.status_code == 204

    # Verify Evaluation
    eval1_res = client.get(
        f"/interviews/{session_id}/interactions/{q1_interaction_id}/evaluation",
        headers=auth_headers,
    )
    assert eval1_res.status_code == 200
    assert eval1_res.json()["overall_score"] > 60.0

    # Verify Learner Model has tracked Q1 topic
    learner_res = client.get("/learner/mastery", headers=auth_headers)
    assert learner_res.status_code == 200
    assert learner_res.json()["total_topics_tracked"] >= 1

    # 5. Next Question (Phase 7 Adaptive transition)
    next_res = client.post(f"/interviews/{session_id}/next", headers=auth_headers)
    assert next_res.status_code == 200
    q2_data = next_res.json()
    assert q2_data["difficulty"] in ["easy", "beginner"]
    assert q2_data["adaptive_explanation"] is not None
    q2_interaction_id = q2_data["interaction_id"]

    # 6. Submit Answer for Q2 (Session completion)
    ans2_res = client.post(
        f"/interviews/{session_id}/interactions/{q2_interaction_id}/answer",
        headers=auth_headers,
        json={
            "answer": f"For {q2_data['topic']}, protocols coordinate packet delivery and network routing efficiently.",
            "duration_seconds": 25,
        },
    )
    assert ans2_res.status_code == 204

    # Verify Session Completed
    session_res = client.get(f"/interviews/{session_id}", headers=auth_headers)
    assert session_res.status_code == 200
    assert session_res.json()["status"] == "completed"
    assert session_res.json()["answered_questions"] == 2
    assert session_res.json()["overall_score"] > 0.0

    # 7. Recommendations Engine (Phase 8)
    recs_res = client.get(f"/recommendations/session/{session_id}", headers=auth_headers)
    assert recs_res.status_code == 200
    recs_data = recs_res.json()
    assert recs_data["session_id"] == session_id
    assert len(recs_data["recommendations"]) >= 1
    assert len(recs_data["recommendations"][0]["resources"]) >= 1
    print("\nFull System Integration (Phases 1-10) verified successfully!")
