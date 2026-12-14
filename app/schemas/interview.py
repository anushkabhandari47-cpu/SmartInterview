from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


QUESTION_TYPES = {
    "conceptual",
    "definition",
    "comparison",
    "application",
    "scenario",
    "reasoning",
    "debugging",
    "follow-up",
    "project_based",
    "resume_based",
}


class InterviewCreateRequest(BaseModel):
    mode: str = Field("text", pattern="^(text|voice)$")
    resume_practice: bool = Field(False, description="Use the signed-in candidate saved resume to guide interview questions")
    subject: Optional[str] = None
    subjects: Optional[List[str]] = Field(None, max_length=20)
    unit_number: Optional[int] = Field(None, ge=1, le=10)
    source_ids: Optional[List[int]] = Field(None, max_length=100)
    topic: Optional[str] = None
    difficulty: Optional[str] = Field(None, pattern="^(beginner|easy|medium|hard)$")
    question_type: str = Field("conceptual", pattern="^(conceptual|definition|comparison|application|scenario|reasoning|debugging|follow-up|project_based|resume_based|introduction)$")
    title: Optional[str] = None
    total_questions: Optional[int] = Field(20, ge=1, le=20)
    include_intro: Optional[bool] = Field(None, description="Whether to start with 'Tell me about yourself' icebreaker")

    @field_validator("source_ids")
    @classmethod
    def validate_source_ids(cls, value: Optional[List[int]]) -> Optional[List[int]]:
        if value is None:
            return None
        if any(source_id < 1 for source_id in value):
            raise ValueError("Source IDs must be positive integers")
        return sorted(set(value))

    @field_validator("subjects")
    @classmethod
    def validate_subjects(cls, value: Optional[List[str]]) -> Optional[List[str]]:
        if value is None:
            return None
        cleaned = list(dict.fromkeys(subject.strip() for subject in value if subject.strip()))
        if not cleaned:
            raise ValueError("Select at least one subject")
        if any(subject.lower() in {"all", "comprehensive", "any", "multi"} for subject in cleaned):
            raise ValueError("Select individual subjects or use the all-subjects option")
        return cleaned


class InterviewModeUpdateRequest(BaseModel):
    mode: Literal["text", "voice"]


class QuestionSourceReference(BaseModel):
    subject_id: Optional[int] = None
    subject: Optional[str] = None
    source_filename: Optional[str] = None
    document_id: Optional[int] = None
    source_id: Optional[int] = None
    topic: Optional[str] = None
    unit_number: Optional[int] = None
    chunk_id: Optional[int] = None
    supporting_passage: str
    retrieval_score: Optional[float] = None


class InterviewQuestionResponse(BaseModel):
    interaction_id: int
    question_id: int
    question_order: int
    subject: str
    topic: str
    difficulty: str
    question_type: str
    question_text: str
    expected_concepts: List[str]
    source_references: List[QuestionSourceReference] = Field(default_factory=list)
    adaptive_explanation: Optional[dict] = None
    is_intro: Optional[bool] = False




class SpeechAnswerMetadata(BaseModel):
    recognition_source: Literal["browser_speech_recognition", "manual_text_fallback"] = "browser_speech_recognition"
    transcription_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    clarification_required: bool = False
    transcription_uncertain: bool = False
    candidate_confirmed_transcript: bool = False
    filler_markers: List[str] = Field(default_factory=list)


class InterviewAnswerRequest(BaseModel):
    answer: str = Field(..., min_length=1, max_length=10000)
    duration_seconds: Optional[int] = Field(None, ge=0)
    speech_metadata: Optional[SpeechAnswerMetadata] = None


class InterviewStreakDecisionRequest(BaseModel):
    interaction_id: int
    decision: Literal["continue", "end"]


class InterviewEvaluationResponse(BaseModel):
    interaction_id: int
    overall_score: float
    semantic_score: float
    concept_score: float
    misconception_penalty: float
    clarity_score: float
    feedback: str
    transparent_rubric: dict
    candidate_answer: Optional[str] = None
    correct_answer: Optional[str] = None
    source_references: List[QuestionSourceReference] = Field(default_factory=list)


class InterviewInteractionDetail(BaseModel):
    id: int
    question_order: int
    question_id: int
    question_text: str
    subject: Optional[str] = None
    topic: str
    difficulty: str
    question_type: str
    expected_concepts: List[str]
    source_references: List[QuestionSourceReference] = Field(default_factory=list)
    candidate_answer: Optional[str] = None
    correct_answer: Optional[str] = None
    evaluation_score: Optional[float] = None
    semantic_score: Optional[float] = None
    concept_score: Optional[float] = None
    feedback: Optional[str] = None
    transparent_rubric: Optional[dict] = None
    duration_seconds: Optional[int] = None
    answered_at: Optional[str] = None


class InterviewSessionResponse(BaseModel):
    id: int
    session_type: str = "mock"
    mode: str = "text"
    question_id: Optional[int] = None
    title: str
    subject: Optional[str]
    topic: Optional[str]
    status: str
    difficulty: str
    total_questions: int
    answered_questions: int
    overall_score: Optional[float] = 0.0
    completion_reason: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    last_activity_at: Optional[str] = None
    submission_id: Optional[int] = None
    passed_tests: Optional[int] = None
    total_tests: Optional[int] = None
    current_question: Optional[InterviewQuestionResponse] = None
    interactions: Optional[List[InterviewInteractionDetail]] = None


class InterviewStartResponse(BaseModel):
    session: InterviewSessionResponse
    question: InterviewQuestionResponse
