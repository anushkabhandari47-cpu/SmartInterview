from datetime import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models.learner import LearnerTopicMastery
from app.models.subject import Subject


class LearnerModelService:
    """
    Phase 6: Dynamic Learner Model Service
    
    Tracks topic-level mastery scores, attempts, accuracy rates,
    and classifies learner performance (mastered, developing, weak).
    """

    LEARNING_RATE = 0.35  # Exponential moving average weight for new evidence

    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _clone_record(record: LearnerTopicMastery) -> LearnerTopicMastery:
        clone = LearnerTopicMastery(
            id=record.id,
            user_id=record.user_id,
            subject_id=record.subject_id,
            topic=record.topic,
            mastery_score=record.mastery_score,
            total_attempts=record.total_attempts,
            correct_attempts=record.correct_attempts,
            last_updated=record.last_updated,
        )
        return clone

    def update_mastery(
        self,
        user_id: int,
        subject_id: int,
        topic: str,
        evaluation_score: float,
    ) -> LearnerTopicMastery:
        """
        Updates topic mastery based on evaluation score (0-100).
        Uses Bayesian/EMA updating to dynamically reflect learner progress.
        """
        topic_clean = topic.strip()
        normalized_score = max(0.0, min(1.0, evaluation_score / 100.0))

        record = (
            self.db.query(LearnerTopicMastery)
            .filter(
                LearnerTopicMastery.user_id == user_id,
                LearnerTopicMastery.subject_id == subject_id,
                LearnerTopicMastery.topic == topic_clean,
            )
            .first()
        )

        if not record:
            initial_mastery = round(0.50 * 0.50 + 0.50 * normalized_score, 3)
            record = LearnerTopicMastery(
                user_id=user_id,
                subject_id=subject_id,
                topic=topic_clean,
                mastery_score=initial_mastery,
                total_attempts=1,
                correct_attempts=1 if normalized_score >= 0.60 else 0,
            )
            self.db.add(record)
        else:
            record.total_attempts += 1
            if normalized_score >= 0.60:
                record.correct_attempts += 1

            prior_mastery = float(record.mastery_score or 0.0)
            if normalized_score >= prior_mastery:
                new_mastery = (1.0 - self.LEARNING_RATE) * prior_mastery + (self.LEARNING_RATE * normalized_score)
            else:
                new_mastery = (1.0 - (self.LEARNING_RATE * 0.5)) * prior_mastery + ((self.LEARNING_RATE * 0.5) * normalized_score)
            record.mastery_score = round(max(0.0, min(1.0, new_mastery)), 3)
            record.last_updated = datetime.now()

        self.db.commit()
        self.db.refresh(record)
        return self._clone_record(record)

    def get_topic_mastery(self, user_id: int, subject_id: int, topic: str) -> Optional[LearnerTopicMastery]:
        return (
            self.db.query(LearnerTopicMastery)
            .filter(
                LearnerTopicMastery.user_id == user_id,
                LearnerTopicMastery.subject_id == subject_id,
                LearnerTopicMastery.topic == topic.strip(),
            )
            .first()
        )

    def get_user_mastery_profile(self, user_id: int, subject_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Retrieves comprehensive topic mastery matrix and diagnostic classification.
        """
        query = self.db.query(LearnerTopicMastery).filter(LearnerTopicMastery.user_id == user_id)
        if subject_id:
            query = query.filter(LearnerTopicMastery.subject_id == subject_id)

        records = query.order_by(LearnerTopicMastery.mastery_score.desc()).all()

        masteries_list = []
        strong_topics = []
        weak_topics = []
        developing_topics = []
        total_score_sum = 0.0

        for r in records:
            score = r.mastery_score
            total_score_sum += score
            pct = round(score * 100.0, 1)
            accuracy = round((r.correct_attempts / r.total_attempts * 100.0), 1) if r.total_attempts > 0 else 0.0

            if score >= 0.75:
                status = "mastered"
                strong_topics.append(r.topic)
            elif score < 0.50:
                status = "weak"
                weak_topics.append(r.topic)
            else:
                status = "developing"
                developing_topics.append(r.topic)

            masteries_list.append({
                "id": r.id,
                "subject_code": r.subject.code.upper() if r.subject else "UNKNOWN",
                "subject_name": r.subject.name if r.subject else "Unknown",
                "topic": r.topic,
                "mastery_score": score,
                "mastery_percentage": pct,
                "total_attempts": r.total_attempts,
                "correct_attempts": r.correct_attempts,
                "accuracy_rate": accuracy,
                "status": status,
            })

        count = len(records)
        avg_mastery = round(total_score_sum / count, 3) if count > 0 else 0.0

        return {
            "user_id": user_id,
            "total_topics_tracked": count,
            "average_mastery": avg_mastery,
            "strong_topics": strong_topics,
            "weak_topics": weak_topics,
            "developing_topics": developing_topics,
            "masteries": masteries_list,
        }

    def reset_mastery(self, user_id: int, subject_id: Optional[int] = None) -> int:
        """
        Resets mastery tracking for a user.
        """
        query = self.db.query(LearnerTopicMastery).filter(LearnerTopicMastery.user_id == user_id)
        if subject_id:
            query = query.filter(LearnerTopicMastery.subject_id == subject_id)
        count = query.delete(synchronize_session=False)
        self.db.commit()
        return count
