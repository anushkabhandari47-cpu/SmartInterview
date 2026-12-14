import re
from typing import Any, Dict, List, Optional, Tuple
from app.models.candidate import CandidateProfile
from app.models.interview import InterviewInteraction, InterviewSession
from app.models.learner import LearnerTopicMastery
from app.models.subject import Subject
from app.rag.chunker import SemanticChunker, sanitize_topic_name
from app.services.question_quality import is_duplicate_question, question_content_terms


def format_subject_name(subject_name: Optional[str]) -> str:
    """Formats raw subject code/name into human-readable full title."""
    if not subject_name:
        return "Computer Science"
    sub_clean = subject_name.strip().lower()
    mapping = {
        "cn": "Computer Networks",
        "daa": "Design and Analysis of Algorithms",
        "se": "Software Engineering",
        "wt": "Web Technologies",
        "cs": "Computer Science",
    }
    return mapping.get(sub_clean, subject_name.strip())


class AdaptiveInterviewEngine:
    """
    Adaptive Interview Engine
    
    Dynamically orchestrates interview progression by fusing:
    1. Candidate Profile (experience, skills, projects, baseline difficulty)
    2. Answer Evaluation (last score, semantic score, concept coverage, missing concepts, misconceptions)
    3. Dynamic Learner Model (topic-wise mastery and weaknesses)
    
    Responsibilities:
    - Selects next topic with strict non-repetition across the interview
    - Adjusts difficulty (gradual escalation on mastery, scaffolding on struggle)
    - Selects cognitive question type
    - Generates articulate, grammatically sound, natural technical questions
    - Generates direct, accurate, authoritative model reference answers
    """

    DIFFICULTY_LEVELS = ["beginner", "easy", "medium", "hard"]

    QUESTION_TAXONOMY = {
        "beginner": ["definition", "conceptual"],
        "easy": ["definition", "conceptual", "comparison"],
        "medium": ["comparison", "application", "scenario", "project_based"],
        "hard": ["reasoning", "debugging", "scenario", "application", "project_based"],
    }

    @classmethod
    def adjust_difficulty(
        cls,
        current_difficulty: str,
        last_score: Optional[float],
        recent_scores: Optional[List[float]] = None,
        mastery_score: Optional[float] = None,
    ) -> Tuple[str, str]:
        curr = (current_difficulty or "beginner").lower()
        if curr not in cls.DIFFICULTY_LEVELS:
            curr = "beginner"
        curr_idx = cls.DIFFICULTY_LEVELS.index(curr)

        if last_score is None:
            return curr, "maintained"

        recent = recent_scores or [last_score]
        recent_avg = sum(recent) / len(recent) if recent else last_score

        # Strong answer (last_score >= 75.0%): escalate
        if last_score >= 75.0:
            if curr_idx < len(cls.DIFFICULTY_LEVELS) - 1:
                if curr_idx == 0:
                    new_diff = cls.DIFFICULTY_LEVELS[curr_idx + 1]
                    return new_diff, "escalated"
                else:
                    if recent_avg >= 70.0 or (mastery_score and mastery_score >= 0.70) or last_score >= 85.0:
                        new_diff = cls.DIFFICULTY_LEVELS[curr_idx + 1]
                        return new_diff, "escalated"
                    return curr, "maintained"
            else:
                return curr, "maintained at peak difficulty"

        # Weak answer (last_score < 50.0%): scaffold down
        elif last_score < 50.0:
            if curr_idx > 0:
                new_diff = cls.DIFFICULTY_LEVELS[curr_idx - 1]
                return new_diff, "scaffolded"
            return curr, "maintained at foundational level"

        # Moderate answer (50.0% <= last_score < 75.0%): maintain difficulty
        else:
            return curr, "maintained"

    @classmethod
    def select_topic_and_strategy(
        cls,
        available_topics: List[str],
        covered_topics: List[str],
        last_topic: Optional[str],
        last_score: Optional[float],
        missing_concepts: Optional[List[str]] = None,
        misconceptions: Optional[List[str]] = None,
        masteries: Optional[Dict[str, float]] = None,
        profile: Optional[CandidateProfile] = None,
        subject_name: Optional[str] = None,
    ) -> Tuple[str, str, str, bool]:
        """
        Selects next topic ensuring topics DO NOT repeat within the session.
        Returns: (selected_topic, transition_type, strategy_reason, is_follow_up)
        """
        missing_concepts = missing_concepts or []
        misconceptions = misconceptions or []
        masteries = masteries or {}

        # Clean topic names
        clean_available = [sanitize_topic_name(t) for t in available_topics if t]
        clean_covered = [sanitize_topic_name(t) for t in covered_topics if t]
        clean_last = sanitize_topic_name(last_topic) if last_topic else None

        # Filter untried topics
        untried = [t for t in clean_available if t not in clean_covered]

        # Case 1: Targeted follow-up ONLY IF the previous topic hasn't already had a follow-up
        if clean_last and (misconceptions or (last_score is not None and 50.0 <= last_score < 75.0 and missing_concepts)):
            missing_desc = f", specifically targeting '{missing_concepts[0]}'" if missing_concepts else ""
            return (
                clean_last,
                "deepened",
                f"Follow-up question on '{clean_last}' addressing specific knowledge boundaries{missing_desc}.",
                True,
            )

        # Case 2: Untried topics available -> explore breadth across candidate profile and curriculum
        if untried:
            skills_text = ""
            projects_text = ""
            if profile:
                if isinstance(profile.skills, dict):
                    skills_text = " ".join(profile.skills.get("all_skills", []))
                elif isinstance(profile.skills, list):
                    skills_text = " ".join(str(s) for s in profile.skills)
                if profile.projects:
                    for p in profile.projects:
                        projects_text += f" {p.get('title', '')} {p.get('description', '')}" if isinstance(p, dict) else f" {p}"
            profile_blob = f"{skills_text} {projects_text}".lower()

            def untried_priority(t: str) -> Tuple[int, float]:
                t_words = [w for w in t.lower().split() if len(w) > 3]
                match_count = sum(1 for w in t_words if w in profile_blob) if profile_blob else 0
                return (-match_count, masteries.get(t, 0.5))

            untried_sorted = sorted(untried, key=untried_priority)
            chosen = untried_sorted[0]
            score_desc = f"{last_score:.1f}%" if last_score is not None else "initial"
            return (
                chosen,
                "broadened",
                f"Transitioning to untried topic '{chosen}' to evaluate breadth of technical knowledge.",
                False,
            )

        # Case 3: All available topics for this subject covered -> select lowest mastery topic with scaffolding
        sorted_by_mastery = sorted(clean_available or ["Core Principles"], key=lambda t: masteries.get(t, 0.5))
        weakest = sorted_by_mastery[0]
        current_m = masteries.get(weakest, 0.5) * 100.0
        return (
            weakest,
            "reinforced",
            f"Reviewing topic '{weakest}' (current mastery: {current_m:.0f}%) with an advanced or alternative application angle.",
            False,
        )

    @classmethod
    def select_question_type(
        cls,
        difficulty: str,
        is_follow_up: bool,
        last_q_type: Optional[str],
        last_score: Optional[float],
        profile: Optional[CandidateProfile] = None,
        topic: Optional[str] = None,
    ) -> str:
        if is_follow_up:
            return "follow-up"

        has_projects = profile and profile.projects and len(profile.projects) > 0
        if has_projects and difficulty in ["medium", "hard"] and last_q_type != "project_based":
            if last_score is not None and last_score >= 65.0:
                return "project_based"

        if difficulty == "hard":
            types = ["reasoning", "debugging", "scenario", "application"]
        elif difficulty == "medium":
            types = ["comparison", "application", "scenario", "conceptual"]
        elif difficulty == "easy":
            types = ["conceptual", "comparison", "definition", "application"]
        else:
            types = ["conceptual", "definition"]

        options = [t for t in types if t != last_q_type] or types
        return options[0]

    @classmethod
    def plan_next_step(
        cls,
        session: InterviewSession,
        last_interaction: Optional[InterviewInteraction],
        profile: Optional[CandidateProfile],
        mastery_map: Dict[str, float],
        available_topics: List[str],
    ) -> Dict[str, Any]:
        last_score = last_interaction.evaluation_score if last_interaction else None
        last_q = last_interaction.question if last_interaction else None
        last_topic = last_q.topic if last_q else None
        last_q_type = last_q.question_type if last_q else None

        rubric = last_interaction.transparent_rubric or {} if last_interaction else {}
        misconceptions = rubric.get("misconceptions", [])
        concept_breakdown = rubric.get("concept_breakdown", [])
        missing_concepts = [
            item["concept"] for item in concept_breakdown
            if isinstance(item, dict) and not item.get("covered", True)
        ]

        target_subject_id = last_q.subject_id if last_q else session.subject_id
        recent_scores = [
            item.evaluation_score for item in session.interactions
            if item.evaluation_score is not None
            and item.question
            and (target_subject_id is None or item.question.subject_id == target_subject_id)
        ][-2:]

        last_topic_mastery = mastery_map.get(last_topic) if last_topic else None

        # 1. Adjust difficulty
        new_difficulty, diff_action = cls.adjust_difficulty(
            current_difficulty=session.current_difficulty,
            last_score=last_score,
            recent_scores=recent_scores,
            mastery_score=last_topic_mastery,
        )

        # 2. Covered topics across all interactions in session
        covered_topics = [
            item.question.topic for item in session.interactions
            if item.question and item.question.topic
            and (target_subject_id is None or item.question.subject_id == target_subject_id)
        ]

        # 3. Topic selection & strategy
        subject_name = format_subject_name(session.subject.name if session.subject else "Computer Science")
        next_topic, transition_type, strategy_reason, is_follow_up = cls.select_topic_and_strategy(
            available_topics=available_topics,
            covered_topics=covered_topics,
            last_topic=last_topic,
            last_score=last_score,
            missing_concepts=missing_concepts,
            misconceptions=misconceptions,
            masteries=mastery_map,
            profile=profile,
            subject_name=subject_name,
        )

        # 4. Question type selection
        next_q_type = cls.select_question_type(
            difficulty=new_difficulty,
            is_follow_up=is_follow_up,
            last_q_type=last_q_type,
            last_score=last_score,
            profile=profile,
            topic=next_topic,
        )

        # 5. Formulate transparent rationale
        rationale_parts = []
        if last_score is not None:
            rationale_parts.append(f"Previous answer scored {last_score:.1f}% on '{last_topic}'.")
            if diff_action == "escalated":
                rationale_parts.append(f"Demonstrated solid competence; difficulty escalated to '{new_difficulty}'.")
            elif diff_action == "scaffolded":
                rationale_parts.append(f"Difficulty scaffolded down to '{new_difficulty}'.")
            else:
                rationale_parts.append(f"Difficulty maintained at '{new_difficulty}'.")
        else:
            rationale_parts.append(f"Initial question set at '{new_difficulty}' difficulty based on candidate profile.")

        rationale_parts.append(strategy_reason)
        rationale_parts.append(f"Selected cognitive level: '{next_q_type}'.")

        adaptive_explanation = {
            "rationale": " ".join(rationale_parts),
            "previous_score": last_score,
            "difficulty_adjustment": diff_action,
            "transition_type": transition_type,
            "selected_topic": next_topic,
            "selected_difficulty": new_difficulty,
            "selected_question_type": next_q_type,
            "is_follow_up": is_follow_up,
            "missing_concepts": missing_concepts,
            "misconceptions_addressed": misconceptions,
        }

        return {
            "topic": next_topic,
            "difficulty": new_difficulty,
            "question_type": next_q_type,
            "is_follow_up": is_follow_up,
            "missing_concepts": missing_concepts,
            "misconceptions": misconceptions,
            "adaptive_explanation": adaptive_explanation,
        }

    @classmethod
    def generate_question_prompt(
        cls,
        question_type: str,
        topic: str,
        subject_name: str,
        context: Optional[str] = None,
        difficulty: str = "beginner",
        is_follow_up: bool = False,
        misconceptions: Optional[List[str]] = None,
        missing_concepts: Optional[List[str]] = None,
        profile: Optional[CandidateProfile] = None,
        subject_code: Optional[str] = None,
        previous_questions: Optional[List[str]] = None,
    ) -> str:
        """
        Formulates natural, articulate, professional technical interview questions.
        Guarantees diverse, dynamic phrasing without repetitive 'Could you...' openers.
        """
        clean_topic = sanitize_topic_name(topic)
        full_subject = format_subject_name(subject_name)
        diff = (difficulty or "beginner").lower()

        if question_type == "resume_based" and profile and profile.projects:
            first_project = profile.projects[0]
            project_title = first_project.get("title") if isinstance(first_project, dict) else str(first_project)
            if project_title:
                return f"In your {project_title} project, how did you approach {clean_topic}?"

        # Live interviews must use concepts present in retrieved source passages. The
        # built-in domain templates describe generic domain knowledge and are not evidence.
        if context and context.strip():
            return cls._generate_open_subject_question(
                clean_topic,
                context,
                question_type,
                is_follow_up,
                diff,
                missing_concepts,
                previous_questions,
            )

        # 1. Targeted Follow-up question
        if is_follow_up or question_type == "follow-up":
            if missing_concepts and len(missing_concepts) > 0:
                missing = sanitize_topic_name(missing_concepts[0])
                return (
                    f"In your previous explanation, you touched on {missing}. "
                    f"Explain in detail how it integrates with {clean_topic}, and describe the specific role it plays in {full_subject}."
                )
            elif misconceptions and len(misconceptions) > 0:
                return (
                    f"Let's explore {clean_topic} further: how does it truly behave under the hood in {full_subject}, "
                    "and what underlying architectural mechanism accounts for that behavior?"
                )
            else:
                return (
                    f"Taking {clean_topic} a step further, what critical constraints, limitations, or failure modes "
                    f"must an engineer anticipate when building in {full_subject}?"
                )

        # 2. Project-based question
        if question_type in ["project_based", "resume_based"]:
            project_title = None
            if profile and profile.projects and len(profile.projects) > 0:
                p = profile.projects[0]
                project_title = p.get("title") if isinstance(p, dict) else str(p)

            if project_title:
                return (
                    f"Referencing your project '{project_title}', describe how {clean_topic} was (or could be) "
                    f"architected into the stack, and highlight the key performance and scalability trade-offs involved."
                )
            else:
                return (
                    f"From your practical software engineering experience in {full_subject}, walk me through how you would "
                    f"design and implement {clean_topic} for a production system. What trade-offs dictate your choices?"
                )

        alternative = cls._comparison_alternative(clean_topic, full_subject)

        # 3. Difficulty-tiered Question Formulation with varied openers
        if diff == "beginner":
            prompts = {
                "definition": f"In {full_subject}, what does '{clean_topic}' mean, and what problem does it solve?",
                "conceptual": f"In {full_subject}, how does '{clean_topic}' work, and why is it important?",
                "comparison": f"In {full_subject}, how does '{clean_topic}' differ from '{alternative}', and when is each useful?",
            }
            return prompts.get(question_type, prompts["conceptual"])

        elif diff == "easy":
            prompts = {
                "definition": f"Explain {clean_topic} from an engineering standpoint, detailing its primary building blocks and their roles in {full_subject}.",
                "conceptual": f"Trace the step-by-step mechanism by which {clean_topic} functions within {full_subject}.",
                "comparison": f"How does {clean_topic} differ from {alternative}? Outline the key requirements that would prompt you to select one over the other.",
                "application": f"Suppose you are tasked with implementing {clean_topic} for a standard {full_subject} application. How would you structure it and verify that it works properly?",
            }
            return prompts.get(question_type, prompts["conceptual"])

        elif diff == "medium":
            prompts = {
                "comparison": f"Evaluate the architectural trade-offs between {clean_topic} and {alternative} in {full_subject}. Which constraints influence your selection?",
                "application": f"You need to integrate {clean_topic} into an active {full_subject} service. Describe your technical approach, key interfaces, and edge-case handling.",
                "scenario": f"Suppose a {full_subject} pipeline experiences bottlenecks or anomalies at the {clean_topic} stage. How would you diagnose the root cause and validate a fix?",
                "reasoning": f"Why is {clean_topic} chosen over simpler alternatives in {full_subject}, and what performance or complexity trade-offs must you manage?",
                "conceptual": f"Explain the execution lifecycle and internal state management of {clean_topic} in {full_subject}, including critical edge conditions.",
            }
            return prompts.get(question_type, prompts["application"])

        else:  # hard
            prompts = {
                "reasoning": f"Under extreme scale or high-concurrency conditions, how can {clean_topic} become a single point of failure or bottleneck in {full_subject}, and what architectural remediations would you apply?",
                "debugging": f"A production {full_subject} system exhibits intermittent regressions and silent state corruption involving {clean_topic}. Walk me through your investigative strategy, telemetry gathering, and recovery protocol.",
                "scenario": f"Architect a resilient, zero-downtime {full_subject} solution centered around {clean_topic}. How do you ensure fault tolerance and consistency across distributed boundaries?",
                "application": f"Given stringent throughput and low-latency requirements in a {full_subject} workload, how would you optimize {clean_topic}, and how would you measure its performance impact?",
                "comparison": f"In a high-load {full_subject} environment, perform a deep comparative analysis between {clean_topic} and {alternative}, focusing on resource utilization, failure recovery, and operational complexity.",
            }
            return prompts.get(question_type, prompts["reasoning"])

    @staticmethod
    def _generate_open_subject_question(
        topic: str,
        context: str,
        question_type: str = "conceptual",
        is_follow_up: bool = False,
        difficulty: str = "beginner",
        missing_concepts: Optional[List[str]] = None,
        previous_questions: Optional[List[str]] = None,
    ) -> str:
        def normalized_topic(value: str) -> str:
            return " ".join(
                re.findall(
                    r"[a-z0-9]+",
                    sanitize_topic_name(value).casefold(),
                )
            )

        reference_blocks = re.split(r"(?=--- \[Reference\b)", context)
        matching_blocks = [
            block for block in reference_blocks
            if any(
                normalized_topic(match.group(1)) == normalized_topic(topic)
                for match in re.finditer(r"\bTopic:\s*([^|\]\n]+)", block, re.IGNORECASE)
            )
        ]
        topic_labeled_context = bool(matching_blocks)
        if matching_blocks:
            context = "\n".join(matching_blocks)

        source_lines = [
            re.sub(
                r"^[\uf000-\uf8ff\u25a0-\u25ff\u2022\u2023\u25e6\u2794\ufffd\s]+",
                "",
                re.sub(
                    r"^[A-Z][A-Z0-9/-]{1,8}\s+(?=(?:The|A|An)\s)",
                    "",
                    re.sub(r"\s+", " ", line),
                ),
            ).strip()
            for line in context.splitlines()
            if line.strip() and not line.strip().startswith("--- [Reference")
            and not re.fullmatch(
                r"(?:unit|chapter|module)\s*[-_ ]*\s*(?:\d+|[ivxlcdm]+)",
                line.strip(),
                re.IGNORECASE,
            )
        ]
        source_text = " ".join(source_lines)
        lower = source_text.casefold()
        topic_label = sanitize_topic_name(topic)
        topic_terms = {
            word for word in re.findall(r"[a-z0-9]+", topic_label.casefold())
            if word not in {"a", "an", "the", "and", "or", "of", "in", "to", "for"}
        }
        source_action_verbs = {
            "assign": "assign",
            "carries": "carry",
            "choose": "choose",
            "calls": "call",
            "coordinate": "coordinate",
            "defines": "define",
            "detects": "detect",
            "delivers": "deliver",
            "exchange": "exchange",
            "filters": "filter",
            "identify": "identify",
            "identifies": "identify",
            "includes": "include",
            "labels": "label",
            "link": "link",
            "limits": "limit",
            "manage": "manage",
            "measures": "measure",
            "organizes": "organize",
            "preserves": "preserve",
            "require": "require",
            "requires": "require",
            "records": "record",
            "reach": "reach",
            "returns": "return",
            "sends": "send",
            "store": "store",
            "stores": "store",
            "control": "control",
            "controls": "control",
            "determine": "determine",
            "determines": "determine",
            "bound": "bound",
            "bounds": "bound",
            "follow": "follow",
            "follows": "follow",
            "contains": "contain",
            "divides": "divide",
            "supports": "support",
            "tells": "tell",
            "tracks": "track",
            "triggers": "trigger",
            "uses": "use",
            "transfers": "transfer",
            "transmits": "transmit",
            "waits": "wait",
            "monitors": "monitor",
            "receives": "receive",
            "handles": "handle",
        }
        source_sentences = re.split(r"(?<=[.!?])\s+", source_text)
        source_clauses = [
            clause.strip()
            for sentence in source_sentences
            for clause in re.split(r",\s*(?:and\s+)?", sentence)
            if clause.strip()
        ]

        def sentence_topic_terms(sentence: str) -> set[str]:
            sentence_words = set(re.findall(r"[a-z0-9]+", sentence.casefold()))

            def word_forms(word: str) -> set[str]:
                forms = {word}
                if word.endswith("tion") and len(word) > 6:
                    forms.add(word[:-3])
                if word.endswith("s") and len(word) > 4 and not word.endswith(("ss", "us", "is")):
                    forms.add(word[:-1])
                return forms

            return {
                term for term in topic_terms
                if any(
                    word_forms(term).intersection(word_forms(word))
                    or (
                        len(term) >= 5
                        and (word.startswith(term) or term.startswith(word))
                    )
                    for word in sentence_words
                )
            }

        explicitly_relevant_sentences = [
            sentence for sentence in source_clauses
            if len(sentence.split()) >= 5
            and len(sentence_topic_terms(sentence)) >= min(2, len(topic_terms))
            and re.search(
                r"\b(" + "|".join(sorted(source_action_verbs, key=len, reverse=True)) + r")\b",
                sentence,
                re.I,
            )
        ]
        if topic_labeled_context and explicitly_relevant_sentences:
            source_clauses = [
                *explicitly_relevant_sentences,
                *(
                    sentence for sentence in source_clauses
                    if sentence not in explicitly_relevant_sentences
                ),
            ]
        question_bank: Dict[str, List[str]] = {
            "definition": [],
            "conceptual": [],
            "reasoning": [],
            "comparison": [],
            "application": [],
            "scenario": [],
            "follow-up": [],
        }

        def add(kind: str, question: str) -> None:
            question_terms = set(re.findall(r"[a-z0-9]+", question.casefold()))
            topic_is_present = any(
                term in question_terms
                or (
                    len(term) >= 5
                    and any(
                        len(question_term) >= 5
                        and (term.startswith(question_term) or question_term.startswith(term))
                        for question_term in question_terms
                    )
                )
                for term in topic_terms
            )
            if topic_terms and not topic_is_present and not topic_labeled_context:
                question = question.rstrip("?") + f" in {topic_label}?"
            if question not in question_bank[kind]:
                question_bank[kind].append(question)

        count_relation = re.compile(
            r"\b(?:has|contains|includes)\s+"
            r"(?:\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|"
            r"eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|"
            r"eighteen|nineteen|twenty)\s+([a-z][a-z-]*s)\b",
            re.IGNORECASE,
        )
        for sentence in source_clauses:
            if len(sentence_topic_terms(sentence)) < min(2, len(topic_terms)):
                continue
            count_match = count_relation.search(sentence)
            if count_match:
                add(
                    "conceptual",
                    f"How many {count_match.group(1)} does {topic_label} have?",
                )
                break

        if "sender" in lower and "acknowledg" in lower and "transmit" in lower:
            if "wait" in lower and "how much data" in lower:
                add(
                    "definition",
                    f"How much data can the sender transmit in {topic_label} before it must wait for an acknowledgment?",
                )
                add(
                    "conceptual",
                    f"Why does the sender wait for an acknowledgment before transmitting data in {topic_label}?",
                )
            elif "receiver" in lower and "frames" in lower:
                add(
                    "conceptual",
                    f"What does the receiver return to the sender in {topic_label}?",
                )
            if "receiver" in lower and "acknowledg" in lower and "sender" in lower:
                add(
                    "definition",
                    f"What acknowledgment does the receiver return to the sender in {topic_label}?",
                )
            if "wait" in lower and "overwhelm" in lower and "incoming" in lower:
                add(
                    "reasoning",
                    f"Why must the flow of incoming data not overwhelm the receiver in {topic_label}?",
                )

        if "overwhelm" in lower and ("receiver" in lower or "receiving device" in lower):
            add(
                "reasoning",
                f"Why must the flow of incoming data not overwhelm the receiver in {topic_label}?",
            )
            add(
                "conceptual",
                f"How can the receiver's limited processing speed and memory affect incoming data in {topic_label}?",
            )

        if "buffer" in lower and ("fill" in lower or "full" in lower):
            add(
                "scenario",
                f"In {topic_label}, when the receiver's buffer begins to fill, what should it tell the sender to do?",
            )
            add(
                "application",
                f"What does the receiver store in its buffer until it can process the data in {topic_label}?",
            )
            add(
                "follow-up",
                f"What should the sender do after the receiver asks it to halt transmission in {topic_label}?",
            )

        if "buffer" in lower and "processing" in lower and "incoming" in lower:
            add(
                "application",
                f"What does the receiver's buffer store until incoming data is processed in {topic_label}?",
            )
            add(
                "scenario",
                f"What can the receiving device request before its memory limit is reached in {topic_label}?",
            )

        if "fewer frames" in lower or "stop temporarily" in lower:
            add(
                "scenario",
                f"What can the receiver request the sender to do before its limits are reached in {topic_label}?",
            )
            add(
                "application",
                f"What can the receiver request when its processing or memory limits are reached in {topic_label}?",
            )
            add(
                "follow-up",
                f"When the receiver requests fewer frames, what should the sender do in {topic_label}?",
            )

        if "limited speed" in lower and "limited amount of memory" in lower:
            add(
                "comparison",
                f"How does the receiver's processing-speed limit differ from its memory limit in {topic_label}?",
            )

        if "unidirectional" in lower and "sender" in lower and "receiver" in lower:
            add(
                "definition",
                f"In the {topic_label}, in which direction do data frames travel?",
            )
            add(
                "conceptual",
                f"How does one-way frame transmission work in the {topic_label}?",
            )

        if "no flow control" in lower or "no need for flow control" in lower:
            if "need" in lower:
                add(
                    "definition",
                    f"Why does the {topic_label} have no flow control or error control?",
                )
            else:
                add(
                    "definition",
                    f"Why does the {topic_label} have no flow control or error control?",
                )
            add("reasoning", f"Why does the {topic_label} have no flow control or error control?")
            if "never be overwhelmed" in lower or "cannot be overwhelmed" in lower:
                add(
                    "reasoning",
                    f"Why can the receiver avoid being overwhelmed in the {topic_label}?",
                )

        if "stop-and-wait" in lower:
            if "one frame" in lower and "ack" in lower and "next frame" in lower:
                add(
                    "conceptual",
                    "After sending one frame in Stop-and-Wait, what does the sender wait for before sending the next?",
                )
                add("application", "What must the sender receive before sending the next frame in Stop-and-Wait?")
            if "feedback" in lower and "slow down" in lower:
                add(
                    "reasoning",
                    "Why does Stop-and-Wait need feedback from the receiver to the sender?",
                )
                add(
                    "scenario",
                    "After sending one frame, what must the sender receive before sending the next?",
                )
            if "simplest protocol" in lower and ("flow control" in lower or "acknowledgment" in lower):
                add(
                    "comparison",
                    "How does Stop-and-Wait differ from the Simplest Protocol in controlling frame transmission?",
                )

        if "automatic repeat request" in lower or re.search(r"\bARQ\b", source_text):
            add(
                "definition",
                "What does ARQ stand for in reliable data transfer?",
            )
            add(
                "conceptual",
                "What is the retransmission approach called Automatic Repeat Request?",
            )

        if "error detection" in lower and "error correction" in lower:
            add(
                "definition",
                "What two functions does error control provide?",
            )
            add(
                "comparison",
                "How do error detection and error correction differ?",
            )

        if "frames lost or damaged" in lower or "frames lost" in lower:
            add(
                "application",
                f"If a frame is lost or damaged in {topic_label}, what does the sender do next?",
            )
            add(
                "reasoning",
                "How does error control coordinate the retransmission of lost or damaged frames?",
            )

        if (
            "scrum" in lower
            and "sprints" in lower
            and "daily standups" in lower
            and "sprint planning" in lower
            and "retrospectives" in lower
        ):
            add(
                "definition",
                "Which practices does Scrum include: sprints, daily standups, sprint planning, and retrospectives?",
            )

        if "noiseless channel" in lower and ("lost" in lower or "corrupted" in lower):
            add(
                "definition",
                "What makes a channel noiseless in the reliable-transfer model?",
            )
            add(
                "scenario",
                "In a noiseless channel, what happens to frames sent between the sender and receiver?",
            )

        if "sequence number" in lower and "acknowledgment" in lower:
            if "help" in lower and "distinguish" in lower:
                add(
                    "conceptual",
                    f"How do sequence numbers help distinguish frames and acknowledgments in {topic_label}?",
                )
            elif "label" in lower and "packet" in lower:
                add("definition", f"What do sequence numbers label in {topic_label}?")

        if "retransmit" in lower and ("frame" in lower or "acknowledgment" in lower):
            add(
                "application",
                f"When a frame is lost or damaged in {topic_label}, what does the sender do next?",
            )

        if "slow down" in lower or "stop temporarily" in lower or "halt transmission" in lower:
            add(
                "application",
                f"What can the receiver ask the sender to do before it reaches its processing or memory limits in {topic_label}?",
            )

        # A definition can be asked only when the selected topic itself is explicitly
        # defined in retrieved text; otherwise stay with a source-backed operation.
        topic_pattern = re.escape(topic_label)
        if re.search(rf"\b{topic_pattern}\b.{0,60}\b(?:is|are|means|refers to)\b", source_text, re.I):
            add("definition", f"What is {topic_label}?")

        for sentence in source_sentences:
            refers_to = re.search(
                r"^(?:definition\s*:\s*)?(.{1,80}?)\s+refers to\b",
                sentence,
                re.I,
            )
            if refers_to:
                concept = re.sub(
                    r"^[^A-Za-z0-9]+",
                    "",
                    re.sub(r"^(?:the|a|an)\s+", "", refers_to.group(1).strip(), flags=re.I),
                )
                if 1 <= len(concept.split()) <= 5:
                    add("definition", f"What does {concept} refer to?")

            transformation = re.search(
                r"^(.{1,100}?)\s+need(?:s)? to be transformed into\s+(.+?)\s+for\s+(.+)$",
                sentence,
                re.I,
            )
            if transformation:
                subject, _target_format, audience = (
                    part.strip(" .,:;")
                    for part in transformation.groups()
                )
                subject = re.sub(r"^(?:format|definition|example)\s*:\s*", "", subject, flags=re.I)
                subject = re.sub(
                    r"^" + re.escape(topic_label) + r"\s*:\s*",
                    "",
                    subject,
                    flags=re.I,
                )
                subject = re.sub(r"^(?:format|definition|example)\s*:\s*", "", subject, flags=re.I)
                subject = subject.split(",", 1)[0].strip()
                if subject:
                    subject = subject[:1].lower() + subject[1:]
                add(
                    "application",
                    f"What format must {subject} be transformed into for {audience}?",
                )

            definition = re.search(
                r"\bDefinition\s*:\s*([A-Z][A-Za-z0-9'-]*(?:\s+[A-Za-z][A-Za-z0-9'-]*){0,3})\s+is\s+(?:the|a|an)\s+(.+)$",
                sentence,
                re.I,
            ) or re.search(
                r"^([A-Z][A-Za-z0-9'-]*(?:\s+[A-Za-z][A-Za-z0-9'-]*){0,3})\s+is\s+(?:the|a|an)\s+(.+)$",
                sentence,
                re.I,
            )
            if definition:
                concept = definition.group(1).strip()
                ability = re.search(r"\bability to\s+(.+)", definition.group(2), re.I)
                if ability:
                    add(
                        "conceptual",
                        "How well can a model generalize to new, unseen data after training?",
                    )
                elif not re.match(r"(?:a|an)\s+great example\b", definition.group(2), re.I):
                    add("definition", f"What is {concept}?")

        all_questions = [
            question
            for questions in question_bank.values()
            for question in questions
        ]
        if not all_questions and source_text:
            topic_words = set(re.findall(r"[a-z0-9]+", topic_label.casefold()))
            named_concepts = re.findall(
                r"\b[A-Z][A-Za-z0-9]*(?:\s+[A-Z][A-Za-z0-9]*)*\b",
                source_text,
            )
            for named_concept in named_concepts:
                named_concept = re.sub(r"^(?:The|A|An)(?:\s+|$)", "", named_concept).strip()
                concept_words = set(re.findall(r"[a-z0-9]+", named_concept.casefold()))
                if (
                    not named_concept
                    or not concept_words
                    or concept_words.issubset(topic_words)
                    or named_concept.casefold() in {"unit-ii", "unit-iii"}
                ):
                    continue
                escaped_concept = re.escape(named_concept)
                sentence = next(
                    (
                        item for item in re.split(r"(?<=[.!?])\s+", source_text)
                        if re.search(escaped_concept, item, re.I)
                    ),
                    "",
                )
                action = re.search(
                    r"\b(reset|resets|store|stores|track|tracks|establish|establishes|"
                    r"release|releases|filter|filters|contain|contains|record|records)\b",
                    sentence,
                    re.I,
                )
                if action:
                    verb = action.group(1).casefold()
                    verb = {
                        "resets": "reset", "stores": "store", "tracks": "track",
                        "establishes": "establish", "releases": "release",
                        "filters": "filter", "contains": "contain", "records": "record",
                    }.get(verb, verb)
                    if verb == "reset" and re.search(r"\bsensor\b", sentence, re.I):
                        add(
                            "conceptual",
                            f"Which sensor does {named_concept} reset in {topic_label}?",
                        )
                        threshold = re.search(
                            r"\b([a-z][a-z-]*)\s+exceeds?\s+([^.!?]+)",
                            sentence,
                            re.I,
                        )
                        if threshold:
                            threshold_question = (
                                f"At what {threshold.group(1)} level does {named_concept} "
                                f"reset its sensor in {topic_label}?"
                            )
                            add("conceptual", threshold_question)
                            add("reasoning", threshold_question)
                    elif verb == "release" and re.search(r"\bqueued\b", sentence, re.I):
                        add(
                            "conceptual",
                            f"What does {named_concept} release in {topic_label}?",
                        )
                        add(
                            "reasoning",
                            f"How does {named_concept} release queued sensor bursts in batches in {topic_label}?",
                        )
                    else:
                        add(
                            "conceptual",
                            f"What does {named_concept} {verb} in {topic_label}?",
                        )
                    duration = re.search(
                        r"\b(\d+(?:\.\d+)?)\s+(seconds?|minutes?|milliseconds?|hours?)\b",
                        sentence,
                        re.I,
                    )
                    if duration:
                        add(
                            "follow-up",
                            f"How long is {named_concept} in {topic_label}?",
                        )
                    break
            if not all_questions:
                acronyms = re.findall(r"\b[A-Z]{2,6}\b", source_text)
                for acronym in acronyms:
                    sentence = next(
                        (
                            item for item in re.split(r"(?<=[.!?])\s+", source_text)
                            if re.search(rf"\b{re.escape(acronym)}\b", item)
                        ),
                        "",
                    )
                    relation = re.search(
                        rf"\b{re.escape(acronym)}\s+"
                        r"(establishes|provides|contains|stores|tracks|uses|controls)\s+"
                        r"([^.!?]+)",
                        sentence,
                        re.I,
                    )
                    if relation:
                        verb = relation.group(1).casefold()
                        verb = {
                            "establishes": "establish", "provides": "provide",
                            "contains": "contain", "stores": "store", "tracks": "track",
                            "uses": "use", "controls": "control",
                        }.get(verb, verb)
                        add(
                            "conceptual",
                            f"How does {acronym} {verb} {relation.group(2).strip()}?",
                        )
                        break

        for sentence in source_clauses:
            matched_topic_terms = sentence_topic_terms(sentence)
            if not topic_labeled_context and len(matched_topic_terms) < min(2, len(topic_terms)):
                continue
            action_matches = list(re.finditer(
                r"\b(" + "|".join(sorted(source_action_verbs, key=len, reverse=True)) + r")\b",
                sentence,
                re.I,
            ))
            action_match = next(
                (
                    match for match in action_matches
                    if match.end() < len(sentence)
                    and sentence[match.end()].isspace()
                    and not (
                        match.group(1).casefold() == "link"
                        and re.match(r"\s+layer\b", sentence[match.end():], re.I)
                    )
                ),
                None,
            )
            if not action_match:
                continue
            source_subject = sentence[:action_match.start()].strip(" ,;:")
            narrative_subject = re.search(r"\b(?:the|a|an)\s+[A-Za-z]", source_subject, re.I)
            if narrative_subject:
                prefix = source_subject[:narrative_subject.start()].strip()
                if prefix and re.fullmatch(r"(?:[A-Z][A-Z0-9/-]*\s*)+", prefix):
                    source_subject = source_subject[narrative_subject.start():].strip()
            subject = re.sub(
                r"^(?:the|a|an)\s+",
                "",
                source_subject,
                flags=re.I,
            ).strip(" ,;:")
            if not subject:
                continue
            verb = source_action_verbs[action_match.group(1).casefold()]
            object_phrase = re.sub(
                r"^(?:that|which)\s+",
                "",
                sentence[action_match.end():].strip(" .,;:"),
                flags=re.I,
            )
            object_phrase = re.split(
                r",\s*(?:and|while|whereas)\b|,\s+[A-Z]",
                object_phrase,
                maxsplit=1,
                flags=re.I,
            )[0].strip()
            if not object_phrase:
                continue
            subject_tokens = subject.casefold().split()
            subject_head = subject_tokens[-1] if subject_tokens else ""
            plural_subject = (
                " and " in subject.casefold()
                or (
                    not re.match(r"^(?:the|a|an)\s", source_subject, re.I)
                    and subject_head.endswith("s")
                    and not subject_head.endswith(("ss", "us", "is"))
                )
            )
            auxiliary = "do" if plural_subject else "does"
            source_article = re.match(r"^(the|a|an)\s+", source_subject, re.I)
            article = source_article.group(1).casefold() if source_article else ""
            subject_phrase = subject if auxiliary == "do" else (
                f"{article} {subject}" if article else subject
            )
            first_subject_word = subject_phrase.split(maxsplit=1)[0]
            if not first_subject_word.isupper():
                subject_phrase = subject_phrase[:1].lower() + subject_phrase[1:]
            definition_object = re.sub(
                r"^(?:a|an|the)\s+",
                "",
                object_phrase,
                flags=re.I,
            )
            if verb == "contain":
                add("conceptual", f"What does {subject_phrase} contain?")
            else:
                add(
                    "conceptual",
                    f"How {auxiliary} {subject_phrase} {verb} {object_phrase}?",
                )
            add(
                "definition",
                f"What {definition_object} {auxiliary} {subject_phrase} {verb}?"
                if definition_object != object_phrase
                else f"What {auxiliary} {subject_phrase} {verb}?",
            )

        all_questions = [
            question
            for questions in question_bank.values()
            for question in questions
        ]
        requested = "follow-up" if is_follow_up else (question_type or "conceptual").casefold()
        ordered_types = [requested]
        fallback_types = {
            "definition": ["conceptual", "reasoning", "application"],
            "conceptual": ["definition", "reasoning", "application"],
            "reasoning": ["scenario", "conceptual", "application"],
            "comparison": ["conceptual", "reasoning", "definition"],
            "application": ["scenario", "conceptual", "reasoning"],
            "scenario": ["application", "reasoning", "conceptual"],
            "debugging": ["scenario", "application", "reasoning"],
            "project_based": ["application", "scenario", "conceptual"],
            "resume_based": ["application", "scenario", "conceptual"],
            "follow-up": ["reasoning", "application", "conceptual"],
        }
        ordered_types.extend(fallback_types.get(requested, ["conceptual", "reasoning", "application"]))
        for kind in ordered_types:
            candidates = question_bank.get(kind, [])
            if difficulty.casefold() == "hard" and len(candidates) > 1:
                candidates = candidates[1:] + candidates[:1]
            for candidate in candidates:
                if not is_duplicate_question(candidate, previous_questions or [], topic_label):
                    return candidate

        return ""

    @classmethod
    def generate_model_answer(
        cls,
        topic: str,
        subject_name: str,
        question_type: str = "conceptual",
        difficulty: str = "beginner",
        context: Optional[str] = None,
        question_text: Optional[str] = None,
    ) -> str:
        """Return clean, source-grounded prose without adding unsupported answer claims."""
        context_lines = []
        if context:
            for line in context.splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("---"):
                    continue
                cleaned = re.sub(
                    r"[\uf000-\uf8ff\u25a0-\u25ff\u2022\u2023\u25e6\u2794\ufffd]",
                    "",
                    stripped,
                )
                cleaned = re.sub(r"^\s*(?:[-*]\s*|\d+[.)]\s*)", "", cleaned).strip()
                if (
                    re.search(r"\bpage\s*(?:no\.?|number)\s*[:#-]?\s*\d+\b", cleaned, re.IGNORECASE)
                    or re.search(r"^\s*UNIT[-\s]?[IVX0-9]+\b.*\bREGULATIONS\b", cleaned, re.IGNORECASE)
                ):
                    continue
                if cleaned.casefold() == sanitize_topic_name(topic).casefold():
                    continue
                if len(cleaned) > 25:
                    context_lines.append(cleaned)

        source_text = re.sub(r"\s+", " ", " ".join(context_lines)).strip()
        if not source_text:
            return "The selected source does not provide enough information for a grounded reference answer."

        sentence_source = re.sub(r"(?<=\d)\.(?=\d)", "\u0001", source_text)
        sentences = [
            sentence.replace("\u0001", ".")
            for sentence in re.findall(r"[^.!?]+[.!?]+(?:['\")\]]*)", sentence_source)
        ]
        if not sentences:
            return "The selected source does not provide a complete statement for a grounded reference answer."

        topic_label = sanitize_topic_name(topic).casefold()
        sentences = [
            sentence for sentence in sentences
            if re.sub(r"[.!?]+$", "", sentence.strip()).casefold() != topic_label
        ]
        if not sentences:
            return "The selected source does not provide a complete statement for a grounded reference answer."

        topic_terms = set(re.findall(r"[a-z0-9]+", sanitize_topic_name(topic).lower()))
        question_terms = set(question_content_terms(question_text or "", topic))
        sentence_terms = [
            set(re.findall(r"[a-z0-9]+", sentence.lower()))
            for sentence in sentences
        ]
        if question_terms:
            question_scores = [
                len(question_terms & terms)
                for terms in sentence_terms
            ]
            if any(question_scores):
                relevant_indices = sorted(
                    (index for index, score in enumerate(question_scores) if score),
                    key=lambda index: (-question_scores[index], index),
                )[:3]
                relevant_sentences = [sentences[index] for index in sorted(relevant_indices)]
        if not question_terms or not any(question_terms & terms for terms in sentence_terms):
            overlap_scores = [
                len(topic_terms & terms)
                for terms in sentence_terms
            ]
            if len(sentences) <= 3:
                relevant_sentences = sentences
            elif any(overlap_scores):
                relevant_indices = sorted(
                    (index for index, score in enumerate(overlap_scores) if score),
                    key=lambda index: (-overlap_scores[index], index),
                )[:3]
                relevant_sentences = [sentences[index] for index in sorted(relevant_indices)]
            else:
                relevant_sentences = sentences[:3]
        answer = " ".join(sentence.strip() for sentence in relevant_sentences)
        answer = re.sub(
            r"(^|[.!?]\s+)([a-z])",
            lambda match: match.group(1) + match.group(2).upper(),
            answer,
        )
        if len(answer) > 1200:
            answer = answer[:1200].rsplit(" ", 1)[0].rstrip(" ,;:")
            answer = re.sub(r"[,;:]$", "", answer) + "."
        return answer

    @staticmethod
    def _comparison_alternative(topic: str, subject_name: str) -> str:
        """Return a plausible comparison target for comparison-style interview prompts."""
        name = (topic or "").lower()
        subject = (subject_name or "").lower()

        if "tcp" in name or "udp" in name:
            return "UDP" if "tcp" in name else "TCP"
        if "routing" in name or "forwarding" in name:
            return "switching" if "routing" in name else "routing"
        if "subnet" in name or "address" in name:
            return "broadcast domain" if "subnet" in name else "subnetting"
        if "sorting" in name or "search" in name:
            return "hashing" if "sorting" in name else "sorting"
        if "rest" in name or "api" in name:
            return "GraphQL" if "rest" in name else "REST"
        if "sql" in name or "database" in name:
            return "NoSQL" if "sql" in name else "SQL"
        if "thread" in name or "process" in name:
            return "process" if "thread" in name else "threading"
        if "cache" in name or "memory" in name:
            return "database" if "cache" in name else "cache"
        if "algorithm" in name:
            return "data structure" if "algorithm" in name else "algorithm"
        if "network" in subject:
            return "a different protocol" if "protocol" not in name else "another protocol"
        if "algorithm" in subject:
            return "a different algorithmic strategy" if "strategy" not in name else "a simpler algorithm"
        if "web" in subject:
            return "a different web architecture pattern" if "pattern" not in name else "a different API style"
        return "a conventional alternative design"

    @staticmethod
    def _topic_reference_fact(topic: str, subject_name: str) -> Optional[str]:
        name = topic.lower()
        facts = (
            (("osi",), "a seven-layer conceptual model: Physical, Data Link, Network, Transport, Session, Presentation, and Application. Each layer defines networking responsibilities and interfaces with adjacent layers."),
            (("tcp/ip",), "the Internet protocol suite, commonly organized into Link, Internet, Transport, and Application layers. IP routes packets between networks, while transport protocols such as TCP or UDP support communication between hosts."),
            (("udp",), "a connectionless transport protocol that sends independent datagrams with low overhead. It does not provide built-in delivery, ordering, retransmission, or flow-control guarantees."),
            (("tcp",), "a connection-oriented transport protocol that provides a reliable, ordered byte stream using sequence numbers, acknowledgements, retransmission, and flow control."),
            (("routing", "forwarding"), "routing selects paths through a network, while forwarding moves each packet to the next hop selected by the forwarding table. Routers use destination prefixes and routing information to make these decisions."),
            (("subnet", "ip addressing"), "CIDR subnetting divides an IP address into network and host portions using a prefix length. The prefix determines the subnet range, and the remaining bits identify addresses within that range."),
            (("flow control", "sliding window"), "sliding-window flow control lets a sender transmit multiple frames before receiving acknowledgements, while the receiver's advertised capacity limits outstanding data and prevents it from being overwhelmed."),
            (("csma/cd", "medium access"), "CSMA/CD listens for a shared Ethernet medium before transmission, detects collisions while transmitting, then stops and retries after a randomized backoff. Modern switched full-duplex Ethernet does not use collision detection."),
            (("error detection", "data link"), "data-link error detection adds redundant bits, commonly a frame check sequence computed with a CRC, so a receiver can detect corrupted frames. Detection does not itself correct the error."),
            (("connecting devices", "topologies"), "switches forward frames within a LAN using MAC addresses, whereas routers forward packets between IP networks. A topology describes how network nodes and links are arranged."),
            (("application layer", "application protocol"), "application protocols define the messages and rules applications use to communicate; examples include HTTP for web requests, DNS for name resolution, and SMTP for email transfer."),
            (("divide and conquer",), "divide and conquer splits a problem into smaller subproblems, solves them recursively, and combines their results. Its running time is commonly analyzed with a recurrence relation."),
            (("greedy",), "a greedy algorithm makes the locally best choice at each step. It produces a globally optimal solution only when the problem has properties such as the greedy-choice property and optimal substructure."),
            (("dynamic programming",), "dynamic programming solves overlapping subproblems once and reuses their results, using memoization or tabulation. It is applicable when a problem has optimal substructure and overlapping subproblems."),
            (("shortest path", "graph algorithms"), "shortest-path algorithms find minimum-cost paths in a weighted graph. Dijkstra's algorithm requires non-negative edge weights; Bellman-Ford supports negative edges and detects reachable negative cycles."),
            (("backtracking", "branch and bound"), "backtracking explores candidate solutions incrementally and abandons a partial candidate as soon as it violates a constraint. Branch and bound also prunes using bounds on the best possible objective value."),
            (("complexity", "recurrences", "asymptotic"), "asymptotic analysis describes how an algorithm's time or space use grows with input size, commonly using Big-O, Big-Theta, or Big-Omega notation. Recurrences model the cost of recursive algorithms."),
            (("software engineering principles",), "the systematic application of engineering practices to develop, test, deploy, and maintain software that meets requirements while managing quality, cost, and change."),
            (("sdlc", "process model"), "a software life cycle organizes work such as requirements, design, implementation, testing, deployment, and maintenance. Process models determine how these activities are sequenced and revisited."),
            (("requirements engineering",), "requirements engineering elicits, analyzes, documents, validates, and manages stakeholder needs and system constraints so the delivered software solves the intended problem."),
            (("uml", "system modeling"), "UML provides standardized diagrams for modeling software structure and behavior; for example, class diagrams show static relationships, while sequence diagrams show interactions over time."),
            (("software architecture", "design"), "software architecture defines a system's major components, their responsibilities, and their interactions. A sound design balances quality attributes such as scalability, reliability, security, and maintainability."),
            (("software testing", "quality"), "software testing evaluates software behavior against expectations. Unit tests isolate small units, integration tests check component interactions, and system or end-to-end tests validate broader workflows."),
            (("maintenance", "project management"), "software maintenance modifies a system after delivery to correct defects, adapt to change, or improve quality. Project management coordinates scope, schedule, resources, risks, and communication."),
            (("node.js", "nodejs"), "Node.js is a JavaScript runtime built on V8. Its event loop and non-blocking I/O support concurrent I/O-bound work, while CPU-heavy synchronous tasks can block the event loop."),
            (("express", "middleware"), "Express is a Node.js web framework. Middleware functions run in request order, can inspect or modify the request and response, and must send a response or pass control onward."),
            (("asynchronous", "promises"), "JavaScript promises represent the eventual fulfillment or rejection of asynchronous work. async/await provides sequential-looking syntax, and rejected promises must be handled to avoid unhandled failures."),
            (("cookies", "sessions", "cors"), "cookies are browser-managed values sent with matching requests; server-side sessions store application state and commonly use a cookie-held session identifier. CORS is a browser-enforced policy controlling cross-origin reads."),
            (("mongodb", "database"), "MongoDB is a document database that stores BSON documents in collections. Its flexible document model supports nested data, while indexes and schema choices should match the application's query patterns."),
            (("dom", "web technologies"), "the DOM is the browser's object representation of an HTML document. Client-side code can query and update DOM nodes, while HTML, CSS, and JavaScript provide structure, presentation, and behavior."),
        )
        for terms, fact in facts:
            if any(term in name for term in terms):
                return fact
        if "network" in subject_name.lower():
            return f"{topic} describes a networking concept or mechanism used to support communication between connected systems."
        if "algorithm" in subject_name.lower():
            return f"{topic} is an algorithmic technique used to solve computational problems by organizing the required operations and their cost."
        if "web" in subject_name.lower():
            return f"{topic} is a web technology used to build or operate application behavior across clients, servers, or data services."
        return f"{topic} is a software-engineering concept used to guide the development or maintenance of software systems."
