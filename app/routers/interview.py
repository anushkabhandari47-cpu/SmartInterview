from io import BytesIO
from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends, status
from fastapi.responses import Response, StreamingResponse
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.coding import CodingInterviewSession, CodingQuestion
from app.models.interview import InterviewSession
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.interview import (
    InterviewAnswerRequest,
    InterviewCreateRequest,
    InterviewModeUpdateRequest,
    InterviewEvaluationResponse,
    InterviewInteractionDetail,
    InterviewQuestionResponse,
    InterviewSessionResponse,
    InterviewStartResponse,
    InterviewStreakDecisionRequest,
)
from app.services.interview_service import InterviewService
from fastapi import HTTPException

router = APIRouter(prefix="/interviews", tags=["Interview Engine"])


def _pdf_text(value) -> str:
    if value is None:
        return "Not provided"
    text = str(value)
    replacements = {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": " - ",
        "\u2026": "...",
        "\u2022": "* ",
        "\u00a0": " ",
        "\u00b7": " - ",
        "•": "* ",
    }
    for orig, rep in replacements.items():
        text = text.replace(orig, rep)
    text = text.encode("latin-1", errors="replace").decode("latin-1")
    return escape(text).replace("\n", "<br/>")


def question_response(interaction, question, session):
    explanation = (interaction.transparent_rubric or {}).get("adaptive_explanation")
    subject_code = question.subject.code.upper() if question.subject else (session.subject.code.upper() if session.subject else "CS")
    is_intro = (interaction.question_order == 0 or (question and question.question_type == "introduction"))
    return InterviewQuestionResponse(
        interaction_id=interaction.id,
        question_id=question.id,
        question_order=interaction.question_order,
        subject=subject_code,
        topic=question.topic,
        difficulty=question.difficulty,
        question_type=question.question_type,
        question_text=question.question_text,
        expected_concepts=question.expected_concepts or [],
        source_references=question.source_references or [],
        adaptive_explanation=explanation,
        is_intro=is_intro,
    )



def session_response(session):
    current = next((item for item in session.interactions if item.candidate_answer is None), None)
    interactions_data = [
        InterviewInteractionDetail(
            id=item.id,
            question_order=item.question_order,
            question_id=item.question_id,
            question_text=item.question.question_text if item.question else "",
            subject=item.question.subject.code.upper() if item.question and item.question.subject else (session.subject.code.upper() if session.subject else "CS"),
            topic=item.question.topic if item.question else "",
            difficulty=item.question.difficulty if item.question else "",
            question_type=item.question.question_type if item.question else "",
            expected_concepts=item.question.expected_concepts or [] if item.question else [],
            source_references=item.question.source_references or [] if item.question else [],
            candidate_answer=item.candidate_answer,
            correct_answer=item.question.reference_answer if (item.question and item.question.question_type != "introduction") else None,
            evaluation_score=item.evaluation_score,
            semantic_score=item.semantic_score,
            concept_score=item.concept_score,
            feedback=item.feedback,
            transparent_rubric=item.transparent_rubric,
            duration_seconds=item.duration_seconds,
            answered_at=item.answered_at.isoformat() if item.answered_at else None,
        )
        for item in session.interactions
    ]
    answered_count = len([item for item in session.interactions if item.candidate_answer is not None and item.question_order > 0])
    activity_times = [session.started_at, session.created_at]
    for item in session.interactions:
        activity_times.extend([item.created_at, item.answered_at])
    last_activity = max((timestamp for timestamp in activity_times if timestamp is not None), default=None)
    return InterviewSessionResponse(
        id=session.id,
        title=session.title,
        subject=session.subject.code.upper() if session.subject else "COMPREHENSIVE",
        topic=current.question.topic if current and current.question else (session.interactions[0].question.topic if session.interactions and session.interactions[0].question else None),
        status=session.status,
        difficulty=session.current_difficulty,
        total_questions=session.total_questions,
        answered_questions=answered_count,
        overall_score=session.overall_score or 0.0,
        completion_reason=session.completion_reason,
        started_at=session.started_at.isoformat() if session.started_at else None,
        completed_at=session.completed_at.isoformat() if session.completed_at else None,
        last_activity_at=last_activity.isoformat() if last_activity else None,
        session_type="mock",
        mode=getattr(session, "mode", "text"),
        current_question=question_response(current, current.question, session)
        if current and current.question
        else None,
        interactions=interactions_data,
    )

