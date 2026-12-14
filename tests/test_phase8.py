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
from app.models.interview import InterviewSession, InterviewInteraction
from app.models.question import Question
from app.models.recommendation import Recommendation
from app.models.user import User
from app.services.recommendation_service import RecommendationService
from app.rag.retriever import MetadataAwareRetriever

client = TestClient(app)


@pytest.fixture
def auth_headers():
    rand = random.randint(100000, 999999)
    email = f"phase8_{rand}@example.com"
    response = client.post(
        "/auth/register",
        json={"name": f"Phase Eight Candidate {rand}", "email": email, "password": "Password123!"},
    )
    assert response.status_code == 201, response.text
    yield {"Authorization": f"Bearer {response.json()['access_token']}"}
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email=email).first()
        if user:
            from app.models.candidate import CandidateProfile
            from app.models.learner import LearnerTopicMastery
            from app.models.user import UserLoginHistory

            sessions = db.query(InterviewSession).filter_by(user_id=user.id).all()
            session_ids = [session.id for session in sessions]
            question_ids = [
                interaction.question_id
                for interaction in db.query(InterviewInteraction).filter(
                    InterviewInteraction.session_id.in_(session_ids)
                ).all()
            ] if session_ids else []
            if session_ids:
                db.query(Recommendation).filter(Recommendation.session_id.in_(session_ids)).delete(synchronize_session=False)
                db.query(InterviewInteraction).filter(InterviewInteraction.session_id.in_(session_ids)).delete(synchronize_session=False)
                db.query(InterviewSession).filter(InterviewSession.id.in_(session_ids)).delete(synchronize_session=False)
            if question_ids:
                db.query(Question).filter(Question.id.in_(question_ids)).delete(synchronize_session=False)
            db.query(LearnerTopicMastery).filter_by(user_id=user.id).delete(synchronize_session=False)
            db.query(CandidateProfile).filter_by(user_id=user.id).delete(synchronize_session=False)
            db.query(UserLoginHistory).filter_by(user_id=user.id).delete(synchronize_session=False)
            db.delete(user)
            db.commit()
    finally:
        db.close()


def test_1_weak_topic_identification():
    db = SessionLocal()
    try:
        service = RecommendationService(db)
        # Mock session with interactions
        subject = db.query(Subject).first()
        if not subject:
            subject = Subject(name="Computer Networks", code="cn", is_active=True)
            db.add(subject)
            db.commit()

        session = InterviewSession(user_id=1, subject_id=subject.id, title="Test", status="completed")
        q1 = Question(subject_id=subject.id, topic="OSI Model", difficulty="beginner", question_type="conceptual", question_text="q1", reference_answer="a1", expected_concepts=[])
        q2 = Question(subject_id=subject.id, topic="Routing Protocols", difficulty="easy", question_type="conceptual", question_text="q2", reference_answer="a2", expected_concepts=[])
        
        i1 = InterviewInteraction(session=session, question=q1, question_order=1, candidate_answer="Good answer", evaluation_score=85.0)
        i2 = InterviewInteraction(
            session=session,
            question=q2,
            question_order=2,
            candidate_answer="Poor answer",
            evaluation_score=40.0,
            transparent_rubric={"misconceptions": ["Confused link-state and distance-vector"], "concept_breakdown": []},
        )
        session.interactions = [i1, i2]

        weak = service.identify_session_weak_topics(session)
        print(f"\nIdentified weak topics: {weak}")
        assert len(weak) == 1
        assert weak[0]["topic"] == "Routing Protocols"
        assert weak[0]["score"] == 40.0
        assert len(weak[0]["misconceptions"]) == 1
    finally:
        db.close()


def test_2_end_to_end_recommendation_flow(monkeypatch, auth_headers):
    # Mock RAG retriever to return internal knowledge citations
    monkeypatch.setattr(
        MetadataAwareRetriever,
        "retrieve",
        lambda self, query, subject, top_k=3, topic=None: [
            {
                "score": 0.88,
                "content": "Transmission Control Protocol (TCP) provides reliable, sequenced delivery with flow control and 3-way handshakes.",
                "topic": topic or "Transport Layer",
                "source": "knowledge_base/cn/CN_Unit_4_Transport_Layer.pdf",
                "chunk_id": 101,
            },
            {
                "score": 0.81,
                "content": "User Datagram Protocol (UDP) is a minimalist, connectionless transport protocol suitable for low-latency streaming.",
                "topic": topic or "Transport Layer",
                "source": "knowledge_base/cn/CN_Unit_4_Transport_Layer.pdf",
                "chunk_id": 102,
            },
        ],
    )
    monkeypatch.setattr(
        MetadataAwareRetriever,
        "retrieve_context_string",
        lambda self, query, subject, top_k=3, topic=None: (
            "--- [Reference 1] Source: CN_Unit_4.pdf | Topic: Transport Layer ---\n"
            "TCP is connection-oriented and provides reliable data transmission."
        ),
    )

    # 1. Create interview session
    create_res = client.post(
        "/interviews",
        headers=auth_headers,
        json={
            "subject": "CN",
            "difficulty": "easy",
            "question_type": "conceptual",
            "total_questions": 1,
        },
    )
    assert create_res.status_code == 201, create_res.text
    session_id = create_res.json()["session"]["id"]
    interaction_id = create_res.json()["question"]["interaction_id"]
    source_topic = create_res.json()["question"]["topic"]

    # 2. Candidate gives an answer containing a severe misconception
    ans_res = client.post(
        f"/interviews/{session_id}/interactions/{interaction_id}/answer",
        headers=auth_headers,
        json={
            "answer": "TCP is connectionless and unreliable, whereas UDP guarantees delivery.",
            "duration_seconds": 20,
        },
    )
    assert ans_res.status_code == 204

    # 3. Generate recommendations for this session
    gen_res = client.post(f"/recommendations/generate/{session_id}", headers=auth_headers)
    assert gen_res.status_code == 201, gen_res.text
    gen_data = gen_res.json()

    print(f"\nGenerated recommendations count: {len(gen_data['recommendations'])}")
    assert len(gen_data["recommendations"]) >= 1
    rec = gen_data["recommendations"][0]
    print(f"Topic: {rec['topic']}")
    print(f"Recommendation text: {rec['recommendation_text']}")
    print(f"Internal resources count: {len(rec['resources'])}")

    assert rec["topic"] == source_topic
    assert "Recommended because" in rec["recommendation_text"]
    assert len(rec["resources"]) >= 1
    assert not {"document_name", "source", "chunk_id", "document_id", "similarity_score"}.intersection(rec["resources"][0])
    assert "CN_Unit_4_Transport_Layer.pdf" not in str(rec["resources"])
    assert len(rec["resources"][0]["excerpt"]) > 0

    # 4. Fetch recommendations by session endpoint
    sess_rec_res = client.get(f"/recommendations/session/{session_id}", headers=auth_headers)
    assert sess_rec_res.status_code == 200
    sess_rec_data = sess_rec_res.json()
    assert sess_rec_data["session_id"] == session_id
    assert len(sess_rec_data["recommendations"]) == len(gen_data["recommendations"])

    # 5. Fetch all recommendations for the user
    all_recs_res = client.get("/recommendations", headers=auth_headers)
    assert all_recs_res.status_code == 200
    assert len(all_recs_res.json()) >= 1
