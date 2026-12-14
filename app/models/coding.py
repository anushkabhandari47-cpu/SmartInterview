from sqlalchemy import Column, Integer, String, Float, Text, JSON, DateTime, ForeignKey, func, Boolean
from sqlalchemy.orm import relationship

from app.core.database import Base


class CodingQuestion(Base):
    """
    Scenario-based coding interview question model.
    Presents real-world software engineering challenges with production context.
    """
    __tablename__ = "coding_questions"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(100), unique=True, index=True, nullable=False)
    title = Column(String(200), nullable=False)
    scenario_title = Column(String(200), nullable=False)
    scenario_description = Column(Text, nullable=False)
    task_description = Column(Text, nullable=False)
    difficulty = Column(String(50), default="Medium", nullable=False, index=True)  # Easy, Medium, Hard
    category = Column(String(100), default="General", nullable=False, index=True)
    tags = Column(JSON, default=list, nullable=False)
    constraints = Column(JSON, default=list, nullable=False)
    examples = Column(JSON, default=list, nullable=False)
    starter_code = Column(JSON, default=dict, nullable=False)
    test_cases = Column(JSON, default=list, nullable=False)  # Public sample test cases
    hidden_test_cases = Column(JSON, default=list, nullable=False)  # Edge cases & performance tests
    hints = Column(JSON, default=list, nullable=False)
    entry_point = Column(String(100), nullable=False)  # Primary function name to invoke
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    submissions = relationship("CodingSubmission", back_populates="question", cascade="all, delete-orphan")


class CodingSubmission(Base):
    """
    Candidate coding solution submission record with execution results and metrics.
    """
    __tablename__ = "coding_submissions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("coding_questions.id", ondelete="CASCADE"), nullable=False, index=True)
    language = Column(String(50), default="python", nullable=False)
    code = Column(Text, nullable=False)
    status = Column(String(50), default="submitted", nullable=False)  # passed, failed, error, timeout
    score = Column(Float, default=0.0, nullable=False)
    passed_tests = Column(Integer, default=0, nullable=False)
    total_tests = Column(Integer, default=0, nullable=False)
    execution_time_ms = Column(Float, default=0.0, nullable=False)
    test_results = Column(JSON, default=list, nullable=False)
    feedback = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="coding_submissions")
    question = relationship("CodingQuestion", back_populates="submissions")


class CodingInterviewSession(Base):
    """Persistent coding workspace state, separate from mock interview sessions."""
    __tablename__ = "coding_interview_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("coding_questions.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(50), default="in_progress", nullable=False)
    language = Column(String(50), default="python", nullable=False)
    code = Column(Text, default="", nullable=False)
    run_count = Column(Integer, default=0, nullable=False)
    last_submission_id = Column(Integer, ForeignKey("coding_submissions.id", ondelete="SET NULL"), nullable=True)
    score = Column(Float, nullable=True)
    passed_tests = Column(Integer, default=0, nullable=False)
    total_tests = Column(Integer, default=0, nullable=False)
    activity_events = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
