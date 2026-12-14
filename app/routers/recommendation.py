from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.interview import InterviewSession
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.recommendation import RecommendationResponse, SessionRecommendationsResponse
from app.services.recommendation_service import RecommendationService

router = APIRouter(prefix="/recommendations", tags=["Recommendations Engine"])


def map_rec_to_schema(rec) -> RecommendationResponse:
    safe_resources = [
        {
            "topic": resource.get("topic", ""),
            "excerpt": resource.get("excerpt") or resource.get("content", ""),
        }
        for resource in (rec.resources or [])
        if isinstance(resource, dict)
    ]
    return RecommendationResponse(
        id=rec.id,
        user_id=rec.user_id,
        session_id=rec.session_id,
        subject_code=rec.subject.code.upper() if rec.subject else "CS",
        subject_name=rec.subject.name if rec.subject else "Computer Science",
        topic=rec.topic,
        recommendation_text=rec.recommendation_text,
        resources=safe_resources,
        created_at=rec.created_at,
    )


@router.post("/generate/{session_id}", response_model=SessionRecommendationsResponse, status_code=status.HTTP_201_CREATED)
def generate_recommendations(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = RecommendationService(db)
    recs = service.generate_recommendations_for_session(current_user.id, session_id)
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Interview session not found")

    weak_topics = [r.topic for r in recs]
    return SessionRecommendationsResponse(
        session_id=session.id,
        subject_code=session.subject.code.upper() if session.subject else "COMPREHENSIVE",
        session_overall_score=session.overall_score or 0.0,
        weak_topics_identified=weak_topics,
        recommendations=[map_rec_to_schema(r) for r in recs],
    )


@router.get("", response_model=List[RecommendationResponse])
def get_recommendations(
    session_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = RecommendationService(db)
    recs = service.get_user_recommendations(current_user.id, session_id=session_id)
    return [map_rec_to_schema(r) for r in recs]


@router.get("/session/{session_id}", response_model=SessionRecommendationsResponse)
def get_session_recommendations(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = (
        db.query(InterviewSession)
        .filter(InterviewSession.id == session_id, InterviewSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Interview session not found")

    service = RecommendationService(db)
    recs = service.get_user_recommendations(current_user.id, session_id=session_id)
    if not recs:
        recs = service.generate_recommendations_for_session(current_user.id, session_id)

    return SessionRecommendationsResponse(
        session_id=session.id,
        subject_code=session.subject.code.upper() if session.subject else "COMPREHENSIVE",
        session_overall_score=session.overall_score or 0.0,
        weak_topics_identified=[r.topic for r in recs],
        recommendations=[map_rec_to_schema(r) for r in recs],
    )
