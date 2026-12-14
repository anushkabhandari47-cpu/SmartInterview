import os
import sys
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import pytest
from fastapi.testclient import TestClient

from main import app
from database import init_db, SessionLocal
from app.models.user import User
from app.models.candidate import CandidateProfile
from app.models.subject import Subject
from app.models.learner import LearnerTopicMastery
from app.models.interview import InterviewSession, InterviewInteraction
from app.models.question import Question
from app.services.interview_service import InterviewService
from app.services.adaptive_engine import AdaptiveInterviewEngine
from app.services.learner_service import LearnerModelService
from app.schemas.interview import InterviewCreateRequest

client = TestClient(app)


def setup_module():
    """Ensure database schema is initialized and migrated."""
    init_db()


def test_1_no_subject_selection_and_resume_influence():
    """
    Verify:
    1. Candidate can start an interview without selecting any subject (subject=None).
    2. Candidate profile skills, projects, and experience automatically determine subject, topic, and difficulty.
    """
    db = SessionLocal()
    try:
        import random
        rand = random.randint(10000, 99999)
        email = f"candidate_adaptive_{rand}@example.com"
        
        # 1. Register candidate with networks & distributed cache experience
        reg_res = client.post(
            "/auth/register",
            json={"name": f"Alex Networker {rand}", "email": email, "password": "Password@123"}
        )
        assert reg_res.status_code == 201
        token = reg_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        user_id = reg_res.json()["user"]["id"]

        # 2. Upload resume containing networking & distributed caching
        resume_text = f"""
        Alex Networker {rand}
        EDUCATION:
        B.Tech in Computer Science - Class of 2022
        EXPERIENCE:
        2.5 years of experience in network engineering and backend microservices.
        SKILLS:
        Computer Networks, TCP/IP, UDP, Routing Protocols, BGP, OSPF, Socket Programming, Python, Linux
        PROJECTS:
        Distributed Cache Engine: Built a resilient distributed key-value store with custom TCP replication protocol.
        """
        upload_res = client.post(
            "/profile/upload-resume",
            headers=headers,
            files={"file": ("resume.txt", resume_text.encode("utf-8"), "text/plain")}
        )
        assert upload_res.status_code == 200

        # 3. Create interview session WITHOUT subject selection (subject is omitted/None)
        start_res = client.post(
            "/interviews",
            headers=headers,
            json={
                "total_questions": 3,
                "question_type": "conceptual",
            }
        )
        assert start_res.status_code == 201, f"Failed to start interview: {start_res.text}"
        data = start_res.json()

        # Verify subject was automatically inferred as Computer Networks (CN)
        assert data["session"]["subject"] in ["CN", "COMPREHENSIVE"]
        assert data["question"]["subject"] == "CN"
        assert data["question"]["difficulty"] in ["easy", "hard", "beginner"]
        # Question text should be grounded in topic & internal knowledge
        assert len(data["question"]["question_text"]) > 20
        assert data["question"]["adaptive_explanation"] is not None
        assert "CN" in str(data["question"]["adaptive_explanation"]) or "Computer Networks" in str(data["question"]["adaptive_explanation"])

    finally:
        db.close()


def test_2_strong_answer_escalates_difficulty_and_broadens_topics():
    """
    Verify:
    1. Strong answer (>= 75%) increases/escalates difficulty or deepens topic.
    2. Learner model mastery score increases.
    3. Next question reflects higher cognitive depth or untried topic exploration (breadth).
    """
    db = SessionLocal()
    try:
        import random
        rand = random.randint(10000, 99999)
        email = f"strong_cand_{rand}@example.com"
        reg = client.post(
            "/auth/register",
            json={"name": f"Strong Candidate {rand}", "email": email, "password": "Password@123"}
        )
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        user_id = reg.json()["user"]["id"]

        # Start interview at beginner difficulty
        start_res = client.post(
            "/interviews",
            headers=headers,
            json={
                "subject": "CN",
                "difficulty": "beginner",
                "total_questions": 3,
                "question_type": "conceptual",
            }
        )
        assert start_res.status_code == 201
        session_id = start_res.json()["session"]["id"]
        interaction_id = start_res.json()["question"]["interaction_id"]
        question_id = start_res.json()["question"]["question_id"]
        initial_topic = start_res.json()["question"]["topic"]

        # Use the source-grounded reference answer for the persisted question snapshot.
        source_question = db.query(Question).filter(Question.id == question_id).one()
        strong_answer = source_question.reference_answer

        ans_res = client.post(
            f"/interviews/{session_id}/interactions/{interaction_id}/answer",
            headers=headers,
            json={"answer": strong_answer, "duration_seconds": 45}
        )
        assert ans_res.status_code == 204

        # Check immediate evaluation
        eval_res = client.get(
            f"/interviews/{session_id}/interactions/{interaction_id}/evaluation",
            headers=headers
        )
        assert eval_res.status_code == 200
        score = eval_res.json()["overall_score"]
        assert score >= 75.0, f"Expected strong score >= 75.0, got {score}"

        # Verify Learner Model updated in DB
        subject = db.query(Subject).filter(Subject.code == "CN").first()
        mastery = (
            db.query(LearnerTopicMastery)
            .filter(LearnerTopicMastery.user_id == user_id, LearnerTopicMastery.topic == initial_topic)
            .first()
        )
        assert mastery is not None
        assert mastery.mastery_score >= 0.60
        assert mastery.correct_attempts >= 1

        # Request Next Question -> should escalate difficulty from beginner to easy
        next_q_res = client.post(
            f"/interviews/{session_id}/next",
            headers=headers
        )
        assert next_q_res.status_code == 200
        next_q = next_q_res.json()
        assert next_q["difficulty"] in ["beginner", "easy"], f"Expected difficulty 'easy', got {next_q['difficulty']}"
        assert next_q["adaptive_explanation"] is not None
        assert next_q["adaptive_explanation"]["difficulty_adjustment"] == "escalated"
        assert "Demonstrated competence" in next_q["adaptive_explanation"]["rationale"] or "escalated" in next_q["adaptive_explanation"]["rationale"]

    finally:
        db.close()


