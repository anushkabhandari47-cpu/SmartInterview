import os
import sys
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app.services.evaluation_service import AnswerEvaluationService
from app.services.adaptive_engine import AdaptiveInterviewEngine
from app.services.interview_service import InterviewService
from app.services.interview_service import consecutive_weak_answer_count
from app.core.database import SessionLocal
from app.models.subject import Subject
from app.models.candidate import CandidateProfile
from app.schemas.interview import InterviewCreateRequest


def test_incorrect_answer_streak_resets_only_on_fully_correct_answers():
    from types import SimpleNamespace

    def interaction(order, quality, score):
        return SimpleNamespace(
            question_order=order,
            candidate_answer="answer",
            transparent_rubric={"quality": quality},
            evaluation_score=score,
        )

    separated_weak = [
        interaction(1, "weak", 20),
        interaction(2, "weak", 20),
        interaction(3, "correct", 90),
        interaction(4, "weak", 20),
        interaction(5, "weak", 20),
        interaction(6, "partially_correct", 60),
    ]
    assert consecutive_weak_answer_count(separated_weak) == 3

    five_weak = [interaction(order, "clearly_wrong", 0) for order in range(1, 6)]
    assert consecutive_weak_answer_count(five_weak) == 5

    partial_does_not_reset = [
        interaction(1, "clearly_wrong", 0),
        interaction(2, "clearly_wrong", 0),
        interaction(3, "minor_mistake", 45),
        interaction(4, "clearly_wrong", 0),
        interaction(5, "clearly_wrong", 0),
        interaction(6, "clearly_wrong", 0),
    ]
    assert consecutive_weak_answer_count(partial_does_not_reset) == 4

    fully_correct_resets = [
        interaction(1, "clearly_wrong", 0),
        interaction(2, "clearly_wrong", 0),
        interaction(3, "clearly_wrong", 0),
        interaction(4, "clearly_wrong", 0),
        interaction(5, "correct", 75),
    ]
    assert consecutive_weak_answer_count(fully_correct_resets) == 0


def test_clean_questions_no_pdf_references():
    """Verify generated questions never contain PDF filenames, reference headers, or source tags."""
    context_with_pdf = (
        "--- [Reference 1 | Document: SoftwareEngineering_Sommerville.pdf | Subject: SE | Topic: Agile Scrum] ---\n"
        "Scrum is an iterative agile framework with sprints, daily standups, sprint planning, and retrospectives."
    )
    
    question = AdaptiveInterviewEngine.generate_question_prompt(
        question_type="conceptual",
        topic="Agile Scrum",
        subject_name="Software Engineering",
        context=context_with_pdf,
        difficulty="beginner",
    )
    
    assert "SoftwareEngineering_Sommerville.pdf" not in question
    assert "--- [Reference" not in question
    assert "Use this internal reference" not in question
    assert "Scrum" in question
    assert len(question) > 20


def test_clean_model_answer_no_pdf_references():
    """Verify generated model answers are clean, structured, and free of PDF filenames."""
    context_with_pdf = (
        "--- [Reference 1 | Document: CN_KuroseRoss.pdf | Subject: CN | Topic: TCP 3-Way Handshake] ---\n"
        "The TCP three-way handshake uses SYN, SYN-ACK, and ACK packets to establish reliable sequence synchronization."
    )
    
    model_answer = AdaptiveInterviewEngine.generate_model_answer(
        topic="TCP 3-Way Handshake",
        subject_name="Computer Networks",
        question_type="conceptual",
        difficulty="easy",
        context=context_with_pdf,
    )
    
    assert "CN_KuroseRoss.pdf" not in model_answer
    assert "--- [Reference" not in model_answer
    assert "three-way handshake" in model_answer.lower()
    assert "Core Definition" not in model_answer
    assert "TCP three-way handshake uses SYN, SYN-ACK, and ACK packets" in model_answer
    assert model_answer.endswith(".")


