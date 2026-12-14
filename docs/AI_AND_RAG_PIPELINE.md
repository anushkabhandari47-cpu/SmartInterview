# AI and RAG Pipeline

SmartInterview uses a **subject-isolated Retrieval-Augmented Generation (RAG)** pipeline powered by **FAISS** and **pretrained `all-MiniLM-L6-v2` embeddings** running locally on CPU.

> **Important Technical Note**: `all-MiniLM-L6-v2` is used **pretrained** (not fine-tuned). SmartInterview does **not** require generative LLM inference by default; question formulation and rubric evaluation run deterministically with optional external LLM support (`LLM_PROVIDER`).

---

## RAG Document-Processing Pipeline

```mermaid
flowchart LR
    Upload["Document Upload\n(.pdf, .docx, .txt, .md)"] --> Extract["Text Extraction\n(PyMuPDF / python-docx)"]
    Extract -->|Scanned PDF Page| OCR["Tesseract OCR\n(Optional, English)"]
    Extract --> Chunk["Text Chunker\n(app/rag/chunker.py)"]
    OCR --> Chunk
    Chunk --> Embed["all-MiniLM-L6-v2\n(384-dim L2-Normalized CPU)"]
    Embed --> FAISS["Subject-Isolated FAISS\n(IndexFlatIP)"]
    FAISS --> Retrieve["Retriever\n(Cosine Similarity >= 0.20)"]
    Retrieve --> Evidence["Question & Reference\nEvidence Snapshots"]
```

---

## Key Components (`app/rag/`)

1. **`ingester.py`**:
   - Extracts text from `.pdf` (PyMuPDF), `.docx` (`python-docx`), `.txt`, and `.md`.
   - For scanned PDFs with insufficient selectable text, falls back to Tesseract OCR (capped at 100 PDF pages, 40 OCR pages, 25 MiB per upload, 12M pixels/page, 20s/page, 180s/document).
2. **`chunker.py`**:
   - Splits extracted text into overlapping chunks with source metadata (filename, page/section).
3. **`embeddings.py` (`EmbeddingService`)**:
   - Singleton managing `SentenceTransformer("all-MiniLM-L6-v2", device="cpu")`.
   - Produces **384-dimensional** L2-normalized `float32` vectors.
   - Sets `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` with `local_files_only=True` fallback so cached models run offline.
4. **`vector_store.py`**:
   - Maintains separate FAISS `IndexFlatIP` indices per `subject_code` under `data/faiss_indices/`.
   - Exact inner product on L2-normalized vectors equals cosine similarity.
5. **`retriever.py`**:
   - Queries the subject-specific FAISS index and filters chunks by `RAG_MIN_RELEVANCE_SCORE` (default `0.20`).
   - Returns chunks with source references attached to each interview question.
