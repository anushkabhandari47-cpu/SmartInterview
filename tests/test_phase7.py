import random
import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from main import app
from app.services.adaptive_engine import AdaptiveInterviewEngine
from app.services.interview_service import InterviewService
from app.agents.question_agent import QuestionAgent
from app.agents.graph import AgenticInterviewWorkflow
from app.services.recommendation_service import RecommendationService
from app.rag.retriever import MetadataAwareRetriever
from app.models.subject import Subject

client = TestClient(app)


@pytest.fixture
def auth_headers():
    rand = random.randint(100000, 999999)
    email = f"phase7_{rand}@example.com"
    response = client.post(
        "/auth/register",
        json={"name": f"Phase Seven Candidate {rand}", "email": email, "password": "Password123!"},
    )
    assert response.status_code == 201, response.text
    yield {"Authorization": f"Bearer {response.json()['access_token']}"}
    from app.core.database import SessionLocal
    from app.models.candidate import CandidateProfile
    from app.models.interview import InterviewInteraction, InterviewSession
    from app.models.learner import LearnerTopicMastery
    from app.models.question import Question
    from app.models.recommendation import Recommendation
    from app.models.user import User, UserLoginHistory

    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email=email).first()
        if user:
            session_ids = [item.id for item in db.query(InterviewSession).filter_by(user_id=user.id).all()]
            question_ids = [
                item.question_id for item in db.query(InterviewInteraction).filter(
                    InterviewInteraction.session_id.in_(session_ids)
                ).all()
            ] if session_ids else []
            db.query(Recommendation).filter_by(user_id=user.id).delete(synchronize_session=False)
            db.query(InterviewInteraction).filter(
                InterviewInteraction.session_id.in_(session_ids)
            ).delete(synchronize_session=False) if session_ids else None
            db.query(InterviewSession).filter(InterviewSession.id.in_(session_ids)).delete(
                synchronize_session=False
            ) if session_ids else None
            if question_ids:
                db.query(Question).filter(Question.id.in_(question_ids)).delete(synchronize_session=False)
            db.query(LearnerTopicMastery).filter_by(user_id=user.id).delete(synchronize_session=False)
            db.query(CandidateProfile).filter_by(user_id=user.id).delete(synchronize_session=False)
            db.query(UserLoginHistory).filter_by(user_id=user.id).delete(synchronize_session=False)
            db.delete(user)
            db.commit()
    finally:
        db.close()


def test_1_difficulty_adjustment_rules():
    # Escalation on strong performance (>= 78%)
    diff, action = AdaptiveInterviewEngine.adjust_difficulty("beginner", 88.0)
    assert diff == "easy"
    assert action == "escalated"

    diff2, action2 = AdaptiveInterviewEngine.adjust_difficulty("easy", 92.0)
    assert diff2 == "medium"
    assert action2 == "escalated"

    # Scaffolding / de-escalation on low score (< 50%)
    diff3, action3 = AdaptiveInterviewEngine.adjust_difficulty("hard", 35.0)
    assert diff3 == "medium"
    assert action3 == "scaffolded"

    diff4, action4 = AdaptiveInterviewEngine.adjust_difficulty("easy", 42.0)
    assert diff4 == "beginner"
    assert action4 == "scaffolded"

    # Maintenance on moderate score (50-77%)
    diff5, action5 = AdaptiveInterviewEngine.adjust_difficulty("easy", 65.0)
    assert diff5 == "easy"
    assert action5 == "maintained"