def test_reference_answers_are_complete_source_grounded_sentences():
    context = (
        "--- [Reference 1 | Document: Example.pdf | Subject: CN | Topic: TCP] ---\n"
        "TCP uses a three-way handshake to establish a connection. The client sends SYN, "
        "the server responds with SYN-ACK, and the client completes the exchange with ACK."
    )
    answer = AdaptiveInterviewEngine.generate_model_answer(
        topic="TCP handshake",
        subject_name="Computer Networks",
        question_type="scenario",
        context=context,
    )
    assert answer == (
        "TCP uses a three-way handshake to establish a connection. The client sends SYN, "
        "the server responds with SYN-ACK, and the client completes the exchange with ACK."
    )
    assert "Example.pdf" not in answer
    assert "Then reproduce the issue" not in answer
    assert " Core Definition:" not in answer


def test_beginner_questions_are_complete_and_do_not_append_examples():
    question = AdaptiveInterviewEngine.generate_question_prompt(
        question_type="conceptual",
        topic="TCP Three-Way Handshake",
        subject_name="Computer Networks",
        context="TCP establishes a connection through a three-way handshake.",
        difficulty="beginner",
    )
    assert question == "How does TCP establish a connection through a three-way handshake?"
    assert question.endswith("?")
    assert "example" not in question.lower()


def test_interview_subjects_exclude_subjects_without_indexed_vectors():
    from types import SimpleNamespace

    class FakeQuery:
        def filter(self, *_args):
            return self

        def order_by(self, *_args):
            return self

        def all(self):
            return [SimpleNamespace(code="CN"), SimpleNamespace(code="EMPTY")]

    class FakeIndex:
        def __init__(self, total):
            self.ntotal = total

    service = InterviewService.__new__(InterviewService)
    service.db = SimpleNamespace(query=lambda _model: FakeQuery())
    service.store = SimpleNamespace(
        get_or_load_index=lambda code: (FakeIndex(2 if code == "CN" else 0), [])
    )

    assert [subject.code for subject in service._subjects()] == ["CN"]


def test_selected_source_filters_topics_when_metadata_ids_are_strings():
    from types import SimpleNamespace

    service = InterviewService.__new__(InterviewService)
    service.store = SimpleNamespace(get_or_load_index=lambda _code: (
        SimpleNamespace(ntotal=2),
        [
            {"source_id": "7", "unit_number": 1, "topic": "TCP Handshake"},
            {"source_id": "8", "unit_number": 1, "topic": "DNS Resolution"},
        ],
    ))
    InterviewService._topics_cache.pop("cn:1:7", None)

    topics = service._get_subject_topics(
        SimpleNamespace(code="CN"),
        unit_number=1,
        source_ids=[7],
    )

    assert topics == ["TCP Handshake"]


def test_vector_search_matches_selected_source_ids_from_string_metadata():
    import numpy as np

    from app.rag.vector_store import SubjectVectorStore

    class FakeIndex:
        ntotal = 2

        def search(self, _query_vector, _fetch_k):
            return np.array([[0.9, 0.8]], dtype=np.float32), np.array([[0, 1]])

    service = SubjectVectorStore.__new__(SubjectVectorStore)
    service.get_or_load_index = lambda _code: (
        FakeIndex(),
        [
            {"source_id": "7", "content": "Selected source", "topic": "TCP"},
            {"source_id": "8", "content": "Other source", "topic": "DNS"},
        ],
    )

    results = service.search(
        "CN",
        np.zeros((1, 384), dtype=np.float32),
        source_ids=[7],
    )

    assert [result["content"] for result in results] == ["Selected source"]


def test_reference_answer_prefers_sentences_relevant_to_selected_topic():
    context = (
        "Distributed systems coordinate work across multiple machines and services. "
        "A deployment can use monitoring to detect operational problems. "
        "TCP establishes connections through a three-way handshake using SYN, SYN-ACK, and ACK. "
        "A separate unrelated database index improves record lookup speed."
    )

    answer = AdaptiveInterviewEngine.generate_model_answer(
        topic="TCP handshake",
        subject_name="Computer Networks",
        context=context,
    )

    assert "TCP establishes connections" in answer
    assert "SYN-ACK" in answer
    assert "database index" not in answer


