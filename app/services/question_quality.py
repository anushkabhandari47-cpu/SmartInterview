import re
from difflib import SequenceMatcher
from typing import Iterable, List
from fastapi import HTTPException


class QuestionQualityError(HTTPException):
    """Raised when no source-grounded, readable interview question can be formed."""

    def __init__(self, detail: str):
        super().__init__(status_code=409, detail=detail)


_STOP_WORDS = set("""a an the and or but if then than to of in on at by for from with within without
is are was were be been being do does did can could should would will may might what which
who whom where when why how according source material uploaded describe described describes
exact condition conditions trigger triggers action actions act acts follows specify specifies under
state states role outcome associated associate play plays use uses used using work works work
process system method result produce produced affect effect explain explaination detail further
does not it its this that these those their they them your you candidate selected topic question
interview technical concept conceptually does according does over as into about up down each
one two first second specific key main basic primary standard actual mention mentions details
information provide provides relate must more available nearly reaches approaching until again much many
after immediately next support before wait need absent long have has level approach""".split())

_BANNED_DOCUMENT_REFERENCES = re.compile(
    r"\b(?:the\s+)?(?:source|document|notes?|material|passage)\b",
    re.IGNORECASE,
)

_QUESTION_FRAMING_WORDS = set("""explain explanation role purpose function problem prevent preventable
regulate regulation difference differences differ compared comparison distinguish distinguished include includes practices level
describe discuss tell state identify list outline mention details information provide provided
understand consider suppose imagine scenario happen happens occurs occur explain why explain how
does do did is are was were be been being what which who whom where when why how if in and or
can could should would will may might to of on at by for from with within without the a an
their its it this that these those your you candidate each before after until once""".split())

_TECHNICAL_ACTION_WORDS = set("""assign carry choose call coordinate define detect deliver exchange filter
identify include label link limit manage measure organize record return send store tell track trigger
use transfer transmit wait""".split())

_SUBJECT_VERB_MISMATCHES = (
    re.compile(
        r"\bhow\s+do\s+(?:(?:a|an|the)\s+)?"
        r"(?:receiver|sender|station|protocol|module|device|client|server)\s+"
        r"[a-z][a-z'-]*(?:s|es|ies)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bhow\s+does\s+(?:(?:a|an|the)\s+)?"
        r"[a-z][a-z'-]*\s+[a-z][a-z'-]*(?:s|es|ies)\b",
        re.IGNORECASE,
    ),
)


def _words(value: str) -> List[str]:
    normalized = re.sub(r"\b([a-z0-9]+)'s\b", r"\1", (value or "").casefold())
    return re.findall(r"[a-z0-9]+", normalized)


def _context_text(context: str) -> str:
    return " ".join(
        line.strip()
        for line in (context or "").splitlines()
        if line.strip() and not line.strip().startswith("--- [Reference")
    )


def _has_word(words: set[str], candidate: str) -> bool:
    if candidate in words:
        return True
    def stems(word: str) -> set[str]:
        values = {word}
        if word.endswith("ing") and len(word) > 6:
            base = word[:-3]
            values.add(base[:-1] if len(base) > 2 and base[-1] == base[-2] else base)
            if base.endswith("v"):
                values.add(base + "e")
        elif word.endswith("ed") and len(word) > 5:
            base = word[:-2]
            values.add(base)
            values.add(base + "e")
        elif word.endswith("s") and len(word) > 4 and not word.endswith(("ss", "us", "is")):
            values.add(word[:-1])
        return values

    candidate_stems = stems(candidate)
    return any(
        candidate_stems & stems(word)
        or (
            len(candidate) >= 5
            and (word.startswith(candidate) or candidate.startswith(word))
        )
        for word in words
    )


def question_content_terms(question: str, topic: str = "") -> List[str]:
    topic_words = set(_words(topic))
    words = [
        word for word in _words(question)
        if word not in _STOP_WORDS and word not in topic_words
    ]
    return [
        word[:-1] if len(word) > 4 and word.endswith("s") and not word.endswith(("ss", "us", "is")) else word
        for word in words
    ]


def is_duplicate_question(
    question: str,
    previous_questions: Iterable[str] = (),
    topic: str = "",
) -> bool:
    normalized_words = question_content_terms(question, topic)
    normalized = " ".join(normalized_words)
    for previous in previous_questions:
        prior = " ".join(question_content_terms(previous, topic))
        if not prior:
            continue
        overlap = len(set(normalized.split()) & set(prior.split())) / max(
            1, len(set(normalized.split()) | set(prior.split()))
        )
        normalized_set = set(normalized.split())
        prior_set = set(prior.split())
        if (
            normalized == prior
            or overlap >= 0.78
            or SequenceMatcher(None, normalized, prior).ratio() >= 0.86
            or (
                min(len(normalized_set), len(prior_set)) >= 2
                and (normalized_set.issubset(prior_set) or prior_set.issubset(normalized_set))
            )
        ):
            return True
    return False