def test_2_topic_and_followup_selection():
    available = ["OSI Model", "TCP/IP", "Routing Protocols", "DNS"]
    
    # Case A: Misconception or struggle -> Follow-up on same topic
    topic_a, trans_a, reason_a, is_fu_a = AdaptiveInterviewEngine.select_topic_and_strategy(
        available_topics=available,
        covered_topics=["OSI Model"],
        last_topic="OSI Model",
        last_score=40.0,
        missing_concepts=[], misconceptions=["Confused layer counts"],
        masteries={"OSI Model": 0.3},
    )
    assert topic_a == "OSI Model"
    assert is_fu_a is True
    assert trans_a == "deepened"

    # Case B: High score -> Broaden to untried topic
    topic_b, trans_b, reason_b, is_fu_b = AdaptiveInterviewEngine.select_topic_and_strategy(
        available_topics=available,
        covered_topics=["OSI Model"],
        last_topic="OSI Model",
        last_score=90.0,
        misconceptions=[],
        masteries={"OSI Model": 0.9, "TCP/IP": 0.4},
    )
    assert topic_b != "OSI Model"
    assert is_fu_b is False
    assert trans_b == "broadened"


def test_3_end_to_end_adaptive_interview_flow(monkeypatch, auth_headers):
    _stub_interview_evaluation(monkeypatch, [90, 90])
    monkeypatch.setattr(
        MetadataAwareRetriever,
        "retrieve_context_string",
        lambda self, query, subject, top_k=3, topic=None: (
            f"--- [Reference 1] Source: internal | Topic: {topic or 'general'} ---\n"
            "The OSI Reference Model organizes network communication into seven layers. TCP/IP Protocol Suite "
            "carries packets, UDP Protocol Datagrams carry payloads, and routing and forwarding choose paths. "
            "IP addressing and subnetting assign addresses. Flow control and sliding window manage transmission. "
            "Medium access control and CSMA/CD coordinate access. The data link layer detects errors. "
            "Connecting devices and topologies link network nodes. Application layer protocols exchange messages."
        ),
    )

    # 1. Start interview at beginner level
    create_res = client.post(
        "/interviews",
        headers=auth_headers,
        json={
            "subject": "CN",
            "difficulty": "beginner",
            "question_type": "conceptual",
            "total_questions": 2,
        },
    )
    assert create_res.status_code == 201, create_res.text
    session_data = create_res.json()["session"]
    question1_data = create_res.json()["question"]
    session_id = session_data["id"]
    interaction1_id = question1_data["interaction_id"]

    assert question1_data["difficulty"] == "beginner"
    assert question1_data["adaptive_explanation"] is not None
    assert "rationale" in question1_data["adaptive_explanation"]
    print(f"\nQ1 Explanation: {question1_data['adaptive_explanation']['rationale']}")

    # 2. Candidate provides an excellent answer to Question 1
    ans1_res = client.post(
        f"/interviews/{session_id}/interactions/{interaction1_id}/answer",
        headers=auth_headers,
        json={
            "answer": "The OSI model specifies seven logical layers: Physical, Data Link, Network, Transport, Session, Presentation, and Application. It enables modular networking.",
            "duration_seconds": 30,
        },
    )
    assert ans1_res.status_code == 204

    # 3. Request next adaptive question -> engine should escalate to easy difficulty!
    next_res = client.post(f"/interviews/{session_id}/next", headers=auth_headers)
    assert next_res.status_code == 200, next_res.text
    question2_data = next_res.json()

    print(f"Q2 Difficulty: {question2_data['difficulty']}")
    print(f"Q2 Explanation: {question2_data['adaptive_explanation']['rationale']}")

    assert question2_data["difficulty"] in ["beginner", "easy"]
    assert question2_data["adaptive_explanation"]["difficulty_adjustment"] == "escalated"
    interaction2_id = question2_data["interaction_id"]

    # 4. Candidate answers Question 2 relevant to the selected topic
    topic2 = question2_data["topic"]
    ans2_res = client.post(
        f"/interviews/{session_id}/interactions/{interaction2_id}/answer",
        headers=auth_headers,
        json={
            "answer": f"In networking, {topic2} is a medium access protocol designed to regulate channel access and coordinate transmission over shared communications media.",
            "duration_seconds": 25,
        },
    )
    assert ans2_res.status_code == 204


    # 5. Check session completion
    final_session_res = client.get(f"/interviews/{session_id}", headers=auth_headers)
    assert final_session_res.status_code == 200
    final_data = final_session_res.json()
    assert final_data["status"] == "completed"
    assert final_data["answered_questions"] == 2
    assert final_data["overall_score"] > 60.0

    # 6. Attempting to get question beyond total_questions should return 409
    overflow_res = client.post(f"/interviews/{session_id}/next", headers=auth_headers)
    assert overflow_res.status_code == 409


