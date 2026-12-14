# SmartInterview – Agentic Adaptive Technical Interview System

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688)
![React](https://img.shields.io/badge/React-18.3-61DAFB)
![Vite](https://img.shields.io/badge/Vite-5.4-646CFF)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0%2B-red)
![LangGraph](https://img.shields.io/badge/LangGraph-0.2%2B-purple)
![FAISS](https://img.shields.io/badge/FAISS-CPU-orange)

SmartInterview is an AI-powered technical interview platform featuring multi-agent workflow orchestration, subject-partitioned Retrieval-Augmented Generation (RAG), adaptive questioning, rubric-driven answer evaluation, coding interview execution, and learner mastery tracking.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Problem Statement & Proposed Solution](#problem-statement--proposed-solution)
- [Key Features](#key-features)
- [Technology Stack](#technology-stack)
- [System Architecture Overview](#system-architecture-overview)
- [AI & RAG Pipeline](#ai--rag-pipeline)
- [Adaptive Interview Workflow](#adaptive-interview-workflow)
- [Quick Start (Windows)](#quick-start-windows)
- [Environment Configuration](#environment-configuration)
- [URLs & Integrated Mode](#urls--integrated-mode)
- [Database & Testing](#database--testing)
- [Security Considerations](#security-considerations)
- [Known Limitations & Future Enhancements](#known-limitations--future-enhancements)
- [Documentation Index](#documentation-index)

---

## Project Overview

SmartInterview simulates realistic technical interviews across core Computer Science subjects (such as DBMS, OS, CN, OOPS, DSA, DAA, and System Design) and candidate resumes. Rather than relying on static question banks or external generative LLM APIs by default, SmartInterview uses a deterministic, rubric-driven **6-agent LangGraph orchestration** paired with **subject-isolated FAISS vector indices** and **pretrained `all-MiniLM-L6-v2` (384-dimensional) embeddings**.

---

## Problem Statement & Proposed Solution

- **Problem**: Traditional mock interview platforms often ask static, non-adaptive questions, lack domain-grounded reference answers, provide opaque scoring, and require expensive external LLM APIs.
- **Proposed Solution**: SmartInterview combines:
  1. **Subject-Partitioned RAG**: Each subject maintains its own FAISS `IndexFlatIP` index built from syllabus PDFs, DOCX, TXT, and Markdown documents (with optional Tesseract OCR for scanned PDFs).
  2. **6-Agent Adaptive Orchestration**: LangGraph coordinates Profile, Knowledge, Question, Evaluation, Learner, and Adaptive Orchestrator agents.
  3. **Multi-Modal Interview Room**: Supports **Text**, **Voice** (Web Speech API + female browser TTS), and **Webcam** (PiP preview) modes, plus an integrated **Coding Interview** environment.

---

## Key Features

- **Conversational Technical Interviews**: Warm-up introduction turn followed by adaptive technical questions with source evidence references.
- **Multi-Modal Interaction**: Text editor, browser SpeechRecognition + SpeechSynthesis (female English voice), and optional candidate webcam PiP.
- **Coding Interview Workspace**: CodeMirror editor supporting Python, Java, and JavaScript with sandboxed execution (`python` via Docker when available, `javac`/`java` locally).
- **Transparent Rubric Evaluation**: Semantic similarity scoring, concept coverage, misconception detection, and benchmark reference answers.
- **5-Consecutive-Wrong-Answer Rule**: Prompts the candidate to continue practice or conclude the interview after 5 consecutive weak technical answers.
- **Learner Mastery & Recommendations**: Tracks per-topic mastery (`LearnerMastery`) and generates post-interview study recommendations and downloadable PDF reports (`reportlab`).
- **Admin & RBAC**: Role-based access control (`candidate`, `admin`), syllabus document upload/rebuild, and weak-topic analytics.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python 3.10+, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0+, SQLite |
| **Agent Orchestration** | LangGraph (`StateGraph`) |
| **RAG & Embeddings** | `sentence-transformers` (`all-MiniLM-L6-v2`, 384-dim, CPU), `faiss-cpu` (`IndexFlatIP`), `pymupdf`, `python-docx`, optional Tesseract OCR |
| **Auth & Security** | `bcrypt` (12 rounds), `pyjwt` (HS256), OTP email verification via SMTP |
| **Frontend** | React 18.3, Vite 5.4, Tailwind CSS 3.4, Lucide React, CodeMirror |
| **Testing** | `pytest` (backend), `node --test` (frontend voice/media/state) |

---

## System Architecture Overview

```mermaid
flowchart LR
    UI["React + Vite Frontend\n(localhost:5173)"] -->|REST / JSON + JWT| API["FastAPI Backend\n(127.0.0.1:8000)"]
    API --> Routers["Routers\n(auth, interview, coding, rag, admin, ...)"]
    Routers --> Agents["LangGraph 6-Agent Workflow"]
    Routers --> Services["Domain Services\n(evaluation, adaptive, code_exec, email)"]
    Agents --> RAG["Subject-Isolated FAISS + all-MiniLM-L6-v2"]
    Services --> DB[("SQLite Database\n(smartinterview.db)")]
    RAG --> KB["knowledge_base/ & data/faiss_indices/"]
```

---

## AI & RAG Pipeline

1. **Ingestion & Chunking**: Documents (`.pdf`, `.docx`, `.txt`, `.md`) are extracted (with Tesseract OCR fallback for scanned PDFs) and split into overlapping chunks (`app/rag/chunker.py`).
2. **Embedding**: Chunks are embedded locally on CPU using the pretrained **`all-MiniLM-L6-v2`** model (384-dimensional L2-normalized float32 vectors). *The model is used pretrained, not fine-tuned.*
3. **Subject-Isolated Indexing**: Vectors are stored per subject in FAISS `IndexFlatIP` indices for exact cosine similarity search.
4. **Evidence-Grounded Retrieval**: Questions and reference answers are grounded in retrieved chunks above `RAG_MIN_RELEVANCE_SCORE` (default `0.20`). External LLMs (`LLM_PROVIDER`) are optional and **not** required by default.

---

## Adaptive Interview Workflow

1. **Profile Agent** loads candidate profile, resume analysis, and baseline directives.
2. **Knowledge Agent** retrieves subject-isolated RAG chunks.
3. **Question Agent** formulates an adaptive question (or warm-up intro).
4. **Evaluation Agent** scores the candidate's answer against the reference snapshot and rubric.
5. **Learner Agent** updates per-topic mastery scores.
6. **Adaptive Orchestrator Agent** adjusts difficulty, checks the 5-consecutive-wrong-answer rule, and triggers recommendations upon completion.

---

## Quick Start (Windows)

### Easiest Method
Double-click `start.bat` in the project root. It launches:
- **FastAPI Backend** on `http://127.0.0.1:8000`
- **Vite React Frontend** on `http://localhost:5173`
- Opens `http://localhost:5173/` in your default browser.

### Manual Terminal Startup
```powershell
# Terminal 1: Backend
.\venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload --reload-dir app --reload-include main.py

# Terminal 2: Frontend
cd frontend
npm run dev
```

See [docs/INSTALLATION_GUIDE.md](docs/INSTALLATION_GUIDE.md) for full prerequisite and troubleshooting steps.

---

## Environment Configuration

Copy `.env.example` to `.env` and configure as needed:
- `SECRET_KEY`: JWT signing key (auto-generated to `.secret_key` in dev if omitted).
- `ACCESS_TOKEN_EXPIRE_MINUTES`: Token lifetime (default `1440`).
- `DATABASE_URL`: Defaults to `sqlite:///./smartinterview.db`.
- `RAG_MIN_RELEVANCE_SCORE`: Minimum cosine similarity for retrieved chunks (default `0.20`).
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_TLS`: Required for welcome and password-reset emails.
- `LLM_PROVIDER`: Defaults to `local` (no external LLM required).

---

## URLs & Integrated Mode

- **Frontend (Vite Dev Server)**: `http://localhost:5173/`
- **Backend API**: `http://127.0.0.1:8000`
- **Swagger UI**: `http://127.0.0.1:8000/docs`
- **ReDoc**: `http://127.0.0.1:8000/redoc`
- **Integrated Mode (Production Build served by FastAPI)**: `http://127.0.0.1:8000/` or `http://127.0.0.1:8000/ui`

---

## Database & Testing

- **Database**: SQLite (`smartinterview.db`) managed via SQLAlchemy 2.0+. See [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md).
- **Backend Tests**: `.\venv\Scripts\python.exe -m pytest`
- **Frontend Voice/Media/State Tests**: `cd frontend && npm run test:voice`
- **Frontend Production Build**: `cd frontend && npm run build`

See [docs/TESTING.md](docs/TESTING.md) for detailed test instructions.

---

## Security Considerations

- Passwords hashed with `bcrypt` (12 rounds).
- Stateless JWT authentication (`HS256`) via `pyjwt`.
- Document upload size, page count, and extension validation.
- Sandboxed code execution restrictions. See [docs/SECURITY.md](docs/SECURITY.md).

---

## Known Limitations & Future Enhancements

- Default question generation and evaluation are deterministic/rubric-driven without generative LLM inference unless an optional external LLM is configured.
- Java/JavaScript code execution in the coding module has local runtime dependencies.
- See [docs/FUTURE_ENHANCEMENTS.md](docs/FUTURE_ENHANCEMENTS.md) for planned improvements.

---

## Documentation Index

| Document | Description |
| :--- | :--- |
| [Project Overview](docs/PROJECT_OVERVIEW.md) | Goals, problem statement, scope, and capabilities |
| [System Architecture](docs/SYSTEM_ARCHITECTURE.md) | High-level architecture, frontend/backend layers, Mermaid diagrams |
| [Installation Guide](docs/INSTALLATION_GUIDE.md) | Step-by-step Windows PowerShell setup, OCR, and troubleshooting |
| [User Guide](docs/USER_GUIDE.md) | Walkthrough for candidates and admins |
| [API Documentation](docs/API_DOCUMENTATION.md) | Complete FastAPI router and endpoint reference |
| [Database Design](docs/DATABASE_DESIGN.md) | SQLAlchemy models and Entity-Relationship diagram |
| [AI & RAG Pipeline](docs/AI_AND_RAG_PIPELINE.md) | Chunking, `all-MiniLM-L6-v2`, FAISS indexing, and retrieval |
| [Adaptive Interview Engine](docs/ADAPTIVE_INTERVIEW_ENGINE.md) | 6-agent LangGraph orchestration, scoring, and mastery updates |
| [Testing Guide](docs/TESTING.md) | Backend `pytest` and frontend `node --test` instructions |
| [Security](docs/SECURITY.md) | Auth, JWT, upload validation, and code-execution sandboxing |
| [Future Enhancements](docs/FUTURE_ENHANCEMENTS.md) | Planned roadmap vs. implemented features |
