from sqlalchemy import Column, Integer, String, Float, Text, JSON, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship

from app.core.database import Base


class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    full_name = Column(String(100), nullable=False)
    email = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    summary = Column(Text, nullable=True)
    education = Column(Text, nullable=True)
    skills = Column(JSON, nullable=True)  # List of identified skills: ["Python", "Algorithms", ...]
    projects = Column(JSON, nullable=True)  # List of extracted projects
    experience_years = Column(Float, default=0.0)
    certifications = Column(JSON, nullable=True)  # List of certifications
    resume_filename = Column(String(255), nullable=True)
    resume_file_path = Column(String(500), nullable=True)
    resume_uploaded_at = Column(DateTime(timezone=True), nullable=True)
    resume_status = Column(String(50), default="not_uploaded")
    raw_resume_text = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationship
    user = relationship("User", back_populates="candidate_profile")
