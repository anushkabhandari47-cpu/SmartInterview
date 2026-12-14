import re
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from app.rag.embeddings import EmbeddingService


class AnswerEvaluationService:
    """
    Phase 5: Answer Evaluation Service
    
    Evaluates candidate answers against questions, reference answers, and internal knowledge contexts.
    Produces:
    - Semantic similarity score (0-100) using local all-MiniLM-L6-v2 embeddings.
    - Concept coverage score (0-100) and concept breakdown.
    - Misconception analysis and penalties.
    - Clarity and structural score (0-100).
    - Transparent rubric breakdown and constructive feedback.
    """

    # Domain-specific misconception rules: (trigger_regex, misconception_description, penalty)
    MISCONCEPTION_RULES: List[Tuple[re.Pattern, str, float]] = [
        # Computer Networks
        (
            re.compile(r"\b(?:tcp\s+is\s+connectionless|tcp\s+(?:does\s+not|doesn't)\s+guarantee\s+delivery|tcp\s+is\s+unreliable)\b", re.IGNORECASE),
            "Incorrectly stated that TCP is connectionless or unreliable; TCP provides reliable, connection-oriented byte streams.",
            20.0
        ),
        (
            re.compile(r"\b(?:udp\s+is\s+connection[\s-]oriented|udp\s+guarantees\s+(?:delivery|order)|udp\s+provides\s+flow\s+control)\b", re.IGNORECASE),
            "Incorrectly claimed UDP is connection-oriented or guarantees delivery; UDP is a connectionless, best-effort datagram protocol.",
            20.0
        ),
        (
            re.compile(r"\b(?:osi\s+(?:has|model\s+has)\s+(?:4|5)\s+layers|tcp/ip\s+(?:has|model\s+has)\s+7\s+layers)\b", re.IGNORECASE),
            "Confused layer counts between OSI (7 layers) and TCP/IP (4 or 5 layers) architectural models.",
            15.0
        ),
        (
            re.compile(r"\b(?:mac\s+address\s+is\s+(?:network|layer\s*3)|ip\s+address\s+is\s+(?:data\s*link|layer\s*2))\b", re.IGNORECASE),
            "Confused MAC addressing (Layer 2 Data Link) with IP addressing (Layer 3 Network).",
            15.0
        ),
        (
            re.compile(r"\b(?:http\s+is\s+stateful|http\s+maintains\s+state\s+by\s+default)\b", re.IGNORECASE),
            "Incorrectly stated HTTP is stateful; HTTP is a stateless protocol by default (state requires cookies/sessions).",
            15.0
        ),
        # Data Structures & Algorithms
        (
            re.compile(r"\b(?:binary\s+search\s+(?:is|takes)\s+o\(n\)|binary\s+search\s+on\s+unsorted)\b", re.IGNORECASE),
            "Incorrectly stated binary search runtime is O(N) or operates on unsorted data; binary search requires sorted input and runs in O(log N).",
            20.0
        ),
        (
            re.compile(r"\b(?:quicksort\s+worst[\s-]case\s+(?:is\s+)?o\(n\s*log\s*n\))\b", re.IGNORECASE),
            "Incorrectly claimed QuickSort worst-case time complexity is O(N log N); without randomized pivot it degrades to O(N^2).",
            15.0
        ),
        (
            re.compile(r"\b(?:stack\s+is\s+fifo|queue\s+is\s+lifo)\b", re.IGNORECASE),
            "Inverted fundamental queue/stack operations; Stack is LIFO (Last In First Out), Queue is FIFO (First In First Out).",
            20.0
        ),
        (
            re.compile(r"\b(?:dijkstra\s+(?:handles|works\s+with)\s+negative\s+(?:edge|weights|cycles))\b", re.IGNORECASE),
            "Incorrectly claimed Dijkstra's algorithm works with negative edge weights; Bellman-Ford or SPFA is required.",
            15.0
        ),
        # Web Technologies & Software Engineering
        (
            re.compile(r"\b(?:rest\s+must\s+(?:use|be)\s+xml|rest\s+only\s+supports\s+get)\b", re.IGNORECASE),
            "Confused REST constraints; REST is format-agnostic (commonly JSON) and utilizes multiple standard HTTP verbs.",
            15.0
        ),
        (
            re.compile(r"\b(?:unit\s+tests\s+test\s+(?:entire\s+systems|the\s+database|end\s+to\s+end))\b", re.IGNORECASE),
            "Confused unit testing with integration or end-to-end testing; unit tests isolate individual functions or classes in isolation.",
            15.0
        ),
        (
            re.compile(r"\b(?:agile\s+(?:prohibits|forbids|has\s+no)\s+documentation)\b", re.IGNORECASE),
            "Misconstrued Agile principles; Agile values working software over comprehensive documentation, but does not forbid documentation.",
            15.0
        ),
    ]

    _embedding_cache: Dict[str, np.ndarray] = {}

    def __init__(self):
        self.embedding_service = EmbeddingService.get_instance()

    def _get_embedding(self, text: str) -> np.ndarray:
        clean = (text or "").strip()
        if not clean:
            return np.zeros(EmbeddingService.EMBEDDING_DIM, dtype=np.float32)
        if clean in self._embedding_cache:
            return self._embedding_cache[clean]
        vec = self.embedding_service.embed_text(clean)
        if len(self._embedding_cache) < 2000:
            self._embedding_cache[clean] = vec
        return vec

    def calculate_semantic_similarity(self, candidate_answer: str, reference_text: str, ans_vec: Optional[np.ndarray] = None) -> float:
        """
        Computes cosine similarity between candidate answer and reference knowledge context.
        Scales and returns score in range [0.0, 100.0].
        """
        if not candidate_answer or len(candidate_answer.strip().split()) < 2:
            return 0.0

        if ans_vec is None:
            ans_vec = self._get_embedding(candidate_answer)
        ref_vec = self._get_embedding(reference_text)

        ans_norm = float(np.linalg.norm(ans_vec))
        ref_norm = float(np.linalg.norm(ref_vec))
        if ans_norm == 0.0 or ref_norm == 0.0:
            return 0.0

        raw_sim = float(np.dot(ans_vec, ref_vec) / (ans_norm * ref_norm))
        raw_sim = float(np.clip(raw_sim, -1.0, 1.0))
        if raw_sim <= 0.25:
            return 0.0

        scaled = (raw_sim - 0.25) / (0.90 - 0.25) * 100.0
        return float(np.clip(scaled, 0.0, 100.0))

    def evaluate_concepts(self, candidate_answer: str, expected_concepts: List[str], ans_vec: Optional[np.ndarray] = None) -> Tuple[float, List[Dict[str, Any]]]:
        """
        Evaluates coverage of expected concepts/keywords in the candidate answer.
        Returns:
            concept_score (0.0 - 100.0)
            breakdown list: [{"concept": str, "covered": bool, "confidence": float}]
        """
        if not expected_concepts:
            return 85.0, []

        lower_answer = candidate_answer.lower()
        if ans_vec is None and candidate_answer:
            ans_vec = self._get_embedding(candidate_answer)

        # Pre-batch any missing concept embeddings
        needed_texts = [
            c.strip() for c in expected_concepts
            if c.strip() and c.strip() not in self._embedding_cache
        ]
        if needed_texts:
            vecs = self.embedding_service.embed_texts(needed_texts)
            for t, v in zip(needed_texts, vecs):
                if len(self._embedding_cache) < 2000:
                    self._embedding_cache[t] = v

        breakdown = []
        covered_count = 0.0

        for concept in expected_concepts:
            c_clean = concept.strip()
            c_lower = c_clean.lower()
            if not c_clean:
                continue

            # 1. Exact or substring match
            is_exact = c_lower in lower_answer
            
            # 2. Token overlap match
            concept_tokens = set(re.findall(r"\w+", c_lower))
            answer_tokens = set(re.findall(r"\w+", lower_answer))
            token_overlap = len(concept_tokens & answer_tokens) / max(len(concept_tokens), 1)

            # 3. Semantic similarity fallback
            sem_sim = 0.0
            if ans_vec is not None and not is_exact and token_overlap < 0.5:
                concept_vec = self._get_embedding(c_clean)
                sem_sim = max(0.0, float(np.dot(ans_vec, concept_vec)))

            # Decision logic
            if is_exact:
                covered = True
                confidence = 1.0
            elif token_overlap >= 0.6:
                covered = True
                confidence = round(token_overlap, 2)
            elif sem_sim >= 0.65:
                covered = True
                confidence = round(sem_sim, 2)
            else:
                covered = False
                confidence = round(max(token_overlap, sem_sim), 2)

            if covered:
                covered_count += confidence

            breakdown.append({
                "concept": c_clean,
                "covered": covered,
                "confidence": confidence,
            })

        total_valid = len(breakdown)
        score = (covered_count / total_valid * 100.0) if total_valid > 0 else 100.0
        return float(np.clip(score, 0.0, 100.0)), breakdown

    def detect_misconceptions(self, candidate_answer: str) -> Tuple[float, List[str]]:
        """
        Detects common technical misconceptions in the candidate's answer.
        Returns:
            penalty (float, 0.0 - 40.0)
            misconceptions_found (list of explanations)
        """
        if not candidate_answer:
            return 0.0, []

        misconceptions = []
        total_penalty = 0.0

        for pattern, desc, penalty in self.MISCONCEPTION_RULES:
            if pattern.search(candidate_answer):
                misconceptions.append(desc)
                total_penalty += penalty

        # Cap penalty at 40 points
        return min(total_penalty, 40.0), misconceptions

    def evaluate_clarity(self, candidate_answer: str) -> Tuple[float, List[str]]:
        """
        Evaluates answer structural clarity, reasoning keywords, and depth.
        """
        words = candidate_answer.strip().split()
        word_count = len(words)

        strengths = []
        clarity_score = 50.0

        if word_count < 5:
            return 10.0, ["Answer is excessively brief; lacking explanation."]
        elif word_count < 15:
            clarity_score = 45.0
        elif word_count < 40:
            clarity_score = 70.0
            strengths.append("Concise and directly addressed the question.")
        else:
            clarity_score = 85.0
            strengths.append("Detailed response with thorough elaboration.")

        # Check for reasoning connective words
        reasoning_words = ["because", "therefore", "in contrast", "for example", "specifically", "ensures", "whereas"]
        found_reasoning = [rw for rw in reasoning_words if rw in candidate_answer.lower()]
        if found_reasoning:
            clarity_score = min(100.0, clarity_score + 15.0)
            strengths.append(f"Demonstrated reasoned thinking using connectors ({', '.join(found_reasoning[:2])}).")

        return float(np.clip(clarity_score, 0.0, 100.0)), strengths

    def generate_feedback(
        self,
        overall_score: float,
        concept_breakdown: List[Dict[str, Any]],
        misconceptions: List[str],
        strengths: List[str],
        topic: str,
    ) -> Tuple[str, List[str]]:
        """
        Synthesizes transparent constructive feedback and targeted areas for improvement.
        """
        missing_concepts = [c["concept"] for c in concept_breakdown if not c["covered"]]
        covered_concepts = [c["concept"] for c in concept_breakdown if c["covered"]]

        improvement_areas = []
        for mc in missing_concepts:
            improvement_areas.append(f"Incorporate '{mc}' to demonstrate comprehensive topic mastery.")
        for misc in misconceptions:
            improvement_areas.append(f"Correction required: {misc}")

        feedback_parts = []
        if overall_score >= 80.0:
            feedback_parts.append(f"Strong response demonstrating solid mastery of {topic}.")
        elif overall_score >= 60.0:
            feedback_parts.append(f"Good foundational answer on {topic}, with room for greater technical precision.")
        elif overall_score >= 40.0:
            feedback_parts.append(f"Partial understanding shown for {topic}. Key technical aspects were missed.")
        else:
            feedback_parts.append(f"Incomplete or inaccurate explanation of {topic}.")

        if covered_concepts:
            feedback_parts.append(f"Covered concepts: {', '.join(covered_concepts)}.")
        if missing_concepts:
            feedback_parts.append(f"Missing core concepts: {', '.join(missing_concepts)}.")
        if misconceptions:
            feedback_parts.append(f"Identified misconceptions: {' '.join(misconceptions)}")

        return " ".join(feedback_parts), improvement_areas

    def evaluate_answer(
        self,
        candidate_answer: str,
        question_text: str,
        reference_answer: str,
        expected_concepts: Optional[List[str]] = None,
        topic: str = "General",
    ) -> Dict[str, Any]:
        """
        Full Phase 5 evaluation pipeline:
        Calculates semantic similarity, concept coverage, misconceptions, clarity,
        combines them into an overall score and generates a transparent rubric.
        """
        expected_concepts = expected_concepts or []
        answer_clean = (candidate_answer or "").strip()
        normalized_answer = re.sub(r"[\s.!?,;:]+$", "", answer_clean.lower()).strip()

        # Common skip / non-answer / ignorance phrases
        skip_phrases = {
            "i don't know", "i dont know", "i don't know anything about this topic",
            "i do not know anything about this topic", "no idea", "skip", "idk", "pass",
            "not sure", "na", "n/a", "none", "dont know", "don't know", "nothing",
        }
        if not answer_clean or normalized_answer in skip_phrases or len(answer_clean.split()) < 2:
            return {
                "overall_score": 0.0,
                "semantic_score": 0.0,
                "concept_score": 0.0,
                "misconception_penalty": 0.0,
                "clarity_score": 0.0,
                "feedback": "No valid technical answer provided. Please provide a relevant explanation to receive credit.",
                "transparent_rubric": {
                    "scores": {
                        "overall": 0.0,
                        "semantic": 0.0,
                        "concept": 0.0,
                        "clarity": 0.0,
                        "misconception_penalty": 0.0,
                    },
                    "concept_breakdown": [{"concept": c, "covered": False, "confidence": 0.0} for c in expected_concepts],
                    "misconceptions": [],
                    "strengths": [],
                    "improvement_areas": [f"Review core fundamentals and key principles of {topic}."],
                }
            }

        # Pre-compute answer embedding once for both semantic similarity and concept fallback
        ans_vec = self._get_embedding(answer_clean)

        # 1. Semantic Similarity
        semantic_score = self.calculate_semantic_similarity(answer_clean, reference_answer or question_text, ans_vec=ans_vec)

        # 2. Concept Coverage
        concept_score, concept_breakdown = self.evaluate_concepts(answer_clean, expected_concepts, ans_vec=ans_vec)

        # 3. Misconceptions
        misconception_penalty, misconceptions = self.detect_misconceptions(answer_clean)

        # 4. Clarity & Reasoning
        clarity_score, strengths = self.evaluate_clarity(answer_clean)

        # Strict Zero Handling: If concept coverage is 0 and semantic similarity is very low (< 35.0),
        # the candidate's answer is completely wrong or off-topic.
        # Everything must be 0.0, not 2% or 4%!
        if semantic_score < 10.0:
            concept_score = 0.0
            concept_breakdown = [
                {**item, "covered": False, "confidence": 0.0}
                for item in concept_breakdown
            ]
        if semantic_score < 15.0:
            semantic_score = 0.0
            if concept_score == 0.0:
                clarity_score = 0.0
                strengths = []

        # Semantic relevance is the primary signal. Exact keywords and a long answer cannot
        # compensate for a response that does not mean the same thing as the reference.
        raw_overall = (
            0.55 * semantic_score
            + 0.30 * concept_score
            + 0.15 * clarity_score
            - misconception_penalty
        )
        overall_score = float(np.clip(round(raw_overall, 1), 0.0, 100.0))
        if semantic_score < 15.0:
            overall_score = min(overall_score, 15.0)
        elif semantic_score < 30.0:
            overall_score = min(overall_score, 30.0)
        if misconceptions:
            overall_score = min(overall_score, 50.0)

        # 6. Feedback & Improvement Areas
        feedback_text, improvement_areas = self.generate_feedback(
            overall_score, concept_breakdown, misconceptions, strengths, topic
        )
        if semantic_score < 15.0:
            feedback_text += " The response does not semantically address the reference answer."

        rubric = {
            "scores": {
                "overall": overall_score,
                "semantic": round(semantic_score, 1),
                "concept": round(concept_score, 1),
                "clarity": round(clarity_score, 1),
                "misconception_penalty": round(misconception_penalty, 1),
            },
            "concept_breakdown": concept_breakdown,
            "misconceptions": misconceptions,
            "strengths": strengths,
            "improvement_areas": improvement_areas,
        }

        return {
            "overall_score": overall_score,
            "semantic_score": round(semantic_score, 1),
            "concept_score": round(concept_score, 1),
            "misconception_penalty": round(misconception_penalty, 1),
            "clarity_score": round(clarity_score, 1),
            "feedback": feedback_text,
            "transparent_rubric": rubric,
        }
