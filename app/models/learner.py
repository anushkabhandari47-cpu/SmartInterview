from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import relationship

from app.core.database import Base


class LearnerTopicMastery(Base):
    """Dynamic learner model tracking topic-wise mastery (e.g. OSI=0.82, TCP=0.71, Routing=0.44)."""
    __tablename__ = "learner_topic_masteries"
    __table_args__ = (
        UniqueConstraint("user_id", "subject_id", "topic", name="uq_user_subject_topic"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    topic = Column(String(100), nullable=False, index=True)
    mastery_score = Column(Float, default=0.5, nullable=False)  # Float normalized between 0.0 and 1.0
    total_attempts = Column(Integer, default=0, nullable=False)
    correct_attempts = Column(Integer, default=0, nullable=False)
    last_updated = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="topic_masteries")
    subject = relationship("Subject", back_populates="masteries")
