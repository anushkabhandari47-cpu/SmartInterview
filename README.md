# SmartInterview – Agentic Adaptive Technical Interview System

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688)
![React](https://img.shields.io/badge/React-18.3-61DAFB)
![Vite](https://img.shields.io/badge/Vite-5.4-646CFF)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0%2B-red)
![LangGraph](https://img.shields.io/badge/LangGraph-0.2%2B-purple)
![FAISS](https://img.shields.io/badge/FAISS-CPU-orange)
![Deployment](https://img.shields.io/badge/Deployment-Live-success)

**SmartInterview** is an AI-powered, agentic adaptive technical interview platform designed to simulate realistic technical interviews through intelligent question generation, evidence-grounded retrieval, rubric-driven answer evaluation, coding assessments, and personalized learning recommendations.

---

## 🚀 Live Demo

<pre>
Frontend Application:
https://smart-interview-two.vercel.app/

Backend API:
https://smartinterview-production-dbf3a5f4.up.railway.app/

Swagger API Documentation:
https://smartinterview-production-dbf3a5f4.up.railway.app/docs
</pre>

| Component | Platform | URL |
| :--- | :--- | :--- |
| Frontend | Vercel | [Open SmartInterview](https://smart-interview-two.vercel.app/) |
| Backend | Railway | [Backend API](https://smartinterview-production-dbf3a5f4.up.railway.app/) |
| API Documentation | FastAPI / Swagger | [Swagger UI](https://smartinterview-production-dbf3a5f4.up.railway.app/docs) |
| API Reference | FastAPI / ReDoc | [ReDoc](https://smartinterview-production-dbf3a5f4.up.railway.app/redoc) |

**Deployment Architecture:** React + Vite frontend hosted on Vercel and FastAPI backend deployed on Railway.

---

## 📑 Table of Contents

- [Project Overview](#project-overview)
- [Problem Statement and Proposed Solution](#problem-statement-and-proposed-solution)
- [Key Features](#key-features)
- [Technology Stack](#technology-stack)
- [System Architecture Overview](#system-architecture-overview)
- [AI and RAG Pipeline](#ai-and-rag-pipeline)
- [Adaptive Interview Workflow](#adaptive-interview-workflow)
- [Quick Start (Windows)](#quick-start-windows)
- [Environment Configuration](#environment-configuration)
- [URLs and Deployment](#urls-and-deployment)
- [Database and Testing](#database-and-testing)
- [Security Considerations](#security-considerations)
- [Known Limitations and Future Enhancements](#known-limitations-and-future-enhancements)
- [Documentation Index](#documentation-index)

---

## Project Overview

SmartInterview simulates realistic technical interviews across core Computer Science subjects such as:

- Database Management Systems (DBMS)
- Operating Systems (OS)
- Computer Networks (CN)
- Object-Oriented Programming (OOPS)
- Data Structures and Algorithms (DSA)
- Design and Analysis of Algorithms (DAA)
- System Design

The platform also supports candidate resume-based interview preparation.

Rather than relying exclusively on static question banks or external generative LLM APIs, SmartInterview combines a deterministic, rubric-driven **6-agent LangGraph orchestration workflow** with **subject-isolated FAISS vector indices** and pretrained `all-MiniLM-L6-v2` embeddings.

The system evaluates candidate responses using semantic similarity, concept coverage, reasoning, communication quality, and misconception detection.

---

## Problem Statement and Proposed Solution

### Problem

Traditional mock interview platforms often:

- Ask static, non-adaptive questions.
- Lack domain-grounded reference answers.
- Provide limited explanations for answer evaluation.
- Fail to adapt interview difficulty based on candidate performance.
- Require expensive external LLM APIs for intelligent interactions.

### Proposed Solution

SmartInterview addresses these challenges through:

1. **Subject-Partitioned RAG:** Each subject maintains its own FAISS `IndexFlatIP` index built from syllabus PDFs, DOCX, TXT, and Markdown documents, with optional Tesseract OCR for scanned PDFs.

2. **6-Agent Adaptive Orchestration:** LangGraph coordinates Profile, Knowledge, Question, Evaluation, Learner, and Adaptive Orchestrator agents.

3. **Multi-Modal Interview Room:** Supports text-based interviews, voice interaction through browser speech APIs, and webcam picture-in-picture preview.

4. **Evidence-Based Evaluation:** Candidate responses are evaluated against reference answers, retrieved knowledge, and structured assessment rubrics.

5. **Personalized Learning:** Tracks topic mastery and generates recommendations based on interview performance.

---

## Key Features

### 1. Conversational Technical Interviews

- Warm-up introduction followed by adaptive technical questions.
- Subject-specific technical interviews.
- Resume-based interview preparation.
- Evidence-grounded reference material.
- Dynamic interview difficulty adjustment.

### 2. Multi-Modal Interaction

- Text-based answer submission.
- Voice interaction using browser SpeechRecognition and SpeechSynthesis APIs.
- Female English browser text-to-speech voice where supported by the device.
- Optional webcam preview with picture-in-picture functionality.
- Automatic voice transcription.

### 3. Coding Interview Workspace

- Integrated CodeMirror code editor.
- Python, Java, and JavaScript support.
- Code execution and test-case evaluation.
- Coding submission history.
- Coding performance tracking.

### 4. Transparent Rubric Evaluation

Evaluates candidate responses through:

- Semantic similarity scoring.
- Concept coverage.
- Misconception detection.
- Reasoning assessment.
- Communication quality.
- Benchmark reference answers.

### 5. Adaptive Interview Intelligence

- Tracks candidate performance.
- Adjusts question difficulty.
- Identifies knowledge gaps.
- Detects weak answer patterns.
- Applies the five-consecutive-wrong-answer rule.
- Allows candidates to continue practicing or conclude the interview.

### 6. Learner Mastery and Recommendations

- Tracks per-topic mastery using `LearnerMastery`.
- Identifies weak technical areas.
- Generates personalized study recommendations.
- Provides post-interview performance reports.
- Supports downloadable PDF interview reports.

### 7. Admin Dashboard and RBAC

- Role-based access control for candidates and administrators.
- Syllabus document upload.
- Knowledge-base management.
- RAG index rebuilding.
- Weak-topic analytics.
- User and interview management.

### 8. Email Authentication

- Email verification through six-digit OTP.
- Registration verification.
- Welcome email after successful registration.
- Password-reset verification.
- Google Apps Script and GmailApp-based email delivery.

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| Backend | Python 3.10+, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0+ |
| Agent Orchestration | LangGraph, StateGraph |
| RAG and Embeddings | Sentence Transformers, `all-MiniLM-L6-v2`, FAISS CPU |
| Document Processing | PyMuPDF, python-docx, Tesseract OCR (optional) |
| Authentication | bcrypt, PyJWT, HS256, JWT authentication |
| Email Delivery | Google Apps Script, GmailApp |
| Frontend | React 18.3, Vite 5.4, Tailwind CSS 3.4 |
| UI Components | Lucide React, CodeMirror |
| Voice and Media | Web Speech API, SpeechRecognition, SpeechSynthesis, WebRTC browser media APIs |
| Database | SQLAlchemy, SQLite (local development configuration) |
| Testing | pytest, Node.js test runner |
| Frontend Hosting | Vercel |
| Backend Hosting | Railway |
| API Documentation | FastAPI Swagger UI, ReDoc |

---

## System Architecture Overview

SmartInterview follows a modular frontend-backend architecture with an agentic interview workflow and subject-isolated knowledge retrieval.

### Production Architecture

```mermaid
flowchart LR
    User["Candidate / Admin"]
    UI["React + Vite Frontend<br/>Vercel"]
    API["FastAPI Backend<br/>Railway"]
    Auth["Authentication<br/>JWT + OTP"]
    Routers["API Routers<br/>Auth, Interview, Coding, RAG, Admin"]
    Agents["LangGraph<br/>6-Agent Workflow"]
    Services["Domain Services<br/>Evaluation, Adaptive, Coding"]
    RAG["FAISS + MiniLM<br/>Knowledge Retrieval"]
    DB[("Database<br/>SQLAlchemy")]
    KB["Knowledge Base<br/>Subject Documents"]
    Email["Google Apps Script<br/>GmailApp"]

    User --> UI
    UI -->|REST API / JSON / JWT| API
    API --> Auth
    API --> Routers
    Routers --> Agents
    Routers --> Services
    Agents --> RAG
    Services --> DB
    RAG --> KB
    Auth --> Email
```

### Local Development Architecture

```mermaid
flowchart LR
    UI["React + Vite<br/>localhost:5173"]
    API["FastAPI<br/>127.0.0.1:8000"]
    Agents["LangGraph Agents"]
    RAG["FAISS Knowledge Retrieval"]
    DB[("SQLite Database")]

    UI --> API
    API --> Agents
    API --> RAG
    API --> DB
```

---

## AI and RAG Pipeline

SmartInterview uses a Retrieval-Augmented Generation (RAG) pipeline to retrieve relevant technical knowledge and ground interview questions and evaluations in reference material.

### 1. Document Ingestion and Chunking

Supported document formats:

- PDF
- DOCX
- TXT
- Markdown

Documents are extracted and split into overlapping chunks using the document-processing pipeline in `app/rag/chunker.py`.

Optional Tesseract OCR supports scanned PDF documents.

### 2. Embedding Generation

- Uses pretrained `all-MiniLM-L6-v2`.
- Produces 384-dimensional embeddings.
- Runs locally on CPU.
- Uses L2-normalized float32 vectors.
- The pretrained model is used without fine-tuning.

### 3. Subject-Isolated Indexing

- Maintains separate knowledge indices for individual subjects.
- Uses FAISS `IndexFlatIP`.
- Enables efficient similarity-based retrieval.
- Prevents unnecessary mixing of unrelated subject knowledge.

### 4. Evidence-Grounded Retrieval

- Retrieves relevant knowledge chunks.
- Uses `RAG_MIN_RELEVANCE_SCORE` to control relevance filtering.
- Supplies retrieved evidence to the interview and evaluation workflow.
- Supports optional external LLM configurations through `LLM_PROVIDER`.

External generative LLM inference is not required by default.

---

## Adaptive Interview Workflow

SmartInterview uses a 6-agent LangGraph workflow.

### Agent Responsibilities

1. **Profile Agent:** Loads candidate information, resume analysis, and baseline interview directives.

2. **Knowledge Agent:** Retrieves relevant subject-specific information from FAISS indices.

3. **Question Agent:** Generates appropriate interview questions based on the candidate's profile and knowledge context.

4. **Evaluation Agent:** Evaluates candidate responses against reference answers and structured rubrics.

5. **Learner Agent:** Updates topic-level mastery scores and tracks candidate learning progress.

6. **Adaptive Orchestrator Agent:** Coordinates the workflow, adjusts question difficulty, checks consecutive weak-answer patterns, and triggers recommendations.

### Adaptive Interview Cycle

```mermaid
flowchart TD
    A["Candidate Profile"] --> B["Knowledge Retrieval"]
    B --> C["Question Generation"]
    C --> D["Candidate Answer"]
    D --> E["Rubric-Based Evaluation"]
    E --> F["Learner Mastery Update"]
    F --> G{"Five Consecutive Weak Answers?"}
    G -->|Yes| H["Offer Interview Conclusion"]
    G -->|No| I["Adjust Difficulty"]
    I --> C
    H --> J["Interview Report and Recommendations"]
```

---

## Quick Start (Windows)

### Prerequisites

Install the following:

- Python 3.10 or higher.
- Node.js and npm.
- Git.
- A code editor such as Visual Studio Code.

### Easiest Method

Double-click `start.bat` in the project root.

It launches:

- FastAPI backend on `http://127.0.0.1:8000`.
- React frontend on `http://localhost:5173`.
- Opens the frontend in your default browser.

### Manual Terminal Startup

**Terminal 1 – Backend**

```powershell
.\venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload --reload-dir app --reload-include main.py
```

**Terminal 2 – Frontend**

```powershell
cd frontend
npm install
npm run dev
```

Open:

```text
http://localhost:5173/
```

For complete installation instructions, see [docs/INSTALLATION_GUIDE.md](docs/INSTALLATION_GUIDE.md).

---

## Environment Configuration

Create a local `.env` file using `.env.example` as a reference.

Configure the required variables according to your development environment.

### Application Configuration

| Variable | Description |
| :--- | :--- |
| `SECRET_KEY` | JWT signing key |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Authentication token lifetime |
| `DATABASE_URL` | Database connection string |
| `FRONTEND_URL` | Frontend application URL |
| `RAG_MIN_RELEVANCE_SCORE` | Minimum retrieval similarity threshold |
| `LLM_PROVIDER` | Optional LLM provider configuration |

### Email Configuration

| Variable | Description |
| :--- | :--- |
| `GMAIL_SCRIPT_URL` | Google Apps Script Web App endpoint |
| `GMAIL_SCRIPT_SECRET` | Secret used to authenticate email requests |

Email delivery is implemented through Google Apps Script using GmailApp.

**Security:** Never commit `.env`, passwords, JWT secrets, Gmail credentials, or `GMAIL_SCRIPT_SECRET` to GitHub.

For production deployment, configure environment variables through the hosting platform's secure variable settings.

---

## URLs and Deployment

SmartInterview is deployed using Vercel and Railway.

### Production Environment

| Service | URL |
| :--- | :--- |
| Live Frontend | https://smart-interview-two.vercel.app/ |
| Backend API | https://smartinterview-production-dbf3a5f4.up.railway.app/ |
| Swagger Documentation | https://smartinterview-production-dbf3a5f4.up.railway.app/docs |
| ReDoc Documentation | https://smartinterview-production-dbf3a5f4.up.railway.app/redoc |

### Local Development Environment

| Service | Local URL |
| :--- | :--- |
| Frontend | http://localhost:5173/ |
| Backend API | http://127.0.0.1:8000/ |
| Swagger UI | http://127.0.0.1:8000/docs |
| ReDoc | http://127.0.0.1:8000/redoc |

### Deployment Platforms

- **Frontend:** Deployed using Vercel.
- **Backend:** Deployed using Railway.
- **Email Service:** Google Apps Script with GmailApp.
- **API Documentation:** Automatically generated through FastAPI.

---

## Database and Testing

### Database

SmartInterview uses SQLAlchemy 2.0+ for database operations.

The local development configuration uses SQLite.

See [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) for database models and Entity-Relationship details.

### Backend Tests

Run:

```powershell
.\venv\Scripts\python.exe -m pytest
```

### Frontend Voice, Media, and State Tests

Run:

```powershell
cd frontend
npm run test:voice
```

### Frontend Production Build

Run:

```powershell
cd frontend
npm run build
```

For detailed testing instructions, see [docs/TESTING.md](docs/TESTING.md).

---

## Security Considerations

SmartInterview incorporates the following security measures:

- Password hashing using bcrypt.
- Stateless JWT authentication using HS256.
- Role-based access control for candidates and administrators.
- Email verification through time-limited OTP codes.
- Password-reset verification.
- Document upload size, page-count, and extension validation.
- Restricted code-execution capabilities.
- Environment-based configuration for sensitive values.
- Protected email-service requests using a shared secret.

See [docs/SECURITY.md](docs/SECURITY.md) for additional security details.

---

## Known Limitations and Future Enhancements

- Default question generation and evaluation are deterministic and rubric-driven without generative LLM inference unless an optional external LLM is configured.
- Java and JavaScript code execution depends on the availability of the required runtimes.
- Browser speech recognition and speech synthesis depend on browser and device support.
- Webcam functionality requires browser camera permissions.
- Further improvements can include expanded coding evaluation, richer analytics, and additional adaptive learning capabilities.

See [docs/FUTURE_ENHANCEMENTS.md](docs/FUTURE_ENHANCEMENTS.md) for the planned roadmap.

---

## Documentation Index

| Document | Description |
| :--- | :--- |
| [Project Overview](docs/PROJECT_OVERVIEW.md) | Goals, problem statement, scope, and capabilities |
| [System Architecture](docs/SYSTEM_ARCHITECTURE.md) | High-level architecture, frontend/backend layers, and Mermaid diagrams |
| [Installation Guide](docs/INSTALLATION_GUIDE.md) | Windows PowerShell setup, OCR, and troubleshooting |
| [User Guide](docs/USER_GUIDE.md) | Candidate and administrator walkthrough |
| [API Documentation](docs/API_DOCUMENTATION.md) | FastAPI routers and endpoint reference |
| [Database Design](docs/DATABASE_DESIGN.md) | SQLAlchemy models and Entity-Relationship diagram |
| [AI and RAG Pipeline](docs/AI_AND_RAG_PIPELINE.md) | Chunking, embeddings, FAISS indexing, and retrieval |
| [Adaptive Interview Engine](docs/ADAPTIVE_INTERVIEW_ENGINE.md) | 6-agent LangGraph orchestration, scoring, and mastery updates |
| [Testing Guide](docs/TESTING.md) | Backend pytest and frontend testing instructions |
| [Security](docs/SECURITY.md) | Authentication, JWT, upload validation, and code-execution security |
| [Future Enhancements](docs/FUTURE_ENHANCEMENTS.md) | Planned roadmap and improvements |

---

## Project Links

- **Live Application:** https://smart-interview-two.vercel.app/
- **GitHub Repository:** https://github.com/anushkabhandari47-cpu/SmartInterview
- **Backend API:** https://smartinterview-production-dbf3a5f4.up.railway.app/
- **Swagger API Documentation:** https://smartinterview-production-dbf3a5f4.up.railway.app/docs

---

**SmartInterview – Making Technical Interview Preparation Intelligent, Adaptive, and Accessible.**
