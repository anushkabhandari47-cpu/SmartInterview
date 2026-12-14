from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from app.services.learner_service import LearnerModelService


class LearnerAgent:
    """
    Agent 5 of 6: Dynamic Learner Model Agent
    
    Responsibilities:
    - Tracks per-topic mastery scores (0.0 to 1.0) using exponential moving average / Bayesian updating.
    - Maintains attempt counters and accuracy metrics.
    - Categorizes topics into: Mastered (>= 0.75), Developing (0.50-0.74), and Weak (< 0.50).
    - Feeds mastery diagnostics into the Adaptive Orchestrator and Recommendations Engine.
    """

    def __init__(self, db: Session):
        self.db = db
        self.service = LearnerModelService(db)

    def record_attempt(
        self,
        user_id: int,
        subject_id: int,
        topic: str,
        evaluation_score: float,
    ) -> Dict[str, Any]:
        """
        Updates mastery following an evaluated answer.
        """
        record = self.service.update_mastery(
            user_id=user_id,
            subject_id=subject_id,
            topic=topic,
            evaluation_score=evaluation_score,
        )
        return {
            "topic": record.topic,
            "mastery_score": record.mastery_score,
            "total_attempts": record.total_attempts,
            "correct_attempts": record.correct_attempts,
        }

    def get_profile(self, user_id: int, subject_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Retrieves learner profile diagnostics.
        """
        return self.service.get_user_mastery_profile(user_id=user_id, subject_id=subject_id)
