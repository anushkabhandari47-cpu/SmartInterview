from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.subject import Subject
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.learner import LearnerProfileResponse
from app.services.learner_service import LearnerModelService

router = APIRouter(prefix="/learner", tags=["Learner Model"])


@router.get("/mastery", response_model=LearnerProfileResponse)
def get_learner_mastery(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = LearnerModelService(db)
    profile = service.get_user_mastery_profile(current_user.id)
    return LearnerProfileResponse(**profile)


@router.get("/mastery/{subject_code}", response_model=LearnerProfileResponse)
def get_subject_mastery(
    subject_code: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subject = (
        db.query(Subject)
        .filter(Subject.code.ilike(subject_code.strip()))
        .first()
    )
    if not subject:
        raise HTTPException(status_code=404, detail=f"Subject '{subject_code}' not found")

    service = LearnerModelService(db)
    profile = service.get_user_mastery_profile(current_user.id, subject_id=subject.id)
    return LearnerProfileResponse(**profile)


@router.post("/reset", status_code=status.HTTP_200_OK)
def reset_learner_mastery(
    subject_code: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subject_id = None
    if subject_code:
        subject = (
            db.query(Subject)
            .filter(Subject.code.ilike(subject_code.strip()))
            .first()
        )
        if not subject:
            raise HTTPException(status_code=404, detail=f"Subject '{subject_code}' not found")
        subject_id = subject.id

    service = LearnerModelService(db)
    deleted_count = service.reset_mastery(current_user.id, subject_id=subject_id)
    return {"message": "Learner mastery reset successfully", "deleted_records": deleted_count}
