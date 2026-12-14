import numpy as np
import pytest

from app.agents.question_agent import QuestionAgent
from app.rag.retriever import MetadataAwareRetriever
from app.services.adaptive_engine import AdaptiveInterviewEngine
from app.services.question_quality import QuestionQualityError, validate_question


CONTEXT = (
    "--- [Reference 1 | Subject: VXQ | Source: notes.txt | Source ID: 44 | Chunk: 0 | Topic: Lumen Drift] ---\n"
    "Lumen Drift tracks spectral movement across a copper prism every twelve seconds. "
    "The HelioGate module resets its sensor when drift exceeds 0.8 millilux."
)


def test_quality_checks_reject_broken_irrelevant_and_duplicate_questions():
    assert validate_question("The HelioGate module resets its sensor.", "Lumen Drift", CONTEXT, "beginner")
    assert validate_question("How does chloroplast respiration affect pollen growth in spring?", "Lumen Drift", CONTEXT, "beginner")
    good = "What role does HelioGate play in Lumen Drift, and what outcome does the source associate with it?"
    assert "source material" in " ".join(validate_question(good, "Lumen Drift", CONTEXT, "beginner"))
    assert "duplicates" in " ".join(validate_question(good, "Lumen Drift", CONTEXT, "beginner", [good]))


def test_question_agent_uses_source_concepts_and_rejects_insufficient_context():
    question = QuestionAgent().formulate_question(
        "conceptual", "Lumen Drift", "Virellium Atelier", context=CONTEXT,
        subject_code="vxq", difficulty="beginner",
    )
    assert "HelioGate" in question["question_text"]
    assert question["question_text"].endswith("?")
    assert "HelioGate" in question["reference_answer"]

    with pytest.raises(QuestionQualityError, match="No relevant source material"):
        QuestionAgent().formulate_question("conceptual", "Lumen Drift", "Virellium", context=" ")

    easier = QuestionAgent().formulate_question(
        "conceptual", "Lumen Drift", "Virellium Atelier", context=CONTEXT,
        subject_code="vxq", difficulty="easy",
    )
    harder = QuestionAgent().formulate_question(
        "conceptual", "Lumen Drift", "Virellium Atelier", context=CONTEXT,
        subject_code="vxq", difficulty="hard",
    )
    assert easier["difficulty"] == "easy" and harder["difficulty"] == "hard"
    assert easier["question_text"] != harder["question_text"]


def test_standalone_question_agent_is_source_grounded_without_subject_code():
    question = QuestionAgent().formulate_question(
        "conceptual", "TCP Three-Way Handshake", "Computer Networks",
        context="TCP establishes a connection through a three-way handshake.",
        difficulty="beginner",
    )

    assert "TCP" in question["question_text"]
    assert "three-way handshake" in question["question_text"].casefold()
    assert not validate_question(
        question["question_text"], "TCP Three-Way Handshake",
        "TCP establishes a connection through a three-way handshake.", "beginner"
    )


def test_count_question_uses_a_source_supported_topic_relation():
    context = "The OSI model has seven layers: Physical to Application."
    question = QuestionAgent().formulate_question(
        "conceptual",
        "OSI Model",
        "Computer Networks",
        context=context,
        difficulty="beginner",
    )

    assert "how many layers" in question["question_text"].casefold()
    assert validate_question(question["question_text"], "OSI Model", context, "beginner") == []


def test_source_sentence_openers_are_not_mistaken_for_named_concepts():
    context = (
        "--- [Reference 1 | Subject: RDF | Source: flow-control.txt | Source ID: 1 | Chunk: 0 | "
        "Topic: Flow Control] ---\n"
        "Unit-II\nFLOW CONTROL\nFlow control is a set of procedures that tells the sender how much data it can "
        "transmit before it must wait for an acknowledgment from the receiver."
    )
    question = QuestionAgent().formulate_question(
        "conceptual", "Flow Control", "Reliable Data Flow", context=context,
        subject_code="rdf", difficulty="beginner",
    )

    assert "Incoming" not in question["question_text"]
    assert "sender" in question["question_text"].casefold()
    assert not validate_question(question["question_text"], "Flow Control", context, "beginner")


@pytest.mark.parametrize(
    "question",
    [
        "What does the source state about flow control?",
        "How does the document describe the sender's role?",
        "Which source details mention the receiver's buffer?",
        "Which words appear in the notes about acknowledgments?",
    ],
)
def test_quality_rejects_document_referencing_questions(question):
    assert validate_question(question, "Flow Control", CONTEXT, "beginner")


