from datetime import datetime
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field


class DomainMatch(BaseModel):
    subject_name: str
    subject_code: str
    match_score: float
    fit_level: str
    overlapping_skills: List[str] = []


class PlanningDirectives(BaseModel):
    primary_subject: str
    suggested_initial_difficulty: str
    domain_priorities: List[str] = []
    total_detected_skills: int = 0


class ProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=100)
    phone: Optional[str] = None
    summary: Optional[str] = None
    education: Optional[str] = None
    skills: Optional[List[str]] = None
    projects: Optional[List[Any]] = None
    experience_years: Optional[float] = Field(None, ge=0.0, le=50.0)
    certifications: Optional[List[str]] = None


class ProfileResponse(BaseModel):
    id: int
    user_id: int
    full_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    summary: Optional[str] = None
    education: Optional[str] = None
    skills: Optional[List[str]] = []
    projects: Optional[List[Any]] = []
    experience_years: float = 0.0
    certifications: Optional[List[str]] = []
    resume_filename: Optional[str] = None
    resume_uploaded_at: Optional[datetime] = None
    resume_status: str = "not_uploaded"
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ResumeAnalysisResponse(BaseModel):
    message: str
    profile: ProfileResponse
    completeness_score: int
    categorized_skills: Dict[str, List[str]]
    domain_alignments: List[DomainMatch]
    suggestions: List[str] = []
    planning_directives: PlanningDirectives
