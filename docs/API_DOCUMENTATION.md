# API Documentation

Base URL: `http://127.0.0.1:8000`  
Interactive Docs: `http://127.0.0.1:8000/docs` (Swagger UI) and `http://127.0.0.1:8000/redoc` (ReDoc).

Most endpoints require a JWT Bearer token in the `Authorization: Bearer <token>` header.

---

## 1. Authentication (`/api/auth`)

| Method | Path | Description | Auth |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/register-request` | Request registration OTP code | Public |
| `POST` | `/api/auth/verify-registration-code` | Verify OTP and create user (returns JWT `Token`) | Public |
| `POST` | `/api/auth/resend-registration-code` | Resend registration OTP | Public |
| `POST` | `/api/auth/register` | Direct user registration (returns JWT `Token`) | Public |
| `POST` | `/api/auth/login` | Login with email/password (returns JWT `Token`) | Public |
| `POST` | `/api/auth/token` | OAuth2 password-flow token endpoint | Public |
| `POST` | `/api/auth/forgot-password` | Request password reset OTP | Public |
| `POST` | `/api/auth/verify-reset-code` | Verify password reset OTP | Public |
| `POST` | `/api/auth/reset-password` | Reset password with verified code | Public |
| `GET` | `/api/auth/me` | Get current authenticated user | Bearer |

---

## 2. Interviews (`/api/interviews`)

| Method | Path | Description | Auth |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/interviews` | List candidate's interview sessions | Bearer |
| `POST` | `/api/interviews` | Start a new interview session | Bearer |
| `PATCH` | `/api/interviews/{session_id}/mode` | Switch answer mode (`text`/`voice`) | Bearer |
| `POST` | `/api/interviews/{session_id}/next` | Generate/fetch next adaptive question | Bearer |
| `GET` | `/api/interviews/{session_id}/report.pdf` | Download PDF interview report | Bearer |
| `POST` | `/api/interviews/{session_id}/interactions/{interaction_id}/answer` | Submit answer (`204 No Content`) | Bearer |
| `POST` | `/api/interviews/{session_id}/streak-decision` | Handle 5-wrong-answer decision (`continue`/`end`) | Bearer |
| `GET` | `/api/interviews/{session_id}/interactions/{interaction_id}/evaluation` | Get rubric evaluation for an interaction | Bearer |
| `GET` | `/api/interviews/stats/overview` | Get candidate interview statistics | Bearer |
| `POST` | `/api/interviews/{session_id}/finish` | Finish an interview session | Bearer |
| `GET` | `/api/interviews/{session_id}` | Get full session details & interactions | Bearer |

---

## 3. Coding Interviews (`/api/coding`)

| Method | Path | Description | Auth |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/coding/questions` | List coding questions | Bearer |
| `GET` | `/api/coding/questions/{question_id}` | Get coding question details | Bearer |
| `POST` | `/api/coding/questions/{question_id}/sessions` | Start a coding session | Bearer |
| `GET` | `/api/coding/sessions/{session_id}` | Get coding session | Bearer |
| `PATCH` | `/api/coding/sessions/{session_id}` | Update coding session | Bearer |
| `POST` | `/api/coding/sessions/{session_id}/abandon` | Abandon coding session | Bearer |
| `POST` | `/api/coding/questions/{question_id}/run` | Run code against sample test cases | Bearer |
| `POST` | `/api/coding/questions/{question_id}/submit` | Submit code for full evaluation | Bearer |
| `GET` | `/api/coding/submissions` | List candidate's coding submissions | Bearer |
| `GET` | `/api/coding/stats` | Get coding statistics | Bearer |

---

## 4. Profile & Resume (`/api/profile`)

| Method | Path | Description | Auth |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/profile/me` | Get current user profile | Bearer |
| `PUT` | `/api/profile/me` | Update current user profile | Bearer |
| `GET` | `/api/profile` | Alias for `/api/profile/me` | Bearer |
| `PUT` | `/api/profile` | Alias for `/api/profile/me` | Bearer |
| `GET` | `/api/profile/me/analysis` | Get parsed resume analysis | Bearer |
| `POST` | `/api/profile/upload-resume` | Upload & parse resume (`.pdf`/`.docx`) | Bearer |
| `POST` | `/api/profile/resume` | Alias for resume upload | Bearer |
| `GET` | `/api/profile/resume-file` | Download uploaded resume file | Bearer |

---

## 5. Learner Mastery (`/api/learner`)

| Method | Path | Description | Auth |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/learner/mastery` | Get overall learner mastery profile | Bearer |
| `GET` | `/api/learner/mastery/{subject_code}` | Get mastery for a specific subject | Bearer |
| `POST` | `/api/learner/reset` | Reset learner mastery data | Bearer |

---

## 6. RAG (`/api/rag`)

| Method | Path | Description | Auth |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/rag/ingest` | Trigger knowledge-base ingestion | Bearer |
| `POST` | `/api/rag/retrieve` | Retrieve top-k chunks for a query & subject | Bearer |
| `GET` | `/api/rag/stats` | Get FAISS index & chunk statistics | Bearer |

---

## 7. Recommendations (`/api/recommendations`)

| Method | Path | Description | Auth |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/recommendations/generate/{session_id}` | Generate study recommendations for session | Bearer |
| `GET` | `/api/recommendations` | List all recommendations for user | Bearer |
| `GET` | `/api/recommendations/session/{session_id}` | Get recommendations for a session | Bearer |

---

## 8. Admin (`/api/admin`)

| Method | Path | Description | Auth |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/admin/users/{user_id}/interviews` | Admin-initiated interview for user | Admin |
| `POST` | `/api/admin/subjects` | Create a new subject | Admin |
| `GET` | `/api/admin/overview` | Platform-wide overview metrics | Admin |
| `GET` | `/api/admin/users` | List registered users | Admin |
| `GET` | `/api/admin/logins` | List login audit records | Admin |
| `GET` | `/api/admin/analytics/weak-topics` | Weak-topic analytics across users | Admin |
| `GET` | `/api/admin/rag/status` | Per-subject RAG index status | Admin |
| `POST` | `/api/admin/syllabus/{subject_code}/upload` | Upload syllabus document to subject | Admin |
| `DELETE` | `/api/admin/syllabus/{subject_code}/documents/{filename}` | Delete syllabus document | Admin |
| `POST` | `/api/admin/rag/rebuild/{subject_code}` | Rebuild FAISS index for subject | Admin |

---

## 9. System & Tavus (`/api/system`, `/api/interviews`)

| Method | Path | Description | Auth |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/system/subjects` | List available interview subjects | Public/Bearer |
| `GET` | `/api/system/health` | Health check (`SystemHealth`) | Public |
| `POST` | `/api/system/sync-knowledge` | Sync knowledge base subjects | Admin/Bearer |
| `POST` | `/api/interviews/{session_id}/tavus-session` | Optional Tavus CVI session endpoint | Bearer |
| `POST` | `/api/interviews/{session_id}/tavus-end` | End optional Tavus CVI session | Bearer |