def test_quality_accepts_natural_grounded_technical_interview_question():
    context = (
        "--- [Reference 1 | Subject: RDF | Source: CN UNIT-2 NOTES.docx | Chunk: 1000000 | "
        "Topic: Flow Control] ---\n"
        "Flow control tells the sender how much data it can transmit before it must wait for an "
        "acknowledgment from the receiver. The flow of data must not overwhelm the receiver."
    )
    question = "Why does the sender wait for an acknowledgment before transmitting data in Flow Control?"

    assert validate_question(question, "Flow Control", context, "medium") == []


@pytest.mark.parametrize(
    "question",
    [
        "How do receiver waits for an acknowledgment in Flow Control?",
        "How does a station monitors incoming frames in Flow Control?",
        "What does CRC The last field contain?",
    ],
)
def test_quality_rejects_malformed_grammar_and_mixed_heading(question):
    context = (
        "--- [Reference 1 | Subject: RDF | Source: CN UNIT-2 NOTES.docx | Chunk: 1000000 | "
        "Topic: Flow Control] ---\n"
        "Flow Control explains how the receiver waits for an acknowledgment. A station monitors "
        "incoming frames. CRC is the last field and contains the frame check sequence."
    )

    assert validate_question(question, "Flow Control", context, "beginner")


@pytest.mark.parametrize(
    ("context", "topic", "expected_question"),
    [
        (
            "--- [Reference 1 | Subject: RDF | Source: notes.txt | Chunk: 2 | Topic: Flow Control] ---\n"
            "Flow control tells the sender how much data it can transmit before it must wait for an "
            "acknowledgment from the receiver.",
            "Flow Control",
            "Why does the sender wait for an acknowledgment before transmitting data in Flow Control?",
        ),
        (
            "--- [Reference 1 | Subject: RDF | Source: notes.txt | Chunk: 3 | Topic: Flow Control] ---\n"
            "A station monitors incoming frames in the flow-control process.",
            "Flow Control",
            "How does a station monitor incoming frames in the flow-control process?",
        ),
        (
            "--- [Reference 1 | Subject: RDF | Source: notes.txt | Chunk: 4 | Topic: CRC] ---\n"
            "CRC The last field contains the frame check sequence.",
            "CRC",
            "What does the last field contain?",
        ),
    ],
)
def test_generation_normalizes_source_verb_and_heading(context, topic, expected_question):
    question = QuestionAgent().formulate_question(
        "conceptual",
        topic,
        "Reliable Data Flow",
        context=context,
        subject_code="rdf",
        difficulty="beginner",
    )

    assert question["question_text"] == expected_question
    assert question["question_type"] == "conceptual"
    assert validate_question(
        question["question_text"], topic, context, "beginner"
    ) == []


def test_question_agent_reports_the_actual_type_of_a_fallback_question(monkeypatch):
    monkeypatch.setattr(
        AdaptiveInterviewEngine,
        "generate_question_prompt",
        lambda **kwargs: "What does a graph contain?",
    )
    context = (
        "--- [Reference 1 | Subject: DAA | Source: algorithms.txt | Chunk: 7 | "
        "Topic: Graph Algorithms] ---\n"
        "A graph contains vertices and edges."
    )

    question = QuestionAgent().formulate_question(
        "comparison",
        "Graph Algorithms",
        "Design and Analysis of Algorithms",
        context=context,
        difficulty="medium",
    )

    assert question["question_text"] == "What does a graph contain?"
    assert question["question_type"] == "definition"


def test_quality_rejects_reworded_repeat_of_the_same_concept():
    context = (
        "--- [Reference 1 | Subject: DAA | Source: algorithms.txt | Chunk: 7 | "
        "Topic: Dynamic Programming] ---\n"
        "Memoization stores results in a table so repeated subproblems can reuse them."
    )
    previous = "What does memoization store?"
    repeated = "How does memoization store results in a table?"

    assert "duplicates" in " ".join(
        validate_question(repeated, "Dynamic Programming", context, "medium", [previous])
    )


