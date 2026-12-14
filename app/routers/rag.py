from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.rag.ingester import KnowledgeIngester
from app.rag.retriever import MetadataAwareRetriever
from app.rag.vector_store import SubjectVectorStore
from app.schemas.rag import (
    RAGQueryRequest,
    RAGQueryResponse,
    RAGChunkResponse,
    IngestionSummary,
    RAGStatsResponse,
)
from app.models.user import User
from app.routers.auth import get_current_admin

router = APIRouter(prefix="/rag", tags=["Internal Knowledge & RAG"])


@router.post("/ingest", response_model=IngestionSummary)
def ingest_internal_knowledge(
    max_files_per_subject: Optional[int] = Query(None, description="Optional cap on files per subject"),
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """
    Triggers internal technical knowledge base ingestion.
    Extracts text from knowledge_base/ (CN, DAA, SE, WT, etc.), chunks content,
    generates all-MiniLM-L6-v2 embeddings on CPU, and indexes into subject-partitioned FAISS stores.
    
    CRITICAL RULE: Candidate never uploads technical material. Technical knowledge belongs to SmartInterview.
    """
    ingester = KnowledgeIngester(db=db)
    summary = ingester.ingest_all_subjects(max_files_per_subject=max_files_per_subject)
    return IngestionSummary(**summary)


@router.post("/retrieve", response_model=RAGQueryResponse)
def retrieve_knowledge(
    request: RAGQueryRequest,
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """
    Metadata-aware knowledge retrieval with strict subject isolation.
    Retrieves relevant internal knowledge chunks strictly within the specified technical domain.
    """
    retriever = MetadataAwareRetriever(db=db)
    chunks_raw = retriever.retrieve(
        query=request.query,
        subject=request.subject,
        top_k=request.top_k,
        topic=request.topic
    )

    formatted_context = retriever.retrieve_context_string(
        query=request.query,
        subject=request.subject,
        top_k=request.top_k,
        topic=request.topic
    )

    chunk_models = [
        RAGChunkResponse(
            chunk_id=c.get("chunk_id", 0),
            subject=c.get("subject", request.subject.upper()),
            topic=c.get("topic", "General"),
            source=c.get("source", ""),
            score=round(c.get("score", 0.0), 4),
            content=c.get("content", ""),
            document_id=c.get("document_id"),
        )
        for c in chunks_raw
    ]

    return RAGQueryResponse(
        query=request.query,
        subject=request.subject.upper(),
        total_results=len(chunk_models),
        chunks=chunk_models,
        formatted_context=formatted_context
    )


@router.get("/stats", response_model=RAGStatsResponse)
def get_rag_statistics():
    """Returns status and chunk counts of all indexed technical subject domains."""
    store = SubjectVectorStore()
    stats = store.get_stats()
    return RAGStatsResponse(
        status="active",
        total_indexed_subjects=len(stats),
        subject_details=stats
    )
