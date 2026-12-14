# System Architecture

## 1. High-Level Architecture

SmartInterview follows a decoupled client-server architecture with an optional integrated production mode where FastAPI serves the built Vite bundle.

```mermaid
flowchart TB
    subgraph Client["Frontend (React 18 + Vite + Tailwind)"]
        AuthUI["Auth & OTP Views"]
        DashUI["Dashboard, Mastery, History, Reports"]
        RoomUI["Conversational Interview Room\n(Text / Voice / Webcam PiP)"]
        CodeUI["Coding Interview Editor\n(CodeMirror)"]
        AdminUI["Admin & RAG Management"]
    end

    subgraph Backend["Backend (FastAPI + Uvicorn)"]
        Routers["API Routers (/api/*)"]
        Security["JWT + bcrypt + RBAC"]
        LangGraph["LangGraph 6-Agent Orchestrator"]
        Services["Evaluation, Adaptive, Code Exec, Email, PDF"]
        RAG["RAG Pipeline\n(Chunker + all-MiniLM-L6-v2 + FAISS)"]
    end

    subgraph Storage["Persistence"]
        SQLite[("SQLite\n(smartinterview.db)")]
        FAISSFiles["data/faiss_indices/"]
        KB["knowledge_base/"]
    end

    Client -->|HTTP/JSON + Bearer JWT| Routers
    Routers --> Security
    Routers --> LangGraph
    Routers --> Services
    LangGraph --> RAG
    Services --> SQLite
    RAG --> FAISSFiles
    RAG --> KB
```

## 2. Backend Layers

- **Routers (`app/routers/`)**: HTTP endpoints for `auth`, `interview`, `coding`, `learner`, `profile`, `rag`, `recommendation`, `admin`, `system`, and `tavus`.
- **Agents (`app/agents/`)**: LangGraph `StateGraph` (`graph.py`) coordinating 6 logical agents.
- **RAG (`app/rag/`)**: Document ingestion (`ingester.py`), chunking (`chunker.py`), CPU embeddings (`embeddings.py`), FAISS vector store (`vector_store.py`), and retrieval (`retriever.py`).
- **Services (`app/services/`)**: Business logic for evaluation, adaptive engine, code execution, email delivery, resume parsing, and recommendations.
- **Models & Schemas (`app/models/`, `app/schemas/`)**: SQLAlchemy ORM models and Pydantic request/response schemas.

## 3. Frontend Architecture

- **Entry & Routing**: `frontend/src/App.jsx` manages authentication state, navigation, and view switching.
- **Interview Room**: `ConversationalInterviewView.jsx`, `InterviewerAvatar.jsx`, `VoiceInterviewControls.jsx`, `voiceInterview.js`, `videoMedia.js`.
- **Coding Workspace**: `CodingInterviewSection.jsx`, `CodingEditor.jsx`.
- **API Client**: `frontend/src/api.js` handles REST calls with JWT Bearer headers.
