from typing import Any, Dict, List, Optional, TypedDict
from langgraph.graph import StateGraph, START, END

from app.agents.profile_agent import ProfileAgent
from app.agents.knowledge_agent import KnowledgeAgent
from app.agents.question_agent import QuestionAgent
from app.agents.evaluation_agent import EvaluationAgent
from app.agents.learner_agent import LearnerAgent
from app.agents.adaptive_agent import AdaptiveOrchestratorAgent
from app.services.adaptive_engine import AdaptiveInterviewEngine


class InterviewWorkflowState(TypedDict, total=False):
    """
    Typed state representation flowing through the LangGraph agentic interview graph.
    """
    user_id: int
    session_id: int
    subject_code: str
    subject_name: str
    subject_id: int
    current_question_order: int
    total_questions: int
    candidate_profile: Dict[str, Any]
    current_question: Dict[str, Any]
    candidate_answer: Optional[str]
    evaluate_existing_question: bool
    skip_recommendations: bool
    evaluation: Optional[Dict[str, Any]]
    learner_mastery: Optional[Dict[str, Any]]
    adaptive_decision: Optional[Dict[str, Any]]
    recommendations: Optional[List[Dict[str, Any]]]
    status: str  # in_progress, completed


class AgenticInterviewWorkflow:
    """
    Phase 9: LangGraph Orchestration for SmartInterview's 6 Logical Agents
    
    Orchestrates the continuous adaptive interview loop:
    1. Profile Agent (Candidate intake & baseline directives)
    2. Knowledge Agent (Domain-isolated RAG retrieval)
    3. Question Agent (Cognitive question formulation & follow-ups)
    4. Evaluation Agent (Semantic scoring, concept coverage, misconceptions)
    5. Learner Agent (Dynamic topic mastery updates)
    6. Adaptive Orchestrator Agent (Routing, difficulty adjustment, completion & recommendations)
    """

    def __init__(self, db=None):
        self.db = db
        self.profile_agent = ProfileAgent(db=db)
        self.knowledge_agent = KnowledgeAgent(db=db)
        self.question_agent = QuestionAgent()
        self.evaluation_agent = EvaluationAgent()
        self.learner_agent = LearnerAgent(db=db) if db else None
        self.adaptive_agent = AdaptiveOrchestratorAgent(db=db) if db else None
        self.graph = self._build_graph()

    def _build_graph(self):
        workflow = StateGraph(InterviewWorkflowState)

        # Register nodes
        workflow.add_node("profile_node", self._profile_node)
        workflow.add_node("question_node", self._question_node)
        workflow.add_node("evaluation_node", self._evaluation_node)
        workflow.add_node("learner_update_node", self._learner_update_node)
        workflow.add_node("adaptive_router_node", self._adaptive_router_node)
        workflow.add_node("recommendation_node", self._recommendation_node)

        # Define graph transitions
        workflow.add_edge(START, "profile_node")

        def route_after_profile(state: InterviewWorkflowState) -> str:
            if state.get("evaluate_existing_question"):
                return "evaluation_node"
            return "question_node"

        workflow.add_conditional_edges(
            "profile_node",
            route_after_profile,
            {
                "evaluation_node": "evaluation_node",
                "question_node": "question_node",
            },
        )
        workflow.add_edge("question_node", "evaluation_node")
        workflow.add_edge("evaluation_node", "learner_update_node")
        workflow.add_edge("learner_update_node", "adaptive_router_node")

        # Conditional branching from adaptive router
        def route_after_decision(state: InterviewWorkflowState) -> str:
            if state.get("status") == "completed" and not state.get("skip_recommendations"):
                return "recommendation_node"
            return END

        workflow.add_conditional_edges(
            "adaptive_router_node",
            route_after_decision,
            {
                "recommendation_node": "recommendation_node",
                END: END,
            },
        )
        workflow.add_edge("recommendation_node", END)

        return workflow.compile()

    # Node implementations
    def _profile_node(self, state: InterviewWorkflowState) -> Dict[str, Any]:
        profile = state.get("candidate_profile") or {}
        if not profile.get("skills"):
            profile["skills"] = ["General CS"]
        return {"candidate_profile": profile}

    def _question_node(self, state: InterviewWorkflowState) -> Dict[str, Any]:
        subject_code = state.get("subject_code", "CN")
        subject_name = state.get("subject_name", "Computer Networks")
        curr_q = state.get("current_question") or {}
        topic = curr_q.get("topic") or "OSI Model"
        q_type = curr_q.get("question_type") or "conceptual"
        diff = curr_q.get("difficulty") or "intermediate"

        # Knowledge Agent context retrieval
        context = self.knowledge_agent.retrieve_context(
            query=f"{topic} {subject_name}",
            subject=subject_code,
            topic=topic,
            top_k=3,
        )

        # Question Agent formulation
        formulated = self.question_agent.formulate_question(
            question_type=q_type,
            topic=topic,
            subject_name=subject_name,
            context=context,
            subject_code=subject_code,
            is_follow_up=curr_q.get("is_follow_up", False),
            misconceptions=curr_q.get("misconceptions", []),
        )
        formulated["difficulty"] = diff

        return {"current_question": formulated}

    def _evaluation_node(self, state: InterviewWorkflowState) -> Dict[str, Any]:
        answer = state.get("candidate_answer", "")
        question = state.get("current_question", {})

        eval_result = self.evaluation_agent.evaluate(
            candidate_answer=answer,
            question_text=question.get("question_text", ""),
            reference_answer=question.get("reference_answer", ""),
            expected_concepts=question.get("expected_concepts", []),
            topic=question.get("topic", "General"),
        )
        return {"evaluation": eval_result}

    def _learner_update_node(self, state: InterviewWorkflowState) -> Dict[str, Any]:
        user_id = state.get("user_id", 1)
        current_question = state.get("current_question", {})
        topic = current_question.get("topic", "General")
        score = (state.get("evaluation") or {}).get("overall_score", 0.0)

        # Dynamic update (in DB if available, else in-memory tracking)
        mastery = {}
        if self.learner_agent and self.db:
            subject_id = current_question.get("subject_id", state.get("subject_id"))
            if subject_id is None:
                raise ValueError("A subject_id is required to update learner mastery.")
            mastery = self.learner_agent.record_attempt(
                user_id=user_id,
                subject_id=subject_id,
                topic=topic,
                evaluation_score=score,
            )
        else:
            norm_score = score / 100.0
            mastery = {
                "topic": topic,
                "mastery_score": round(0.4 * 0.5 + 0.6 * norm_score, 3),
                "total_attempts": 1,
                "correct_attempts": 1 if norm_score >= 0.6 else 0,
            }
        return {"learner_mastery": mastery}

    def _adaptive_router_node(self, state: InterviewWorkflowState) -> Dict[str, Any]:
        curr_order = state.get("current_question_order", 1)
        total_q = state.get("total_questions", 1)
        eval_res = state.get("evaluation") or {}
        score = eval_res.get("overall_score", 50.0)
        curr_q = state.get("current_question") or {}
        curr_diff = curr_q.get("difficulty", "intermediate")

        # 1. Check completion
        if curr_order >= total_q:
            return {
                "status": "completed",
                "adaptive_decision": {
                    "action": "complete_session",
                    "final_question_answered": curr_order,
                    "session_completed": True,
                },
            }

        # 2. Adaptive progression for next question
        new_diff, diff_action = AdaptiveInterviewEngine.adjust_difficulty(curr_diff, score)
        return {
            "status": "in_progress",
            "current_question_order": curr_order + 1,
            "adaptive_decision": {
                "next_difficulty": new_diff,
                "difficulty_adjustment": diff_action,
                "previous_score": score,
            },
        }

    def _recommendation_node(self, state: InterviewWorkflowState) -> Dict[str, Any]:
        subject_code = state.get("subject_code", "CN")
        topic = state.get("current_question", {}).get("topic", "OSI Model")
        eval_score = (state.get("evaluation") or {}).get("overall_score", 50.0)

        # Retrieve citations for recommendation
        citations = self.knowledge_agent.retrieve_citations(
            query=f"{topic} study guide",
            subject=subject_code,
            topic=topic,
            top_k=2,
        )

        recommendations = [
            {
                "topic": topic,
                "reason": f"Evaluation score was {eval_score:.1f}% on topic '{topic}'.",
                "internal_resources": [
                    {
                        "document": c.get("source", "Knowledge Base"),
                        "excerpt": c.get("content", "")[:200] + "...",
                    }
                    for c in citations
                ],
            }
        ]
        return {"recommendations": recommendations}

    def execute(self, initial_state: InterviewWorkflowState) -> InterviewWorkflowState:
        """
        Executes the compiled LangGraph workflow synchronously.
        """
        return self.graph.invoke(initial_state)
