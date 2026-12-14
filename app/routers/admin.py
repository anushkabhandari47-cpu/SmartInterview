from datetime import datetime
import logging
import os
from pathlib import Path
import tempfile
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.config import KNOWLEDGE_BASE_DIR
from app.core.database import get_db
from app.models.candidate import CandidateProfile
from app.models.interview import InterviewInteraction, InterviewSession
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.models.learner import LearnerTopicMastery
from app.models.question import Question
from app.models.subject import Subject
from app.models.user import User, UserLoginHistory
from app.schemas.admin import SubjectCreateRequest
from app.schemas.interview import InterviewCreateRequest
from app.rag.chunker import sanitize_topic_name
from app.rag.ingester import MAX_UPLOAD_BYTES, KnowledgeIngester
from app.rag.vector_store import EMBEDDING_DIM, extract_source_unit, get_shared_vector_store
from app.routers.auth import get_current_admin
from app.services.knowledge_scanner import KnowledgeScanner
from app.services.interview_service import InterviewService

router = APIRouter(prefix="/admin", tags=["Admin Dashboard"])
logger = logging.getLogger(__name__)


@router.post("/users/{user_id}/interviews", status_code=status.HTTP_201_CREATED)
def configure_user_interview(
    user_id: int,
    request: InterviewCreateRequest,
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Create an interview for a selected candidate using the same validated interview flow."""
    candidate = db.query(User).filter(User.id == user_id, User.role != "admin").first()
    if candidate is None:
        raise HTTPException(status_code=404, detail="Candidate not found")
    session, _, question = InterviewService(db).create_session(candidate.id, request)
    return {
        "session_id": session.id,
        "user_id": candidate.id,
        "title": session.title,
        "subject": question.subject.code.upper() if question.subject else "COMPREHENSIVE",
        "status": session.status,
    }


def _is_test_email(email: Optional[str]) -> bool:
    if not email:
        return True
    e = email.lower().strip()
    return (
        e.endswith("@example.com")
        or e.startswith("candidate_")
        or e.startswith("phase")
        or e.startswith("test_")
        or e.startswith("cand_")
        or "admin_test" in e
        or "newadmin@" in e
    )


@router.post("/subjects", status_code=status.HTTP_201_CREATED)
def create_subject(
    request: SubjectCreateRequest,
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Create an empty subject and knowledge folder without indexing documents."""
    existing_subjects = db.query(Subject.code, Subject.name).all()
    if any(
        code.casefold() == request.code.casefold()
        or name.casefold() == request.name.casefold()
        for code, name in existing_subjects
    ):
        raise HTTPException(status_code=409, detail="A subject with this code or name already exists")

    kb_root = Path(KNOWLEDGE_BASE_DIR).resolve()
    kb_root.mkdir(parents=True, exist_ok=True)
    existing_folder = next((
        entry for entry in kb_root.iterdir()
        if entry.is_dir() and entry.name.casefold() == request.code.casefold()
    ), None)
    subject_folder = existing_folder or kb_root / request.code.upper()
    if subject_folder.resolve().parent != kb_root:
        raise HTTPException(status_code=400, detail="Subject folder must be directly inside the knowledge base")

    folder_created = not subject_folder.exists()
    subject_folder.mkdir(parents=True, exist_ok=True)
    subject = Subject(
        name=request.name,
        code=request.code,
        description=request.description,
        is_active=True,
    )
    db.add(subject)
    try:
        db.commit()
        db.refresh(subject)
    except Exception:
        db.rollback()
        if folder_created:
            subject_folder.rmdir()
        raise

    return {
        "id": subject.id,
        "name": subject.name,
        "code": subject.code.upper(),
        "description": subject.description,
        "folder_path": str(subject_folder.resolve()),
        "status": "created",
        "message": f"Created {subject.name} and its knowledge folder. Upload documents to build its index.",
    }


@router.get("/overview")
def admin_overview(
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Global system metrics, candidate activity, and interview performance overview for real users."""
    all_users = db.query(User).all()
    real_users = [u for u in all_users if not _is_test_email(u.email)]
    real_user_ids = {u.id for u in real_users}

    total_users = len(real_users)
    total_candidates = len([u for u in real_users if u.role != "admin"])
    total_admins = len([u for u in real_users if u.role == "admin"])

    sessions = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id.in_(real_user_ids) if real_user_ids else False)
        .order_by(InterviewSession.created_at.desc())
        .all()
    )
    finished_sessions = [s for s in sessions if s.status in ("completed", "terminated")]
    scores = [s.overall_score for s in finished_sessions if s.overall_score is not None]

    avg_score = round(sum(scores) / len(scores), 1) if scores else 0.0
    best_score = max(scores) if scores else 0.0

    recent_sessions_data = []
    for s in sessions[:25]:
        user = s.user
        answered_count = len([i for i in s.interactions if i.candidate_answer is not None and i.question_order > 0])
        recent_sessions_data.append({
            "id": s.id,
            "title": s.title,
            "user_id": s.user_id,
            "candidate_name": user.name if user else "Unknown",
            "candidate_email": user.email if user else "Unknown",
            "status": s.status,
            "overall_score": s.overall_score or 0.0,
            "answered_questions": answered_count,
            "total_questions": s.total_questions or len(s.interactions) or 20,
            "subject": s.subject.code.upper() if s.subject else "COMPREHENSIVE",
            "completion_reason": s.completion_reason,
            "started_at": s.started_at.isoformat() if s.started_at else None,
            "completed_at": s.completed_at.isoformat() if s.completed_at else None,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        })

    # Calculate subject breakdown stats
    subject_stats = {}
    subjects = db.query(Subject).all()
    for subj in subjects:
        subj_sessions = [s for s in sessions if s.subject_id == subj.id]
        subj_finished = [s for s in subj_sessions if s.status in ("completed", "terminated")]
        subj_scores = [s.overall_score for s in subj_finished if s.overall_score is not None]
        subject_stats[subj.code.upper()] = {
            "name": subj.name,
            "total_interviews": len(subj_sessions),
            "completed_interviews": len(subj_finished),
            "avg_score": round(sum(subj_scores) / len(subj_scores), 1) if subj_scores else 0.0,
            "total_questions": db.query(Question).filter(Question.subject_id == subj.id).count(),
        }

    return {
        "total_users": total_users,
        "total_candidates": total_candidates,
        "total_admins": total_admins,
        "total_interviews": len(sessions),
        "completed_interviews": len(finished_sessions),
        "average_score": avg_score,
        "best_score": best_score,
        "subject_stats": subject_stats,
        "recent_interviews": recent_sessions_data,
    }


@router.get("/users")
def admin_users_list(
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Complete candidate list with login activity, test counts and performance snapshots."""
    all_users = db.query(User).order_by(User.created_at.desc()).all()
    real_users = [u for u in all_users if not _is_test_email(u.email)]
    users_data = []

    for u in real_users:
        u_sessions = db.query(InterviewSession).filter(InterviewSession.user_id == u.id).all()
        finished = [s for s in u_sessions if s.status in ("completed", "terminated")]
        scores = [s.overall_score for s in finished if s.overall_score is not None]
        avg_score = round(sum(scores) / len(scores), 1) if scores else None
        latest = max((s.created_at for s in u_sessions if s.created_at), default=None)
        login_count = db.query(UserLoginHistory).filter(UserLoginHistory.user_id == u.id).count()

        profile = u.candidate_profile
        users_data.append({
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "role": u.role or "candidate",
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            "login_count": max(login_count, 1 if u.last_login_at else 0),
            "created_at": u.created_at.isoformat() if u.created_at else None,
            "total_interviews": len(u_sessions),
            "completed_interviews": len(finished),
            "average_score": avg_score,
            "latest_interview_at": latest.isoformat() if latest else None,
            "resume_status": profile.resume_status if profile else "not_uploaded",
            "experience_years": profile.experience_years if profile else 0.0,
            "skills_count": len(profile.skills) if profile and isinstance(profile.skills, list) else 0,
        })

    return users_data


@router.get("/logins")
def admin_logins_history(
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Real candidate and admin login event history with timestamps and IP/User-Agent."""
    logins = db.query(UserLoginHistory).order_by(UserLoginHistory.logged_in_at.desc()).limit(150).all()
    real_logins = [l for l in logins if not _is_test_email(l.email)]
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "name": l.name,
            "email": l.email,
            "role": l.role or "candidate",
            "ip_address": l.ip_address or "Localhost",
            "user_agent": l.user_agent or "Web Browser",
            "logged_in_at": l.logged_in_at.isoformat() if l.logged_in_at else None,
        }
        for l in real_logins
    ]


@router.get("/analytics/weak-topics")
def admin_weak_topics_analysis(
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """
    Aggregates weak answer patterns, missed concepts, and recurring misconceptions
    across all candidate interviews.
    """
    interactions = (
        db.query(InterviewInteraction)
        .filter(
            InterviewInteraction.candidate_answer.isnot(None),
            InterviewInteraction.question_order > 0,
            InterviewInteraction.evaluation_score.isnot(None)
        )
        .all()
    )

    topic_stats: Dict[str, Dict[str, Any]] = {}

    for it in interactions:
        q = it.question
        if not q or q.question_type == "introduction":
            continue

        subj_code = q.subject.code.upper() if q.subject else "CS"
        raw_topic = q.topic or "General"
        topic_key = f"{subj_code}::{sanitize_topic_name(raw_topic)}"

        if topic_key not in topic_stats:
            topic_stats[topic_key] = {
                "subject": subj_code,
                "topic": sanitize_topic_name(raw_topic),
                "total_attempts": 0,
                "scores": [],
                "weak_count": 0,
                "misconceptions": [],
                "missing_concepts": [],
            }

        score = it.evaluation_score or 0.0
        topic_stats[topic_key]["total_attempts"] += 1
        topic_stats[topic_key]["scores"].append(score)

        if score < 65.0:
            topic_stats[topic_key]["weak_count"] += 1

        rubric = it.transparent_rubric or {}
        misc_list = rubric.get("misconceptions") or []
        for m in misc_list:
            if m not in topic_stats[topic_key]["misconceptions"]:
                topic_stats[topic_key]["misconceptions"].append(m)

        concept_breakdown = rubric.get("concept_breakdown") or []
        for c in concept_breakdown:
            if not c.get("covered", False):
                c_name = c.get("concept")
                if c_name and c_name not in topic_stats[topic_key]["missing_concepts"]:
                    topic_stats[topic_key]["missing_concepts"].append(c_name)

    results = []
    for key, data in topic_stats.items():
        scores = data["scores"]
        avg = round(sum(scores) / len(scores), 1) if scores else 0.0
        results.append({
            "subject": data["subject"],
            "topic": data["topic"],
            "total_attempts": data["total_attempts"],
            "average_score": avg,
            "weak_attempts_count": data["weak_count"],
            "weak_rate_percentage": round((data["weak_count"] / data["total_attempts"]) * 100, 1) if data["total_attempts"] else 0.0,
            "common_misconceptions": data["misconceptions"][:5],
            "frequently_missed_concepts": data["missing_concepts"][:6],
        })

    # Sort primarily by most weak attempts then lowest average score
    results.sort(key=lambda x: (x["weak_attempts_count"], -x["average_score"]), reverse=True)
    return results


@router.get("/rag/status")
def admin_rag_status(
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Returns document ingestion status and FAISS state for all active subjects."""
    KnowledgeScanner.sync_subjects_with_db(db)
    subjects = db.query(Subject).filter(Subject.is_active.is_(True)).order_by(Subject.id).all()
    store = get_shared_vector_store()
    kb_path = Path(KNOWLEDGE_BASE_DIR)

    status_data = []

    for subj in subjects:
        code = subj.code.upper()
        subj_dir = None
        for entry in kb_path.iterdir() if kb_path.exists() else []:
            if entry.is_dir() and entry.name.lower() == subj.code.lower():
                subj_dir = entry
                break

        # List files on disk
        files_info = []
        documents = db.query(KnowledgeDocument).filter(
            KnowledgeDocument.subject_id == subj.id
        ).all()
        if subj_dir and subj_dir.exists():
            for f in sorted(subj_dir.rglob("*")):
                if f.is_file() and not f.name.startswith("."):
                    ext = f.suffix.lower()
                    if ext in [".pdf", ".docx", ".txt", ".md"]:
                        stat = f.stat()
                        resolved_file = f.resolve()
                        db_doc = next((
                            document for document in documents
                            if Path(document.file_path).resolve() == resolved_file
                        ), None) or next((
                            document for document in documents
                            if document.filename.casefold() == f.name.casefold()
                        ), None)
                        files_info.append({
                            "document_id": db_doc.id if db_doc else None,
                            "source_id": db_doc.id if db_doc else None,
                            "filename": f.name,
                            "relative_path": str(f.relative_to(kb_path)),
                            "file_type": ext.lstrip("."),
                            "size_bytes": stat.st_size,
                            "last_modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                            "chunks_count": db_doc.total_chunks if db_doc else 0,
                            "unit_number": (db_doc.unit_number if db_doc else None)
                            or extract_source_unit(f.relative_to(subj_dir).as_posix()),
                            "ingestion_status": db_doc.ingestion_status if db_doc else "not_indexed",
                            "ingestion_error": db_doc.ingestion_error if db_doc else None,
                        })

        visible_document_ids = {item["document_id"] for item in files_info if item["document_id"] is not None}
        for db_doc in documents:
            if db_doc.id in visible_document_ids:
                continue
            files_info.append({
                "document_id": db_doc.id,
                "source_id": db_doc.id,
                "filename": db_doc.filename,
                "relative_path": "",
                "file_type": db_doc.file_type,
                "size_bytes": 0,
                "last_modified": None,
                "chunks_count": db_doc.total_chunks,
                "unit_number": db_doc.unit_number,
                "ingestion_status": db_doc.ingestion_status,
                "ingestion_error": db_doc.ingestion_error,
                "file_missing": True,
            })

        # FAISS Index metadata & state
        idx_file = store._get_index_path(code)
        meta_file = store._get_meta_path(code)
        index_exists = idx_file.exists() and meta_file.exists()

        vector_count = 0
        topics = []
        if index_exists:
            try:
                _, meta = store.get_or_load_index(code)
                vector_count = len(meta)
                topics = sorted(list({m.get("topic") for m in meta if m.get("topic")}))
            except Exception:
                vector_count = 0

        sqlite_chunk_count = db.query(KnowledgeChunk).filter(KnowledgeChunk.subject_id == subj.id).count()

        status_data.append({
            "subject_id": subj.id,
            "subject_code": code,
            "subject_name": subj.name,
            "is_active": subj.is_active,
            "total_files": len(files_info),
            "files": files_info,
            "faiss_index_exists": index_exists,
            "total_vectors": vector_count,
            "sqlite_chunks_count": sqlite_chunk_count,
            "unique_topics_count": len(topics),
            "sample_topics": topics[:8],
            "dimension": EMBEDDING_DIM,
            "status": "ready" if vector_count > 0 else "empty",
            "ingestion_status": "error" if any(
                document.ingestion_status == "failed" for document in documents
            ) else "ready" if any(
                document.ingestion_status == "indexed" for document in documents
            ) else "idle",
        })

    return status_data


@router.post("/syllabus/{subject_code}/upload")
async def admin_upload_syllabus(
    subject_code: str,
    file: UploadFile = File(...),
    unit_number: Optional[int] = Form(None, ge=1, le=10),
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Stage and index one document without re-embedding other subject sources."""
    subject = db.query(Subject).filter(Subject.code.ilike(subject_code.strip())).first()
    if not subject:
        raise HTTPException(status_code=404, detail=f"Subject '{subject_code}' not found")

    kb_root = Path(KNOWLEDGE_BASE_DIR).resolve()
    kb_root.mkdir(parents=True, exist_ok=True)
    kb_dir = next((
        entry for entry in kb_root.iterdir()
        if entry.is_dir() and entry.name.casefold() == subject.code.casefold()
    ), kb_root / subject.code.upper())
    kb_dir.mkdir(parents=True, exist_ok=True)

    raw_filename = (file.filename or "").replace("\\", "/")
    filename = Path(raw_filename).name
    allowed_extensions = {".pdf", ".docx", ".txt", ".md"}
    if not filename or filename in {".", ".."} or filename != raw_filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    if len(filename) > 255 or Path(filename).suffix.lower() not in allowed_extensions:
        raise HTTPException(status_code=415, detail="Supported document formats are PDF, DOCX, TXT, and MD.")

    target_path = kb_dir / filename
    if target_path.resolve().parent != kb_dir.resolve():
        raise HTTPException(status_code=400, detail="Document must be stored directly in the selected subject folder")

    if file.size is not None and file.size > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"The upload is {file.size} bytes; the maximum document size is {MAX_UPLOAD_BYTES} bytes.",
        )
    content_parts = []
    upload_size = 0
    while True:
        part = await file.read(1024 * 1024)
        if not part:
            break
        upload_size += len(part)
        if upload_size > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"The upload exceeds the {MAX_UPLOAD_BYTES}-byte document size limit.",
            )
        content_parts.append(part)
    upload_content = b"".join(content_parts)
    if not upload_content:
        raise HTTPException(status_code=400, detail="The uploaded document is empty.")

    staged_fd, staged_name = tempfile.mkstemp(prefix=".upload-", suffix=target_path.suffix.lower(), dir=kb_dir)
    staged_path = Path(staged_name)
    try:
        with os.fdopen(staged_fd, "wb") as staged_file:
            staged_file.write(upload_content)

        doc_candidates = db.query(KnowledgeDocument).filter(
            KnowledgeDocument.subject_id == subject.id
        ).all()
        db_doc = next((
            document for document in doc_candidates
            if Path(document.file_path).resolve() == target_path.resolve()
            or document.filename.casefold() == filename.casefold()
        ), None)
        if db_doc is None:
            db_doc = KnowledgeDocument(
                subject_id=subject.id,
                filename=filename,
                file_path=str(target_path.resolve()),
                file_type=target_path.suffix.lstrip(".").lower(),
                total_chunks=0,
                unit_number=unit_number or extract_source_unit(filename),
                ingestion_status="processing",
            )
            db.add(db_doc)
        else:
            db_doc.filename = filename
            db_doc.file_path = str(target_path.resolve())
            db_doc.file_type = target_path.suffix.lstrip(".").lower()
            db_doc.unit_number = unit_number if unit_number is not None else (
                db_doc.unit_number or extract_source_unit(filename)
            )
            db_doc.ingestion_status = "processing"
            db_doc.ingestion_error = None
        db.commit()
        db.refresh(db_doc)

        ingester = KnowledgeIngester(db=db, vector_store=get_shared_vector_store())
        staged_text = ingester.extract_file_content(staged_path)
        if not staged_text or len(staged_text.strip()) < 30:
            extracted_chars = len(staged_text.strip()) if staged_text else 0
            raise ValueError(
                f"The document contains only {extracted_chars} extractable characters; "
                "at least 30 are needed to index it."
            )

        backup_path = None
        if target_path.exists():
            backup_fd, backup_name = tempfile.mkstemp(prefix=".backup-", suffix=target_path.suffix, dir=kb_dir)
            os.close(backup_fd)
            backup_path = Path(backup_name)
            os.replace(target_path, backup_path)
        os.replace(staged_path, target_path)

        summary = ingester.ingest_document(
            subject=subject,
            document=db_doc,
            file_path=target_path,
            unit_number=unit_number if unit_number is not None else db_doc.unit_number,
            extracted_text=staged_text,
        )
        InterviewService.invalidate_subject_topics(subject.code)
        if backup_path and backup_path.exists():
            try:
                backup_path.unlink()
            except OSError:
                pass

        return {
            "status": "success",
            "subject_code": subject.code.upper(),
            "document_id": db_doc.id,
            "source_id": db_doc.id,
            "filename": filename,
            "unit_number": db_doc.unit_number,
            "ingestion_status": db_doc.ingestion_status,
            "action": "document_indexed",
            "documents_indexed": summary["documents_indexed"],
            "chunks_created": summary["chunks_created"],
            "message": f"Indexed {filename} into {subject.code.upper()} without re-embedding other documents.",
        }
    except Exception as exc:
        logger.exception(
            "Syllabus upload failed for subject %s and file %s",
            subject.code,
            filename,
        )
        if "backup_path" in locals() and backup_path and backup_path.exists():
            if target_path.exists():
                target_path.unlink()
            os.replace(backup_path, target_path)
        db.rollback()
        failed_doc = db.query(KnowledgeDocument).filter(
            KnowledgeDocument.subject_id == subject.id,
            KnowledgeDocument.filename == filename,
        ).first()
        if failed_doc:
            failed_doc.ingestion_status = "failed"
            failed_doc.ingestion_error = str(exc)[:2000]
            db.commit()
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(status_code=422, detail=f"Document indexing failed: {str(exc)[:500]}") from exc
    finally:
        if staged_path.exists():
            try:
                staged_path.unlink()
            except OSError:
                logger.warning("Could not remove staged syllabus upload %s", staged_path, exc_info=True)


@router.delete("/syllabus/{subject_code}/documents/{filename}")
def admin_delete_document(
    subject_code: str,
    filename: str,
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Deletes a syllabus document and updates the FAISS vector index."""
    subject = db.query(Subject).filter(Subject.code.ilike(subject_code.strip())).first()
    if not subject:
        raise HTTPException(status_code=404, detail=f"Subject '{subject_code}' not found")

    normalized_filename = filename.replace("\\", "/")
    if not filename or Path(normalized_filename).name != normalized_filename:
        raise HTTPException(status_code=400, detail="Invalid filename")

    kb_root = Path(KNOWLEDGE_BASE_DIR).resolve()
    kb_dir = next((
        entry for entry in (kb_root.iterdir() if kb_root.exists() else [])
        if entry.is_dir() and entry.name.casefold() == subject.code.casefold()
    ), kb_root / subject.code.upper()).resolve()
    documents = db.query(KnowledgeDocument).filter(KnowledgeDocument.subject_id == subject.id).all()
    db_doc = next((document for document in documents if document.filename.casefold() == filename.casefold()), None)
    target_file = Path(db_doc.file_path).resolve() if db_doc else (kb_dir / filename).resolve()
    try:
        target_file.relative_to(kb_dir)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Document is outside the selected subject folder") from exc

    backup_path = None
    try:
        if target_file.exists():
            backup_fd, backup_name = tempfile.mkstemp(prefix=".delete-", suffix=target_file.suffix, dir=target_file.parent)
            os.close(backup_fd)
            backup_path = Path(backup_name)
            os.replace(target_file, backup_path)

        if db_doc:
            store = get_shared_vector_store()
            _, metadata = store.get_or_load_index(subject.code)
            if any(
                int(item.get("source_id", item.get("document_id", -1)) or -1) == db_doc.id
                for item in metadata
            ):
                store.replace_document_chunks(subject.code, db_doc.id, [], [])
            db.query(KnowledgeChunk).filter(KnowledgeChunk.document_id == db_doc.id).delete()
            db.delete(db_doc)
            db.commit()
            InterviewService.invalidate_subject_topics(subject.code)

        if backup_path and backup_path.exists():
            try:
                backup_path.unlink()
            except OSError:
                pass
    except Exception as exc:
        db.rollback()
        if backup_path and backup_path.exists():
            if target_file.exists():
                target_file.unlink()
            os.replace(backup_path, target_file)
        raise HTTPException(status_code=500, detail=f"Failed to delete document: {str(exc)[:500]}") from exc

    return {
        "status": "success",
        "message": f"Successfully deleted '{filename}' and removed only its {subject.code.upper()} vectors.",
        "documents_indexed": 0,
        "chunks_created": 0,
    }


@router.post("/rag/rebuild/{subject_code}")
def admin_rebuild_rag_index(
    subject_code: str,
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Manually triggers a full FAISS index rebuild for a specific subject or 'ALL'."""
    ingester = KnowledgeIngester(db=db, vector_store=get_shared_vector_store())

    if subject_code.upper() == "ALL":
        result = ingester.ingest_all_subjects()
        InterviewService.invalidate_subject_topics()
        return {
            "status": "success",
            "message": "Successfully rebuilt all FAISS vector stores and SQLite chunk tables.",
            "details": result,
        }

    subject = db.query(Subject).filter(Subject.code.ilike(subject_code.strip())).first()
    if not subject:
        raise HTTPException(status_code=404, detail=f"Subject '{subject_code}' not found")

    kb_path = Path(KNOWLEDGE_BASE_DIR)
    subject_folder = None
    for entry in kb_path.iterdir() if kb_path.exists() else []:
        if entry.is_dir() and entry.name.lower() == subject.code.lower():
            subject_folder = entry
            break

    if not subject_folder or not subject_folder.exists():
        subject_folder = kb_path / subject.code.upper()
        subject_folder.mkdir(parents=True, exist_ok=True)

    summary = ingester.ingest_subject(subject=subject, folder_path=subject_folder)
    InterviewService.invalidate_subject_topics(subject.code)
    return {
        "status": "success",
        "message": f"Successfully rebuilt FAISS vector index for {subject.name} ({subject.code.upper()}).",
        "details": summary,
    }
