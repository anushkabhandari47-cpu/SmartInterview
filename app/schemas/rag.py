from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field


class RAGQueryRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=1000, description="Interview question or technical query")
    subject: str = Field(..., description="Target technical subject (e.g. CN, DAA, SE, WT, DBMS, OS)")
    top_k: Optional[int] = Field(4, ge=1, le=20, description="Number of top knowledge chunks to retrieve")
    topic: Optional[str] = Field(None, description="Optional topic filter (e.g. OSI, Routing, Trees, Agile)")


class RAGChunkResponse(BaseModel):
    chunk_id: int
    subject: str
    topic: str
    source: str
    score: float
    content: str
    document_id: Optional[int] = None


class RAGQueryResponse(BaseModel):
    query: str
    subject: str
    total_results: int
    chunks: List[RAGChunkResponse]
    formatted_context: str


class IngestionSummary(BaseModel):
    status: str
    total_subjects: int
    total_documents: int
    total_chunks: int
    duration_seconds: float
    subjects: Dict[str, Any]


class RAGStatsResponse(BaseModel):
    status: str
    total_indexed_subjects: int
    subject_details: Dict[str, Any]
