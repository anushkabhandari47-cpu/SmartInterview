from datetime import datetime
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.coding import CodingInterviewSession, CodingQuestion, CodingSubmission
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.coding import (
    CodeRunRequest,
    CodeRunResponse,
    CodeSubmitRequest,
    CodeSubmitResponse,
    CodingQuestionDetailResponse,
    CodingQuestionSummaryResponse,
    CodingSubmissionHistoryResponse,
    CodingSessionResponse,
    CodingSessionUpdateRequest,
)
from app.services.code_execution_service import CodeExecutionService
from app.services.coding_seed_data import seed_coding_questions_if_empty
from app.services.coding_seed_data import DAA_SCENARIO_METADATA

router = APIRouter(prefix="/coding", tags=["Coding Interview Engine"])


ALLOWED_LANGUAGES = {"python", "java"}


def normalize_language(language: str | None) -> str:
    normalized = (language or "python").strip().lower()
    if normalized in {"py", "python3"}:
        return "python"
    if normalized == "python":
        return "python"
    if normalized in {"java", "javac"}:
        return "java"
    if normalized in {"javascript", "js", "node"}:
        raise HTTPException(status_code=422, detail="JavaScript is not supported for SmartInterview coding interviews. Please use Python or Java.")
    raise HTTPException(status_code=422, detail=f"Unsupported coding language '{language}'. Supported: python, java.")