def _stub_interview_evaluation(monkeypatch, scores):
    score_iter = iter(scores)

    def evaluate(self, state):
        score = next(score_iter)
        return {
            "evaluation": {
                "overall_score": score,
                "semantic_score": score,
                "concept_score": score,
                "feedback": "Review the key concepts in the model answer.",
                "transparent_rubric": {"scores": {}},
            }
        }

    monkeypatch.setattr(AgenticInterviewWorkflow, "execute", evaluate)
    monkeypatch.setattr(
        MetadataAwareRetriever,
        "retrieve_context_string",
        lambda self, query, subject, top_k=3, topic=None: (
            f"--- [Reference 1 | Subject: {subject.upper()} | Source: cn-notes.txt | "
            f"Topic: {topic or 'Computer Networks'} ---\n"
            f"{topic or 'Computer Networks'}. The sender transmits frames. The receiver returns acknowledgments. "
            "Sequence numbers label packets. A sliding window tracks outstanding frames. Buffer capacity limits queued "
            "segments. Checksum values detect corrupted bits. A timeout triggers retransmission. Throughput measures "
            "bandwidth use. Connection state records protocol phase. Duplicate messages require filtering. Error codes "
            "identify malformed packets. Routing tables store destination addresses. Acknowledgment timers control "
            "retry intervals. Client requests reach server processes. The link layer delivers data units. Network nodes "
            "exchange messages. Congestion control limits traffic. Fragment size determines payload boundaries. "
            "Window size bounds sequence numbers. Delivery order follows acknowledgment state."
        ),
    )
    monkeypatch.setattr(
        RecommendationService,
        "generate_recommendations_for_session",
        lambda *args, **kwargs: [],
    )


@pytest.mark.parametrize("mode", ["text", "voice"])
def test_five_answer_streak_requires_persisted_continue_or_end(monkeypatch, auth_headers, mode):
    scores = [0] * 10
    _stub_interview_evaluation(monkeypatch, scores)
    created = client.post(
        "/interviews",
        headers=auth_headers,
        json={"subject": "CN", "mode": mode, "total_questions": 20},
    )
    assert created.status_code == 201, created.text
    assert created.json()["session"]["mode"] == mode
    session_id = created.json()["session"]["id"]
    question = created.json()["question"]

    last_evaluation = None
    last_interaction_id = None
    for index, score in enumerate(scores):
        if index:
            next_response = client.post(f"/interviews/{session_id}/next", headers=auth_headers)
            assert next_response.status_code == 200, next_response.text
            question = next_response.json()

        answer = f"candidate answer {index + 1}"
        submit_response = client.post(
            f"/interviews/{session_id}/interactions/{question['interaction_id']}/answer",
            headers=auth_headers,
            json={"answer": answer, "duration_seconds": 5},
        )
        assert submit_response.status_code == 204

        evaluation_response = client.get(
            f"/interviews/{session_id}/interactions/{question['interaction_id']}/evaluation",
            headers=auth_headers,
        )
        assert evaluation_response.status_code == 200
        evaluation = evaluation_response.json()
        last_evaluation = evaluation
        last_interaction_id = question["interaction_id"]
        assert evaluation["candidate_answer"] == answer
        assert evaluation["correct_answer"]

        session = client.get(f"/interviews/{session_id}", headers=auth_headers).json()
        assert session["interactions"][-1]["candidate_answer"] == answer
        assert session["interactions"][-1]["correct_answer"] == evaluation["correct_answer"]
        if index == 4:
            decision = evaluation["transparent_rubric"]["streak_decision"]
            assert decision["decision"] == "pending"
            assert session["status"] == "in_progress"
            from app.core.database import SessionLocal
            from app.models.interview import InterviewSession
            db = SessionLocal()
            try:
                persisted_session = db.query(InterviewSession).filter_by(id=session_id).one()
                assert persisted_session.consecutive_incorrect_answers == 5
            finally:
                db.close()
            blocked_next = client.post(f"/interviews/{session_id}/next", headers=auth_headers)
            assert blocked_next.status_code == 409
            duplicate_answer = client.post(
                f"/interviews/{session_id}/interactions/{question['interaction_id']}/answer",
                headers=auth_headers,
                json={"answer": answer, "duration_seconds": 5},
            )
            assert duplicate_answer.status_code == 204
            continue_response = client.post(
                f"/interviews/{session_id}/streak-decision",
                headers=auth_headers,
                json={"interaction_id": question["interaction_id"], "decision": "continue"},
            )
            assert continue_response.status_code == 200
            assert continue_response.json()["status"] == "in_progress"
            db = SessionLocal()
            try:
                persisted_session = db.query(InterviewSession).filter_by(id=session_id).one()
                assert persisted_session.consecutive_incorrect_answers == 0
            finally:
                db.close()
            duplicate_continue = client.post(
                f"/interviews/{session_id}/streak-decision",
                headers=auth_headers,
                json={"interaction_id": question["interaction_id"], "decision": "continue"},
            )
            assert duplicate_continue.status_code == 200

    assert last_evaluation["transparent_rubric"]["streak_decision"]["decision"] == "pending"
    end_response = client.post(
        f"/interviews/{session_id}/streak-decision",
        headers=auth_headers,
        json={"interaction_id": last_interaction_id, "decision": "end"},
    )
    assert end_response.status_code == 200
    assert end_response.json()["status"] == "terminated"
    assert "Candidate ended" in end_response.json()["completion_reason"]
    duplicate_end = client.post(
        f"/interviews/{session_id}/streak-decision",
        headers=auth_headers,
        json={"interaction_id": last_interaction_id, "decision": "end"},
    )
    assert duplicate_end.status_code == 200