def test_source_action_questions_keep_the_supported_operation_and_object():
    context = (
        "--- [Reference 1 | Subject: CN | Source: network-notes.txt | Chunk: 12 | "
        "Topic: OSI Reference Model] ---\n"
        "The OSI Reference Model organizes network communication into seven layers."
    )
    question = QuestionAgent().formulate_question(
        "conceptual", "OSI Reference Model", "Computer Networks",
        context=context, difficulty="beginner",
    )

    assert question["question_text"].endswith("?")
    assert "OSI Reference Model" in question["question_text"]
    assert "organize" in question["question_text"]
    assert "seven layers" in question["question_text"]
    assert validate_question(
        question["question_text"], "OSI Reference Model", context, "beginner"
    ) == []


def test_question_agent_retains_retrieval_citations():
    context = (
        "--- [Reference 1 | Subject: RDF | Source: CN UNIT-2 NOTES.docx | Source ID: 44 | "
        "Chunk: 44000007 | Topic: Flow Control | Unit: 2 | Score: 0.864200 | "
        "Heading: Flow Control ---\n"
        "Flow control tells the sender how much data it can transmit before it must wait for an "
        "acknowledgment from the receiver."
    )
    question = QuestionAgent().formulate_question(
        "conceptual",
        "Flow Control",
        "Reliable Data Flow",
        context=context,
        subject_code="rdf",
        subject_id=9,
        difficulty="beginner",
    )

    reference = question["source_references"][0]
    assert reference == {
        "subject_id": 9,
        "subject": "RDF",
        "source_filename": "CN UNIT-2 NOTES.docx",
        "document_id": 44,
        "source_id": 44,
        "topic": "Flow Control",
        "unit_number": 2,
        "chunk_id": 44000007,
        "supporting_passage": (
            "Flow control tells the sender how much data it can transmit before it must wait for an "
            "acknowledgment from the receiver."
        ),
        "retrieval_score": pytest.approx(0.8642),
    }


def test_generator_asks_a_new_direct_question_without_repeating_topic_metadata():
    topic = "Asymptotic Complexity Recurrences"
    context = (
        f"--- [Reference 1 | Subject: DAA | Source: algorithms.txt | Chunk: 7 | Topic: {topic} ---\n"
        f"{topic}. Memoization stores results in a table. Complexity measures computation. "
        "A graph contains vertices, edges, weights, and paths."
    )
    previous_questions = [
        "What does memoization store in Asymptotic Complexity Recurrences?",
        "How does complexity measure computation?",
        "How does a heap store priorities in Asymptotic Complexity Recurrences?",
    ]

    question = QuestionAgent().formulate_question(
        "conceptual",
        topic,
        "Design and Analysis of Algorithms",
        context=context,
        difficulty="beginner",
        previous_questions=previous_questions,
    )

    assert question["question_text"] == "What does a graph contain?"
    assert validate_question(
        question["question_text"], topic, context, "beginner", previous_questions
    ) == []


def test_source_grounded_generation_selects_a_new_supported_concept_for_follow_up():
    context = (
        "--- [Reference 1 | Subject: RDF | Source: flow-control.txt | Source ID: 1 | Chunk: 0 | "
        "Topic: Flow Control] ---\n"
        "Unit-II\nFLOW CONTROL\nFlow control is a set of procedures that tells the sender how much data it can "
        "transmit before it must wait for an acknowledgment from the receiver."
    )
    agent = QuestionAgent()
    first = agent.formulate_question(
        "conceptual", "Flow Control", "Reliable Data Flow", context=context,
        subject_code="rdf", difficulty="beginner",
    )
    second = agent.formulate_question(
        "follow-up", "Flow Control", "Reliable Data Flow", context=context,
        subject_code="rdf", difficulty="beginner",
        is_follow_up=True, previous_questions=[first["question_text"]],
    )

    assert first["question_text"] != second["question_text"]
    assert not validate_question(second["question_text"], "Flow Control", context, "beginner", [first["question_text"]])


def test_retriever_applies_configurable_relevance_cutoff_and_keeps_citations(monkeypatch):
    class FakeEmbedder:
        def embed_text(self, _text):
            return np.ones(384, dtype=np.float32)

    class FakeStore:
        def search(self, **_kwargs):
            return [
                {"score": 0.19, "content": "weak", "topic": "Topic"},
                {
                    "score": 0.72, "content": "grounded source content", "topic": "Topic",
                    "subject": "VXQ", "source": "notes.txt", "source_id": 44,
                    "document_id": 44, "chunk_id": 7,
                },
            ]

    monkeypatch.setenv("RAG_MIN_RELEVANCE_SCORE", "0.25")
    retriever = MetadataAwareRetriever(vector_store=FakeStore())
    results = retriever.retrieve("query", "vxq")
    assert [item["score"] for item in results] == [0.72]
    context = retriever.retrieve_context_string("query", "vxq")
    assert "Source: notes.txt" in context
    assert "Source ID: 44" in context
    assert "Chunk: 7" in context