def _get_question_for_candidate(question_id: int, current_user: User, db: Session) -> CodingQuestion:
    question = db.query(CodingQuestion).filter(CodingQuestion.id == question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Coding question not found")
    if not question.is_active:
        has_submission = (
            db.query(CodingSubmission.id)
            .filter(
                CodingSubmission.user_id == current_user.id,
                CodingSubmission.question_id == question.id,
            )
            .first()
        )
        if not has_submission:
            raise HTTPException(status_code=404, detail="Coding question not found")
    return question


def _get_coding_session(session_id: int, current_user: User, db: Session) -> CodingInterviewSession:
    session = (
        db.query(CodingInterviewSession)
        .filter(CodingInterviewSession.id == session_id, CodingInterviewSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Coding session not found")
    return session


def _session_response(session: CodingInterviewSession) -> CodingSessionResponse:
    return CodingSessionResponse(
        id=session.id,
        question_id=session.question_id,
        status=session.status,
        language=session.language,
        code=session.code,
        run_count=session.run_count,
        last_submission_id=session.last_submission_id,
        score=session.score,
        passed_tests=session.passed_tests,
        total_tests=session.total_tests,
        started_at=session.created_at.isoformat() if session.created_at else None,
        last_activity_at=session.updated_at.isoformat() if session.updated_at else None,
    )


@router.post("/questions/{question_id}/sessions", response_model=CodingSessionResponse)
def start_coding_session(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    question = _get_question_for_candidate(question_id, current_user, db)
    starter_code = question.starter_code or {}
    default_language = "python" if "python" in starter_code else ("java" if "java" in starter_code else "python")

    session = (
        db.query(CodingInterviewSession)
        .filter(
            CodingInterviewSession.user_id == current_user.id,
            CodingInterviewSession.question_id == question.id,
            CodingInterviewSession.status == "in_progress",
        )
        .order_by(CodingInterviewSession.created_at.desc())
        .first()
    )
    if not session:
        session = CodingInterviewSession(
            user_id=current_user.id,
            question_id=question.id,
            language=default_language,
            code=starter_code.get(default_language, starter_code.get("python", "")),
        )
        db.add(session)
        db.commit()
        db.refresh(session)
    return _session_response(session)


@router.get("/sessions/{session_id}", response_model=CodingSessionResponse)
def get_coding_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _session_response(_get_coding_session(session_id, current_user, db))


@router.patch("/sessions/{session_id}", response_model=CodingSessionResponse)
def save_coding_session(
    session_id: int,
    request: CodingSessionUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = _get_coding_session(session_id, current_user, db)
    if session.status != "in_progress":
        raise HTTPException(status_code=409, detail="Only in-progress coding sessions can be edited")
    session.language = normalize_language(request.language)
    session.code = request.code
    db.commit()
    db.refresh(session)
    return _session_response(session)


@router.post("/sessions/{session_id}/abandon", response_model=CodingSessionResponse)
def abandon_coding_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = _get_coding_session(session_id, current_user, db)
    if session.status == "completed":
        raise HTTPException(status_code=409, detail="Completed coding sessions cannot be abandoned")
    if session.status != "abandoned":
        session.status = "abandoned"
        db.commit()
        db.refresh(session)
    return _session_response(session)


@router.get("/questions", response_model=List[CodingQuestionSummaryResponse])
def get_coding_questions(
    difficulty: str = None,
    topic: str = None,
    unit_number: int = None,
    search: str = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    List all active scenario-based coding questions with candidate's solved status and best score.
    """
    seed_coding_questions_if_empty(db)

    questions = db.query(CodingQuestion).filter(CodingQuestion.is_active == True).order_by(CodingQuestion.id.asc()).all()

    # Get user submissions for all questions
    subs = db.query(CodingSubmission).filter(CodingSubmission.user_id == current_user.id).all()
    user_scores = {}
    user_counts = {}
    for s in subs:
        user_counts[s.question_id] = user_counts.get(s.question_id, 0) + 1
        if s.question_id not in user_scores or s.score > user_scores[s.question_id]:
            user_scores[s.question_id] = s.score
    in_progress_question_ids = {
        session.question_id
        for session in db.query(CodingInterviewSession)
        .filter(
            CodingInterviewSession.user_id == current_user.id,
            CodingInterviewSession.status == "in_progress",
        )
        .all()
    }

    results = []
    for q in questions:
        best = user_scores.get(q.id)
        is_solved = best is not None and best >= 100.0
        metadata = DAA_SCENARIO_METADATA.get(q.slug, {})
        results.append(
            CodingQuestionSummaryResponse(
                id=q.id,
                slug=q.slug,
            scenario_id=q.slug,
                title=q.title,
                scenario_title=q.scenario_title,
                scenario_description=q.scenario_description,
                search_text=" ".join(
                    [
                        q.title,
                        q.scenario_title,
                        q.scenario_description,
                        q.task_description,
                        q.category,
                        " ".join(q.tags or []),
                        metadata.get("source_topic", ""),
                        " ".join(metadata.get("keywords", [])),
                        f"unit {metadata.get('unit_number', '')}",
                    ]
                ),
                difficulty=q.difficulty,
                category=q.category,
                tags=q.tags or [],
                unit_number=metadata.get("unit_number"),
                source_topic=metadata.get("source_topic", q.category),
                keywords=metadata.get("keywords", q.tags or []),
                session_in_progress=q.id in in_progress_question_ids,
                solved=is_solved,
                best_score=best,
                submission_count=user_counts.get(q.id, 0),
            )
        )
    normalized_search = search.strip().casefold() if search else ""
    return [
        question
        for question in results
        if (difficulty is None or question.difficulty.casefold() == difficulty.strip().casefold())
        and (topic is None or question.category.casefold() == topic.strip().casefold())
        and (unit_number is None or question.unit_number == unit_number)
        and (not normalized_search or normalized_search in question.search_text.casefold())
    ]


@router.get("/questions/{question_id}", response_model=CodingQuestionDetailResponse)
def get_coding_question_detail(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Get full scenario description, engineering task, starter code, and sample test cases.
    """
    seed_coding_questions_if_empty(db)

    q = _get_question_for_candidate(question_id, current_user, db)

    best_sub = (
        db.query(CodingSubmission)
        .filter(CodingSubmission.user_id == current_user.id, CodingSubmission.question_id == q.id)
        .order_by(CodingSubmission.score.desc())
        .first()
    )

    best_score = best_sub.score if best_sub else None
    solved = best_score is not None and best_score >= 100.0
    metadata = DAA_SCENARIO_METADATA.get(q.slug, {})

    return CodingQuestionDetailResponse(
        id=q.id,
        slug=q.slug,
        scenario_id=q.slug,
        unit_number=metadata.get("unit_number"),
        source_topic=metadata.get("source_topic", q.category),
        keywords=metadata.get("keywords", q.tags or []),
        assumptions=metadata.get("assumptions"),
        title=q.title,
        scenario_title=q.scenario_title,
        scenario_description=q.scenario_description,
        task_description=q.task_description,
        expected_complexity=DAA_SCENARIO_METADATA.get(q.slug, {}).get("expected_complexity"),
        difficulty=q.difficulty,
        category=q.category,
        tags=q.tags or [],
        constraints=q.constraints or [],
        examples=q.examples or [],
        starter_code={
            **(q.starter_code or {}),
            "java": CodeExecutionService.build_java_starter_code(q.entry_point, q.test_cases or []),
        },
        test_cases=q.test_cases or [],
        hints=q.hints or [],
        entry_point=q.entry_point,
        solved=solved,
        best_score=best_score,
    )


@router.post("/questions/{question_id}/run", response_model=CodeRunResponse)
def run_code_tests(
    question_id: int,
    request: CodeRunRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Run candidate code against public sample test cases without persisting a final submission.
    """
    q = _get_question_for_candidate(question_id, current_user, db)
    coding_session = None
    if request.session_id is not None:
        coding_session = _get_coding_session(request.session_id, current_user, db)
        if coding_session.question_id != q.id:
            raise HTTPException(status_code=404, detail="Coding session not found")
        if coding_session.status != "in_progress":
            raise HTTPException(status_code=409, detail="Coding session is not in progress")

    test_cases_to_run = request.custom_test_cases if request.custom_test_cases else (q.test_cases or [])
    request.language = normalize_language(request.language)

    run_result = CodeExecutionService.run_tests(
        code=request.code,
        language=request.language,
        entry_point=q.entry_point,
        test_cases=test_cases_to_run,
    )

    if coding_session:
        coding_session.code = request.code
        coding_session.language = request.language
        coding_session.run_count += 1
        db.commit()

    return CodeRunResponse(
        error=run_result.get("error"),
        results=run_result.get("results", []),
        session_status=coding_session.status if coding_session else None,
        session_run_count=coding_session.run_count if coding_session else None,
    )


@router.post("/questions/{question_id}/submit", response_model=CodeSubmitResponse)
def submit_coding_solution(
    question_id: int,
    request: CodeSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Submit candidate solution, execute against full test suite (sample + hidden edge cases),
    evaluate performance, and record submission in database.
    """
    q = _get_question_for_candidate(question_id, current_user, db)
    coding_session = None
    request.language = normalize_language(request.language)
    if request.session_id is not None:
        coding_session = _get_coding_session(request.session_id, current_user, db)
        if coding_session.question_id != q.id:
            raise HTTPException(status_code=404, detail="Coding session not found")
        if coding_session.status != "in_progress":
            raise HTTPException(status_code=409, detail="Coding session is not in progress")

    evaluation = CodeExecutionService.evaluate_submission(
        code=request.code,
        language=request.language,
        entry_point=q.entry_point,
        sample_tests=q.test_cases or [],
        hidden_tests=q.hidden_test_cases or [],
        scenario_title=q.scenario_title,
        task_description=q.task_description,
    )

    submission = CodingSubmission(
        user_id=current_user.id,
        question_id=q.id,
        language=request.language,
        code=request.code,
        status=evaluation.get("status", "submitted"),
        score=evaluation.get("score", 0.0),
        passed_tests=evaluation.get("passed_tests", 0),
        total_tests=evaluation.get("total_tests", 0),
        execution_time_ms=evaluation.get("execution_time_ms", 0.0),
        test_results=evaluation.get("test_results", []),
        feedback=evaluation.get("feedback", ""),
    )
    db.add(submission)
    db.commit()
    db.refresh(submission)

    if coding_session:
        coding_session.code = request.code
        coding_session.language = request.language
        coding_session.last_submission_id = submission.id
        coding_session.score = submission.score
        coding_session.passed_tests = submission.passed_tests
        coding_session.total_tests = submission.total_tests
        coding_session.status = (
            "completed"
            if submission.total_tests > 0 and submission.passed_tests * 5 >= submission.total_tests * 4
            else "in_progress"
        )
        db.commit()

    return CodeSubmitResponse(
        submission_id=submission.id,
        status=submission.status,
        score=submission.score,
        passed_tests=submission.passed_tests,
        total_tests=submission.total_tests,
        execution_time_ms=submission.execution_time_ms,
        feedback=submission.feedback or "",
        test_results=evaluation.get("test_results", []),
        rubric=evaluation.get("rubric", {}),
        session_status=coding_session.status if coding_session else None,
    )


@router.get("/submissions", response_model=List[CodingSubmissionHistoryResponse])
def get_coding_submissions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    List all coding interview submissions made by current user.
    """
    submissions = (
        db.query(CodingSubmission)
        .filter(CodingSubmission.user_id == current_user.id)
        .order_by(CodingSubmission.created_at.desc())
        .all()
    )

    results = []
    for s in submissions:
        q = s.question
        results.append(
            CodingSubmissionHistoryResponse(
                id=s.id,
                question_id=s.question_id,
                question_title=q.title if q else f"Question #{s.question_id}",
                scenario_title=q.scenario_title if q else "Engineering Scenario",
                difficulty=q.difficulty if q else "Medium",
                language=s.language,
                status=s.status,
                score=s.score,
                passed_tests=s.passed_tests,
                total_tests=s.total_tests,
                execution_time_ms=s.execution_time_ms,
                created_at=s.created_at.isoformat() if s.created_at else "",
                feedback=s.feedback,
            )
        )
    return results


@router.get("/stats")
def get_coding_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Summary stats for candidate's coding interview performance.
    """
    seed_coding_questions_if_empty(db)

    total_questions = db.query(CodingQuestion).filter(CodingQuestion.is_active == True).count()
    active_question_ids = [
        question_id
        for (question_id,) in db.query(CodingQuestion.id).filter(CodingQuestion.is_active == True).all()
    ]
    submissions = (
        db.query(CodingSubmission)
        .filter(
            CodingSubmission.user_id == current_user.id,
            CodingSubmission.question_id.in_(active_question_ids),
        )
        .all()
        if active_question_ids
        else []
    )

    solved_questions = set()
    attempted_questions = set()
    scores = []

    for s in submissions:
        attempted_questions.add(s.question_id)
        scores.append(s.score)
        if s.score >= 100.0:
            solved_questions.add(s.question_id)

    avg_score = round(sum(scores) / len(scores), 1) if scores else 0.0

    return {
        "total_questions": total_questions,
        "solved_count": len(solved_questions),
        "attempted_count": len(attempted_questions),
        "total_submissions": len(submissions),
        "average_score": avg_score,
        "completion_rate": round((len(solved_questions) / total_questions) * 100, 1) if total_questions else 0.0,
    }