@router.get("", response_model=list[InterviewSessionResponse])
def list_interviews(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    mock_sessions = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == current_user.id)
        .order_by(InterviewSession.created_at.desc())
        .all()
    )
    history = [
        (session.created_at.isoformat() if session.created_at else "", session_response(session))
        for session in mock_sessions
    ]

    coding_sessions = (
        db.query(CodingInterviewSession, CodingQuestion)
        .join(CodingQuestion, CodingQuestion.id == CodingInterviewSession.question_id)
        .filter(CodingInterviewSession.user_id == current_user.id)
        .order_by(CodingInterviewSession.updated_at.desc(), CodingInterviewSession.id.desc())
        .all()
    )
    for coding_session, question in coding_sessions:
        activity_time = coding_session.updated_at or coding_session.created_at
        history.append(
            (activity_time.isoformat() if activity_time else "", InterviewSessionResponse(
                id=coding_session.id,
                session_type="coding",
                question_id=question.id,
                title=question.scenario_title,
                subject="DAA",
                topic=question.category,
                status=coding_session.status,
                difficulty=question.difficulty,
                total_questions=1,
                answered_questions=1 if coding_session.status == "completed" else 0,
                overall_score=coding_session.score or 0.0,
                started_at=coding_session.created_at.isoformat() if coding_session.created_at else None,
                completed_at=activity_time.isoformat()
                if coding_session.status == "completed" and activity_time
                else None,
                last_activity_at=activity_time.isoformat() if activity_time else None,
                submission_id=coding_session.last_submission_id,
                passed_tests=coding_session.passed_tests,
                total_tests=coding_session.total_tests,
                interactions=[],
            ))
        )

    history.sort(key=lambda entry: entry[0], reverse=True)
    return [session for _, session in history]