def test_reference_answer_targets_the_question_concept_within_its_topic():
    context = (
        "--- [Reference 1 | Subject: RDF | Source: flow-control.txt | Topic: Error Control] ---\n"
        "If the buffer begins to fill up, the receiver must be able to tell the sender to halt transmission "
        "until it is once again able to receive. ERROR CONTROL Error control is both error detection and error "
        "correction. It allows the receiver to inform the sender of frames lost or damaged in transmission."
    )

    answer = AdaptiveInterviewEngine.generate_model_answer(
        topic="Error Control",
        subject_name="Reliable Data Flow",
        context=context,
        question_text="What does the source state about the buffer in Error Control?",
    )

    assert answer.startswith("If the buffer begins to fill up")
    assert "error detection and error correction" not in answer


def test_expected_concepts_follow_the_source_supported_question_anchor():
    context = (
        "--- [Reference 1 | Subject: RDF | Source: flow-control.txt | Topic: Error Control] ---\n"
        "If the buffer begins to fill up, the receiver must be able to tell the sender to halt transmission "
        "until it is once again able to receive."
    )
    reference_answer = (
        "If the buffer begins to fill up, the receiver must be able to tell the sender to halt transmission "
        "until it is once again able to receive."
    )

    concepts = InterviewService._concepts(
        "Error Control",
        context,
        "RDF",
        "What does the buffer do in Error Control, according to the source?",
        reference_answer,
    )

    assert concepts == ["buffer"]


def test_simple_protocol_question_uses_a_specific_supported_concept():
    from app.services.question_quality import validate_question

    context = (
        "--- [Reference 1 | Subject: RDF | Source: flow-control.txt | Topic: Simplest Protocol] ---\n"
        "Simplest Protocol has no flow control and no error control mechanism."
    )
    question = AdaptiveInterviewEngine._generate_open_subject_question(
        topic="Simplest Protocol",
        context=context,
        question_type="conceptual",
        difficulty="beginner",
        previous_questions=["How does the source describe the sender within Flow Control?"],
    )

    assert "flow control" in question.casefold() or "error control" in question.casefold()
    assert "need for flow control" not in question.casefold()
    assert "the flow" not in question.casefold()
    assert validate_question(question, "Simplest Protocol", context, "beginner") == []


def test_topic_retrieval_retries_only_the_selected_subjects_indexed_topics():
    from fastapi import HTTPException
    from types import SimpleNamespace

    service = InterviewService.__new__(InterviewService)
    attempted = []

    def retrieve(_subject, topic, _profile, _unit_number=None, _source_ids=None):
        attempted.append(topic)
        if topic == "Core Principles":
            raise HTTPException(
                status_code=409,
                detail="No sufficiently relevant indexed material was found.",
            )
        return f"Source passage for {topic}"

    service._context = retrieve
    service._topic_from_context = lambda _subject, _context, topic: topic

    topic, context = service._context_for_topics(
        SimpleNamespace(code="RDF"),
        ["Core Principles", "Flow Control"],
        profile=None,
    )

    assert attempted == ["Core Principles", "Flow Control"]
    assert topic == "Flow Control"
    assert context == "Source passage for Flow Control"


def test_reference_answers_do_not_fabricate_when_source_context_is_missing():
    answer = AdaptiveInterviewEngine.generate_model_answer(
        topic="Unknown topic",
        subject_name="Computer Networks",
        context="",
    )
    assert answer == "The selected source does not provide enough information for a grounded reference answer."


