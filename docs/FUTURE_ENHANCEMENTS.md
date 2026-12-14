# Future Enhancements

The following items represent potential future improvements beyond the currently implemented system:

1. **Containerized Multi-Language Sandboxing**: Extend Docker-based isolation to Java and JavaScript coding interview execution.
2. **Optional Generative LLM Follow-Ups**: Expand optional `LLM_PROVIDER` integration for richer conversational follow-up phrasing while preserving deterministic rubric scoring.
3. **PostgreSQL & Managed Vector Store Support**: Add migration scripts and production configuration templates for PostgreSQL + pgvector/remote FAISS scaling.
4. **Automated End-to-End Browser Tests**: Add Playwright or Cypress E2E suites covering login, interview room (text/voice/webcam), and coding submission flows.
5. **Multi-Language OCR**: Extend Tesseract OCR configuration beyond English (`eng`) for international syllabus documents.
