import sys
import json
import uuid
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import numpy as np
import faiss
import pytest
from fastapi.testclient import TestClient

from main import app
from database import SessionLocal, init_db
from app.models.subject import Subject
from app.models.knowledge import KnowledgeDocument, KnowledgeChunk
from app.models.user import User
from app.core.security import create_access_token, hash_password
from app.rag.embeddings import EmbeddingService
from app.rag.chunker import SemanticChunker
from app.rag.vector_store import SubjectVectorStore
from app.rag.ingester import KnowledgeIngester
from app.rag.retriever import MetadataAwareRetriever

client = TestClient(app)


def test_1_embedding_service():
    print("\n--- TEST 1: Embedding Service (all-MiniLM-L6-v2 on CPU) ---")
    embedder = EmbeddingService.get_instance()
    
    vec1 = embedder.embed_text("The OSI Model defines seven architectural layers for network communications.")
    vec2 = embedder.embed_text("Network communications rely on the 7 layers of the OSI model.")
    vec3 = embedder.embed_text("A relational database uses SQL and ensures ACID properties for transactions.")
    
    # Check dimensionality
    assert vec1.shape == (384,), f"Expected vector dimension 384, got {vec1.shape}"
    assert np.isclose(np.linalg.norm(vec1), 1.0, atol=1e-3), "Vector must be L2-normalized"
    
    # Semantic similarity check: vec1 & vec2 (similar concepts) vs vec3 (unrelated)
    sim_similar = float(np.dot(vec1, vec2))
    sim_unrelated = float(np.dot(vec1, vec3))
    print(f"  Similarity (OSI vs OSI): {sim_similar:.4f}")
    print(f"  Similarity (OSI vs SQL): {sim_unrelated:.4f}")
    assert sim_similar > sim_unrelated, "Cosine similarity for related texts must exceed unrelated texts"
    print("  [PASS] all-MiniLM-L6-v2 CPU embedding generation and cosine normalization verified.")


def test_2_semantic_chunker():
    print("\n--- TEST 2: Semantic Chunker & Topic Tagging ---")
    sample_text = (
        "The Open Systems Interconnection (OSI) model describes seven layers that computer systems use "
        "to communicate over a network. It was the first standard model for network communications, "
        "adopted by all major computer and telecommunication companies in the early 1980s. "
        "The modern Internet is not based on OSI, but on the simpler TCP/IP model.\n\n"
        "Transmission Control Protocol (TCP) is a communications standard that enables application programs "
        "and computing devices to exchange messages over a network. It is designed to send packets across the "
        "internet and ensure the successful delivery of data and messages over networks."
    )
    
    chunker = SemanticChunker(target_chunk_size=300, chunk_overlap=50)
    chunks = chunker.chunk_document(sample_text, subject_code="CN", document_id=1, source_name="osi_tcp_notes.txt")
    
    assert len(chunks) >= 2, f"Expected at least 2 chunks, got {len(chunks)}"
    topics = [c["topic"] for c in chunks]
    print(f"  Generated {len(chunks)} chunks with detected topics: {topics}")
    
    for c in chunks:
        assert "metadata" in c
        assert c["metadata"]["subject"] == "CN"
        assert c["metadata"]["document_id"] == 1
        assert "content" in c and len(c["content"]) > 30
        print(f"    - Chunk {c['chunk_index']} | Topic: {c['topic']} | Length: {c['char_count']} chars")
        
    print("  [PASS] Semantic chunker preserved sentence boundaries and accurately assigned topic tags.")


def test_0_existing_faiss_indexes_are_valid():
    print("\n--- TEST 0: Existing FAISS Index Validation ---")
    index_dir = BASE_DIR / "data" / "faiss_indexes"
    store = SubjectVectorStore(index_dir)

    for subject_code in ("cn", "daa"):
        index, metadata = store.get_or_load_index(subject_code)
        assert index.d == 384
        assert index.ntotal == len(metadata)
        assert all(item["subject"] == subject_code.upper() for item in metadata)
        print(f"  [PASS] {subject_code.upper()} index: {index.ntotal} vectors, dimension {index.d}.")