def test_pdf_docx_and_txt_extraction_preserve_headings_and_reject_unreadable_files(tmp_path):
    import pymupdf
    from docx import Document
    from app.rag.ingester import DocumentTextExtractionError, KnowledgeIngester
    from app.rag.vector_store import SubjectVectorStore

    ingester = KnowledgeIngester(db=None, vector_store=SubjectVectorStore(tmp_path / "indexes"))
    docx_path = tmp_path / "notes.docx"
    docx = Document()
    docx.add_heading("Signal Routing", level=1)
    docx.add_paragraph("The Amber Relay forwards each signed packet to the regional hub.")
    docx.save(docx_path)
    docx_text = ingester.extract_file_content(docx_path)
    assert "Signal Routing" in docx_text and "Amber Relay" in docx_text

    pdf_path = tmp_path / "notes.pdf"
    pdf = pymupdf.open()
    pdf.new_page().insert_text((72, 72), "Signal Routing\nThe Amber Relay forwards each signed packet to the regional hub.")
    pdf.save(pdf_path)
    pdf.close()
    pdf_text = ingester.extract_file_content(pdf_path)
    assert "Signal Routing" in pdf_text and "Amber Relay" in pdf_text
    assert KnowledgeIngester._remove_repeated_pdf_noise([
        "Institute Header\nRouting Basics\nPage no: 1\nThe first packet is forwarded by the relay.",
        "Institute Header\nFailure Recovery\nPage no: 2\nThe relay retries a packet after a timeout.",
    ]) == [
        "Routing Basics\nThe first packet is forwarded by the relay.",
        "Failure Recovery\nThe relay retries a packet after a timeout.",
    ]

    empty_pdf = tmp_path / "empty.pdf"
    empty = pymupdf.open()
    empty.new_page()
    empty.save(empty_pdf)
    empty.close()
    with pytest.raises(DocumentTextExtractionError, match="empty or contains no extractable text"):
        ingester.extract_file_content(empty_pdf)


def test_unknown_subject_chunking_uses_section_heading_not_unit_label():
    from app.rag.chunker import SemanticChunker

    chunks = SemanticChunker().chunk_document(
        "Unit-II\nFLOW CONTROL\nFlow control regulates how much data a sender transmits "
        "before waiting for receiver acknowledgment.",
        subject_code="RDF",
        source_name="flow-control.txt",
    )

    assert chunks
    assert chunks[0]["topic"] == "Flow Control"
    assert chunks[0]["metadata"]["heading"] == "Flow Control"
    assert SemanticChunker().detect_topic("Therefore need a half-duplex link.", "RDF") == "RDF General"


def test_context_topic_metadata_is_trimmed_to_terms_present_in_source():
    from types import SimpleNamespace
    from app.services.interview_service import InterviewService

    topic = InterviewService._topic_from_context(
        SimpleNamespace(code="DAA"),
        "--- [Reference 1 | Topic: Algorithm Analysis & Design] ---\n"
        "Algorithm analysis compares the number of steps used by each method.",
        "Algorithm Analysis & Design",
    )

    assert topic == "Algorithm Analysis"


def test_faiss_partitions_prevent_cross_subject_retrieval(tmp_path):
    from app.rag.vector_store import SubjectVectorStore

    store = SubjectVectorStore(tmp_path / "indexes")
    first = np.zeros((1, 384), dtype=np.float32)
    first[0, 0] = 1.0
    second = np.zeros((1, 384), dtype=np.float32)
    second[0, 1] = 1.0
    store.add_chunks("vxq", first, [{
        "chunk_index": 0, "content": "Saffron window timing", "topic": "Scheduler",
        "metadata": {"document_id": 41, "source_id": 41, "source": "vxq.txt"},
    }])
    store.add_chunks("bio", second, [{
        "chunk_index": 0, "content": "Chloroplast respiration", "topic": "Biology",
        "metadata": {"document_id": 72, "source_id": 72, "source": "bio.txt"},
    }])

    retrieved = store.search("vxq", first[0], top_k=3)
    assert [item["content"] for item in retrieved] == ["Saffron window timing"]
    assert retrieved[0]["chunk_id"] == 41_000_000
