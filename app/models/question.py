from sqlalchemy import Column, Integer, String, Text, JSON, Boolean, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship

from app.core.database import Base


class Question(Base):
    """Technical question model supporting multiple cognitive question types, difficulties, and expected concepts."""
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    topic = Column(String(100), nullable=False, index=True)
    difficulty = Column(String(50), nullable=False, index=True)  # beginner, intermediate, advanced
    question_type = Column(
        String(50),
        nullable=False,
        index=True
    )  # conceptual, definition, comparison, application, scenario, reasoning, debugging, follow-up
    question_text = Column(Text, nullable=False)
    reference_answer = Column(Text, nullable=False)
    expected_concepts = Column(JSON, nullable=False)  # List of core technical concepts/keywords
    source_references = Column(JSON, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    subject = relationship("Subject", back_populates="questions")
    interactions = relationship("InterviewInteraction", back_populates="question")