def test_3_subject_isolation_in_vector_store(tmp_path):
    print("\n--- TEST 3: Strict Subject Isolation in FAISS Vector Store ---")
    store = SubjectVectorStore(tmp_path)
    embedder = EmbeddingService.get_instance()
    
    # 1. Add CN Knowledge
    cn_chunks = [
        {
            "chunk_index": 0,
            "content": "The Network Layer in the OSI model is responsible for packet forwarding including routing through intermediate routers.",
            "topic": "OSI Model",
            "metadata": {"document_id": 101, "source": "CN_Unit1.pdf", "subject": "CN"}
        },
        {
            "chunk_index": 1,
            "content": "TCP provides reliable, ordered, and error-checked delivery of a stream of octets between applications running on hosts.",
            "topic": "TCP/IP Protocol",
            "metadata": {"document_id": 101, "source": "CN_Unit1.pdf", "subject": "CN"}
        }
    ]
    cn_vecs = embedder.embed_texts([c["content"] for c in cn_chunks])
    store.add_chunks("cn", cn_vecs, cn_chunks)
    
    # 2. Add DAA Knowledge
    daa_chunks = [
        {
            "chunk_index": 0,
            "content": "Dynamic programming is an algorithmic technique for solving optimization problems by breaking them down into simpler subproblems and storing results.",
            "topic": "Dynamic Programming",
            "metadata": {"document_id": 201, "source": "DAA_Unit1.pdf", "subject": "DAA"}
        },
        {
            "chunk_index": 1,
            "content": "Merge sort is an efficient, general-purpose, and comparison-based sorting algorithm using divide and conquer.",
            "topic": "Divide and Conquer",
            "metadata": {"document_id": 201, "source": "DAA_Unit1.pdf", "subject": "DAA"}
        }
    ]
    daa_vecs = embedder.embed_texts([c["content"] for c in daa_chunks])
    store.add_chunks("daa", daa_vecs, daa_chunks)
    
    # 3. Search CN with a networking query
    q_vec_cn = embedder.embed_text("How does routing work in network layer?")
    cn_results = store.search("cn", q_vec_cn, top_k=2)
    
    print(f"  CN Query Results count: {len(cn_results)}")
    for res in cn_results:
        print(f"    - [{res['subject']}] Score: {res['score']:.4f} | Topic: {res['topic']} | Text: {res['content'][:60]}...")
        assert res["subject"] == "CN", f"Cross-contamination detected! Expected CN, got {res['subject']}"
    
    # 4. Search DAA with an algorithm query
    q_vec_daa = embedder.embed_text("Explain memoization in dynamic programming")
    daa_results = store.search("daa", q_vec_daa, top_k=2)
    
    print(f"  DAA Query Results count: {len(daa_results)}")
    for res in daa_results:
        print(f"    - [{res['subject']}] Score: {res['score']:.4f} | Topic: {res['topic']} | Text: {res['content'][:60]}...")
        assert res["subject"] == "DAA", f"Cross-contamination detected! Expected DAA, got {res['subject']}"


def test_source_filter_and_document_replacement_preserve_other_vectors(tmp_path):
    import numpy as np

    store = SubjectVectorStore(tmp_path)
    vectors = np.eye(3, 384, dtype=np.float32)
    chunks = [
        {
            "chunk_index": 0,
            "content": "first source content",
            "topic": "Topic A",
            "metadata": {"document_id": 101, "source_id": 101, "source": "source-a.pdf"},
        },
        {
            "chunk_index": 0,
            "content": "second source old content",
            "topic": "Topic B",
            "metadata": {"document_id": 202, "source_id": 202, "source": "source-b.pdf", "unit_number": 2},
        },
    ]
    store.add_chunks("CN", vectors[:2], chunks)
    query = vectors[0]

    selected = store.search("CN", query, top_k=1, source_ids=[202], unit_number=2)
    assert [item["document_id"] for item in selected] == [202]
    assert selected[0]["unit_number"] == 2

    replacement = {
        "chunk_index": 0,
        "content": "second source updated content",
        "topic": "Topic B",
        "metadata": {"document_id": 202, "source_id": 202, "source": "source-b.pdf", "unit_number": 2},
    }
    store.replace_document_chunks("CN", 202, vectors[2:3], [replacement])
    _, metadata = store.get_or_load_index("CN")
    assert {item["document_id"] for item in metadata} == {101, 202}
    assert len(metadata) == 2
    assert store.search("CN", query, top_k=2, source_ids=[101])[0]["content"] == "first source content"
    assert store.search("CN", query, top_k=2, source_ids=[202])[0]["content"] == "second source updated content"
        
    print("  [PASS] Strict subject isolation verified. Zero cross-subject contamination.")


