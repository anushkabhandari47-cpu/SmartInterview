# Testing Guide

## 1. Backend Tests (`pytest`)

Run all backend tests from the project root:
```powershell
.\venv\Scripts\python.exe -m pytest
```

### Existing Test Coverage (`tests/`)
- **Auth & Profile**: `test_auth_profile_flow.py`, `test_email_service.py`, `test_email_verification_and_pdf.py`
- **Adaptive Engine & Evaluation**: `test_adaptive_interview_engine.py`, `test_answer_evaluation_quality.py`
- **RAG & Document Upload**: `test_document_upload_extraction.py`, `test_rag_question_quality.py`, `test_question_source_migration.py`, `test_wt_index_pruning.py`
- **Coding Interview**: `test_coding_interview.py`
- **Admin & RBAC**: `test_admin_dashboard_and_rbac.py`
- **Phase Integration Suites**: `test_phase1.py` through `test_phase10.py`, `test_new_requirements.py`

---

## 2. Frontend Tests (`node --test`)

Run the frontend voice, media, and interview-room state tests:
```powershell
cd frontend
npm run test:voice
```
This executes:
- `src/voiceInterview.test.js` (speech transcript assembly, female English voice selection, voice state transitions)
- `src/videoMedia.test.js` (camera permission helper, error recovery messages, stream track cleanup)
- `src/interviewRoomState.test.js` (mode switching, shared timer, presence notifications)

---

## 3. Frontend Production Build

```powershell
cd frontend
npm run build
```
Outputs the production bundle to `frontend/dist/`, which can also be served by FastAPI in integrated mode (`http://127.0.0.1:8000/`).