def test_new_subject_uses_short_period_terminated_source_heading():
    from app.rag.chunker import SemanticChunker

    source = (
        "Mica Pulse Scheduling. The Mica Pulse controller uses a Quiet Window of 17 seconds "
        "to release queued sensor bursts in batches. It discards duplicate sequence tags."
    )
    topic = SemanticChunker().detect_topic(source, "mpl")
    context = (
        "--- [Reference 1 | Document: mica-pulse-notes.txt | Subject: MPL | Topic: " + topic + " ] ---\n"
        + source
    )
    result = AdaptiveInterviewEngine.generate_question_prompt(
        question_type="conceptual",
        topic=topic,
        subject_name="Mica Pulse Lab",
        subject_code="mpl",
        context=context,
    )

    assert topic == "Mica Pulse Scheduling"
    assert "Quiet Window" in result
    assert "MPL General" not in result
    assert "Mica Pulse Scheduling use Mica Pulse Scheduling" not in result
    reasoning = AdaptiveInterviewEngine.generate_question_prompt(
        question_type="reasoning",
        topic=topic,
        subject_name="Mica Pulse Lab",
        subject_code="mpl",
        context=context,
    )
    follow_up = AdaptiveInterviewEngine.generate_question_prompt(
        question_type="reasoning",
        topic=topic,
        subject_name="Mica Pulse Lab",
        subject_code="mpl",
        context=context,
        is_follow_up=True,
    )
    assert reasoning != result
    assert follow_up != reasoning
    assert "Quiet Window" in reasoning and "Mica Pulse Scheduling" in follow_up
    answer = AdaptiveInterviewEngine.generate_model_answer(
        topic=topic,
        subject_name="Mica Pulse Lab",
        context=context,
    )
    assert answer.startswith("The Mica Pulse controller uses a Quiet Window")
    assert not answer.startswith("Mica Pulse Scheduling. The Mica Pulse")


def test_reference_answers_exclude_pdf_running_headers_and_fix_sentence_case():
    context = (
        "--- [Reference 1 | Document: DAA UNIT-I.pdf | Subject: DAA | Topic: Majority Element] ---\n"
        "UNIT-I KR24 Regulations\n"
        "KMIT Page no: 58\n"
        "Given an integer array nums of size n, determine whether the array contains a majority element.\n"
        "A majority element is an element that appears more than n/2 times in the array.\n"
        "implement a Divide and Conquer algorithm to find the majority element."
    )
    answer = AdaptiveInterviewEngine.generate_model_answer(
        topic="Majority Element",
        subject_name="Design and Analysis of Algorithms",
        context=context,
    )

    assert answer.startswith("Given an integer array")
    assert "Page no" not in answer
    assert "Implement a Divide and Conquer algorithm" in answer

def test_admin_created_subject_questions_use_source_terms_and_reference_answer():
    from app.agents.question_agent import QuestionAgent

    context = (
        "--- [Reference 1 | Document: lumen_notes.txt | Subject: VXQ | Topic: Lumen Drift Measurement] ---\n"
        "Lumen Drift Measurement tracks spectral movement across a copper prism every twelve seconds. "
        "The HelioGate module resets its sensor when the drift exceeds 0.8 millilux. "
        "The source material for a separate biology course describes chloroplast respiration and pollen germination. "
        "It also describes unrelated marine taxonomy and coral classification."
    )

    result = QuestionAgent().formulate_question(
        question_type="conceptual",
        topic="Lumen Drift Measurement",
        subject_name="Virellium Atelier",
        subject_code="vxq",
        context=context,
        difficulty="beginner",
    )

    assert result["question_text"] == "Which sensor does HelioGate reset in Lumen Drift Measurement?"
    assert result["reference_answer"] == (
        "The HelioGate module resets its sensor when the drift exceeds 0.8 millilux."
    )
    assert "chloroplast" not in result["reference_answer"].lower()
    assert "lumen_notes.txt" not in result["question_text"]

    verdant_question = AdaptiveInterviewEngine.generate_question_prompt(
        question_type="conceptual",
        topic="Verdant Trace Verification",
        subject_name="Virellium Atelier",
        subject_code="vxq",
        context=(
            "--- [Reference 1] Topic: Pollen Clamp Filtering ---\n"
            "The Pollen Clamp filters readings using Saffron Mesh.\n"
            "--- [Reference 2] Topic: Verdant Trace Verification ---\n"
            "Verdant Trace Verification. The Verdant Ledger stores accepted traces with a phase stamp "
            "and confidence score. Analysts compare three consecutive traces before confirming an event."
        ),
    )
    assert "Verdant Ledger" in verdant_question
    assert "Analysts" not in verdant_question

    verdant_answer = AdaptiveInterviewEngine.generate_model_answer(
        topic="Verdant Trace Verification",
        subject_name="Virellium Atelier",
        context=(
            "--- [Reference 1] Topic: Verdant Trace Verification ---\n"
            "Verdant Trace Verification\n"
            "The Verdant Ledger stores accepted traces with a phase stamp and confidence score. "
            "Analysts compare three consecutive traces before confirming a propagation event."
        ),
    )
    assert verdant_answer.startswith("The Verdant Ledger stores accepted traces")
    assert not verdant_answer.startswith("Verdant Trace Verification The")


