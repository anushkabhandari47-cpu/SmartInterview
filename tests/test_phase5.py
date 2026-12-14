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
from app.services.evaluation_service import AnswerEvaluationService
from app.rag.retriever import MetadataAwareRetriever

client = TestClient(app)


@pytest.fixture
def auth_headers():
    email = f"phase5_{random.randint(100000, 999999)}@example.com"
    response = client.post(
        "/auth/register",
        json={"name": "Phase Five Candidate", "email": email, "password": "Password123!"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_1_semantic_similarity():
    evaluator = AnswerEvaluationService()
    ref = "The OSI model consists of seven layers: Physical, Data Link, Network, Transport, Session, Presentation, and Application."
    good_answer = "The OSI architecture divides networking into 7 distinct layers ranging from Physical and Data Link up to Presentation and Application."
    unrelated_answer = "Cooking pasta requires boiling salted water and simmering tomato sauce with garlic and herbs."

    score_good = evaluator.calculate_semantic_similarity(good_answer, ref)
    score_unrelated = evaluator.calculate_semantic_similarity(unrelated_answer, ref)

    print(f"\nSemantic score (good): {score_good:.2f}")
    print(f"Semantic score (unrelated): {score_unrelated:.2f}")

    assert score_good > 65.0, f"Expected high semantic similarity, got {score_good}"
    assert score_unrelated < 25.0, f"Expected low semantic similarity, got {score_unrelated}"


def test_2_concept_coverage():
    evaluator = AnswerEvaluationService()
    concepts = ["three-way handshake", "SYN", "ACK", "reliability", "sequence numbers"]
    answer = "TCP establishes connections using a three-way handshake with SYN, SYN-ACK, and ACK packets to provide reliable communication."

    concept_score, breakdown = evaluator.evaluate_concepts(answer, concepts)
    print(f"\nConcept score: {concept_score:.2f}")
    for item in breakdown:
        print(f"  Concept '{item['concept']}': covered={item['covered']} (confidence={item['confidence']})")

    assert concept_score >= 60.0
    covered_names = [c["concept"] for c in breakdown if c["covered"]]
    assert "three-way handshake" in covered_names
    assert "SYN" in covered_names
    assert "ACK" in covered_names


def test_3_misconception_detection():
    evaluator = AnswerEvaluationService()
    wrong_answer = "UDP is connection-oriented and guarantees delivery, whereas TCP is connectionless and unreliable."
    penalty, misconceptions = evaluator.detect_misconceptions(wrong_answer)

    print(f"\nDetected misconceptions: {misconceptions}")
    print(f"Penalty: {penalty}")

    assert len(misconceptions) >= 1
    assert penalty > 0.0
    assert any("TCP" in m or "UDP" in m for m in misconceptions)


def test_4_transparent_rubric_evaluation():
    evaluator = AnswerEvaluationService()
    result = evaluator.evaluate_answer(
        candidate_answer="The OSI reference model defines 7 abstraction layers for telecommunications. It includes the physical layer, data link layer, network layer, transport layer, session layer, presentation layer, and application layer. Each layer provides services to the layer above it.",
        question_text="Explain the structure and purpose of the OSI Model in computer networks.",
        reference_answer="The OSI model organizes network communication into seven layers: Physical, Data Link, Network, Transport, Session, Presentation, and Application.",
        expected_concepts=["7 layers", "Physical", "Data Link", "Network", "Transport", "Application"],
        topic="OSI Model",
    )

    print(f"\nEvaluation overall score: {result['overall_score']}")
    assert result["overall_score"] >= 75.0
    assert "transparent_rubric" in result
    rubric = result["transparent_rubric"]
    assert "scores" in rubric
    assert rubric["scores"]["semantic"] > 60.0
    assert rubric["scores"]["concept"] > 70.0
    assert len(result["feedback"]) > 10


def test_5_api_answer_evaluation_flow(monkeypatch, auth_headers):
    # Mock retriever for fast deterministic execution
    monkeypatch.setattr(
        MetadataAwareRetriever,
        "retrieve_context_string",
        lambda self, query, subject, top_k=3, topic=None: (
            "--- [Reference 1] Source: internal | Topic: OSI Model ---\n"
            "The OSI model defines 7 networking layers: Physical, Data Link, Network, Transport, Session, Presentation, Application."
        ),
    )

    # 1. Create interview
    create_res = client.post(
        "/interviews",
        headers=auth_headers,
        json={
            "subject": "CN",
            "difficulty": "easy",
            "question_type": "conceptual",
            "total_questions": 2,
        },
    )
    assert create_res.status_code == 201, create_res.text
    created_data = create_res.json()
    session_id = created_data["session"]["id"]
    interaction_id = created_data["question"]["interaction_id"]
    question_id = created_data["question"]["question_id"]
    db = SessionLocal()
    try:
        source_answer = db.query(Question).filter(Question.id == question_id).one().reference_answer
    finally:
        db.close()

    # 2. Submit answer (status code 204 to maintain backward compatibility)
    ans_res = client.post(
        f"/interviews/{session_id}/interactions/{interaction_id}/answer",
        headers=auth_headers,
        json={
            "answer": source_answer,
            "duration_seconds": 35,
        },
    )
    assert ans_res.status_code == 204, ans_res.text

    # 3. Retrieve evaluation detail
    eval_res = client.get(
        f"/interviews/{session_id}/interactions/{interaction_id}/evaluation",
        headers=auth_headers,
    )
    assert eval_res.status_code == 200, eval_res.text
    eval_data = eval_res.json()
    assert eval_data["interaction_id"] == interaction_id
    assert eval_data["overall_score"] > 50.0
    assert eval_data["semantic_score"] > 50.0
    assert "transparent_rubric" in eval_data
    assert len(eval_data["feedback"]) > 0
    assert eval_data["candidate_answer"] == source_answer
    assert eval_data["correct_answer"]

    # 4. Check session reflects overall score and interactions
    session_res = client.get(f"/interviews/{session_id}", headers=auth_headers)
    assert session_res.status_code == 200
    session_data = session_res.json()
    assert session_data["answered_questions"] == 1
    assert session_data["overall_score"] > 50.0
    assert len(session_data["interactions"]) == 1
    assert session_data["interactions"][0]["evaluation_score"] == eval_data["overall_score"]
    assert session_data["interactions"][0]["candidate_answer"] == eval_data["candidate_answer"]
    assert session_data["interactions"][0]["correct_answer"] == eval_data["correct_answer"]