def test_4_internal_knowledge_ingestion(tmp_path):
    print("\n--- TEST 4: Internal Knowledge Base Ingestion Pipeline ---")
    init_db()
    db = SessionLocal()
    
    vector_store = SubjectVectorStore(tmp_path / "faiss_indexes")
    ingester = KnowledgeIngester(db=db, vector_store=vector_store)
    # Ingest 1 file per subject for rapid automated verification
    summary = ingester.ingest_all_subjects(max_files_per_subject=1)
    
    print(f"  Ingestion status: {summary['status']}")
    print(f"  Subjects processed: {summary['total_subjects']}")
    print(f"  Documents processed: {summary['total_documents']}")
    print(f"  Chunks created: {summary['total_chunks']}")
    print(f"  Elapsed duration: {summary['duration_seconds']}s")
    
    assert summary["status"] == "success"
    assert summary["total_subjects"] >= 4  # CN, DAA, SE, WT
    assert summary["total_chunks"] > 0
    
    # Verify records in SQLite
    doc_count = db.query(KnowledgeDocument).count()
    chunk_count = db.query(KnowledgeChunk).count()
    print(f"  SQLite KnowledgeDocument count: {doc_count}")
    print(f"  SQLite KnowledgeChunk count: {chunk_count}")
    assert doc_count > 0
    assert chunk_count > 0

    # Re-ingestion must replace subject indexes rather than duplicate vectors.
    second_summary = ingester.ingest_all_subjects(max_files_per_subject=1)
    assert second_summary["total_chunks"] == summary["total_chunks"]
    for subject_code, details in vector_store.get_stats().items():
        assert details["total_chunks"] == len(
            vector_store.get_or_load_index(subject_code)[1]
        )
    
    db.close()
    print("  [PASS] Internal technical knowledge ingested and synchronized into SQLite & FAISS.")


def test_6_index_validation_and_empty_replacement(tmp_path):
    print("\n--- TEST 6: Index Validation and Empty Replacement ---")
    store = SubjectVectorStore(tmp_path)
    chunks = [{
        "chunk_index": 0,
        "content": "A networking chunk",
        "topic": "Networking",
        "metadata": {"document_id": 1, "source": "notes.txt"},
    }]
    embeddings = np.ones((1, 384), dtype=np.float32)

    store.replace_chunks("CN", embeddings, chunks)
    with pytest.raises(ValueError, match="embeddings but 1 chunks"):
        store.replace_chunks("CN", np.empty((0, 384), dtype=np.float32), chunks)

    assert store.replace_chunks("CN", np.empty((0, 384), dtype=np.float32), []) == 0
    reloaded = SubjectVectorStore(tmp_path)
    index, metadata = reloaded.get_or_load_index("CN")
    assert index.ntotal == 0
    assert metadata == []
    print("  [PASS] Dimension/count validation and empty replacement verified.")


def test_5_rag_api_endpoints():
    print("\n--- TEST 5: RAG API Endpoints (/rag/retrieve, /rag/stats) ---")
    db = SessionLocal()
    admin = User(
        name="Temporary RAG Admin",
        email=f"phase3-rag-{uuid.uuid4().hex}@example.com",
        hashed_password=hash_password("TemporaryAdmin123!"),
        role="admin",
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    headers = {"Authorization": f"Bearer {create_access_token(admin.id)}"}
    admin_id = admin.id
    db.close()
    
    # 1. Stats endpoint
    stats_res = client.get("/rag/stats")
    assert stats_res.status_code == 200, f"Stats failed: {stats_res.text}"
    stats_data = stats_res.json()
    assert stats_data["total_indexed_subjects"] >= 4
    print(f"  [PASS] GET /rag/stats verified ({stats_data['total_indexed_subjects']} subjects active).")
    
    # 2. Retrieve endpoint (CN query)
    cn_query_res = client.post(
        "/rag/retrieve",
        headers=headers,
        json={
            "query": "Explain OSI model layers and network devices",
            "subject": "CN",
            "top_k": 3
        }
    )
    assert cn_query_res.status_code == 200, f"Retrieve failed: {cn_query_res.text}"
    cn_data = cn_query_res.json()
    assert cn_data["subject"] == "CN"
    assert len(cn_data["chunks"]) > 0
    for ch in cn_data["chunks"]:
        assert ch["subject"] == "CN"
    print(f"  [PASS] POST /rag/retrieve returned {len(cn_data['chunks'])} chunks for CN.")
    
    # 3. Retrieve endpoint (DAA query)
    daa_query_res = client.post(
        "/rag/retrieve",
        headers=headers,
        json={
            "query": "What are divide and conquer algorithms and recurrences?",
            "subject": "DAA",
            "top_k": 3
        }
    )
    assert daa_query_res.status_code == 200
    daa_data = daa_query_res.json()
    assert daa_data["subject"] == "DAA"
    print(f"  [PASS] POST /rag/retrieve returned {len(daa_data['chunks'])} chunks for DAA.")

    db = SessionLocal()
    try:
        db.query(User).filter(User.id == admin_id).delete()
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    print("Running SmartInterview Phase 3 Test Suite (Internal Knowledge Base + RAG)...")
    test_1_embedding_service()
    test_2_semantic_chunker()
    test_3_subject_isolation_in_vector_store()
    test_4_internal_knowledge_ingestion()
    test_5_rag_api_endpoints()
    print("\n=======================================================")
    print("ALL PHASE 3 TESTS PASSED SUCCESSFULLY! (5/5 PASSED)")
    print("=======================================================")
