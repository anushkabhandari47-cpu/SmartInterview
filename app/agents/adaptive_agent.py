from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models.candidate import CandidateProfile
from app.models.interview import InterviewInteraction, InterviewSession
from app.services.adaptive_engine import AdaptiveInterviewEngine


class AdaptiveOrchestratorAgent:
    """
    Agent 6 of 6: Adaptive Orchestrator Agent
    
    Responsibilities:
    - Master controller fusing Profile Agent directives, Evaluation Agent rubrics, and Learner Agent mastery.
    - Decides next topic (breadth vs depth vs scaffolding).
    - Dynamically escalates or reduces question difficulty.
    - Selects cognitive question type and initiates follow-up probes.
    - Formulates transparent rationale explaining every adaptive decision.
    - Determines session completion and initiates the Recommendations Engine.
    """

    def __init__(self, db: Session):
        self.db = db

    def orchestrate_next_step(
        self,
        session: InterviewSession,
        last_interaction: Optional[InterviewInteraction],
        profile: Optional[CandidateProfile],
        mastery_map: Dict[str, float],
        available_topics: List[str],
    ) -> Dict[str, Any]:
        """
        Plans next step and generates transparent explanation.
        """
        return AdaptiveInterviewEngine.plan_next_step(
            session=session,
            last_interaction=last_interaction,
            profile=profile,
            mastery_map=mastery_map,
            available_topics=available_topics,
        )

    def check_completion(self, session: InterviewSession) -> bool:
        """
        Checks whether the interview has reached its planned question limit.
        """
        answered_count = len([i for i in session.interactions if i.candidate_answer is not None])
        return answered_count >= session.total_questions
