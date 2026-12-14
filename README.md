# SmartInterview - Agentic Adaptive Technical Interview System

SmartInterview is an AI-powered technical interview system featuring multi-agent workflow orchestration, subject-partitioned RAG knowledge retrieval, adaptive questioning, and rubric-driven answer evaluation.

---

## 🚀 Quick Start (Easiest Method)

Simply double-click the included batch script:

```bash
start.bat
```

This will automatically:
1. Detect and activate the Python virtual environment (`venv`).
2. Start the **FastAPI Backend** on `http://127.0.0.1:8000`.
3. Start the **Vite React Frontend** on `http://localhost:5173`.
4. Open the application directly in your default web browser!

---

## 💻 Manual Running

If you prefer running services manually via terminal:

### 1. Start the Backend

Open a terminal in the project root:

```powershell
.\venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Or double-click:
```bash
run_backend.bat
```

- **Backend API**: [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **Interactive Swagger Docs**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Alternative ReDoc**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

### 2. Start the Frontend

Open another terminal in the `frontend` folder:

```powershell
cd frontend
npm run dev
```

Or double-click:
```bash
run_frontend.bat
```

- **Frontend Application**: [http://localhost:5173](http://localhost:5173)

---

## 🌐 Integrated Mode (All-in-One)

The built production frontend is also served directly by the FastAPI backend:
- Navigate to: **[http://127.0.0.1:8000/](http://127.0.0.1:8000/)** or **[http://127.0.0.1:8000/ui](http://127.0.0.1:8000/ui)**
- Both frontend and backend work from this single URL!

## Email delivery

Copy `.env.example` to `.env` and replace the example values with the SMTP
settings provided by your email provider. Configure `SMTP_HOST`, `SMTP_PORT`,
`SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, and `SMTP_TLS`; the backend
loads these values from `.env` at startup. Port 587 uses STARTTLS, while port
465 uses implicit TLS. Password reset reports an error rather than claiming
delivery when SMTP is unavailable; account registration still works, with the
welcome email sent best-effort.

## Scanned PDF OCR

PDF uploads first use PyMuPDF's normal text extraction. Pages that contain scanned
images and do not have enough selectable text are sent to Tesseract OCR. OCR is
limited to 100 PDF pages, 40 OCR pages, 25 MiB per upload, 12 million rendered
pixels per page, 20 seconds per page, and 180 seconds per document. OCR output is
passed through the same chunking and subject-specific indexing path as other
documents. Tesseract is optional for text-based PDFs and required only when OCR
is needed.

On Windows, install Tesseract 5 with WinGet, then run the installer and select
English language data (`eng.traineddata`):

```powershell
winget install --id UB-Mannheim.TesseractOCR -e
tesseract --version
tesseract --list-langs
```

The language list must include `eng`. The Tesseract Windows build is distributed
by [UB Mannheim](https://github.com/UB-Mannheim/tesseract); see the
[Tesseract Windows installation guide](https://github.com/tesseract-ocr/tessdoc/blob/main/Installation.md).
The project does not need an additional Python OCR package.

If the Tesseract installer folder is not on `PATH`, set these variables in the
PowerShell window used to start the backend (adjust the path if installed
elsewhere):

```powershell
$env:TESSERACT_CMD = "C:\Program Files\Tesseract-OCR\tesseract.exe"
$env:TESSDATA_PREFIX = "C:\Program Files\Tesseract-OCR\tessdata"
.\start.bat
```

If English data was not selected during setup, install `eng.traineddata` into
Tesseract's `tessdata` directory. OCR failures, missing language data, oversized
pages, and timeouts return explicit upload errors; a document is never indexed
when OCR produces no meaningful text.

---

## 📁 Project Architecture

- `app/agents/`: Multi-agent orchestration (Adaptive, Evaluation, Knowledge, Learner, Profile, Question).
- `app/rag/`: Subject-partitioned vector indexing, retrievers, chunking, and embeddings.
- `app/services/`: Core business logic (auth, evaluation, adaptive interview engine, learner modeling).
- `app/routers/`: REST API endpoints for authentication, interviews, profiles, RAG, and recommendations.
- `frontend/`: React + Vite + Tailwind CSS candidate interface.
- `smartinterview.db`: SQLite database.

Interview starts reuse the process-wide FAISS index and CPU embedding model.
WT retrieval excludes project/task guides and ignores index entries whose
source files are no longer present.

## Coding interview execution

Candidate Python code runs in Docker with no network access, a read-only root
filesystem, an unprivileged user, and CPU, memory, process, file-size, and time
limits. Python uses the locally available `python:3.13-slim` image.

Java submissions compile and run with the local `javac` and `java` commands.
Install a JDK and add it to `PATH` to enable Java. The runner uses a temporary
directory, execution timeouts, a capped output stream, and a bounded Java heap.
Unlike the Python Docker runner, local Java execution is **not a strong sandbox**:
candidate code can access host resources available to the backend process. Only
enable Java submissions in a trusted, appropriately restricted environment.

If Docker is unavailable, Python execution returns an execution error. If a
local Java compiler or runtime is unavailable, Java execution reports which
command is missing; it never falls back to another language.

During an active interview, browser-reported page visibility or focus changes
show leave/return notifications only. The application does not block tab
switching, collect clipboard or activity data, or change answers, scoring, or
interview completion.
