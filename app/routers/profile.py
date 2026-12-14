from typing import Optional
from pathlib import Path
from uuid import uuid4
import logging
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.routers.auth import get_current_user
from app.models.user import User
from app.services.resume_parser import ResumeParserService
from app.services.profile_service import ProfileService
from app.agents.profile_agent import ProfileAgent
from app.schemas.profile import (
    ProfileResponse,
    ProfileUpdate,
    ResumeAnalysisResponse,
    DomainMatch,
    PlanningDirectives,
)

router = APIRouter(prefix="/profile", tags=["Candidate Profile & Resume"])
logger = logging.getLogger("smartinterview.profile")
RESUME_STORAGE_DIR = Path(__file__).resolve().parents[2] / "data" / "resumes"

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


@router.post("/upload-resume", response_model=ResumeAnalysisResponse)
async def upload_resume(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Candidate uploads their technical resume (PDF, DOCX, or TXT).
    Executes Profile Agent analysis, extracts skills, aligns with internal knowledge domains,
    and updates CandidateProfile in database.
    
    CRITICAL RULE: Candidates upload ONLY their resume. Never technical learning materials.
    """
    # 1. Validate file extension
    filename = file.filename or "resume.pdf"
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Only .pdf, .docx, and .txt resumes are accepted."
        )

    # 2. Read and validate file content
    content = await file.read()
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty."
        )
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size exceeds maximum limit of 10 MB."
        )

    # 3. Extract text from document
    try:
        extracted_text = ResumeParserService.extract_text(content, filename)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Could not extract text from resume: {str(e)}"
        )

    if not extracted_text or len(extracted_text.strip()) < 25:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Insufficient readable text extracted from resume. Please ensure the document is not an image-only scan."
        )

    # 4. Profile Agent Execution & Decision Making
    agent = ProfileAgent(db=db)
    analysis = agent.analyze_resume(extracted_text)

    # Store each upload as an immutable version; only this user's profile points to it.
    safe_filename = Path(filename).name
    user_dir = RESUME_STORAGE_DIR / str(current_user.id)
    stored_path = user_dir / f"{uuid4().hex}{Path(safe_filename).suffix.lower()}"
    try:
        user_dir.mkdir(parents=True, exist_ok=True)
        stored_path.write_bytes(content)
        updated_profile = ProfileService.update_profile_from_analysis(
            db=db,
            user_id=current_user.id,
            analysis=analysis,
            raw_text=extracted_text,
            filename=safe_filename,
            file_path=str(stored_path.resolve()),
        )
    except Exception as exc:
        stored_path.unlink(missing_ok=True)
        db.rollback()
        logger.exception("Resume persistence failed for user %s", current_user.id)
        raise HTTPException(status_code=500, detail="Could not save resume. Please try again.") from exc

    domain_alignments = [DomainMatch(**d) for d in analysis["domain_alignments"]]
    planning_directives = PlanningDirectives(**analysis["planning_directives"])

    return ResumeAnalysisResponse(
        message="Resume successfully analyzed and candidate profile updated.",
        profile=ProfileResponse.model_validate(updated_profile),
        completeness_score=analysis["completeness_score"],
        categorized_skills=analysis["categorized_skills"],
        domain_alignments=domain_alignments,
        suggestions=analysis["suggestions"],
        planning_directives=planning_directives,
    )


@router.get("/me", response_model=ProfileResponse)
def get_my_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve current candidate's profile."""
    profile = ProfileService.get_or_create_profile(db, current_user.id)
    return ProfileResponse.model_validate(profile)


@router.get("/me/analysis")
def get_my_profile_analysis(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve Profile Agent's dynamic analysis and internal knowledge alignment for candidate."""
    profile = ProfileService.get_or_create_profile(db, current_user.id)
    agent = ProfileAgent(db=db)
    domain_alignments = agent.compute_domain_alignment(profile.skills or [])
    completeness_score, suggestions = agent.compute_completeness({
        "full_name": profile.full_name,
        "email": profile.email,
        "phone": profile.phone,
        "education": profile.education,
        "experience_years": profile.experience_years,
        "skills": profile.skills or [],
    })

    top_domain = domain_alignments[0]["subject_name"] if domain_alignments else "General CS"
    initial_difficulty = "beginner" if profile.experience_years < 1.0 else ("intermediate" if profile.experience_years < 3.0 else "advanced")

    return {
        "profile": ProfileResponse.model_validate(profile),
        "completeness_score": completeness_score,
        "domain_alignments": domain_alignments,
        "suggestions": suggestions,
        "planning_directives": {
            "primary_subject": top_domain,
            "suggested_initial_difficulty": initial_difficulty,
            "domain_priorities": [d["subject_name"] for d in domain_alignments],
            "total_detected_skills": len(profile.skills or []),
        }
    }


@router.put("/me", response_model=ProfileResponse)
@router.put("", response_model=ProfileResponse)
def update_my_profile(
    update_data: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Allow candidate to manually update profile attributes."""
    updated = ProfileService.update_profile_manual(db, current_user.id, update_data)
    return ProfileResponse.model_validate(updated)


@router.get("", response_model=ProfileResponse)
def get_profile_root(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Alias for /profile/me"""
    return get_my_profile(current_user, db)


@router.get("/resume-file")
def download_my_resume(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download only the active resume belonging to the authenticated user."""
    profile = ProfileService.get_or_create_profile(db, current_user.id)
    if not profile.resume_file_path:
        raise HTTPException(status_code=404, detail="No stored resume file is available.")
    path = Path(profile.resume_file_path).resolve()
    allowed_root = (RESUME_STORAGE_DIR / str(current_user.id)).resolve()
    if not path.is_relative_to(allowed_root) or not path.is_file():
        raise HTTPException(status_code=404, detail="Stored resume file is unavailable.")
    return FileResponse(path, filename=profile.resume_filename or path.name, media_type="application/octet-stream")


@router.post("/resume", response_model=ResumeAnalysisResponse)
async def upload_resume_alias(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Alias for /profile/upload-resume"""
    return await upload_resume(file, current_user, db)