def test_interview_unit_choices_are_index_backed_and_enforced(auth_headers):
    from app.core.database import SessionLocal
    from app.models.interview import InterviewInteraction, InterviewSession
    from app.models.question import Question
    from app.models.subject import Subject
    from app.rag.vector_store import extract_source_unit, get_shared_vector_store

    indexed_subjects = client.get("/system/subjects").json()
    subject_data = next(subject for subject in indexed_subjects if subject["eligible_units"])
    unit_number = subject_data["eligible_units"][0]
    selected_source = next(source for source in subject_data["sources"] if source["unit_number"] == unit_number)
    assert not {"filename", "source", "chunk_id"}.intersection(selected_source)
    created = client.post(
        "/interviews",
        headers=auth_headers,
        json={
            "subject": subject_data["code"],
            "unit_number": unit_number,
            "source_ids": [selected_source["id"]],
            "total_questions": 2,
        },
    )
    assert created.status_code == 201, created.text
    session_id = created.json()["session"]["id"]
    initial_question_id = created.json()["question"]["interaction_id"]
    mode_voice = client.patch(
        f"/interviews/{session_id}/mode",
        headers=auth_headers,
        json={"mode": "voice"},
    )
    assert mode_voice.status_code == 200, mode_voice.text
    assert mode_voice.json()["id"] == session_id
    assert mode_voice.json()["mode"] == "voice"
    assert mode_voice.json()["current_question"]["interaction_id"] == initial_question_id
    mode_text = client.patch(
        f"/interviews/{session_id}/mode",
        headers=auth_headers,
        json={"mode": "text"},
    )
    assert mode_text.status_code == 200, mode_text.text
    assert mode_text.json()["id"] == session_id
    assert mode_text.json()["mode"] == "text"
    assert mode_text.json()["current_question"]["interaction_id"] == initial_question_id

    db = SessionLocal()
    try:
        session = db.query(InterviewSession).filter_by(id=session_id).one()
        subject = db.query(Subject).filter_by(id=session.subject_id).one()
        assert session.unit_number == unit_number
        assert session.source_document_ids == [selected_source["id"]]
        _, metadata = get_shared_vector_store().get_or_load_index(subject.code)
        eligible_sources = {
            entry["content"] for entry in metadata
            if extract_source_unit(entry.get("source", "")) == unit_number
            and entry.get("document_id") == selected_source["id"]
        }
        context = __import__("app.services.interview_service", fromlist=["InterviewService"]).InterviewService(db)._context(
            subject, session.interactions[0].question.topic, None, unit_number, [selected_source["id"]]
        )
        assert eligible_sources
        assert any(content in context for content in eligible_sources)
        other_source_contents = {
            entry["content"] for entry in metadata
            if entry.get("document_id") != selected_source["id"]
        }
        assert not any(content in context for content in other_source_contents)
        assert "Similarity:" not in context
        assert not any(Path(source["label"]).name in context for source in subject_data["sources"])
    finally:
        question_ids = [
            item.question_id for item in db.query(InterviewInteraction).filter_by(session_id=session_id).all()
        ]
        db.query(InterviewInteraction).filter_by(session_id=session_id).delete(synchronize_session=False)
        db.query(InterviewSession).filter_by(id=session_id).delete(synchronize_session=False)
        if question_ids:
            db.query(Question).filter(Question.id.in_(question_ids)).delete(synchronize_session=False)
        db.commit()
        db.close()

    unavailable_unit = next(unit for unit in range(1, 11) if unit not in subject_data["eligible_units"])
    rejected = client.post(
        "/interviews",
        headers=auth_headers,
        json={"subject": subject_data["code"], "unit_number": unavailable_unit, "total_questions": 2},
    )
    assert rejected.status_code == 422


