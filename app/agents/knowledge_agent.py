from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.rag.retriever import MetadataAwareRetriever
from app.rag.vector_store import SubjectVectorStore, get_shared_vector_store


class KnowledgeAgent:
    """
    Agent 2 of 6: Knowledge / RAG Agent
    
    Responsibilities:
    - Maintains domain isolation across subjects (CN, DAA, SE, WT, etc.).
    - Retrieves precise contextual excerpts from internal textbook documents and lecture notes.
    - Curates technical citations for questions, answer evaluations, and post-interview study recommendations.
    """

    def __init__(self, db: Optional[Session] = None):
        self.db = db
        self.vector_store = get_shared_vector_store()
        self.retriever = MetadataAwareRetriever(db=db, vector_store=self.vector_store)

    def retrieve_context(
        self,
        query: str,
        subject: str,
        topic: Optional[str] = None,
        top_k: int = 3,
        unit_number: Optional[int] = None,
        source_ids: Optional[List[int]] = None,
    ) -> str:
        """
        Retrieves formatted internal context string for a topic query.
        """
        filters = {}
        if unit_number is not None:
            filters["unit_number"] = unit_number
        if source_ids is not None:
            filters["source_ids"] = source_ids
        return self.retriever.retrieve_context_string(
            query=query,
            subject=subject,
            top_k=top_k,
            topic=topic,
            **filters,
        )

    def retrieve_citations(
        self,
        query: str,
        subject: str,
        topic: Optional[str] = None,
        top_k: int = 3,
    ) -> List[Dict[str, Any]]:
        """
        Retrieves chunk citations with metadata.
        """
        return self.retriever.retrieve(
            query=query,
            subject=subject,
            top_k=top_k,
            topic=topic,
        )

    def get_subject_topics(self, subject: str) -> List[str]:
        """
        Retrieves indexed topics for a subject domain.
        """
        stats = self.vector_store.get_stats().get(subject.upper(), {})
        return stats.get("topics", [])