def test_interview_request_accepts_multiple_named_subjects():
    request = InterviewCreateRequest(subject="ALL", subjects=["CN", " DAA ", "CN"])
    assert request.subjects == ["CN", "DAA"]


def test_complete_wrong_answer_scores_strictly_zero():
    """Verify completely wrong, irrelevant, or non-answers receive strictly 0.0% across all scores."""
    evaluator = AnswerEvaluationService()
    
    # 1. Non-answer / ignorance
    res_skip = evaluator.evaluate_answer(
        candidate_answer="I don't know anything about this topic.",
        question_text="Explain the TCP 3-way handshake mechanism.",
        reference_answer="TCP establishes connections via SYN, SYN-ACK, ACK.",
        expected_concepts=["SYN", "ACK", "handshake", "sequence number"],
        topic="TCP 3-Way Handshake",
    )
    assert res_skip["overall_score"] == 0.0
    assert res_skip["semantic_score"] == 0.0
    assert res_skip["concept_score"] == 0.0
    assert res_skip["clarity_score"] == 0.0

    # 2. Completely wrong / irrelevant answer
    res_wrong = evaluator.evaluate_answer(
        candidate_answer="Bananas and apples are sweet tropical fruits that grow on trees in warm climates.",
        question_text="Explain the TCP 3-way handshake mechanism.",
        reference_answer="TCP establishes connections via SYN, SYN-ACK, ACK.",
        expected_concepts=["SYN", "ACK", "handshake", "sequence number"],
        topic="TCP 3-Way Handshake",
    )
    assert res_wrong["overall_score"] == 0.0
    assert res_wrong["semantic_score"] == 0.0
    assert res_wrong["concept_score"] == 0.0
    assert res_wrong["clarity_score"] == 0.0


def test_difficulty_graduation_and_adaptation():
    """Verify difficulty transitions from beginner to hard as scores increase, and scaffolds down on weak scores."""
    # Beginner -> Easy on strong score
    diff1, action1 = AdaptiveInterviewEngine.adjust_difficulty("beginner", last_score=85.0)
    assert diff1 == "easy"
    assert action1 == "escalated"

    # Easy -> Medium on strong score
    diff2, action2 = AdaptiveInterviewEngine.adjust_difficulty("easy", last_score=90.0)
    assert diff2 == "medium"
    assert action2 == "escalated"

    # Medium -> Hard on strong score
    diff3, action3 = AdaptiveInterviewEngine.adjust_difficulty("medium", last_score=88.0)
    assert diff3 == "hard"
    assert action3 == "escalated"

    # Hard -> Medium on weak score
    diff4, action4 = AdaptiveInterviewEngine.adjust_difficulty("hard", last_score=30.0)
    assert diff4 == "medium"
    assert action4 == "scaffolded"


