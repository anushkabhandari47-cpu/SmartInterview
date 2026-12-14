import random
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from main import app
from app.rag.retriever import MetadataAwareRetriever


client = TestClient(app)


@pytest.fixture
def auth_headers():
    email = f"phase4_{random.randint(100000, 999999)}@example.com"
    response = client.post(
        "/auth/register",
        json={"name": "Phase Four Candidate", "email": email, "password": "Password123!"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_interview_session_flow_and_question_types(monkeypatch, auth_headers):
    monkeypatch.setattr(
        MetadataAwareRetriever,
        "retrieve_context_string",
        lambda self, query, subject, top_k=3, topic=None: (
            f"--- [Reference 1] Source: internal | Topic: {topic or 'general'} (Similarity: 0.90) ---\n"
            "The OSI Reference Model organizes network communication into seven layers. TCP/IP Protocol Suite "
            "carries packets, UDP Protocol Datagrams carry payloads, and routing and forwarding choose paths. "
            "IP addressing and subnetting assign addresses. Flow control and sliding window manage transmission. "
            "Medium access control and CSMA/CD coordinate access. The data link layer detects errors. "
            "Connecting devices and topologies link network nodes. Application layer protocols exchange messages."
        ),
    )

    question_types = [
        "conceptual", "definition", "comparison", "application",
        "scenario", "reasoning", "debugging", "follow-up",
    ]
    for question_type in question_types:
        response = client.post(
            "/interviews",
            headers=auth_headers,
            json={
                "subject": "CN",
                "difficulty": "easy",
                "question_type": question_type,
                "total_questions": 2,
            },
        )
        assert response.status_code == 201, response.text
        payload = response.json()
        assert payload["question"]["question_type"] in {
            question_type, "conceptual", "definition", "reasoning", "application",
            "scenario", "follow-up",
        }
        assert payload["question"]["subject"] == "CN"
        question_words = set(payload["question"]["question_text"].casefold().split())
        assert all(
            word.casefold() in question_words
            for word in payload["question"]["topic"].split()
        )
        assert payload["session"]["status"] == "in_progress"
        assert payload["session"]["mode"] == "text"

    dynamic_response = client.post(
        "/interviews",
        headers=auth_headers,
        json={"subject": "CN", "total_questions": 2},
    )
    assert dynamic_response.status_code == 201, dynamic_response.text
    dynamic_payload = dynamic_response.json()
    session_id = dynamic_payload["session"]["id"]
    interaction_id = dynamic_payload["question"]["interaction_id"]
    assert dynamic_payload["question"]["difficulty"] == "beginner"

    answer_response = client.post(
        f"/interviews/{session_id}/interactions/{interaction_id}/answer",
        headers=auth_headers,
        json={"answer": "The OSI model separates networking responsibilities into layers.", "duration_seconds": 20},
    )
    assert answer_response.status_code == 204, answer_response.text

    next_response = client.post(f"/interviews/{session_id}/next", headers=auth_headers)
    assert next_response.status_code == 200, next_response.text
    assert next_response.json()["question_order"] == 2

    session_response = client.get(f"/interviews/{session_id}", headers=auth_headers)
    assert session_response.status_code == 200, session_response.text
    assert session_response.json()["answered_questions"] == 1


def test_interview_requires_authentication():
    response = client.post("/interviews", json={"subject": "CN"})
    assert response.status_code == 401


def test_voice_mode_persists_transcript_metadata_and_resumes(monkeypatch, auth_headers):
    monkeypatch.setattr(
        MetadataAwareRetriever,
        "retrieve_context_string",
        lambda self, query, subject, top_k=3, topic=None: (
            f"--- [Reference 1 | Subject: CN | Source: cn-notes.txt | Topic: {topic or 'OSI Reference Model'} ---\n"
            f"{topic or 'OSI Reference Model'}. The sender transmits frames. The receiver returns an "
            "acknowledgment. A sequence number identifies each frame, and the sliding window tracks outstanding frames."
        ),
    )
    started = client.post(
        "/interviews",
        headers=auth_headers,
        json={"subject": "CN", "mode": "voice", "include_intro": True, "total_questions": 2},
    )
    assert started.status_code == 201, started.text
    session_id = started.json()["session"]["id"]
    intro = started.json()["question"]
    assert started.json()["session"]["mode"] == "voice"

    resumed = client.get(f"/interviews/{session_id}", headers=auth_headers)
    assert resumed.status_code == 200
    assert resumed.json()["mode"] == "voice"
    assert resumed.json()["current_question"]["interaction_id"] == intro["interaction_id"]

    unconfirmed = client.post(
        f"/interviews/{session_id}/interactions/{intro['interaction_id']}/answer",
        headers=auth_headers,
        json={
            "answer": "possibly misheard transcript",
            "speech_metadata": {
                "transcription_confidence": 0.2,
                "clarification_required": True,
            },
        },
    )
    assert unconfirmed.status_code == 409
    untouched = client.get(f"/interviews/{session_id}", headers=auth_headers).json()
    assert untouched["interactions"][0]["candidate_answer"] is None

    answer = client.post(
        f"/interviews/{session_id}/interactions/{intro['interaction_id']}/answer",
        headers=auth_headers,
        json={
            "answer": "I work on backend systems and networking projects.",
            "duration_seconds": 8,
            "speech_metadata": {
                "transcription_confidence": 0.91,
                "clarification_required": False,
                "filler_markers": ["um"],
            },
        },
    )
    assert answer.status_code == 204
    resumed_after_answer = client.get(f"/interviews/{session_id}", headers=auth_headers).json()
    saved_intro = resumed_after_answer["interactions"][0]
    assert saved_intro["candidate_answer"] == "I work on backend systems and networking projects."
    assert saved_intro["transparent_rubric"]["voice_input"]["transcription_confidence"] == 0.91
    assert saved_intro["transparent_rubric"]["voice_input"]["pronunciation"] == "not_assessed_from_transcript"
    assert resumed_after_answer["status"] == "in_progress"

    technical_question = client.post(f"/interviews/{session_id}/next", headers=auth_headers)
    assert technical_question.status_code == 200
    technical = technical_question.json()
    technical_answer = client.post(
        f"/interviews/{session_id}/interactions/{technical['interaction_id']}/answer",
        headers=auth_headers,
        json={
            "answer": "The OSI model separates network communication into seven layers. Each layer has specific responsibilities, and protocols at adjacent layers provide services to one another.",
            "duration_seconds": 14,
            "speech_metadata": {
                "transcription_confidence": 0.88,
                "clarification_required": False,
                "filler_markers": [],
            },
        },
    )
    assert technical_answer.status_code == 204
    evaluation = client.get(
        f"/interviews/{session_id}/interactions/{technical['interaction_id']}/evaluation",
        headers=auth_headers,
    )
    assert evaluation.status_code == 200
    evaluation_data = evaluation.json()
    assert evaluation_data["transparent_rubric"]["voice_input"]["transcription_confidence"] == 0.88
    assert evaluation_data["transparent_rubric"]["voice_input"]["fluency"] == "transcript_proxy_only"
    assert "voice_input" not in evaluation_data["transparent_rubric"].get("scores", {})

    history = client.get("/interviews", headers=auth_headers).json()
    voice_history = next(item for item in history if item["id"] == session_id)
    assert voice_history["mode"] == "voice"
    assert voice_history["status"] == "in_progress"

    other_email = f"phase4_other_{random.randint(100000, 999999)}@example.com"
    other_user = client.post(
        "/auth/register",
        json={"name": "Other Candidate", "email": other_email, "password": "Password123!"},
    )
    assert other_user.status_code == 201
    other_headers = {"Authorization": f"Bearer {other_user.json()['access_token']}"}
    assert client.get(f"/interviews/{session_id}", headers=other_headers).status_code == 404