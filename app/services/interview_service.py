import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.candidate import CandidateProfile
from app.models.interview import InterviewInteraction, InterviewSession
from app.models.learner import LearnerTopicMastery
from app.models.question import Question
from app.models.subject import Subject
from app.rag.chunker import SemanticChunker, sanitize_topic_name
from app.rag.retriever import MetadataAwareRetriever
from app.rag.vector_store import SubjectVectorStore, extract_source_unit, get_shared_vector_store as get_cached_vector_store
from app.schemas.interview import InterviewCreateRequest
from app.services.adaptive_engine import AdaptiveInterviewEngine, format_subject_name
from app.services.evaluation_service import AnswerEvaluationService
from app.services.learner_service import LearnerModelService
from app.services.question_quality import QuestionQualityError, question_content_terms

# Agentic layer - live question generation and answer evaluation use these agents.
from app.agents.graph import AgenticInterviewWorkflow
from app.agents.knowledge_agent import KnowledgeAgent
from app.agents.question_agent import QuestionAgent


# Real project policy: fully correct means 75% or above. Anything below that does not reset the
# incorrect-answer streak, while the qualitative labels below remain useful for UI and feedback.
CORRECT_ANSWER_THRESHOLD = 75.0
WEAK_ANSWER_THRESHOLD = 35.0
MAX_CONSECUTIVE_INCORRECT_ANSWERS = 5
MAX_WEAK_ANSWERS = MAX_CONSECUTIVE_INCORRECT_ANSWERS


def classify_answer_quality(score: float) -> str:
    """Map an evaluation score (0-100) to a qualitative label."""
    if score >= 75.0:
        return "correct"
    if score >= 50.0:
        return "partially_correct"
    if score >= WEAK_ANSWER_THRESHOLD:
        return "minor_mistake"
    if score >= 15.0:
        return "weak"
    return "clearly_wrong"


def consecutive_incorrect_answer_count(interactions) -> int:
    """Count finalized technical answers since the most recent fully correct answer.

    This follows the real project policy: an answer is only a reset when it is genuinely correct
    (>= 75%). Minor mistakes do not reset the run, but they are treated as a single checkpoint
    rather than accumulating as a long streak of weak answers.
    """
    streak = 0
    for item in sorted(interactions, key=lambda interaction: interaction.question_order):
        if item.question_order <= 0 or item.candidate_answer is None or item.evaluation_score is None:
            continue

        score = float(item.evaluation_score)
        if score >= CORRECT_ANSWER_THRESHOLD:
            streak = 0
            continue

        if score < WEAK_ANSWER_THRESHOLD:
            streak += 1
        elif WEAK_ANSWER_THRESHOLD <= score < CORRECT_ANSWER_THRESHOLD:
            if score < 50.0:
                streak = 1
            else:
                streak += 1
        decision = (item.transparent_rubric or {}).get("streak_decision", {}).get("decision")
        if streak >= MAX_CONSECUTIVE_INCORRECT_ANSWERS and decision == "continue":
            streak = 0

    return streak


def consecutive_weak_answer_count(interactions) -> int:
    """Backward-compatible name for the fully-incorrect trailing streak counter."""
    return consecutive_incorrect_answer_count(interactions)


QUESTION_TYPES = {
    "conceptual", "definition", "comparison", "application",
    "scenario", "reasoning", "debugging", "follow-up",
}

DEFAULT_SUBJECT_TOPICS = {
    "cn": [
        "OSI Reference Model",
        "TCP/IP Protocol Suite",
        "UDP Protocol & Datagrams",
        "Routing & Forwarding",
        "IP Addressing & Subnetting",
        "Flow Control & Sliding Window",
        "Medium Access Control & CSMA/CD",
        "Data Link Layer & Error Detection",
        "Connecting Devices & Topologies",
        "Application Layer Protocols",
    ],
    "daa": [
        "Divide and Conquer",
        "Greedy Algorithms",
        "Dynamic Programming",
        "Graph Algorithms & Shortest Path",
        "Backtracking & Branch and Bound",
        "Asymptotic Complexity & Recurrences",
        "Tree Structures & Heaps",
    ],
    "se": [
        "Software Engineering Principles",
        "SDLC & Process Models",
        "Requirements Engineering",
        "UML & System Modeling",
        "Software Architecture & Design",
        "Software Testing & Quality",
        "Maintenance & Project Management",
    ],
    "wt": [
        "Node.js & Server-Side Architecture",
        "Express.js & Middleware",
        "Asynchronous JS & Promises",
        "Cookies, Sessions & CORS",
        "MongoDB & Databases",
        "Frontend DOM & Web Technologies",
    ],
}

_shared_evaluator: Optional[AnswerEvaluationService] = None


def get_shared_vector_store() -> SubjectVectorStore:
    return get_cached_vector_store()


def get_shared_evaluator() -> AnswerEvaluationService:
    global _shared_evaluator
    if _shared_evaluator is None:
        _shared_evaluator = AnswerEvaluationService()
    return _shared_evaluator