def validate_question(
    question: str,
    topic: str,
    context: str,
    difficulty: str,
    previous_questions: Iterable[str] = (),
) -> List[str]:
    """Reject document-reading prompts and require a clear, specific, source-supported interview question."""
    errors: List[str] = []
    candidate = re.sub(r"\s+", " ", (question or "")).strip()
    if len(candidate.split()) < 5 or len(candidate.split()) > 36:
        errors.append("Question length is outside the readable interview range")
    if not candidate.endswith("?") or candidate.count("?") != 1:
        errors.append("Question must be one complete interrogative sentence")
    if not re.match(r"^(?:what|which|who|when|where|why|how|if|in|at|according|explain|describe|compare|given)\b", candidate, re.I):
        errors.append("Question does not start with a clear question or instruction")
    if _BANNED_DOCUMENT_REFERENCES.search(candidate):
        errors.append("Question refers to the source material instead of testing technical understanding")
    if any(pattern.search(candidate) for pattern in _SUBJECT_VERB_MISMATCHES):
        errors.append("Question has incorrect subject-verb agreement")
    if re.search(
        r"\b(?:does|do)\s+(?:the|a|an)\s+(?:contain|include|mean|work|do|provide|store|send|use)\b",
        candidate,
        re.I,
    ):
        errors.append("Question is missing a subject after its article")
    if re.search(
        r"\b(?i:do|does)\s+[A-Z][A-Z0-9/-]{1,8}\s+(?:The|A|An)\s+[a-z]",
        candidate,
    ):
        errors.append("Question contains a source heading mixed into its subject")
    if re.search(r"\b(?:which|what)\s+(?:words?|details?|information|parts?)\b.*\b(?:appear|mention|state|provide)\b", candidate, re.I):
        errors.append("Question asks the candidate to locate wording rather than explain a technical concept")
    if re.search(r"\b(?:and then|and also)\s+(?:explain|describe|compare|identify|discuss|state)\b", candidate, re.I):
        errors.append("Question contains more than one central task")
    if re.search(r"^(?:what|which|who|where|when|why|how)\s+(?:is|are|does|do|did)\s+(?:it|this|that|they|these|those)\s+(?:mean|do|work)\??$", candidate, re.I):
        errors.append("Question is too vague to assess a specific technical concept")
    if re.search(r"[\ufffd\uf000-\uf8ff]{2,}|--- \[Reference|\b\S+\.(?:pdf|docx|txt|md)\b", candidate, re.I):
        errors.append("Question contains extraction or source-citation artifacts")

    source_words = set(_words(_context_text(context)))
    topic_words = {word for word in _words(topic) if word not in _STOP_WORDS}
    if not source_words:
        errors.append("No retrieved source text is available")
    if not topic_words or not any(_has_word(source_words, word) for word in topic_words):
        errors.append("Selected topic is not supported by the retrieved text")

    question_words = [word for word in _words(candidate) if word not in _STOP_WORDS]
    topic_overlap = {word for word in question_words if any(_has_word(topic_words, word) or _has_word({word}, topic_word) for topic_word in topic_words)}
    source_overlap = {word for word in question_words if _has_word(source_words, word)}
    normalized_topic = " ".join(_words(topic))
    topic_reference_match = any(
        " ".join(_words(match.group(1))) == normalized_topic
        for match in re.finditer(r"\bTopic:\s*([^|\]\n]+)", context or "", re.IGNORECASE)
    )
    question_concepts = {
        word for word in question_words
        if word not in _QUESTION_FRAMING_WORDS
        and (
            word in _TECHNICAL_ACTION_WORDS
            or not any(_has_word(topic_words, word) or _has_word({word}, topic_word) for topic_word in topic_words)
        )
    }
    if not question_concepts:
        errors.append("Question is too vague to test a specific source-supported concept")
    if not topic_overlap and not topic_reference_match:
        errors.append("Question does not address the selected topic")
    if not source_overlap or not any(_has_word(source_words, word) for word in question_concepts):
        errors.append("Question has no specific concept grounded in the retrieved source")
    unsupported = [word for word in question_words if not _has_word(source_words, word)]
    if unsupported:
        errors.append("Question includes terms not supported by the retrieved source: " + ", ".join(unsupported[:5]))

    if is_duplicate_question(candidate, previous_questions, topic):
        errors.append("Question duplicates an earlier interview question")

    # Adaptive difficulty is preserved, but a prompt cannot ask for more than its source can support.
    if difficulty.casefold() not in {"beginner", "easy", "medium", "hard"}:
        errors.append("Question difficulty is invalid")
    return errors
