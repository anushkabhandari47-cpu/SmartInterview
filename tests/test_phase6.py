import random
import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from main import app
from database import SessionLocal
from app.models.subject import Subject
from app.models.user import User
from app.models.question import Question
from app.services.learner_service import LearnerModelService
from app.rag.retriever import MetadataAwareRetriever

client = TestClient(app)


@pytest.fixture
def auth_candidate():
    rand = random.randint(100000, 999999)
    email = f"phase6_{rand}@example.com"
    response = client.post(
        "/auth/register",
        json={"name": f"Phase Six Candidate {rand}", "email": email, "password": "Password123!"},
    )
    assert response.status_code == 201, response.text
    data = response.json()
    return {
        "user_id": data["user"]["id"],
        "email": email,
        "token": data["access_token"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }


def test_1_learner_mastery_updates():
    db = SessionLocal()
    try:
        service = LearnerModelService(db)
        # Create a test subject if not exists
        subject = db.query(Subject).first()
        if not subject:
            subject = Subject(name="Computer Networks", code="cn", description="Networking", is_active=True)
            db.add(subject)
            db.commit()
            db.refresh(subject)

        # Unique user id for test
        test_user_id = 999990 + random.randint(1, 999)

        # 1. Initial attempt: Good score (85)
        rec1 = service.update_mastery(test_user_id, subject.id, "OSI Model", 85.0)
        assert rec1.total_attempts == 1
        assert rec1.correct_attempts == 1
        assert rec1.mastery_score > 0.60
        first_mastery = rec1.mastery_score
        print(f"\nInitial mastery after score 85: {first_mastery}")

        # 2. Second attempt: Even better score (95) -> should increase mastery
        rec2 = service.update_mastery(test_user_id, subject.id, "OSI Model", 95.0)
        assert rec2.total_attempts == 2
        assert rec2.correct_attempts == 2
        assert rec2.mastery_score > first_mastery
        print(f"Mastery after score 95: {rec2.mastery_score}")

        # 3. Third attempt on different topic: Poor score (20) -> should be weak
        rec3 = service.update_mastery(test_user_id, subject.id, "Routing Protocols", 20.0)
        assert rec3.total_attempts == 1
        assert rec3.correct_attempts == 0
        assert rec3.mastery_score < 0.50
        print(f"Mastery after score 20 on Routing: {rec3.mastery_score}")

        # 4. Check profile diagnostic classification
        profile = service.get_user_mastery_profile(test_user_id)
        assert profile["total_topics_tracked"] == 2
        assert "OSI Model" in profile["strong_topics"] or "OSI Model" in profile["developing_topics"]
        assert "Routing Protocols" in profile["weak_topics"]

        # 5. Clean up
        service.reset_mastery(test_user_id)
        profile_after = service.get_user_mastery_profile(test_user_id)
        assert profile_after["total_topics_tracked"] == 0
    finally:
        db.close()


def test_2_api_learner_mastery_flow(monkeypatch, auth_candidate):
    monkeypatch.setattr(
        MetadataAwareRetriever,
        "retrieve_context_string",
        lambda self, query, subject, top_k=3, topic=None: (
            "--- [Reference 1] Source: internal | Topic: Transport Layer ---\n"
            "TCP provides reliable, ordered, and error-checked transmission of packets."
        ),
    )

    headers = auth_candidate["headers"]

    # 1. Initially, learner mastery profile is empty
    init_res = client.get("/learner/mastery", headers=headers)
    assert init_res.status_code == 200, init_res.text
    assert init_res.json()["total_topics_tracked"] == 0

    # 2. Create interview session and submit an answer
    create_res = client.post(
        "/interviews",
        headers=headers,
        json={
            "subject": "CN",
            "difficulty": "easy",
            "question_type": "conceptual",
            "total_questions": 2,
        },
    )
    assert create_res.status_code == 201, create_res.text
    session_id = create_res.json()["session"]["id"]
    interaction_id = create_res.json()["question"]["interaction_id"]
    source_topic = create_res.json()["question"]["topic"]
    source_question_id = create_res.json()["question"]["question_id"]
    db = SessionLocal()
    try:
        source_answer = db.query(Question).filter(Question.id == source_question_id).one().reference_answer
    finally:
        db.close()

    answer_res = client.post(
        f"/interviews/{session_id}/interactions/{interaction_id}/answer",
        headers=headers,
        json={
            "answer": source_answer,
            "duration_seconds": 40,
        },
    )
    assert answer_res.status_code == 204

    # 3. Check /learner/mastery now tracks the selected indexed topic
    mastery_res = client.get("/learner/mastery", headers=headers)
    assert mastery_res.status_code == 200
    m_data = mastery_res.json()
    assert m_data["total_topics_tracked"] == 1
    item = m_data["masteries"][0]
    assert item["topic"] == source_topic
    assert item["mastery_score"] > 0.50
    assert item["total_attempts"] == 1
    print(f"\nAPI verified: topic '{item['topic']}' mastery={item['mastery_score']} ({item['status']})")
