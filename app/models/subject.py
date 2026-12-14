from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, func
from sqlalchemy.orm import relationship

from app.core.database import Base


class Subject(Base):
    """Dynamic technical subject model representing internal knowledge domains (e.g. CN, DAA, SE, WT, DBMS, OS)."""
    __tablename__ = "subjects"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    code = Column(String(50), unique=True, nullable=False, index=True)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    documents = relationship("KnowledgeDocument", back_populates="subject", cascade="all, delete-orphan")
    chunks = relationship("KnowledgeChunk", back_populates="subject", cascade="all, delete-orphan")
    questions = relationship("Question", back_populates="subject", cascade="all, delete-orphan")
    masteries = relationship("LearnerTopicMastery", back_populates="subject", cascade="all, delete-orphan")
