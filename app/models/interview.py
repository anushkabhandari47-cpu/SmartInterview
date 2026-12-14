from sqlalchemy import Boolean, Column, Integer, String, Float, Text, JSON, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship

from app.core.database import Base


class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True, index=True)
    selected_subject_ids = Column(JSON, nullable=True)
    resume_practice = Column(Boolean, nullable=False, default=False)
    unit_number = Column(Integer, nullable=True)
    source_document_ids = Column(JSON, nullable=True)
    title = Column(String(255), nullable=False)
    status = Column(String(50), default="created", nullable=False, index=True)  # created, in_progress, completed, terminated
    mode = Column(String(20), default="text", nullable=False)
    consecutive_incorrect_answers = Column(Integer, nullable=True)
    current_difficulty = Column(String(50), default="beginner", nullable=False)
    total_questions = Column(Integer, default=0, nullable=False)
    overall_score = Column(Float, default=0.0, nullable=False)
    completion_reason = Column(String(500), nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    user = relationship("User", back_populates="interview_sessions")
    subject = relationship("Subject")
    interactions = relationship("InterviewInteraction", back_populates="session", cascade="all, delete-orphan", order_by="InterviewInteraction.question_order")
    recommendations = relationship("Recommendation", back_populates="session")


class InterviewInteraction(Base):
    __tablename__ = "interview_interactions"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    question_order = Column(Integer, nullable=False)
    candidate_answer = Column(Text, nullable=True)
    evaluation_score = Column(Float, nullable=True)  # Combined score (0.0 to 100.0)
    semantic_score = Column(Float, nullable=True)    # Semantic similarity score
    concept_score = Column(Float, nullable=True)     # Expected concept match score
    feedback = Column(Text, nullable=True)
    transparent_rubric = Column(JSON, nullable=True) # Full transparent rubric breakdown
    duration_seconds = Column(Integer, nullable=True)
    answered_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    session = relationship("InterviewSession", back_populates="interactions")
    question = relationship("Question", back_populates="interactions")
