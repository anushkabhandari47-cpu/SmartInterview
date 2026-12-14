import os
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session

from app.rag.embeddings import EmbeddingService
from app.rag.ingester import KnowledgeIngester
from app.rag.vector_store import SubjectVectorStore
from app.models.subject import Subject


_wt_cleanup_done = False


class MetadataAwareRetriever:
    """
    Metadata-aware technical knowledge retriever for SmartInterview.
    
    Guarantees strict subject isolation:
    Querying 'CN' searches ONLY computer networks internal documents,
    preventing any cross-subject mixing.
    """

    def __init__(
        self,
        db: Optional[Session] = None,
        vector_store: Optional[SubjectVectorStore] = None
    ):
        self.db = db
        self.vector_store = vector_store or SubjectVectorStore()
        self.embedder = EmbeddingService.get_instance()

    def retrieve(
        self,
        query: str,
        subject: str,
        top_k: int = 4,
        topic: Optional[str] = None,
        unit_number: Optional[int] = None,
        source_ids: Optional[List[int]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieves relevant internal knowledge chunks for a query within a specific subject.
        """
        if not query or not query.strip() or not subject:
            return []

        global _wt_cleanup_done
        if subject.strip().lower() == "wt" and self.db is not None and not _wt_cleanup_done:
            try:
                KnowledgeIngester.cleanup_stale_wt_documents(self.db)
                _wt_cleanup_done = True
            except Exception:
                pass

        # 1. Generate query embedding (384-d normalized vector)
        query_vector = self.embedder.embed_text(query)

        # 2. Search strictly within the subject's dedicated FAISS index
        filters = {}
        if unit_number is not None:
            filters["unit_number"] = unit_number
        if source_ids is not None:
            filters["source_ids"] = source_ids
        results = self.vector_store.search(
            subject_code=subject,
            query_vector=query_vector,
            top_k=top_k,
            topic_filter=topic,
            **filters,
        )
        try:
            minimum_score = float(os.getenv("RAG_MIN_RELEVANCE_SCORE", "0.20"))
        except ValueError:
            minimum_score = 0.20
        minimum_score = max(-1.0, min(1.0, minimum_score))
        return [item for item in results if float(item.get("score", -1.0)) >= minimum_score]

    def retrieve_context_string(
        self,
        query: str,
        subject: str,
        top_k: int = 3,
        topic: Optional[str] = None,
        unit_number: Optional[int] = None,
        source_ids: Optional[List[int]] = None,
    ) -> str:
        """
        Retrieves and formats top knowledge chunks into a coherent context block
        for interview question formulation or answer evaluation.
        """
        filters = {}
        if unit_number is not None:
            filters["unit_number"] = unit_number
        if source_ids is not None:
            filters["source_ids"] = source_ids
        chunks = self.retrieve(
            query=query,
            subject=subject,
            top_k=top_k,
            topic=topic,
            **filters,
        )
        if not chunks:
            return ""

        context_lines = []
        for i, chunk in enumerate(chunks, start=1):
            topic_name = chunk.get("topic", subject.upper())
            context_lines.append(
                f"--- [Reference {i} | Subject: {chunk.get('subject', subject).upper()}"
                f" | Source: {chunk.get('source', 'unknown')}"
                f" | Source ID: {chunk.get('source_id', chunk.get('document_id', 'unknown'))}"
                f" | Chunk: {chunk.get('chunk_id', 'unknown')} | Topic: {topic_name}"
                f" | Unit: {chunk.get('unit_number') or 'unknown'}"
                f" | Score: {float(chunk.get('score', 0.0)):.6f}"
                f" | Heading: {chunk.get('heading') or topic_name} ---\n"
                f"{chunk.get('content', '').strip()}\n"
            )

        return "\n".join(context_lines)
