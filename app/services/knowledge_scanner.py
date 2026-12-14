from pathlib import Path
from typing import List, Dict, Any
from sqlalchemy.orm import Session

from app.core.config import KNOWLEDGE_BASE_DIR
from app.models.subject import Subject


class KnowledgeScanner:
    """
    Dynamically scans internal knowledge_base directory for subject folders.
    Supports dynamic additions (e.g. DBMS, OS, Java, AI/ML) without hardcoding subjects.
    """

    @classmethod
    def get_knowledge_base_path(cls) -> Path:
        return Path(KNOWLEDGE_BASE_DIR)

    @classmethod
    def scan_subject_folders(cls) -> List[Dict[str, Any]]:
        """
        Inspects knowledge_base/ directory and returns metadata for each detected subject folder.
        """
        kb_path = cls.get_knowledge_base_path()
        if not kb_path.exists() or not kb_path.is_dir():
            return []

        subjects = []
        for entry in sorted(kb_path.iterdir()):
            if entry.is_dir() and not entry.name.startswith("."):
                # Count files inside this subject folder recursively
                files = [f for f in entry.rglob("*") if f.is_file()]
                normalized_name = entry.name.upper()
                subjects.append({
                    "name": normalized_name,
                    "code": entry.name.lower(),
                    "folder_name": entry.name,
                    "folder_path": str(entry.resolve()),
                    "file_count": len(files),
                })
        return subjects

    @classmethod
    def sync_subjects_with_db(cls, db: Session) -> List[Subject]:
        """
        Dynamically registers detected subject folders in the Subject database table.
        Adds any newly discovered subject folders without disturbing existing ones.
        """
        discovered = cls.scan_subject_folders()
        synced_subjects = []

        for item in discovered:
            subject = db.query(Subject).filter(
                (Subject.code == item["code"]) | (Subject.name == item["name"])
            ).first()

            if not subject:
                subject = Subject(
                    name=item["name"],
                    code=item["code"],
                    description=f"Internal technical knowledge domain: {item['name']}",
                    is_active=True
                )
                db.add(subject)
                db.commit()
                db.refresh(subject)
            synced_subjects.append(subject)

        return synced_subjects
