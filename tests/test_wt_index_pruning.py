import faiss
import numpy as np

from app.rag.vector_store import EMBEDDING_DIM, SubjectVectorStore
from app.agents.knowledge_agent import KnowledgeAgent


def test_wt_index_drops_removed_and_task_guide_sources(tmp_path, monkeypatch):
    kb_root = tmp_path / "knowledge_base"
    wt_folder = kb_root / "WT"
    wt_folder.mkdir(parents=True)
    (wt_folder / "Nodejs_Slides.txt").write_text("educational material", encoding="utf-8")
    (wt_folder / "Build Healthcare Server - Student Guide.pdf").write_bytes(b"guide remains on disk")
    monkeypatch.setattr("app.rag.vector_store.KNOWLEDGE_BASE_DIR", kb_root)

    store = SubjectVectorStore(tmp_path / "indexes")
    index = faiss.IndexFlatIP(EMBEDDING_DIM)
    index.add(np.eye(3, EMBEDDING_DIM, dtype=np.float32))
    store._indexes["wt"] = index
    store._metadata["wt"] = [
        {"chunk_id": i, "content": f"chunk {i}", "topic": "Node.js", "document_id": i, "source": source}
        for i, source in enumerate([
            "Nodejs_Slides.txt",
            "Build Healthcare Server - Student Guide.pdf",
            "Removed assignment.pdf",
        ])
    ]
    store.save_subject_index("wt")

    reloaded = SubjectVectorStore(tmp_path / "indexes")
    loaded_index, metadata = reloaded.get_or_load_index("WT")

    assert loaded_index.ntotal == 1
    assert [entry["source"] for entry in metadata] == ["Nodejs_Slides.txt"]
    assert faiss.read_index(str(tmp_path / "indexes" / "wt.index")).ntotal == 1

    (wt_folder / "Nodejs_Slides.txt").unlink()
    refreshed_index, refreshed_metadata = reloaded.get_or_load_index("WT")
    assert refreshed_index.ntotal == 0
    assert refreshed_metadata == []


def test_knowledge_agents_share_the_cached_faiss_store():
    assert KnowledgeAgent().vector_store is KnowledgeAgent().vector_store
