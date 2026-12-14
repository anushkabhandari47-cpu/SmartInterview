import sys
from pathlib import Path
import pytest

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from database import SessionLocal
from app.agents import (
    ProfileAgent,
    KnowledgeAgent,
    QuestionAgent,
    EvaluationAgent,
    LearnerAgent,
    AdaptiveOrchestratorAgent,
    AgenticInterviewWorkflow,
)
from app.rag.retriever import MetadataAwareRetriever


def test_1_six_logical_agents_initialization_and_methods():
    db = SessionLocal()
    try:
        # 1. Profile Agent
        profile_agent = ProfileAgent(db=db)
        sample_resume = (
            "Jane Doe\n"
            "jane.doe@example.com | +1 555-123-4567\n"
            "Education: Bachelor of Technology (B.Tech) in Computer Science\n"
            "Experience: 3 years of experience as Software Engineer\n"
            "Skills: Python, TCP/IP, OSI Model, React, SQL, Algorithms, Git\n"
        )
        res_analysis = profile_agent.analyze_resume(sample_resume)
        assert res_analysis["completeness_score"] >= 70
        assert len(res_analysis["domain_alignments"]) > 0


        # 2. Knowledge Agent
        knowledge_agent = KnowledgeAgent(db=db)
        assert hasattr(knowledge_agent, "retrieve_context")
        assert hasattr(knowledge_agent, "retrieve_citations")

        # 3. Question Agent
        question_agent = QuestionAgent()
        q_out = question_agent.formulate_question(
            question_type="conceptual",
            topic="OSI Model",
            subject_name="Computer Networks",
            context="The OSI model has seven layers: Physical to Application.",
        )
        assert "OSI Model" in q_out["question_text"]
        assert "expected_concepts" in q_out
        assert len(q_out["expected_concepts"]) >= 1

        # 4. Evaluation Agent
        eval_agent = EvaluationAgent()
        eval_out = eval_agent.evaluate(
            candidate_answer="The OSI model has seven abstraction layers starting from physical and data link layers.",
            question_text=q_out["question_text"],
            reference_answer=q_out["reference_answer"],
            expected_concepts=q_out["expected_concepts"],
            topic="OSI Model",
        )
        assert eval_out["overall_score"] > 50.0
        assert "transparent_rubric" in eval_out

        # 5. Learner Agent
        learner_agent = LearnerAgent(db=db)
        assert hasattr(learner_agent, "record_attempt")
        assert hasattr(learner_agent, "get_profile")

        # 6. Adaptive Orchestrator Agent
        adaptive_agent = AdaptiveOrchestratorAgent(db=db)
        assert hasattr(adaptive_agent, "orchestrate_next_step")
        assert hasattr(adaptive_agent, "check_completion")
    finally:
        db.close()


def test_2_langgraph_interview_workflow_execution(monkeypatch):
    # Mock RAG retrieval for fast, deterministic unit test
    monkeypatch.setattr(
        MetadataAwareRetriever,
        "retrieve_context_string",
        lambda self, query, subject, top_k=3, topic=None: (
            "--- [Reference 1] Source: internal | Topic: OSI Model ---\n"
            "The OSI model specifies 7 networking layers: Physical, Data Link, Network, Transport, Session, Presentation, Application."
        ),
    )
    monkeypatch.setattr(
        MetadataAwareRetriever,
        "retrieve",
        lambda self, query, subject, top_k=3, topic=None: [
            {
                "score": 0.91,
                "content": "The OSI model specifies 7 networking layers for modular protocol design.",
                "topic": "OSI Model",
                "source": "knowledge_base/cn/CN_Unit_1_OSI.pdf",
            }
        ],
    )

    workflow = AgenticInterviewWorkflow(db=None)

    # Initial state representing question 1 of 1
    initial_state = {
        "user_id": 42,
        "session_id": 101,
        "subject_code": "CN",
        "subject_name": "Computer Networks",
        "current_question_order": 1,
        "total_questions": 1,
        "candidate_profile": {
            "full_name": "Test Candidate",
            "experience_years": 2.0,
            "skills": ["Networking", "OSI Model", "Python"],
        },
        "current_question": {
            "topic": "OSI Model",
            "question_type": "conceptual",
            "difficulty": "easy",
        },
        "candidate_answer": "The OSI reference model defines 7 abstraction layers ranging from physical layer up to application layer.",
    }

    final_state = workflow.execute(initial_state)

    print(f"\nFinal State Status: {final_state.get('status')}")
    assert final_state.get("status") == "completed"

    # Verify all agent nodes executed and populated the state
    assert "current_question" in final_state
    assert "question_text" in final_state["current_question"]
    assert "evaluation" in final_state
    assert final_state["evaluation"]["overall_score"] > 60.0
    assert "learner_mastery" in final_state
    assert final_state["learner_mastery"]["mastery_score"] > 0.5
    assert "adaptive_decision" in final_state
    assert final_state["adaptive_decision"]["session_completed"] is True
    assert "recommendations" in final_state
    assert len(final_state["recommendations"]) >= 1
    rec = final_state["recommendations"][0]
    assert rec["topic"] == "OSI Model"
    assert len(rec["internal_resources"]) >= 1
    print(f"LangGraph execution verified: {rec['reason']}")