def test_3_weak_answer_scaffolds_difficulty_and_follow_up(monkeypatch):
    """
    Verify:
    1. Weak or partial answer triggers targeted follow-up or scaffolds difficulty down.
    2. Learner model accurately records low mastery.
    """
    from app.rag.retriever import MetadataAwareRetriever

    monkeypatch.setattr(
        MetadataAwareRetriever,
        "retrieve_context_string",
        lambda self, query, subject, top_k=3, topic=None: (
            f"--- [Reference 1 | Subject: CN | Source: cn-notes.txt | Topic: {topic or 'Computer Networks'} ---\n"
            f"The topic is {topic or 'Computer Networks'}. The sender transmits frames. The receiver returns an "
            "acknowledgment. A sequence number identifies each frame, and the sliding window tracks outstanding frames."
        ),
    )

    db = SessionLocal()
    try:
        import random
        rand = random.randint(10000, 99999)
        email = f"weak_cand_{rand}@example.com"
        reg = client.post(
            "/auth/register",
            json={"name": f"Struggling Candidate {rand}", "email": email, "password": "Password@123"}
        )
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        user_id = reg.json()["user"]["id"]

        # Start interview at hard difficulty
        start_res = client.post(
            "/interviews",
            headers=headers,
            json={
                "subject": "CN",
                "difficulty": "hard",
                "total_questions": 3,
                "question_type": "reasoning",
            }
        )
        assert start_res.status_code == 201
        session_id = start_res.json()["session"]["id"]
        interaction_id = start_res.json()["question"]["interaction_id"]
        initial_topic = start_res.json()["question"]["topic"]

        # Submit a weak, vague response
        weak_answer = "TCP is fast and UDP is slow or maybe the other way around. Packets just move across cables."

        ans_res = client.post(
            f"/interviews/{session_id}/interactions/{interaction_id}/answer",
            headers=headers,
            json={"answer": weak_answer, "duration_seconds": 15}
        )
        assert ans_res.status_code == 204

        # Check evaluation score
        eval_res = client.get(
            f"/interviews/{session_id}/interactions/{interaction_id}/evaluation",
            headers=headers
        )
        score = eval_res.json()["overall_score"]
        assert score < 50.0

        # Request Next Question -> should scaffold difficulty down from hard to easy
        next_q_res = client.post(
            f"/interviews/{session_id}/next",
            headers=headers
        )
        assert next_q_res.status_code == 200
        next_q = next_q_res.json()
        assert next_q["difficulty"] in ["easy", "beginner", "medium"]
        assert next_q["adaptive_explanation"]["difficulty_adjustment"] == "scaffolded"
        assert "scaffold" in next_q["adaptive_explanation"]["rationale"].lower() or "reducing" in next_q["adaptive_explanation"]["rationale"].lower()

    finally:
        db.close()


def test_4_question_generation_rejects_unexplained_topic_term_lists():
    """A list of technical names alone cannot support explanatory interview questions."""
    from app.agents.question_agent import QuestionAgent
    from app.services.question_quality import QuestionQualityError

    context = (
        "--- [Reference 1 | Topic: TCP Congestion Control] ---\n"
        "TCP Slow Start, Congestion Avoidance, Fast Retransmit, and Fast Recovery."
    )
    with pytest.raises(QuestionQualityError, match="Could not produce a clear"):
        QuestionAgent().formulate_question(
            question_type="conceptual",
            topic="TCP Congestion Control",
            subject_name="Computer Networks",
            context=context,
        )


def test_5_learner_model_continuous_bayesian_tracking():
    """
    Verify continuous learner model updates:
    - Multiple evaluations update mastery score progressively
    - Status transitions from weak -> developing -> mastered
    """
    db = SessionLocal()
    try:
        import random
        rand = random.randint(10000, 99999)
        email = f"learner_cand_{rand}@example.com"
        reg = client.post(
            "/auth/register",
            json={"name": f"Learner Candidate {rand}", "email": email, "password": "Password@123"}
        )
        user_id = reg.json()["user"]["id"]
        subject = db.query(Subject).first()
        learner_service = LearnerModelService(db)

        # 1. Low score attempt
        m1 = learner_service.update_mastery(user_id, subject.id, "B-Trees", 30.0)
        assert m1.mastery_score < 0.50

        # 2. Moderate score attempt
        m2 = learner_service.update_mastery(user_id, subject.id, "B-Trees", 65.0)
        assert m2.mastery_score > m1.mastery_score

        # 3. Multiple high score attempts
        m3 = learner_service.update_mastery(user_id, subject.id, "B-Trees", 95.0)
        m4 = learner_service.update_mastery(user_id, subject.id, "B-Trees", 98.0)
        assert m4.mastery_score >= 0.70

        # Verify mastery profile API
        token = reg.json()["access_token"]
        prof_res = client.get("/learner/mastery", headers={"Authorization": f"Bearer {token}"})
        assert prof_res.status_code == 200
        p_data = prof_res.json()
        assert p_data["total_topics_tracked"] >= 1
        assert p_data["masteries"][0]["topic"] == "B-Trees"
        assert p_data["masteries"][0]["total_attempts"] == 4

    finally:
        db.close()