@router.post("", response_model=InterviewStartResponse, status_code=status.HTTP_201_CREATED)
def create_interview(request: InterviewCreateRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    service = InterviewService(db)
    session, interaction, question = service.create_session(current_user.id, request)
    response = session_response(session)
    response.current_question = question_response(interaction, question, session)
    return InterviewStartResponse(session=response, question=response.current_question)


@router.patch("/{session_id}/mode", response_model=InterviewSessionResponse)
def update_interview_mode(
    session_id: int,
    request: InterviewModeUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = InterviewService(db)._session(current_user.id, session_id)
    if session.status != "in_progress":
        raise HTTPException(status_code=409, detail="Only an in-progress interview can change answer mode")
    session.mode = request.mode
    db.commit()
    db.refresh(session)
    return session_response(session)


@router.post("/{session_id}/next", response_model=InterviewQuestionResponse)
def get_next_question(session_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    session, interaction, question = InterviewService(db).next_question(current_user.id, session_id)
    return question_response(interaction, question, session)


@router.get("/{session_id}/report.pdf")
def download_interview_report(session_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    session = InterviewService(db)._session(current_user.id, session_id)
    from app.models.recommendation import Recommendation
    recs = db.query(Recommendation).filter(Recommendation.session_id == session_id).all()
    if not recs:
        try:
            from app.services.recommendation_service import RecommendationService
            recs = RecommendationService(db).generate_recommendations_for_session(current_user.id, session_id)
        except Exception:
            recs = []

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        name="PDFTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#0284c7"),
        spaceAfter=8,
    )
    section_heading = ParagraphStyle(
        name="PDFSection",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#0f172a"),
        spaceBefore=12,
        spaceAfter=6,
    )
    question_heading = ParagraphStyle(
        name="PDFQHead",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#0369a1"),
        spaceBefore=8,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        name="PDFBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=3,
    )
    user_answer_style = ParagraphStyle(
        name="PDFUserAns",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=3,
    )
    correct_answer_style = ParagraphStyle(
        name="PDFCorrectAns",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#065f46"),
        spaceAfter=3,
    )
    improve_style = ParagraphStyle(
        name="PDFImprove",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#92400e"),
        spaceAfter=3,
    )

    answered_count = sum(1 for item in session.interactions if item.candidate_answer is not None and item.question_order > 0)
    overall_score = round(session.overall_score or 0)
    status_text = (session.status or "In Progress").capitalize()
    track_title = session.title or "Adaptive Technical Interview"
    difficulty_text = (session.current_difficulty or "Beginner").capitalize()
    total_q = session.total_questions or len(session.interactions) or 1

    story = [
        Paragraph("SmartInterview - Technical Assessment Report", title_style),
        Spacer(1, 0.08 * inch),
    ]

    # Overview summary box table
    summary_data = [
        [
            Paragraph(f"<b>Candidate:</b> {_pdf_text(current_user.name or current_user.email)}", body_style),
            Paragraph(f"<b>Session Status:</b> {_pdf_text(status_text)}", body_style),
        ],
        [
            Paragraph(f"<b>Interview Track:</b> {_pdf_text(track_title)}", body_style),
            Paragraph(f"<b>Overall Score:</b> <b>{overall_score}%</b>", body_style),
        ],
        [
            Paragraph(f"<b>Questions Answered:</b> {answered_count} / {total_q}", body_style),
            Paragraph(f"<b>Difficulty Level:</b> {_pdf_text(difficulty_text)}", body_style),
        ],
    ]
    summary_table = Table(summary_data, colWidths=[3.4 * inch, 3.4 * inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor("#cbd5e1")),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 0.1 * inch))

    # Candidate Intro section if available
    intro_item = next((item for item in session.interactions if item.question_order == 0 and item.candidate_answer), None)
    if intro_item:
        story.append(Paragraph("<b>Candidate Self-Introduction:</b>", question_heading))
        story.append(Paragraph(f"<i>{_pdf_text(intro_item.candidate_answer)}</i>", body_style))
        story.append(Spacer(1, 0.08 * inch))

    # Section 2: Detailed Questions & Answers
    story.append(Paragraph("Detailed Question-by-Question Evaluation", section_heading))

    tech_interactions = [item for item in session.interactions if item.question_order > 0]
    if not tech_interactions:
        story.append(Paragraph("<i>No technical questions have been answered in this session yet.</i>", body_style))
    else:
        for idx, interaction in enumerate(tech_interactions, 1):
            question = interaction.question
            if not question:
                continue

            subj_code = question.subject.code.upper() if question.subject else "CS"
            diff_str = (question.difficulty or "beginner").capitalize()
            q_score = f"{round(interaction.evaluation_score)}%" if interaction.evaluation_score is not None else "Pending"
            sem_score = f"{round(interaction.semantic_score or 0)}%"
            con_score = f"{round(interaction.concept_score or 0)}%"
            rubric = interaction.transparent_rubric or {}
            clar_score = f"{round(rubric.get('scores', {}).get('clarity', 80))}%"
            improve_areas = rubric.get("improvement_areas") or []

            story.append(Paragraph(f"<b>Q{idx} ({subj_code} - {_pdf_text(question.topic or 'General')}) - Score: {q_score}</b> [Difficulty: {diff_str}]", question_heading))
            story.append(Paragraph(f"<b>Question:</b> {_pdf_text(question.question_text)}", body_style))
            story.append(Paragraph(f"<b>Your Answer:</b> {_pdf_text(interaction.candidate_answer or '(No answer submitted)')}", user_answer_style))
            story.append(Paragraph(f"<b>Scores:</b> Semantic Match: {sem_score} | Concept Coverage: {con_score} | Clarity: {clar_score}", body_style))
            if question.reference_answer:
                story.append(Paragraph(f"<b>Model / Reference Answer:</b> {_pdf_text(question.reference_answer)}", correct_answer_style))
            if interaction.feedback:
                story.append(Paragraph(f"<b>Evaluation Feedback:</b> {_pdf_text(interaction.feedback)}", improve_style))
            if improve_areas:
                bullet_text = "<br/>".join([f"* {_pdf_text(item)}" for item in improve_areas])
                story.append(Paragraph(f"<b>Areas to Improve:</b><br/>{bullet_text}", improve_style))
            story.append(Spacer(1, 0.08 * inch))

    # Section 3: Recommendations
    if recs:
        story.append(Spacer(1, 0.08 * inch))
        story.append(Paragraph("Personalized Study Recommendations & Knowledge References", section_heading))
        for r in recs:
            story.append(Paragraph(f"<b>Topic: {_pdf_text(r.topic or 'General')}</b>", question_heading))
            story.append(Paragraph(f"{_pdf_text(r.recommendation_text)}", body_style))
            if r.resources and isinstance(r.resources, list):
                res_lines = []
                for res in r.resources:
                    if isinstance(res, dict):
                        excerpt = res.get("excerpt") or res.get("content") or ""
                        res_lines.append(f"<b>Knowledge reference:</b> {_pdf_text(excerpt)}")
                if res_lines:
                    bullets = "<br/>".join([f"* {line}" for line in res_lines])
                    story.append(Paragraph(f"<b>Knowledge References:</b><br/>{bullets}", body_style))
            story.append(Spacer(1, 0.06 * inch))

    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=letter,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
        title=f"SmartInterview Report - {_pdf_text(track_title)}",
    )
    document.build(story)
    pdf_bytes = output.getvalue()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="smartinterview-report-{session.id}.pdf"',
            "Content-Length": str(len(pdf_bytes)),
        },
    )