def test_multi_subject_switching_after_five_questions(monkeypatch):
    """Comprehensive sessions keep one subject for five questions, then rotate."""
    from app.models.user import User
    from app.rag.retriever import MetadataAwareRetriever

    def retrieve_grounded_context(self, query, subject, top_k=3, topic=None):
        if subject.casefold() == "cn":
            content = (
                "The sender transmits frames. The receiver returns acknowledgments. Sequence numbers label packets. "
                "A sliding window tracks outstanding frames. Buffer capacity limits queued segments. Checksum values "
                "detect corrupted bits. A timeout triggers retransmission. Throughput measures bandwidth use. "
                "Connection state records protocol phase. Duplicate messages require filtering. Error codes identify "
                "malformed packets. Routing tables store destination addresses. Acknowledgment timers control retry "
                "intervals. Client requests reach server processes. The link layer delivers data units. Network nodes "
                "exchange messages. Congestion control limits traffic. Fragment size determines payload boundaries. "
                "Window size bounds sequence numbers. Delivery order follows acknowledgment state."
            )
        else:
            content = (
                "The algorithm processes input and produces output. A subproblem has a base case and a recurrence. "
                "Memoization stores results in a table. Complexity measures computation. A graph contains vertices, "
                "edges, weights, and paths. A heap stores priorities. A queue preserves order. A tree has a root and "
                "leaves. Merge sort divides arrays, while partitioning supports quick sort. A candidate solution "
                "may improve the optimum in a knapsack problem."
            )
        selected_topic = topic or ("Computer Networks" if subject.casefold() == "cn" else "Algorithm Analysis")
        return (
            f"--- [Reference 1 | Subject: {subject.upper()} | Source: course-notes.txt | "
            f"Topic: {selected_topic} ---\n{selected_topic}. {content}"
        )

    monkeypatch.setattr(
        MetadataAwareRetriever, "retrieve_context_string", retrieve_grounded_context
    )
    db = SessionLocal()
    try:
        user = db.query(User).first()
        if not user:
            user = User(email="test_switch@example.com", hashed_password="pw", full_name="Test Switch", role="candidate")
            db.add(user)
            db.commit()
            db.refresh(user)
            
        service = InterviewService(db)
        
        # Create session with "ALL" subjects
        req = InterviewCreateRequest(
            subject="ALL",
            subjects=["CN", "DAA"],
            difficulty="beginner",
            question_type="conceptual",
            total_questions=10,
        )
        session, interaction1, q1 = service.create_session(user_id=user.id, request=req)
        first_subject = q1.subject.code.upper()
        current_interaction = interaction1
        current_question = q1
        questions = [q1]
        for _ in range(9):
            service.answer(
                user_id=user.id,
                session_id=session.id,
                interaction_id=current_interaction.id,
                answer="A complete strong answer explaining the concepts thoroughly with detailed mechanisms.",
                duration_seconds=30,
            )
            if (current_interaction.transparent_rubric or {}).get("streak_decision", {}).get("decision") == "pending":
                service.decide_streak(user.id, session.id, current_interaction.id, "continue")
            _, current_interaction, current_question = service.next_question(user_id=user.id, session_id=session.id)
            questions.append(current_question)

        second_subject = questions[5].subject.code.upper()
        assert len(questions) == 10
        assert first_subject in {"CN", "DAA"} and second_subject in {"CN", "DAA"}
        assert first_subject != second_subject
        assert all(question.subject.code.upper() == first_subject for question in questions[:5])
        assert all(question.subject.code.upper() == second_subject for question in questions[5:])
        assert {question.subject.code.upper() for question in questions} == {"CN", "DAA"}
        # Question text should be clean
        assert "--- [Reference" not in questions[5].question_text
        assert "SoftwareEngineering" not in questions[5].question_text
        assert questions[5].reference_answer is not None
        assert "--- [Reference" not in questions[5].reference_answer
    finally:
        db.close()
