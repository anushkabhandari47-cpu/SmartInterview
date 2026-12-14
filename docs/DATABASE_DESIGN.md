# Database Design

SmartInterview uses **SQLAlchemy 2.0+** with **SQLite** (`smartinterview.db` by default, configurable via `DATABASE_URL`).

## Entity-Relationship Diagram

```mermaid
erDiagram
    User ||--o| CandidateProfile : has
    User ||--o{ InterviewSession : takes
    User ||--o{ LearnerMastery : tracks
    User ||--o{ CodingSession : attempts
    User ||--o{ Recommendation : receives
    Subject ||--o{ KnowledgeDocument : contains
    Subject ||--o{ InterviewSession : scopes
    Subject ||--o{ QuestionBank : categorizes
    InterviewSession ||--o{ InterviewInteraction : includes
    CodingQuestion ||--o{ CodingSession : has
    CodingSession ||--o{ CodingSubmission : records
```

## Core Models (`app/models/`)

- **`User` (`user.py`)**: Stores `id`, `email`, `hashed_password` (bcrypt), `role` (`candidate` / `admin`), `is_active`, and login timestamps.
- **`PendingRegistration` (`pending_registration.py`)**: Stores temporary OTP verification codes and expiration timestamps before user creation.
- **`CandidateProfile` (`candidate.py`)**: Stores candidate details, resume file path, and parsed resume analysis JSON.
- **`Subject` (`subject.py`)**: Defines interview subjects (`subject_code`, `name`, `description`).
- **`KnowledgeDocument` (`knowledge.py`)**: Tracks ingested syllabus/textbook files, chunk counts, and FAISS index metadata.
- **`QuestionBank` (`question.py`)**: Stores curated/indexed technical questions by subject and difficulty.
- **`InterviewSession` (`interview.py`)**: Tracks session status (`in_progress`, `completed`, `terminated`), `answer_mode`, `current_difficulty`, `consecutive_wrong_count`, and timestamps.
- **`InterviewInteraction` (`interview.py`)**: Stores each turn (`question_text`, `reference_answer`, `candidate_answer`, `overall_score`, `transparent_rubric`, `source_references`).
- **`LearnerMastery` (`learner.py`)**: Tracks per-user, per-subject, per-topic mastery scores and attempt counts.
- **`CodingQuestion` / `CodingSession` / `CodingSubmission` (`coding.py`)**: Stores coding problems, test cases, session state, and execution results.
- **`Recommendation` (`recommendation.py`)**: Stores post-interview study recommendations linked to weak topics.
