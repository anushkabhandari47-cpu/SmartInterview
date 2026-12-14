import os
import urllib.request
import urllib.error
import json
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from app.routers.auth import get_current_user

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
except Exception:
    pass

router = APIRouter(prefix="/interviews", tags=["tavus"])

DEFAULT_PAL_ID = "p6fd0692a5c5"
DEFAULT_FACE_ID = "rc8992fe8e8e"


class TavusSessionRequest(BaseModel):
    subject: Optional[str] = None
    target_role: Optional[str] = None
    interview_mode: Optional[str] = None
    first_question: Optional[str] = None
    candidate_name: Optional[str] = None


class TavusEndRequest(BaseModel):
    conversation_id: str


@router.post("/{session_id}/tavus-session")
def create_tavus_session(
    session_id: int,
    body: Optional[TavusSessionRequest] = None,
    current_user=Depends(get_current_user),
):
    """
    Create a secure server-side Tavus CVI conversation session for Ava.
    Uses TAVUS_API_KEY, TAVUS_PAL_ID (fallback TAVUS_PERSONA_ID),
    and TAVUS_FACE_ID (fallback TAVUS_REPLICA_ID).
    """
    api_key = os.getenv("TAVUS_API_KEY", "").strip()
    pal_id = (
        os.getenv("TAVUS_PAL_ID", "").strip()
        or os.getenv("TAVUS_PERSONA_ID", "").strip()
        or DEFAULT_PAL_ID
    )
    face_id = (
        os.getenv("TAVUS_FACE_ID", "").strip()
        or os.getenv("TAVUS_REPLICA_ID", "").strip()
        or DEFAULT_FACE_ID
    )

    if not api_key:
        return {
            "configured": False,
            "conversation_url": None,
            "conversation_id": None,
            "reason": "Tavus CVI credentials missing: set TAVUS_API_KEY in backend environment.",
        }

    subject = (body.subject if body and body.subject else "Technical Interview").strip()
    role = (body.target_role if body and body.target_role else "Software Engineer").strip()
    mode = (body.interview_mode if body and body.interview_mode else "conversational").strip()
    candidate = (body.candidate_name if body and body.candidate_name else "Candidate").strip()
    first_q = (body.first_question if body and body.first_question else "").strip()

    context_parts = [
        f"You are Ava, the official AI technical interviewer for SmartInterview (session {session_id}).",
        f"Candidate: {candidate}. Target role: {role}. Subject: {subject}. Mode: {mode}.",
        "Personality: Professional, warm, friendly, confident, attentive, and encouraging without giving away answers.",
        "Never act as a receptionist, customer-support agent, or tutor, and never mention Tavus, PAL, or backend prompts.",
        "Warm-up sequence: (1) Greet and ask how they are doing; (2) Ask for a brief introduction and technical background; (3) Ask what area of technology or CS they enjoyed exploring recently; (4) Transition naturally into the technical interview.",
        "Technical sequence: Ask the exact SmartInterview-selected question, wait patiently for the candidate to finish speaking, acknowledge naturally, and never invent or skip questions.",
    ]
    if first_q:
        context_parts.append(f"First SmartInterview technical question (ask after warm-up): {first_q}")

    greeting = "Hello! Welcome to your SmartInterview technical interview. I'm Ava, and I'll be conducting your interview today. Before we begin, let's get comfortable. How are you doing today?"

    payload = {
        "replica_id": face_id,
        "persona_id": pal_id,
        "conversation_name": f"SmartInterview Session {session_id}",
        "conversational_context": " ".join(context_parts),
        "custom_greeting": greeting,
        "properties": {
            "max_call_duration": 1800,
            "participant_left_timeout": 120,
        },
    }

    req = urllib.request.Request(
        "https://tavusapi.com/v2/conversations",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return {
                "configured": True,
                "conversation_url": data.get("conversation_url"),
                "conversation_id": data.get("conversation_id"),
            }
    except urllib.error.HTTPError as e:
        error_detail = ""
        try:
            error_body = json.loads(e.read().decode("utf-8"))
            error_detail = error_body.get("message") or str(error_body)
        except Exception:
            pass
        reason_msg = f"Tavus API error ({e.code}): {error_detail}" if error_detail else f"Tavus API error ({e.code}): unable to start CVI session."
        return {
            "configured": False,
            "conversation_url": None,
            "conversation_id": None,
            "reason": reason_msg,
        }
    except Exception as e:
        return {
            "configured": False,
            "conversation_url": None,
            "conversation_id": None,
            "reason": f"Tavus connection error: {str(e)}",
        }


@router.post("/{session_id}/tavus-end")
def end_tavus_session(
    session_id: int,
    body: TavusEndRequest,
    current_user=Depends(get_current_user),
):
    """End an active Tavus CVI conversation when the interview session ends."""
    api_key = os.getenv("TAVUS_API_KEY", "").strip()
    if not api_key or not body.conversation_id:
        return {"ended": False}

    req = urllib.request.Request(
        f"https://tavusapi.com/v2/conversations/{body.conversation_id}/end",
        data=b"{}",
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8):
            return {"ended": True}
    except Exception:
        return {"ended": False}
