from typing import Optional, Dict, Any
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.candidate import CandidateProfile
from app.models.user import User
from app.schemas.profile import ProfileUpdate


class ProfileService:
    @staticmethod
    def get_or_create_profile(db: Session, user_id: int) -> CandidateProfile:
        """Retrieves existing profile or creates a default one for the user."""
        profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
        if not profile:
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
            profile = CandidateProfile(
                user_id=user.id,
                full_name=user.name,
                email=user.email,
                skills=[],
                projects=[],
                certifications=[],
                experience_years=0.0,
                resume_status="not_uploaded"
            )
            db.add(profile)
            db.commit()
            db.refresh(profile)
        else:
            # Ensure resume_status is consistent
            if (profile.raw_resume_text and len(profile.raw_resume_text.strip()) > 0) or profile.resume_filename or profile.resume_file_path:
                if profile.resume_status != "uploaded":
                    profile.resume_status = "uploaded"
                    db.commit()
                    db.refresh(profile)
        return profile

    @staticmethod
    def update_profile_from_analysis(
        db: Session,
        user_id: int,
        analysis: Dict[str, Any],
        raw_text: str,
        filename: Optional[str] = None,
        file_path: Optional[str] = None,
    ) -> CandidateProfile:
        """Updates candidate profile in database from Profile Agent's parsed results."""
        profile = ProfileService.get_or_create_profile(db, user_id)
        extracted = analysis.get("profile", {})

        # A resume replacement is a fresh source of truth; clear old extracted data first.
        user = db.query(User).filter(User.id == user_id).first()
        profile.full_name = extracted.get("full_name") if extracted.get("full_name") not in (None, "", "Candidate") else (user.name if user else profile.full_name)
        profile.email = extracted.get("email") or (user.email if user else profile.email)
        profile.phone = extracted.get("phone") or None
        profile.summary = extracted.get("summary") or None
        profile.education = extracted.get("education") or None
        profile.experience_years = extracted.get("experience_years") or 0.0
        profile.skills = extracted.get("skills") or []
        profile.projects = extracted.get("projects") or []
        profile.certifications = extracted.get("certifications") or []

        if filename:
            profile.resume_filename = filename
        if file_path:
            profile.resume_file_path = file_path
        profile.resume_uploaded_at = datetime.now(timezone.utc)

        profile.resume_status = "uploaded"
        profile.raw_resume_text = raw_text

        db.commit()
        db.refresh(profile)
        return profile

    @staticmethod
    def update_profile_manual(
        db: Session,
        user_id: int,
        update_data: ProfileUpdate
    ) -> CandidateProfile:
        """Applies manual modifications to candidate profile."""
        profile = ProfileService.get_or_create_profile(db, user_id)

        if update_data.full_name is not None:
            profile.full_name = update_data.full_name
        if update_data.phone is not None:
            profile.phone = update_data.phone
        if update_data.summary is not None:
            profile.summary = update_data.summary
        if update_data.education is not None:
            profile.education = update_data.education
        if update_data.skills is not None:
            profile.skills = update_data.skills
        if update_data.projects is not None:
            profile.projects = update_data.projects
        if update_data.certifications is not None:
            profile.certifications = update_data.certifications
        if update_data.experience_years is not None:
            profile.experience_years = update_data.experience_years

        db.commit()
        db.refresh(profile)
        return profile
