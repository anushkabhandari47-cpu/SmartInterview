# Adaptive Interview Engine

SmartInterview orchestrates technical interviews using a **LangGraph `StateGraph`** (`app/agents/graph.py`) that coordinates **6 logical agents**.

---

## Six-Agent Orchestration Flow

```mermaid
flowchart TD
    START((Start)) --> Profile["1. Profile Agent\n(Candidate intake & directives)"]
    Profile -->|New Question| Question["2. Knowledge + Question Agents\n(Subject RAG & adaptive question)"]
    Profile -->|Evaluate Existing| Eval["4. Evaluation Agent\n(Semantic & rubric scoring)"]
    Question --> Eval
    Eval --> Learner["5. Learner Agent\n(Update topic mastery)"]
    Learner --> Adaptive["6. Adaptive Orchestrator Agent\n(Difficulty, 5-wrong rule, routing)"]
    Adaptive -->|Continue| END1((Return State))
    Adaptive -->|Completed| Rec["Recommendation Node\n(Generate study plan)"]
    Rec --> END2((End Session))
```

---

## Agent Responsibilities (`app/agents/`)

1. **Profile Agent (`profile_agent.py`)**: Loads candidate profile, resume analysis, and baseline interview directives.
2. **Knowledge Agent (`knowledge_agent.py`)**: Queries the subject-isolated FAISS index for relevant evidence chunks.
3. **Question Agent (`question_agent.py`)**: Formulates the warm-up introduction or adaptive technical question grounded in retrieved chunks and current difficulty.
4. **Evaluation Agent (`evaluation_agent.py`)**: Evaluates the candidate's answer against the reference answer snapshot using semantic similarity, concept coverage, and misconception detection, producing a transparent rubric.
5. **Learner Agent (`learner_agent.py`)**: Updates `LearnerMastery` records for the topic/subject.
6. **Adaptive Orchestrator Agent (`adaptive_agent.py`)**: Adjusts difficulty up/down based on performance, enforces the **5-consecutive-wrong-technical-answer rule** (pausing to ask the candidate whether to continue practice or conclude), and triggers post-interview recommendations upon completion.