def test_topic_from_context_preserves_supported_punctuation():
    context = (
        "--- [Reference 1 | Subject: CN | Source: cn-notes.txt | "
        "Topic: Flow Control & Sliding Window ---\n"
        "Flow Control uses a sliding window to manage transmission."
    )

    topic = InterviewService._topic_from_context(
        Subject(code="CN"),
        context,
        "Flow Control & Sliding Window",
    )

    assert topic == "Flow Control & Sliding Window"


def test_question_generation_uses_supported_source_action_relations():
    context = (
        "--- [Reference 1 | Subject: CN | Source: cn-notes.txt | "
        "Topic: Network Routing ---\n"
        "Routing tables store destination addresses. "
        "Fragment size determines payload boundaries. "
        "Acknowledgment timers control retry intervals. "
        "Error codes identify malformed packets."
    )

    question = QuestionAgent().formulate_question(
        question_type="conceptual",
        topic="Network Routing",
        subject_name="Computer Networks",
        context=context,
        difficulty="medium",
        subject_code="CN",
    )

    assert question["question_text"] == "How do routing tables store destination addresses?"


def test_interview_completes_after_twenty_answers(monkeypatch, auth_headers):
    _stub_interview_evaluation(monkeypatch, [90] * 20)
    created = client.post(
        "/interviews",
        headers=auth_headers,
        json={"subject": "CN", "total_questions": 20},
    )
    assert created.status_code == 201, created.text
    session_id = created.json()["session"]["id"]
    question = created.json()["question"]
    first_topic = question["topic"]

    for index in range(20):
        if index:
            next_response = client.post(f"/interviews/{session_id}/next", headers=auth_headers)
            assert next_response.status_code == 200, next_response.text
            question = next_response.json()
            if index == 1:
                assert question["topic"] != first_topic
        answer_response = client.post(
            f"/interviews/{session_id}/interactions/{question['interaction_id']}/answer",
            headers=auth_headers,
            json={"answer": f"strong answer {index + 1}", "duration_seconds": 5},
        )
        assert answer_response.status_code == 204
        session = client.get(f"/interviews/{session_id}", headers=auth_headers).json()
        if index < 19:
            assert session["status"] == "in_progress"

    assert session["status"] == "completed"
    assert session["answered_questions"] == 20
    assert "20 planned questions" in session["completion_reason"]
