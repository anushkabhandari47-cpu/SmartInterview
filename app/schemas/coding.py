from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class CodeRunRequest(BaseModel):
    language: str = "python"
    code: str
    custom_test_cases: Optional[List[Dict[str, Any]]] = None
    session_id: Optional[int] = None


class CodeSubmitRequest(BaseModel):
    language: str = "python"
    code: str
    session_id: Optional[int] = None


class CodingSessionUpdateRequest(BaseModel):
    language: str
    code: str


class CodingSessionResponse(BaseModel):
    id: int
    question_id: int
    status: str
    language: str
    code: str
    run_count: int
    last_submission_id: Optional[int] = None
    score: Optional[float] = None
    passed_tests: int = 0
    total_tests: int = 0
    started_at: Optional[str] = None
    last_activity_at: Optional[str] = None


class CodingQuestionSummaryResponse(BaseModel):
    id: int
    slug: str
    scenario_id: str
    title: str
    scenario_title: str
    scenario_description: str
    search_text: str
    difficulty: str
    category: str
    tags: List[str]
    unit_number: Optional[int] = None
    source_topic: Optional[str] = None
    keywords: List[str] = []
    session_in_progress: bool = False
    solved: bool = False
    best_score: Optional[float] = None
    submission_count: int = 0


class CodingQuestionDetailResponse(BaseModel):
    id: int
    slug: str
    scenario_id: str
    unit_number: Optional[int] = None
    source_topic: Optional[str] = None
    keywords: List[str] = []
    assumptions: Optional[str] = None
    title: str
    scenario_title: str
    scenario_description: str
    task_description: str
    expected_complexity: Optional[str] = None
    difficulty: str
    category: str
    tags: List[str]
    constraints: List[str]
    examples: List[Dict[str, Any]]
    starter_code: Dict[str, str]
    test_cases: List[Dict[str, Any]]
    hints: List[str]
    entry_point: str
    solved: bool = False
    best_score: Optional[float] = None


class CodeRunResponse(BaseModel):
    error: Optional[str] = None
    results: List[Dict[str, Any]]
    session_status: Optional[str] = None
    session_run_count: Optional[int] = None


class CodeSubmitResponse(BaseModel):
    submission_id: int
    status: str
    score: float
    passed_tests: int
    total_tests: int
    execution_time_ms: float
    feedback: str
    test_results: List[Dict[str, Any]]
    rubric: Dict[str, Any]
    session_status: Optional[str] = None


class CodingSubmissionHistoryResponse(BaseModel):
    id: int
    question_id: int
    question_title: str
    scenario_title: str
    difficulty: str
    language: str
    status: str
    score: float
    passed_tests: int
    total_tests: int
    execution_time_ms: float
    created_at: str
    feedback: Optional[str] = None