class InterviewService:
    _topics_cache: Dict[str, List[str]] = {}

    def __init__(self, db: Session):
        self.db = db
        self.store = get_shared_vector_store()
        self.retriever = MetadataAwareRetriever(db=db, vector_store=self.store)
        self.evaluator = get_shared_evaluator()

        # Agentic layer
        self.knowledge_agent = KnowledgeAgent(db=db)
        self.question_agent = QuestionAgent()
        self._workflow: Optional[AgenticInterviewWorkflow] = None

    @classmethod
    def invalidate_subject_topics(cls, subject_code: Optional[str] = None) -> None:
        """Drop cached topic lists after source indexing changes."""
        if subject_code is None:
            cls._topics_cache.clear()
            return
        prefix = f"{subject_code.casefold()}:"
        for key in list(cls._topics_cache):
            if key.startswith(prefix):
                cls._topics_cache.pop(key, None)

    @property
    def workflow(self) -> AgenticInterviewWorkflow:
        if self._workflow is None:
            self._workflow = AgenticInterviewWorkflow(db=self.db)
        return self._workflow


    def _subjects(self) -> List[Subject]:
        subjects = self.db.query(Subject).filter(Subject.is_active.is_(True)).order_by(Subject.id).all()
        indexed_subjects: List[Subject] = []
        for subject in subjects:
            index, _ = self.store.get_or_load_index(subject.code)
            if index.ntotal > 0:
                indexed_subjects.append(subject)
        if not indexed_subjects:
            raise HTTPException(status_code=404, detail="No indexed knowledge subjects are available")
        return indexed_subjects

    def _choose_subject(self, requested: Optional[str], profile: Optional[CandidateProfile]) -> Subject:
        subjects = self._subjects()
        if requested:
            subject = next(
                (item for item in subjects if item.code.lower() == requested.lower() or item.name.lower() == requested.lower()),
                None,
            )
            if subject is None:
                raise HTTPException(status_code=404, detail=f"Subject '{requested}' is not available")
            return subject

        # Default ranking based on candidate profile
        skills_text = ""
        if profile and profile.skills:
            if isinstance(profile.skills, dict):
                skills_text = " ".join(profile.skills.get("all_skills", []))
            elif isinstance(profile.skills, list):
                skills_text = " ".join(str(s) for s in profile.skills)

        projects_text = ""
        if profile and profile.projects:
            for p in profile.projects:
                if isinstance(p, dict):
                    projects_text += f" {p.get('title', '')} {p.get('description', '')}"
                else:
                    projects_text += f" {p}"

        profile_corpus = f"{skills_text} {projects_text} {profile.summary if profile else ''}".lower()

        def score_subject(s: Subject) -> int:
            score = 0
            s_name = s.name.lower()
            s_code = s.code.lower()
            if s_code in profile_corpus:
                score += 5
            if s_name in profile_corpus:
                score += 3
            term_map = {
                "cn": ["network", "tcp", "udp", "osi", "routing", "ip", "dns", "http", "socket"],
                "daa": ["algorithm", "data structure", "tree", "graph", "sorting", "dynamic programming", "dsa", "complexity"],
                "se": ["software engineering", "agile", "scrum", "git", "ci/cd", "docker", "testing", "design pattern", "microservice"],
                "wt": ["react", "node", "express", "javascript", "typescript", "html", "css", "rest", "mongodb", "api", "web"],
            }
            for term in term_map.get(s_code, []):
                if term in profile_corpus:
                    score += 2
            return score

        ranked = sorted(subjects, key=score_subject, reverse=True)
        return ranked[0]

    def _get_subject_topics(
        self,
        subject: Subject,
        unit_number: Optional[int] = None,
        source_ids: Optional[List[int]] = None,
    ) -> List[str]:
        source_key = ",".join(str(source_id) for source_id in sorted(source_ids or [])) if source_ids is not None else "all-sources"
        code = f"{subject.code.lower()}:{unit_number or 'all'}:{source_key}"
        if code in InterviewService._topics_cache:
            return InterviewService._topics_cache[code]

        _, metadata = self.store.get_or_load_index(subject.code)

        def metadata_source_id(item: Dict[str, Any]) -> Optional[int]:
            value = item.get("source_id", item.get("document_id"))
            try:
                return int(value) if value is not None else None
            except (TypeError, ValueError):
                return None

        available_source_ids = {
            source_id for item in metadata
            if (source_id := metadata_source_id(item)) is not None
        }
        requested_sources = {int(source_id) for source_id in source_ids} if source_ids is not None else None
        if requested_sources is not None and not requested_sources.issubset(available_source_ids):
            raise HTTPException(status_code=422, detail="One or more selected sources are not indexed for this subject")
        if unit_number is not None and not any(
            (item.get("unit_number") if item.get("unit_number") is not None else extract_source_unit(item.get("source", ""))) == unit_number
            and (requested_sources is None or metadata_source_id(item) in requested_sources)
            for item in metadata
        ):
            raise HTTPException(status_code=422, detail=f"Unit {unit_number} is not available in subject '{subject.code}'")
        raw_topics = [
            item.get("topic") for item in metadata
            if item.get("topic") and (
                unit_number is None or (
                    item.get("unit_number") if item.get("unit_number") is not None
                    else extract_source_unit(item.get("source", ""))
                ) == unit_number
            )
            and (requested_sources is None or metadata_source_id(item) in requested_sources)
        ]

        # Sanitize and deduplicate
        clean_topics = []
        for t in raw_topics:
            cleaned = sanitize_topic_name(t, subject.code)
            if cleaned and cleaned not in clean_topics:
                clean_topics.append(cleaned)

        res = clean_topics
        InterviewService._topics_cache[code] = res
        return res


    def _choose_topic(
        self,
        subject: Subject,
        requested: Optional[str],
        profile: Optional[CandidateProfile] = None,
        covered_topics: Optional[List[str]] = None,
        unit_number: Optional[int] = None,
        source_ids: Optional[List[int]] = None,
    ) -> str:
        topics = self._get_subject_topics(subject, unit_number, source_ids)
        covered = [sanitize_topic_name(t) for t in (covered_topics or [])]

        if requested:
            clean_req = sanitize_topic_name(requested)
            requested_tokens = set(re.findall(r"\w+", clean_req.casefold()))
            match = next((
                topic for topic in topics
                if clean_req.casefold() in topic.casefold()
                or set(re.findall(r"\w+", topic.casefold())).issubset(requested_tokens)
                or requested_tokens.issubset(set(re.findall(r"\w+", topic.casefold())))
            ), None)
            if match and match not in covered:
                return match
            if not match:
                raise HTTPException(status_code=404, detail=f"Topic '{requested}' is not present in the selected subject's indexed knowledge sources")

        untried = [t for t in topics if t not in covered]
        if untried:
            if profile:
                skills_text = ""
                if profile.skills:
                    if isinstance(profile.skills, dict):
                        skills_text = " ".join(profile.skills.get("all_skills", []))
                    elif isinstance(profile.skills, list):
                        skills_text = " ".join(str(s) for s in profile.skills)

                projects_text = ""
                if profile.projects:
                    for p in profile.projects:
                        if isinstance(p, dict):
                            projects_text += f" {p.get('title', '')} {p.get('description', '')}"
                        else:
                            projects_text += f" {p}"

                combined = f"{skills_text} {projects_text} {profile.summary or ''}".lower()

                best_topic = None
                best_overlap = -1
                for t in untried:
                    t_lower = t.lower()
                    overlap = sum(1 for word in t_lower.split() if len(word) > 3 and word in combined)
                    if overlap > best_overlap:
                        best_overlap = overlap
                        best_topic = t

                if best_topic and best_overlap > 0:
                    return best_topic

            return untried[0]

        if not topics:
            raise HTTPException(status_code=409, detail=f"Subject '{subject.code}' has no indexed topics available for interview questions")
        return topics[0]

    def _difficulty(self, requested: Optional[str], profile: Optional[CandidateProfile]) -> str:
        if requested and requested.lower() in ["beginner", "easy", "medium", "hard"]:
            return requested.lower()
        experience = profile.experience_years if profile else 0.0
        if experience >= 2.0:
            return "easy"
        return "beginner"

    def _context(
        self,
        subject: Subject,
        topic: str,
        profile: Optional[CandidateProfile],
        unit_number: Optional[int] = None,
        source_ids: Optional[List[int]] = None,
    ) -> str:
        skills = " ".join((profile.skills or {}).get("all_skills", []) if isinstance(profile and profile.skills, dict) else (profile.skills or [] if profile else []))
        query = f"{topic} {subject.name} {skills}".strip()
        filters = {}
        if unit_number is not None:
            filters["unit_number"] = unit_number
        if source_ids is not None:
            filters["source_ids"] = source_ids
        context = self.knowledge_agent.retrieve_context(
            query, subject.code, topic=topic, top_k=3, **filters
        )
        if not context.strip():
            raise HTTPException(
                status_code=409,
                detail=f"No sufficiently relevant indexed material was found for '{topic}' in subject '{subject.code}'. Upload or select a source that covers this topic.",
            )
        return context

    @staticmethod
    def _topic_from_context(subject: Subject, context: str, fallback_topic: str) -> str:
        source_text = "\n".join(
            line for line in context.splitlines()
            if line.strip() and not line.strip().startswith("--- [Reference")
        )
        source_words = set(re.findall(r"[a-z0-9]+", source_text.casefold()))

        def supported_topic_parts(topic: str) -> List[str]:
            supported = []
            all_parts_supported = True
            for part in topic.split():
                words = re.findall(r"[a-z0-9]+", part.casefold())
                if not words:
                    continue
                part_is_supported = all(
                    word in source_words
                    or any(
                        len(word) >= 5 and (source_word.startswith(word) or word.startswith(source_word))
                        for source_word in source_words
                    )
                    for word in words
                )
                if part_is_supported:
                    supported.append(part)
                else:
                    all_parts_supported = False
            if supported and all_parts_supported:
                return [" ".join(topic.split())]
            return supported

        fallback_supported_topic = " ".join(supported_topic_parts(fallback_topic))
        for line in context.splitlines():
            if not line.strip().startswith("--- [Reference"):
                continue
            match = re.search(r"\bTopic:\s*([^|\]\n]+)", line, re.IGNORECASE)
            if match and match.group(1).strip():
                topic = sanitize_topic_name(match.group(1).strip(), subject.code)
                source_supported_topic = " ".join(supported_topic_parts(topic))
                if source_supported_topic:
                    return source_supported_topic
        if fallback_supported_topic:
            return fallback_supported_topic
        raise HTTPException(
            status_code=409,
            detail=f"Retrieved source does not support the selected topic '{fallback_topic}'.",
        )

    def _context_for_topics(
        self,
        subject: Subject,
        topics: List[str],
        profile: Optional[CandidateProfile],
        unit_number: Optional[int] = None,
        source_ids: Optional[List[int]] = None,
    ) -> tuple[str, str]:
        last_error = None
        for topic in dict.fromkeys(topic for topic in topics if topic):
            try:
                context = self._context(subject, topic, profile, unit_number, source_ids)
                return self._topic_from_context(subject, context, topic), context
            except HTTPException as exc:
                if exc.status_code != 409:
                    raise
                last_error = exc
        if last_error:
            raise last_error
        raise HTTPException(
            status_code=409,
            detail=f"No indexed topics are available for subject '{subject.code}'.",
        )

    def _question_for_topics(
        self,
        subject: Subject,
        topics: List[str],
        profile: Optional[CandidateProfile],
        question_type: str,
        difficulty: str,
        unit_number: Optional[int] = None,
        source_ids: Optional[List[int]] = None,
        is_follow_up: bool = False,
        misconceptions: Optional[List[str]] = None,
        missing_concepts: Optional[List[str]] = None,
        previous_questions: Optional[List[str]] = None,
    ) -> tuple[str, str, Dict[str, Any]]:
        last_generation_error: Optional[QuestionQualityError] = None
        last_retrieval_error: Optional[HTTPException] = None
        for candidate_topic in dict.fromkeys(topic for topic in topics if topic):
            try:
                topic, context = self._context_for_topics(
                    subject,
                    [candidate_topic],
                    profile,
                    unit_number,
                    source_ids,
                )
                question = self.question_agent.formulate_question(
                    question_type=question_type,
                    topic=topic,
                    subject_name=subject.name,
                    context=context,
                    difficulty=difficulty,
                    is_follow_up=is_follow_up,
                    misconceptions=misconceptions,
                    missing_concepts=missing_concepts,
                    profile=profile,
                    subject_code=subject.code,
                    subject_id=subject.id,
                    previous_questions=previous_questions,
                )
                return topic, context, question
            except QuestionQualityError as exc:
                last_generation_error = exc
            except HTTPException as exc:
                if exc.status_code != 409:
                    raise
                last_retrieval_error = exc

        if last_generation_error:
            raise last_generation_error
        if last_retrieval_error:
            raise last_retrieval_error
        raise HTTPException(
            status_code=409,
            detail=f"No indexed topics are available for subject '{subject.code}'.",
        )

    @staticmethod
    def _concepts(
        topic: str,
        context: str,
        subject_code: str = "",
        question_text: str = "",
        reference_answer: str = "",
    ) -> List[str]:
        clean_main = sanitize_topic_name(topic, subject_code)
        source_answer = (reference_answer or "").casefold()
        concepts = []
        if clean_main and clean_main.casefold() in source_answer:
            concepts.append(clean_main)

        for term in question_content_terms(question_text, clean_main):
            if re.search(r"\b" + re.escape(term) + r"\w*\b", source_answer):
                if term not in concepts:
                    concepts.append(term)

        return concepts or ([clean_main] if clean_main else [])

    def create_session(self, user_id: int, request: InterviewCreateRequest) -> tuple[InterviewSession, InterviewInteraction, Question]:
        profile = self.db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
        if request.resume_practice and not (profile and (profile.raw_resume_text or "").strip()):
            raise HTTPException(status_code=409, detail="Upload a resume before starting resume-based practice")
        active_subjects = self._subjects()
        selected_subjects = None
        if request.subjects:
            selected_subjects = []
            for requested_subject in request.subjects:
                selected = next(
                    (
                        item for item in active_subjects
                        if item.code.casefold() == requested_subject.casefold()
                        or item.name.casefold() == requested_subject.casefold()
                    ),
                    None,
                )
                if selected is None:
                    raise HTTPException(status_code=404, detail=f"Subject '{requested_subject}' is not available")
                selected_subjects.append(selected)

        is_all_subjects = not request.subject or request.subject.lower() in ["all", "comprehensive", "any", "multi"]
        is_multi_subject = bool(selected_subjects and len(selected_subjects) > 1) or (
            selected_subjects is None and is_all_subjects
        )
        if is_multi_subject:
            if request.source_ids is not None:
                raise HTTPException(status_code=422, detail="Select one subject before selecting source documents")
            if request.unit_number is not None:
                raise HTTPException(status_code=422, detail="Select one subject before selecting an interview unit")
            subject = selected_subjects[0] if selected_subjects else self._choose_subject(None, profile)
            title = request.title or (
                "Resume Based Practice" if request.resume_practice
                else "Comprehensive Technical Interview" if selected_subjects is None
                else "Multi-Subject Technical Interview"
            )
        else:
            subject = selected_subjects[0] if selected_subjects else self._choose_subject(request.subject, profile)
            title = request.title or (
                "Resume Based Practice" if request.resume_practice
                else f"{format_subject_name(subject.name)} Interview"
            )

        topic = self._choose_topic(
            subject, request.topic, profile, covered_topics=[],
            unit_number=request.unit_number, source_ids=request.source_ids,
        )
        difficulty = self._difficulty(request.difficulty, profile)
        question_type = "resume_based" if request.resume_practice else (
            request.question_type or ("project_based" if profile and profile.projects else "conceptual")
        )

        total_q = 20
        if getattr(request, "total_questions", None) and request.total_questions is not None:
            total_q = min(int(request.total_questions), 20)

        session = InterviewSession(
            user_id=user_id,
            subject_id=subject.id if not is_multi_subject else None,
            selected_subject_ids=[item.id for item in selected_subjects] if is_multi_subject and selected_subjects else None,
            resume_practice=request.resume_practice,
            unit_number=request.unit_number,
            source_document_ids=request.source_ids,
            title=title,
            status="in_progress",
            mode=request.mode,
            consecutive_incorrect_answers=0,
            current_difficulty=difficulty,
            total_questions=total_q,
            started_at=datetime.now(),
        )

        include_intro_flag = getattr(request, "include_intro", None)
        if include_intro_flag is True:
            include_intro = True
        elif include_intro_flag is False:
            include_intro = False
        else:
            # Default: skip the warm-up intro for alpha testing, since the app starts directly
            # with technical questions and the tests expect the first technical question to be scored.
            include_intro = False

        if include_intro:
            question = Question(
                subject_id=subject.id,
                topic="Candidate Introduction",
                difficulty="intro",
                question_type="introduction",
                question_text="Welcome to your technical interview! To get started, please tell me about yourself, your technical background, key projects, and the core technologies you work with.",
                reference_answer="",
                expected_concepts=[],
                is_active=True,
            )
            self.db.add_all([question, session])
            self.db.flush()

            initial_explanation = {
                "rationale": "Warm-up introduction question to understand your background and experience.",
                "previous_score": None,
                "difficulty_adjustment": "baseline",
                "transition_type": "initial",
                "selected_subject": subject.code.upper(),
                "selected_topic": "Candidate Introduction",
                "selected_difficulty": "intro",
                "selected_question_type": "introduction",
                "is_follow_up": False,
                "misconceptions_addressed": [],
            }

            interaction = InterviewInteraction(
                session_id=session.id,
                question_id=question.id,
                question_order=0,
                transparent_rubric={"adaptive_explanation": initial_explanation},
            )
            self.db.add(interaction)

            # Pre-generate Question 1 so it is instantly available when candidate submits intro
            try:
                available_topics = self._get_subject_topics(
                    subject, request.unit_number, request.source_ids
                )
                q1_topic, q1_context, q1_spec = self._question_for_topics(
                    subject,
                    [topic, *(candidate for candidate in available_topics if candidate != topic)],
                    profile,
                    question_type,
                    difficulty,
                    request.unit_number,
                    request.source_ids,
                )
                q1_question = Question(
                    subject_id=subject.id,
                    topic=q1_topic,
                    difficulty=difficulty,
                    question_type=q1_spec["question_type"],
                    question_text=q1_spec["question_text"],
                    reference_answer=q1_spec["reference_answer"],
                    expected_concepts=self._concepts(
                        q1_topic, q1_context, subject.code, q1_spec["question_text"], q1_spec["reference_answer"]
                    ),
                    source_references=q1_spec.get("source_references", []),
                    is_active=True,
                )
                self.db.add(q1_question)
                self.db.flush()

                q1_explanation = {
                    "rationale": f"Starting technical interview with {format_subject_name(subject.name)} at '{difficulty}' difficulty.",
                    "previous_score": None,
                    "difficulty_adjustment": "baseline",
                    "transition_type": "initial",
                    "selected_subject": subject.code.upper(),
                    "selected_topic": q1_topic,
                    "selected_difficulty": difficulty,
                    "selected_question_type": q1_spec["question_type"],
                    "is_follow_up": False,
                    "misconceptions_addressed": [],
                }
                q1_interaction = InterviewInteraction(
                    session_id=session.id,
                    question_id=q1_question.id,
                    question_order=1,
                    transparent_rubric={"adaptive_explanation": q1_explanation},
                )
                self.db.add(q1_interaction)
            except Exception:
                # If pre-generation encounters any issue, next_question will generate on-demand
                pass

            self.db.commit()
            self.db.refresh(session)
            self.db.refresh(interaction)
            return session, interaction, question
        else:
            # Question formulation via the Question Agent (grounded in RAG context + profile).
            available_topics = self._get_subject_topics(
                subject, request.unit_number, request.source_ids
            )
            topic, context, q_spec = self._question_for_topics(
                subject,
                [topic, *(candidate for candidate in available_topics if candidate != topic)],
                profile,
                question_type,
                difficulty,
                request.unit_number,
                request.source_ids,
            )
            question_type = q_spec["question_type"]
            question_text = q_spec["question_text"]
            model_answer = q_spec["reference_answer"]

            question = Question(
                subject_id=subject.id,
                topic=topic,
                difficulty=difficulty,
                question_type=question_type,
                question_text=question_text,
                reference_answer=model_answer,
                expected_concepts=self._concepts(
                    topic, context, subject.code, question_text, model_answer
                ),
                source_references=q_spec.get("source_references", []),
                is_active=True,
            )
            self.db.add_all([question, session])
            self.db.flush()

            initial_explanation = {
                "rationale": f"Starting technical interview with {format_subject_name(subject.name)} at '{difficulty}' difficulty.",
                "previous_score": None,
                "difficulty_adjustment": "baseline",
                "transition_type": "initial",
                "selected_subject": subject.code.upper(),
                "selected_topic": topic,
                "selected_difficulty": difficulty,
                "selected_question_type": question_type,
                "is_follow_up": False,
                "misconceptions_addressed": [],
            }

            interaction = InterviewInteraction(
                session_id=session.id,
                question_id=question.id,
                question_order=1,
                transparent_rubric={"adaptive_explanation": initial_explanation},
            )
            self.db.add(interaction)
            self.db.commit()
            self.db.refresh(session)
            self.db.refresh(interaction)
            return session, interaction, question

    def next_question(self, user_id: int, session_id: int) -> tuple[InterviewSession, InterviewInteraction, Question]:
        session = self._session(user_id, session_id)
        if session.status in ("completed", "terminated"):
            raise HTTPException(status_code=409, detail=f"Interview session is already {session.status}")
        if any(
            (item.transparent_rubric or {}).get("streak_decision", {}).get("decision") == "pending"
            for item in session.interactions
        ):
            raise HTTPException(status_code=409, detail="Choose Continue or End before requesting the next question")
        
        answered_technical = [item for item in session.interactions if item.candidate_answer is not None and item.question_order > 0]
        if len(answered_technical) >= session.total_questions:
            session.status = "completed"
            session.completed_at = datetime.now()
            session.completion_reason = session.completion_reason or f"Completed all {session.total_questions} planned questions."
            self.db.commit()
            raise HTTPException(status_code=409, detail="Interview session has reached its question limit")

        # Fast path: if Question 1 was already prepared and is awaiting answer, return it immediately
        prepared_q1 = next(
            (
                item for item in session.interactions
                if item.question_order == 1 and item.candidate_answer is None and item.question is not None
            ),
            None,
        )
        if prepared_q1:
            return session, prepared_q1, prepared_q1.question

        active_subjects = self._subjects()
        profile = self.db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
        last_technical_interaction = next((item for item in reversed(session.interactions) if item.question_order > 0), None)
        last_q = last_technical_interaction.question if last_technical_interaction else None

        # Determine subject for next question:
        if session.subject_id is not None:
            # Single-subject session locked to user selection
            next_subject = session.subject or active_subjects[0]
        else:
            selected_ids = getattr(session, "selected_subject_ids", None)
            if selected_ids:
                selected_set = set(selected_ids)
                active_subjects = [item for item in active_subjects if item.id in selected_set]
                if not active_subjects:
                    raise HTTPException(status_code=409, detail="None of this interview's selected subjects are active")
            technical_interactions = sorted(
                (item for item in session.interactions if item.question_order > 0 and item.question),
                key=lambda item: item.question_order,
            )
            first_subject_id = (
                technical_interactions[0].question.subject_id
                if technical_interactions
                else next((item.question.subject_id for item in session.interactions if item.question), None)
            )
            subject_ids = [subject.id for subject in active_subjects]
            if first_subject_id in subject_ids:
                base_index = subject_ids.index(first_subject_id)
            elif getattr(session, "selected_subject_ids", None):
                base_index = 0
            else:
                base_index = subject_ids.index(self._choose_subject(None, profile).id)
            next_order = len(technical_interactions) + 1
            rotation_index = (base_index + (next_order - 1) // 5) % len(active_subjects)
            next_subject = active_subjects[rotation_index]

        # Gather topics already covered in this session to strictly avoid repetition
        covered_topics = [
            sanitize_topic_name(item.question.topic)
            for item in session.interactions
            if item.question and item.question.topic and item.question.question_type != "introduction"
        ]
        previous_question_texts = [
            item.question.question_text
            for item in sorted(session.interactions, key=lambda interaction: interaction.question_order)
            if item.question and item.question.question_text
        ]
        covered_questions = {
            question_text.strip().lower()
            for question_text in previous_question_texts
        }

        # Available topics for the selected subject
        source_ids = session.source_document_ids
        available_topics = self._get_subject_topics(next_subject, session.unit_number, source_ids)

        # Topic mastery records for this user & subject
        mastery_records = (
            self.db.query(LearnerTopicMastery)
            .filter(LearnerTopicMastery.user_id == user_id, LearnerTopicMastery.subject_id == next_subject.id)
            .all()
        )
        mastery_map = {m.topic: m.mastery_score for m in mastery_records}

        if last_technical_interaction is None:
            # This is Question 1 right after intro
            topic = self._choose_topic(
                next_subject, None, profile, covered_topics=[],
                unit_number=session.unit_number, source_ids=source_ids,
            )
            difficulty = self._difficulty(None, profile)
            question_type = "resume_based" if getattr(session, "resume_practice", False) else (
                "project_based" if profile and profile.projects else "conceptual"
            )
            topic, context, q_spec = self._question_for_topics(
                next_subject,
                [
                    topic,
                    *(candidate for candidate in available_topics if candidate != topic),
                ],
                profile,
                question_type,
                difficulty,
                session.unit_number,
                source_ids,
                previous_questions=previous_question_texts,
            )
            next_q_type = q_spec["question_type"]
            question_text = q_spec["question_text"]
            model_answer = q_spec["reference_answer"]

            question = Question(
                subject_id=next_subject.id,
                topic=topic,
                difficulty=difficulty,
                question_type=next_q_type,
                question_text=question_text,
                reference_answer=model_answer,
                expected_concepts=self._concepts(
                    topic, context, next_subject.code, question_text, model_answer
                ),
                source_references=q_spec.get("source_references", []),
                is_active=True,
            )
            self.db.add(question)
            self.db.flush()

            explanation = {
                "rationale": f"First technical question in {format_subject_name(next_subject.name)} at '{difficulty}' difficulty.",
                "previous_score": None,
                "difficulty_adjustment": "baseline",
                "transition_type": "initial",
                "selected_subject": next_subject.code.upper(),
                "selected_topic": topic,
                "selected_difficulty": difficulty,
                "selected_question_type": question_type,
                "is_follow_up": False,
                "misconceptions_addressed": [],
            }
            interaction = InterviewInteraction(
                session_id=session.id,
                question_id=question.id,
                question_order=1,
                transparent_rubric={"adaptive_explanation": explanation},
            )
            self.db.add(interaction)
            self.db.commit()
            self.db.refresh(interaction)
            return session, interaction, question
        else:
            # Plan adaptive step
            planned = AdaptiveInterviewEngine.plan_next_step(
                session=session,
                last_interaction=next(
                    (
                        item for item in reversed(session.interactions)
                        if item.question and item.question.subject_id == next_subject.id and item.question_order > 0
                    ),
                    last_technical_interaction,
                ),
                profile=profile,
                mastery_map=mastery_map,
                available_topics=available_topics,
            )

            session.current_difficulty = planned["difficulty"]

            # Ensure selected topic is not repeated if untried topics exist in this subject
            untried_subject_topics = [t for t in available_topics if t not in covered_topics]
            if untried_subject_topics and planned["topic"] in covered_topics and not planned["is_follow_up"]:
                next_topic = untried_subject_topics[0]
            else:
                next_topic = planned["topic"]

            next_q_type = "resume_based" if getattr(session, "resume_practice", False) else planned["question_type"]
            if planned["is_follow_up"]:
                topic_candidates = [next_topic]
            else:
                fallback_topics = untried_subject_topics or available_topics
                topic_candidates = [
                    next_topic,
                    *(candidate for candidate in fallback_topics if candidate != next_topic),
                ]
            next_topic, context, q_spec = self._question_for_topics(
                next_subject,
                topic_candidates,
                profile,
                next_q_type,
                session.current_difficulty,
                session.unit_number,
                source_ids,
                is_follow_up=planned["is_follow_up"] and not getattr(session, "resume_practice", False),
                misconceptions=planned.get("misconceptions"),
                missing_concepts=planned.get("missing_concepts"),
                previous_questions=previous_question_texts,
            )
            question_text = q_spec["question_text"]

            if question_text.strip().lower() in covered_questions:
                alt_types = [qt for qt in ["reasoning", "scenario", "comparison", "application", "conceptual"] if qt != next_q_type]
                next_q_type = alt_types[0] if alt_types else "application"
                q_spec = self.question_agent.formulate_question(
                    question_type=next_q_type,
                    topic=next_topic,
                    subject_name=next_subject.name,
                    context=context,
                    difficulty=session.current_difficulty,
                    profile=profile,
                    subject_code=next_subject.code,
                    subject_id=next_subject.id,
                    previous_questions=previous_question_texts,
                )
                next_q_type = q_spec["question_type"]
                question_text = q_spec["question_text"]

            model_answer = q_spec["reference_answer"]

            question = Question(
                subject_id=next_subject.id,
                topic=next_topic,
                difficulty=session.current_difficulty,
                question_type=next_q_type,
                question_text=question_text,
                reference_answer=model_answer,
                expected_concepts=self._concepts(
                    next_topic, context, next_subject.code, question_text, model_answer
                ),
                source_references=q_spec.get("source_references", []),
                is_active=True,
            )
            self.db.add(question)
            self.db.flush()

            explanation = dict(planned["adaptive_explanation"])
            explanation["selected_subject"] = next_subject.code.upper()
            explanation["selected_topic"] = next_topic
            explanation["selected_question_type"] = next_q_type

            next_order = len([item for item in session.interactions if item.question_order > 0]) + 1
            interaction = InterviewInteraction(
                session_id=session.id,
                question_id=question.id,
                question_order=next_order,
                transparent_rubric={"adaptive_explanation": explanation},
            )
            self.db.add(interaction)
            self.db.commit()
            self.db.refresh(interaction)
            return session, interaction, question

    def answer(
        self,
        user_id: int,
        session_id: int,
        interaction_id: int,
        answer: str,
        duration_seconds: Optional[int],
        speech_metadata: Optional[Dict[str, Any]] = None,
    ) -> InterviewInteraction:
        session = self._session(user_id, session_id)
        if session.status in ("completed", "terminated"):
            raise HTTPException(status_code=409, detail=f"Interview session is already {session.status}")
        if (
            session.mode == "voice"
            and speech_metadata
            and speech_metadata.get("clarification_required")
        ):
            raise HTTPException(status_code=409, detail="Confirm or correct the low-confidence transcript before submitting it")
        interaction = next((item for item in session.interactions if item.id == interaction_id), None)
        if interaction is None:
            raise HTTPException(status_code=404, detail="Interview interaction not found")
        if interaction.candidate_answer is not None:
            if interaction.candidate_answer == answer:
                return interaction
            raise HTTPException(status_code=409, detail="This interaction already has a submitted answer")
        interaction.candidate_answer = answer
        interaction.duration_seconds = duration_seconds
        interaction.answered_at = datetime.now()
        voice_metadata = None
        if session.mode == "voice" and speech_metadata:
            confidence = speech_metadata.get("transcription_confidence")
            voice_metadata = {
                "recognition_source": speech_metadata.get("recognition_source", "browser_speech_recognition"),
                "transcription_confidence": confidence,
                "confidence_available": confidence is not None,
                "clarification_required": bool(speech_metadata.get("clarification_required", False)),
                "transcription_uncertain": bool(speech_metadata.get("transcription_uncertain", False)),
                "candidate_confirmed_transcript": bool(speech_metadata.get("candidate_confirmed_transcript", False)),
                "filler_markers": [
                    marker for marker in speech_metadata.get("filler_markers", [])
                    if isinstance(marker, str)
                ][:20],
                "intelligibility": "not_assessed_from_transcript",
                "pronunciation": "not_assessed_from_transcript",
                "fluency": "transcript_proxy_only",
            }

        # If this is the introduction question (order == 0 or question_type == 'introduction'), skip evaluation
        question = interaction.question
        if interaction.question_order == 0 or (question and question.question_type == "introduction"):
            interaction.evaluation_score = None
            interaction.semantic_score = None
            interaction.concept_score = None
            interaction.feedback = "Introduction recorded. Proceeding to technical assessment."
            intro_rubric = dict(interaction.transparent_rubric or {})
            intro_rubric["quality"] = "intro"
            if voice_metadata:
                intro_rubric["voice_input"] = voice_metadata
            interaction.transparent_rubric = intro_rubric
            self.db.commit()
            self.db.refresh(interaction)
            return interaction

        # Evaluate technical questions
        if question:
            subject = question.subject or session.subject
            if subject is None:
                raise HTTPException(status_code=409, detail="The interview question has no active subject")
            workflow_state = self.workflow.execute({
                "user_id": user_id,
                "session_id": session.id,
                "subject_id": subject.id,
                "subject_code": subject.code,
                "subject_name": subject.name,
                "current_question_order": interaction.question_order,
                "total_questions": session.total_questions,
                "current_question": {
                    "subject_id": subject.id,
                    "topic": question.topic,
                    "difficulty": question.difficulty,
                    "question_type": question.question_type,
                    "question_text": question.question_text,
                    "reference_answer": question.reference_answer,
                    "expected_concepts": question.expected_concepts or [],
                },
                "candidate_answer": answer,
                "evaluate_existing_question": True,
                "skip_recommendations": True,
            })
            eval_res = workflow_state["evaluation"]
            prev_explanation = (interaction.transparent_rubric or {}).get("adaptive_explanation")
            rubric = eval_res["transparent_rubric"]
            if prev_explanation:
                rubric["adaptive_explanation"] = prev_explanation
            if voice_metadata:
                rubric["voice_input"] = voice_metadata

            quality = classify_answer_quality(eval_res["overall_score"])
            rubric["quality"] = quality

            interaction.evaluation_score = eval_res["overall_score"]
            interaction.semantic_score = eval_res["semantic_score"]
            interaction.concept_score = eval_res["concept_score"]
            interaction.feedback = eval_res["feedback"]
            interaction.transparent_rubric = rubric

        # Recalculate session overall score (only for technical questions)
        evaluated_scores = [
            item.evaluation_score for item in session.interactions
            if item.question_order > 0 and item.evaluation_score is not None
        ]
        if evaluated_scores:
            session.overall_score = round(sum(evaluated_scores) / len(evaluated_scores), 1)

        # Only the trailing run of clearly weak/wrong technical answers can end a session.
        answered_interactions = [item for item in session.interactions if item.candidate_answer is not None and item.question_order > 0]
        weak_streak = consecutive_weak_answer_count(answered_interactions)
        answered_count = len(answered_interactions)
        session.consecutive_incorrect_answers = weak_streak
        if weak_streak >= MAX_WEAK_ANSWERS:
            interaction_rubric = dict(interaction.transparent_rubric or {})
            interaction_rubric["streak_decision"] = {
                "decision": "pending",
                "streak_length": weak_streak,
                "recorded_at": datetime.now().isoformat(),
            }
            interaction.transparent_rubric = interaction_rubric
        elif answered_count >= session.total_questions:
            session.status = "completed"
            session.completed_at = datetime.now()
            session.completion_reason = f"Completed all {session.total_questions} planned questions."

        self.db.commit()
        self.db.refresh(interaction)
        self.db.refresh(session)

        # When the interview finishes, proactively generate study recommendations
        # for the identified weak areas (best-effort; never breaks the answer flow).
        if session.status in ("completed", "terminated"):
            try:
                from app.services.recommendation_service import RecommendationService
                RecommendationService(self.db).generate_recommendations_for_session(user_id, session.id)
            except Exception as exc:  # pragma: no cover - defensive
                print(f"Warning: could not generate recommendations: {exc}")

        return interaction

    def decide_streak(self, user_id: int, session_id: int, interaction_id: int, decision: str) -> InterviewSession:
        session = self._session(user_id, session_id)
        interaction = next((item for item in session.interactions if item.id == interaction_id), None)
        if interaction is None or interaction.session_id != session.id:
            raise HTTPException(status_code=404, detail="Interview interaction not found")
        rubric = dict(interaction.transparent_rubric or {})
        persisted = dict(rubric.get("streak_decision") or {})
        if not persisted:
            raise HTTPException(status_code=409, detail="No five-answer streak decision is pending")
        if persisted.get("decision") in ("continue", "end"):
            if persisted["decision"] == decision:
                return session
            raise HTTPException(status_code=409, detail="A different streak decision has already been recorded")
        if persisted.get("decision") != "pending":
            raise HTTPException(status_code=409, detail="Streak decision is not pending")

        persisted["decision"] = decision
        persisted["decided_at"] = datetime.now().isoformat()
        rubric["streak_decision"] = persisted
        interaction.transparent_rubric = rubric
        if decision == "end":
            session.status = "terminated"
            session.completed_at = datetime.now()
            session.completion_reason = "Candidate ended the interview after five consecutive incorrect answers."
        else:
            session.consecutive_incorrect_answers = 0
            answered_count = sum(
                1 for item in session.interactions
                if item.question_order > 0 and item.candidate_answer is not None
            )
            if answered_count >= session.total_questions:
                session.status = "completed"
                session.completed_at = datetime.now()
                session.completion_reason = f"Completed all {session.total_questions} planned questions."
        self.db.commit()
        self.db.refresh(session)
        if session.status in ("completed", "terminated"):
            try:
                from app.services.recommendation_service import RecommendationService
                RecommendationService(self.db).generate_recommendations_for_session(user_id, session.id)
            except Exception as exc:  # pragma: no cover - defensive
                print(f"Warning: could not generate study recommendations: {exc}")
        return session

    def _session(self, user_id: int, session_id: int) -> InterviewSession:
        session = self.db.query(InterviewSession).filter(InterviewSession.id == session_id, InterviewSession.user_id == user_id).first()
        if session is None:
            raise HTTPException(status_code=404, detail="Interview session not found")
        return session
