from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.core.config import PROJECT_NAME, API_VERSION
from app.core.database import get_db
from app.models.subject import Subject
from app.rag.vector_store import extract_source_unit, get_shared_vector_store
from app.schemas.system import SystemHealth, SubjectInfo
from app.services.knowledge_scanner import KnowledgeScanner

router = APIRouter(prefix="/system", tags=["System & Knowledge"])


@router.get("/subjects")
def list_indexed_interview_subjects(db: Session = Depends(get_db)):
    """List active subjects that have actual indexed chunks available for interviews."""
    store = get_shared_vector_store()
    results = []
    for subject in db.query(Subject).filter(Subject.is_active.is_(True)).order_by(Subject.name).all():
        try:
            index, metadata = store.get_or_load_index(subject.code)
        except Exception:
            continue
        if index.ntotal <= 0:
            continue
        source_units = {}
        for entry in metadata:
            source_id = entry.get("source_id", entry.get("document_id"))
            if source_id is None:
                continue
            source_id = int(source_id)
            unit_number = entry.get("unit_number")
            if unit_number is None:
                unit_number = extract_source_unit(entry.get("source", ""))
            source_units[source_id] = unit_number
        sources = [
            {
                "id": source_id,
                "label": f"Source {index + 1}" + (f" · Unit {unit_number}" if unit_number is not None else ""),
                "unit_number": unit_number,
            }
            for index, (source_id, unit_number) in enumerate(sorted(source_units.items()))
        ]
        results.append({
            "code": subject.code.upper(),
            "name": subject.name,
            "topics": sorted({entry.get("topic") for entry in metadata if entry.get("topic")}),
            "eligible_units": sorted({
                unit_number for entry in metadata
                if (unit_number := (entry.get("unit_number") if entry.get("unit_number") is not None else extract_source_unit(entry.get("source", "")))) is not None
            }),
            "sources": sources,
        })
    return results


@router.get("/health", response_model=SystemHealth)
def health_check(db: Session = Depends(get_db)):
    """System health check and dynamic internal knowledge summary."""
    # Check DB connectivity
    db_status = "connected"
    try:
        db.execute(text("SELECT 1"))
    except Exception as e:
        db_status = f"error: {str(e)}"

    discovered = KnowledgeScanner.scan_subject_folders()
    subjects_info = []

    for item in discovered:
        # Check if synced in DB
        db_subject = db.query(Subject).filter(Subject.code == item["code"]).first()
        subjects_info.append(
            SubjectInfo(
                id=db_subject.id if db_subject else None,
                name=item["name"],
                code=item["code"],
                folder_path=item["folder_path"],
                file_count=item["file_count"],
                is_synced=db_subject is not None
            )
        )

    return SystemHealth(
        status="healthy",
        app_name=PROJECT_NAME,
        version=API_VERSION,
        database=db_status,
        detected_subjects_count=len(subjects_info),
        subjects=subjects_info
    )


@router.post("/sync-knowledge", response_model=List[SubjectInfo])
def sync_knowledge_subjects(db: Session = Depends(get_db)):
    """
    Dynamically synchronizes knowledge_base folders (e.g. CN, SE, DAA, WT, or any future additions)
    into the Subject database table.
    """
    synced_db_subjects = KnowledgeScanner.sync_subjects_with_db(db)
    discovered = KnowledgeScanner.scan_subject_folders()
    disc_map = {item["code"]: item for item in discovered}

    result = []
    for sub in synced_db_subjects:
        disc = disc_map.get(sub.code, {})
        result.append(
            SubjectInfo(
                id=sub.id,
                name=sub.name,
                code=sub.code,
                folder_path=disc.get("folder_path", ""),
                file_count=disc.get("file_count", 0),
                is_synced=True
            )
        )
    return result
