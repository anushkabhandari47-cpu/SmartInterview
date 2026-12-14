from typing import List, Optional
from pydantic import BaseModel, Field


class TopicMasteryItem(BaseModel):
    id: int
    subject_code: str
    subject_name: str
    topic: str
    mastery_score: float = Field(..., ge=0.0, le=1.0)
    mastery_percentage: float
    total_attempts: int
    correct_attempts: int
    accuracy_rate: float
    status: str  # mastered, developing, weak


class LearnerProfileResponse(BaseModel):
    user_id: int
    total_topics_tracked: int
    average_mastery: float
    strong_topics: List[str]
    weak_topics: List[str]
    developing_topics: List[str]
    masteries: List[TopicMasteryItem]
