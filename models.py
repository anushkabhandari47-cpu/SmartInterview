"""
Models module for SmartInterview.
Re-exports all database entities for backward compatibility.
"""
from app.models import (
    Base,
    User,
    PendingRegistration,
    CandidateProfile,
    Subject,
    KnowledgeDocument,
    KnowledgeChunk,
    Question,
    InterviewSession,
    InterviewInteraction,
    LearnerTopicMastery,
    Recommendation,
    CodingQuestion,
    CodingSubmission,
    CodingInterviewSession,
)

__all__ = [
    "Base",
    "User",
    "PendingRegistration",
    "CandidateProfile",
    "Subject",
    "KnowledgeDocument",
    "KnowledgeChunk",
    "Question",
    "InterviewSession",
    "InterviewInteraction",
    "LearnerTopicMastery",
    "Recommendation",
    "CodingQuestion",
    "CodingSubmission",
    "CodingInterviewSession",
]