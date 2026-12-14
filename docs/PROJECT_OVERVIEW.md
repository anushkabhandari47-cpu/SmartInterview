# Project Overview

## 1. Introduction

**SmartInterview – Agentic Adaptive Technical Interview System** is a full-stack technical interview preparation and assessment platform built with **FastAPI**, **React (Vite)**, **SQLAlchemy/SQLite**, **LangGraph**, and **FAISS**.

## 2. Problem Statement

Technical interview preparation tools typically suffer from three limitations:
1. **Static Question Banks**: Questions do not adapt to the candidate's demonstrated mastery or weak topics.
2. **Lack of Grounded Reference Answers**: Generic or hallucinated feedback without verifiable syllabus/textbook evidence.
3. **High API Costs**: Heavy reliance on paid external LLM APIs for basic question selection and rubric scoring.

## 3. Proposed Solution

SmartInterview addresses these gaps with:
- **Subject-Isolated RAG**: Knowledge documents (PDF, DOCX, TXT, MD) are indexed per subject using pretrained `all-MiniLM-L6-v2` (384-dim) embeddings and FAISS `IndexFlatIP`.
- **6-Agent LangGraph Orchestration**: Coordinates Profile, Knowledge, Question, Evaluation, Learner, and Adaptive Orchestrator agents.
- **Deterministic, Transparent Rubric Evaluation**: Evaluates answers using semantic similarity, concept coverage, and misconception checks without requiring external LLM inference by default.
- **Multi-Modal Interview Room**: Supports Text, Voice (Web Speech API), and Webcam PiP modes, alongside a Coding Interview workspace.

## 4. Implemented vs. Planned

- **Implemented**:
  - JWT + bcrypt authentication, OTP email verification, password reset.
  - Conversational technical interviews (text, voice, webcam) with warm-up turn and 5-consecutive-wrong-answer rule.
  - Coding interview workspace (Python, Java, JavaScript) with execution and submission tracking.
  - Subject-partitioned FAISS RAG ingestion, retrieval, and PDF report generation.
  - Admin dashboard, syllabus upload/rebuild, and weak-topic analytics.
- **Planned**: See [Future Enhancements](FUTURE_ENHANCEMENTS.md).
