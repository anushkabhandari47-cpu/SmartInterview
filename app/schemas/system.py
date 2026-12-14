from typing import List, Optional
from pydantic import BaseModel


class SubjectInfo(BaseModel):
    id: Optional[int] = None
    name: str
    code: str
    folder_path: str
    file_count: int
    is_synced: bool


class SystemHealth(BaseModel):
    status: str
    app_name: str
    version: str
    database: str
    detected_subjects_count: int
    subjects: List[SubjectInfo]
