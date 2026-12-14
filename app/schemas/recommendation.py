from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class ResourceItem(BaseModel):
    document_name: str
    topic: str
    excerpt: str
    page_or_section: Optional[str] = None
    similarity_score: Optional[float] = None


class RecommendationResponse(BaseModel):
    id: int
    user_id: int
    session_id: Optional[int]
    subject_code: str
    subject_name: str
    topic: str
    recommendation_text: str
    resources: List[Dict[str, Any]]
    created_at: Optional[datetime] = None


class SessionRecommendationsResponse(BaseModel):
    session_id: int
    subject_code: str
    session_overall_score: float
    weak_topics_identified: List[str]
    recommendations: List[RecommendationResponse]
