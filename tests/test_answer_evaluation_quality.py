import numpy as np
import pytest

from app.services.evaluation_service import AnswerEvaluationService


REFERENCE = (
    "TCP establishes a connection through a three-way handshake. The client sends SYN, "
    "the server responds with SYN-ACK, and the client sends ACK. This exchange supports "
    "reliable delivery and coordinates sequence numbers."
)
CONCEPTS = ["TCP", "three-way handshake", "SYN", "SYN-ACK", "ACK", "reliable delivery", "sequence numbers"]

ANSWERS = {
    "correct": (
        "TCP establishes a connection through a three-way handshake: the client sends SYN, "
        "the server returns SYN-ACK, and the client replies with ACK. This supports reliable "
        "delivery and coordinates sequence numbers."
    ),
    "paraphrased": (
        "TCP opens a connection in three steps. The client starts with SYN, the server answers "
        "with SYN-ACK, and the client confirms with ACK, supporting reliable delivery and "
        "coordinated sequence numbers."
    ),
    "partial": "TCP starts with SYN, receives SYN-ACK, and replies with ACK.",
    "incorrect": "An application opens a connection by writing a file to disk.",
    "random_keyword": (
        "TCP bananas purple furniture whispering clouds calendar bicycle lantern meadow copper "
        "violin ocean kettle window amber pillow marble."
    ),
    "irrelevant": "I enjoy hiking through forests and cooking dinner with friends.",
    "contradictory": (
        "TCP is connectionless and does not guarantee delivery. SYN and ACK are unnecessary "
        "because the protocol never establishes a connection."
    ),
}


class ControlledEmbeddingService:
    """Deterministic cosine signals keep score-pipeline tests independent of model downloads."""

    def embed_text(self, text):
        lower = text.casefold()
        if text == REFERENCE or text in {ANSWERS["correct"], ANSWERS["paraphrased"]}:
            similarity = 0.96 if text != ANSWERS["paraphrased"] else 0.88
        elif text == ANSWERS["partial"]:
            similarity = 0.56
        elif text == ANSWERS["contradictory"]:
            similarity = 0.82
        else:
            similarity = 0.0
        return np.array([similarity, np.sqrt(max(0.0, 1.0 - similarity**2))], dtype=np.float32)

    def embed_texts(self, texts):
        return np.zeros((len(texts), 2), dtype=np.float32)


@pytest.fixture
def evaluator(monkeypatch):
    monkeypatch.setattr(AnswerEvaluationService, "_embedding_cache", {})
    service = AnswerEvaluationService()
    service.embedding_service = ControlledEmbeddingService()
    return service


def evaluate(evaluator, answer):
    return evaluator.evaluate_answer(
        candidate_answer=answer,
        question_text="Explain how TCP establishes a reliable connection.",
        reference_answer=REFERENCE,
        expected_concepts=CONCEPTS,
        topic="TCP connection establishment",
    )


def test_correct_answer_receives_high_score(evaluator):
    result = evaluate(evaluator, ANSWERS["correct"])

    assert result["overall_score"] >= 75
    assert result["semantic_score"] >= 75


def test_technically_correct_paraphrase_receives_high_score(evaluator):
    result = evaluate(evaluator, ANSWERS["paraphrased"])

    assert result["overall_score"] >= 70
    assert result["semantic_score"] >= 70


def test_incomplete_answer_receives_partial_score(evaluator):
    result = evaluate(evaluator, ANSWERS["partial"])

    assert 35 <= result["overall_score"] < 75
    assert "reliable delivery" in result["feedback"]
    assert "sequence numbers" in result["feedback"]


@pytest.mark.parametrize("answer_key", ["incorrect", "random_keyword", "irrelevant"])
def test_incorrect_irrelevant_and_random_keyword_answers_score_low(evaluator, answer_key):
    result = evaluate(evaluator, ANSWERS[answer_key])

    assert result["overall_score"] < 20
    assert result["semantic_score"] == 0
    assert "semantically address" in result["feedback"]


def test_contradictory_answer_is_detected_and_capped(evaluator):
    result = evaluate(evaluator, ANSWERS["contradictory"])

    assert result["misconception_penalty"] > 0
    assert result["overall_score"] <= 50
    assert result["transparent_rubric"]["misconceptions"]
    assert "Correction required" in " ".join(result["transparent_rubric"]["improvement_areas"])


def test_empty_answer_receives_zero_and_actionable_feedback(evaluator):
    result = evaluate(evaluator, "")

    assert result["overall_score"] == 0
    assert result["semantic_score"] == 0
    assert "No valid technical answer" in result["feedback"]