@router.post("/{session_id}/interactions/{interaction_id}/answer", status_code=status.HTTP_204_NO_CONTENT)
def submit_answer(session_id: int, interaction_id: int, request: InterviewAnswerRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    InterviewService(db).answer(
        current_user.id,
        session_id,
        interaction_id,
        request.answer,
        request.duration_seconds,
        request.speech_metadata.model_dump(exclude_none=True) if request.speech_metadata else None,
    )


@router.post("/{session_id}/streak-decision", response_model=InterviewSessionResponse)
def decide_interview_streak(
    session_id: int,
    request: InterviewStreakDecisionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = InterviewService(db).decide_streak(
        current_user.id, session_id, request.interaction_id, request.decision
    )
    return session_response(session)


@router.get("/{session_id}/interactions/{interaction_id}/evaluation", response_model=InterviewEvaluationResponse)
def get_interaction_evaluation(session_id: int, interaction_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    session = InterviewService(db)._session(current_user.id, session_id)
    interaction = next((item for item in session.interactions if item.id == interaction_id), None)
    if not interaction:
        raise HTTPException(status_code=404, detail="Interaction not found")
    if interaction.evaluation_score is None:
        raise HTTPException(status_code=400, detail="Answer has not yet been evaluated")
    return InterviewEvaluationResponse(
        interaction_id=interaction.id,
        overall_score=interaction.evaluation_score or 0.0,
        semantic_score=interaction.semantic_score or 0.0,
        concept_score=interaction.concept_score or 0.0,
        misconception_penalty=(interaction.transparent_rubric or {}).get("scores", {}).get("misconception_penalty", 0.0),
        clarity_score=(interaction.transparent_rubric or {}).get("scores", {}).get("clarity", 0.0),
        feedback=interaction.feedback or "",
        transparent_rubric=interaction.transparent_rubric or {},
        candidate_answer=interaction.candidate_answer or "",
        correct_answer=interaction.question.reference_answer if interaction.question else "",
        source_references=interaction.question.source_references or [] if interaction.question else [],
    )


@router.get("/stats/overview")
def interview_stats(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Dashboard summary: total interviews, scores, and recent history."""
    sessions = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == current_user.id)
        .order_by(InterviewSession.created_at.desc())
        .all()
    )
    finished = [s for s in sessions if s.status in ("completed", "terminated")]
    scores = [s.overall_score for s in finished if s.overall_score is not None]
    return {
        "total_interviews": len(sessions),
        "completed_interviews": len(finished),
        "average_score": round(sum(scores) / len(scores), 1) if scores else 0.0,
        "best_score": max(scores) if scores else 0.0,
        "recent": [
            {
                "id": s.id,
                "title": s.title,
                "status": s.status,
                "score": s.overall_score or 0.0,
                "answered": len([i for i in s.interactions if i.candidate_answer is not None]),
                "total_questions": s.total_questions,
                "subject": s.subject.code.upper() if s.subject else "COMPREHENSIVE",
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "completed_at": s.completed_at.isoformat() if s.completed_at else None,
                "completion_reason": s.completion_reason,
            }
            for s in sessions[:10]
        ],
    }


@router.post("/{session_id}/finish", response_model=InterviewSessionResponse)
def finish_interview(session_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    session = InterviewService(db)._session(current_user.id, session_id)
    if session.status not in ("completed", "terminated"):
        session.status = "completed"
        session.completed_at = datetime.now()
        answered = len([i for i in session.interactions if i.candidate_answer is not None and i.question_order > 0])
        session.completion_reason = f"Concluded session after {answered} questions answered."
        db.commit()
        try:
            from app.services.recommendation_service import RecommendationService
            RecommendationService(db).generate_recommendations_for_session(current_user.id, session.id)
        except Exception:
            pass
        db.refresh(session)
    return session_response(session)


@router.get("/{session_id}", response_model=InterviewSessionResponse)
def get_interview(session_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    session = InterviewService(db)._session(current_user.id, session_id)
    return session_response(session)
