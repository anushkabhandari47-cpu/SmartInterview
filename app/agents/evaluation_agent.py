from typing import Any, Dict, List, Optional
from app.services.evaluation_service import AnswerEvaluationService


class EvaluationAgent:
    """
    Agent 4 of 6: Answer Evaluation Agent
    
    Responsibilities:
    - Analyzes candidate answers using local CPU embedding similarity.
    - Matches candidate response against expected concept checklist.
    - Scans for domain-specific technical misconceptions and applies calibrated penalties.
    - Produces a transparent multi-dimensional rubric with actionable constructive feedback.
    """

    def __init__(self):
        self.evaluator = AnswerEvaluationService()

    def evaluate(
        self,
        candidate_answer: str,
        question_text: str,
        reference_answer: str,
        expected_concepts: Optional[List[str]] = None,
        topic: str = "General",
    ) -> Dict[str, Any]:
        """
        Executes evaluation pipeline and returns transparent evaluation payload.
        """
        return self.evaluator.evaluate_answer(
            candidate_answer=candidate_answer,
            question_text=question_text,
            reference_answer=reference_answer,
            expected_concepts=expected_concepts or [],
            topic=topic,
        )
