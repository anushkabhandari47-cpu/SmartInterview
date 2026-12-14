from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.interview import InterviewSession, InterviewInteraction
from app.models.learner import LearnerTopicMastery
from app.models.recommendation import Recommendation
from app.models.subject import Subject
from app.rag.chunker import sanitize_topic_name
from app.rag.retriever import MetadataAwareRetriever
from app.rag.vector_store import SubjectVectorStore
from app.services.adaptive_engine import format_subject_name


class RecommendationService:
    """
    Recommendations Engine
    
    Identifies candidate weak topics from:
    1. Interview session evaluation scores and misconception flags
    2. Dynamic Learner Model mastery ratings (< 0.60)
    
    Queries internal knowledge base via MetadataAwareRetriever to curate exact internal study references,
    and synthesizes personalized learning recommendations with clear rationale.
    Supports single-subject and multi-subject comprehensive interview sessions.
    """

    def __init__(self, db: Session):
        self.db = db
        self.vector_store = SubjectVectorStore()
        self.retriever = MetadataAwareRetriever(db=db, vector_store=self.vector_store)

    def identify_session_weak_topics(self, session: InterviewSession) -> List[Dict[str, Any]]:
        weak_topics = []
        seen_topics = set()

        for interaction in session.interactions:
            if not interaction.candidate_answer or interaction.evaluation_score is None:
                continue

            q = interaction.question
            if not q or interaction.question_order == 0 or q.question_type == "introduction":
                continue

            topic = sanitize_topic_name(q.topic if q else "General")
            subject_obj = q.subject if (q and q.subject) else session.subject
            score = interaction.evaluation_score
            rubric = interaction.transparent_rubric or {}
            misconceptions = rubric.get("misconceptions", [])
            concept_breakdown = rubric.get("concept_breakdown", [])
            missing_concepts = [c["concept"] for c in concept_breakdown if not c.get("covered", False)]

            is_weak = score < 65.0 or len(misconceptions) > 0

            if is_weak and topic not in seen_topics:
                seen_topics.add(topic)
                weak_topics.append({
                    "topic": topic,
                    "score": score,
                    "subject": subject_obj,
                    "misconceptions": misconceptions,
                    "missing_concepts": missing_concepts,
                    "reason_type": "session_performance",
                })

        return weak_topics

    def identify_learner_model_weak_topics(self, user_id: int, subject_id: Optional[int] = None) -> List[Dict[str, Any]]:
        query = self.db.query(LearnerTopicMastery).filter(
            LearnerTopicMastery.user_id == user_id,
            LearnerTopicMastery.mastery_score < 0.60,
        )
        if subject_id:
            query = query.filter(LearnerTopicMastery.subject_id == subject_id)

        masteries = query.all()
        return [
            {
                "topic": sanitize_topic_name(m.topic),
                "mastery_score": m.mastery_score,
                "subject": m.subject,
                "reason_type": "low_topic_mastery",
                "misconceptions": [],
                "missing_concepts": [],
            }
            for m in masteries
        ]

    def generate_recommendations_for_session(
        self, user_id: int, session_id: int
    ) -> List[Recommendation]:
        """
        Generates and persists personalized study recommendations for an interview session.
        Fully supports multi-subject sessions and single-subject sessions.
        """
        session = (
            self.db.query(InterviewSession)
            .filter(InterviewSession.id == session_id, InterviewSession.user_id == user_id)
            .first()
        )
        if not session:
            raise HTTPException(status_code=404, detail="Interview session not found")

        active_subjects = self.db.query(Subject).filter(Subject.is_active.is_(True)).all()
        default_subject = session.subject or (active_subjects[0] if active_subjects else None)

        # 1. Identify weak topics from session and learner model
        session_weak = self.identify_session_weak_topics(session)
        learner_weak = self.identify_learner_model_weak_topics(
            user_id,
            session.subject_id if session.subject_id else None
        )

        combined_topics: Dict[str, Dict[str, Any]] = {}
        for item in session_weak:
            combined_topics[item["topic"]] = item
        for item in learner_weak:
            if item["topic"] not in combined_topics:
                combined_topics[item["topic"]] = item

        # If candidate showed high performance everywhere, provide enrichment recommendations from session
        if not combined_topics:
            for item in session.interactions:
                if item.question and item.question.topic and item.question_order > 0 and item.question.question_type != "introduction":
                    t_clean = sanitize_topic_name(item.question.topic)
                    if t_clean not in combined_topics:
                        combined_topics[t_clean] = {
                            "topic": t_clean,
                            "score": item.evaluation_score or session.overall_score or 85.0,
                            "subject": item.question.subject or default_subject,
                            "reason_type": "enrichment",
                            "misconceptions": [],
                            "missing_concepts": [],
                        }
                    if len(combined_topics) >= 3:
                        break

        created_recommendations = []

        for topic_name, info in combined_topics.items():
            topic_subject = info.get("subject") or default_subject
            if not topic_subject:
                continue

            sub_code = topic_subject.code.lower()
            sub_name = format_subject_name(topic_subject.name)

            # 2. Retrieve internal RAG knowledge chunks
            chunks = self.retriever.retrieve(
                query=f"{topic_name} {sub_name} core principles and architecture",
                subject=sub_code,
                top_k=3,
                topic=topic_name,
            )
            if not chunks:
                chunks = self.retriever.retrieve(
                    query=f"{topic_name} {sub_name}",
                    subject=sub_code,
                    top_k=3,
                )

            # Format internal resource citations
            resource_list = []
            for c in chunks:
                src = c.get("source") or ""
                doc_name = Path(src).name if src else f"{sub_name} Internal Knowledge"
                resource_list.append({
                    "document_name": doc_name,
                    "topic": sanitize_topic_name(c.get("topic", topic_name), sub_code),
                    "excerpt": c.get("content", "")[:280].strip() + ("..." if len(c.get("content", "")) > 280 else ""),
                    "similarity_score": round(c.get("score", 0.0), 3),
                    "chunk_id": c.get("chunk_id"),
                })

            # 3. Formulate transparent rationale
            reason_type = info.get("reason_type", "session_performance")
            misconceptions = info.get("misconceptions", [])
            missing_concepts = info.get("missing_concepts", [])

            lines = []
            if reason_type == "session_performance":
                score = info.get("score", 0.0)
                lines.append(f"Recommended because your response on '{topic_name}' in {sub_name} scored {score:.1f}%.")
                if misconceptions:
                    lines.append(f"Key misconception identified: {misconceptions[0]}")
                if missing_concepts:
                    lines.append(f"Important concepts to revisit: {', '.join(missing_concepts)}.")
            elif reason_type == "low_topic_mastery":
                m_score = info.get("mastery_score", 0.5)
                lines.append(f"Recommended because your overall learner model mastery for '{topic_name}' in {sub_name} is {m_score * 100:.0f}%, indicating a developing skill area.")
            else:
                lines.append(f"Advanced study recommendation: You demonstrated strong baseline proficiency on '{topic_name}' in {sub_name}. Explore internal documentation for advanced architectural trade-offs.")

            lines.append(f"Consult the {sub_name} internal knowledge references below to reinforce core principles.")
            recommendation_text = " ".join(lines)

            # 4. Check if recommendation already exists for this session and topic
            existing = (
                self.db.query(Recommendation)
                .filter(
                    Recommendation.user_id == user_id,
                    Recommendation.session_id == session.id,
                    Recommendation.topic == topic_name,
                )
                .first()
            )

            if existing:
                existing.subject_id = topic_subject.id
                existing.recommendation_text = recommendation_text
                existing.resources = resource_list
                rec_obj = existing
            else:
                rec_obj = Recommendation(
                    user_id=user_id,
                    session_id=session.id,
                    subject_id=topic_subject.id,
                    topic=topic_name,
                    recommendation_text=recommendation_text,
                    resources=resource_list,
                )
                self.db.add(rec_obj)

            created_recommendations.append(rec_obj)

        self.db.commit()
        for r in created_recommendations:
            self.db.refresh(r)

        return created_recommendations

    def get_user_recommendations(
        self, user_id: int, session_id: Optional[int] = None, subject_id: Optional[int] = None
    ) -> List[Recommendation]:
        query = self.db.query(Recommendation).filter(Recommendation.user_id == user_id)
        if session_id:
            query = query.filter(Recommendation.session_id == session_id)
        if subject_id:
            query = query.filter(Recommendation.subject_id == subject_id)

        return query.order_by(Recommendation.created_at.desc()).all()
