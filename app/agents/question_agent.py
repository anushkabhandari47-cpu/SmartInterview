import re
from typing import Any, Dict, List, Optional
from app.services.adaptive_engine import AdaptiveInterviewEngine
from app.services.question_quality import QuestionQualityError, validate_question


class QuestionAgent:
    """
    Agent 3 of 6: Question Formulation Agent
    
    Responsibilities:
    - Formulates technical questions targeting 8 cognitive levels:
      conceptual, definition, comparison, application, scenario, reasoning, debugging, follow-up.
    - Grounded strictly in internal RAG references.
    - Crafts targeted follow-up prompts to address candidate misconceptions or knowledge gaps.
    - Extracts expected technical concepts and keywords for downstream evaluation.
    """

    @staticmethod
    def _source_references(
        context: str,
        subject_id: Optional[int],
        fallback_topic: str,
    ) -> List[Dict[str, Any]]:
        references: List[Dict[str, Any]] = []
        for block in re.split(r"(?=--- \[Reference\b)", context or ""):
            lines = block.splitlines()
            if not lines or not lines[0].strip().startswith("--- [Reference"):
                continue
            metadata: Dict[str, str] = {}
            for field in lines[0].split("|")[1:]:
                key, separator, value = field.partition(":")
                if separator:
                    metadata[key.strip().casefold()] = value.strip().removesuffix(" ---")

            source = metadata.get("source", "")
            try:
                document_id = int(metadata.get("source id", ""))
            except ValueError:
                document_id = None
            try:
                chunk_id = int(metadata.get("chunk", ""))
            except ValueError:
                chunk_id = None
            try:
                unit_number = int(metadata.get("unit", ""))
            except ValueError:
                unit_number = None
            try:
                retrieval_score = float(metadata.get("score", ""))
            except ValueError:
                retrieval_score = None

            passage = "\n".join(lines[1:]).strip()
            if not source or not passage:
                continue
            references.append(
                {
                    "subject_id": subject_id,
                    "subject": metadata.get("subject"),
                    "source_filename": re.split(r"[\\/]", source)[-1],
                    "document_id": document_id,
                    "source_id": document_id,
                    "topic": metadata.get("topic") or fallback_topic,
                    "unit_number": unit_number,
                    "chunk_id": chunk_id,
                    "supporting_passage": passage,
                    "retrieval_score": retrieval_score,
                }
            )
        return references

    def formulate_question(
        self,
        question_type: str,
        topic: str,
        subject_name: str,
        context: Optional[str] = None,
        difficulty: str = "beginner",
        is_follow_up: bool = False,
        misconceptions: Optional[List[str]] = None,
        missing_concepts: Optional[List[str]] = None,
        profile: Optional[Any] = None,
        subject_code: Optional[str] = None,
        subject_id: Optional[int] = None,
        previous_questions: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Formulates question text, model reference answer, and expected concepts.
        """
        if not context or not context.strip():
            raise QuestionQualityError("No relevant source material was retrieved; no interview question was generated.")

        # Try only source-grounded variants and record the actual category of the accepted
        # prompt so its persisted type always describes the wording the candidate sees.
        variants = [question_type, "definition", "conceptual", "reasoning", "application", "scenario"]
        variants = list(dict.fromkeys(variants))[:4]
        question_text = ""
        failures = []
        quality_context = context
        if question_type == "resume_based" and profile and profile.projects:
            project = profile.projects[0]
            project_title = project.get("title") if isinstance(project, dict) else str(project)
            if project_title:
                quality_context = f"{context}\nCandidate resume project: {project_title}"
        for candidate_type in variants:
            candidate = AdaptiveInterviewEngine.generate_question_prompt(
                question_type=candidate_type,
                topic=topic,
                subject_name=subject_name,
                context=context,
                difficulty=difficulty,
                is_follow_up=is_follow_up if candidate_type == question_type else False,
                misconceptions=misconceptions,
                missing_concepts=missing_concepts,
                profile=profile,
                subject_code=subject_code,
                previous_questions=previous_questions,
            )
            if not self._matches_question_type(candidate, candidate_type):
                failures.append(
                    f"Generated prompt does not match the requested {candidate_type} question type"
                )
                continue
            validation_errors = validate_question(
                candidate, topic, quality_context, difficulty, previous_questions or []
            )
            if not validation_errors:
                question_text = candidate
                question_type = candidate_type
                break
            failures.extend(validation_errors)
        if not question_text:
            reason = "; ".join(dict.fromkeys(failures))
            raise QuestionQualityError(
                "Could not produce a clear, non-duplicate question supported by the selected source. "
                + (reason or "Please upload more relevant material.")
            )

        expected_concepts = self.extract_expected_concepts(topic, context)
        model_answer = AdaptiveInterviewEngine.generate_model_answer(
            topic=topic,
            subject_name=subject_name,
            question_type=question_type,
            difficulty=difficulty,
            context=context,
            question_text=question_text,
        )

        return {
            "question_text": question_text,
            "topic": topic,
            "question_type": question_type,
            "difficulty": difficulty,
            "reference_answer": model_answer,
            "expected_concepts": expected_concepts,
            "is_follow_up": is_follow_up,
            "source_references": self._source_references(context, subject_id, topic),
        }

    @staticmethod
    def _matches_question_type(question: str, question_type: str) -> bool:
        candidate = (question or "").casefold()
        if question_type == "comparison":
            return bool(
                re.search(
                    r"\b(?:differ|difference|compare|comparison|contrast|versus|whereas)\b",
                    candidate,
                )
            )
        if question_type == "definition":
            return bool(re.match(r"^(?:what|which|define)\b", candidate))
        if question_type == "debugging":
            return bool(
                re.search(
                    r"\b(?:debug|diagnos|failure|bug|error|unexpected|issue)\w*\b",
                    candidate,
                )
            )
        return True

    def extract_expected_concepts(self, topic: str, context: str) -> List[str]:
        """
        Derives key expected technical concepts from topic and internal context.
        """
        concepts = [topic]
        if context:
            parts = context.split("--- [Reference")
            for part in parts[1:4]:
                header = part.split("\n")[0]
                if "|" in header:
                    topic_part = header.split("|")[-1].replace("Topic:", "").strip()
                    if topic_part and topic_part not in concepts:
                        concepts.append(topic_part)
        return list(dict.fromkeys(concepts))[:5]
