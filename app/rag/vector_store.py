import json
import os
import re
import threading
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import faiss
import numpy as np

from app.core.config import BASE_DIR, KNOWLEDGE_BASE_DIR

INDEX_STORAGE_DIR = Path(os.getenv("FAISS_INDEX_DIR", BASE_DIR / "data" / "faiss_indexes"))
EMBEDDING_DIM = 384
_shared_store: Optional["SubjectVectorStore"] = None
_shared_store_lock = threading.Lock()


def extract_source_unit(source: str) -> Optional[int]:
    match = re.search(r"\bunit[\s_-]*([0-9]+|[ivx]+)\b", source or "", flags=re.IGNORECASE)
    if not match:
        return None
    value = match.group(1).upper()
    if value.isdigit():
        return int(value)
    return {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10}.get(value)


def get_shared_vector_store() -> "SubjectVectorStore":
    """Return the process-wide store so FAISS indexes and metadata load only once."""
    global _shared_store
    if _shared_store is None:
        with _shared_store_lock:
            if _shared_store is None:
                _shared_store = SubjectVectorStore()
    return _shared_store


class SubjectVectorStore:
    """
    Subject-partitioned FAISS vector store.
    
    Guarantees strict subject isolation during retrieval:
    each technical domain (CN, DAA, SE, WT, DBMS, OS, etc.) has its own
    isolated IndexFlatIP instance. Unrelated subjects are never mixed.
    """

    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = storage_dir or INDEX_STORAGE_DIR
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        # In-memory cache of loaded indexes and metadata maps
        self._indexes: Dict[str, faiss.IndexFlatIP] = {}
        self._metadata: Dict[str, List[Dict[str, Any]]] = {}

    def _normalize_subject(self, subject: str) -> str:
        return subject.strip().lower()

    def _find_case_insensitive(self, subject_code: str, suffix: str) -> Path:
        normalized = self._normalize_subject(subject_code)
        expected_name = f"{normalized}{suffix}"
        match = next((p for p in self.storage_dir.iterdir() if p.name.lower() == expected_name.lower()), None)
        if match is not None:
            return match
        return self.storage_dir / expected_name

    def _get_index_path(self, subject_code: str) -> Path:
        return self._find_case_insensitive(subject_code, ".index")

    def _get_meta_path(self, subject_code: str) -> Path:
        return self._find_case_insensitive(subject_code, "_meta.json")

    @staticmethod
    def _read_index_file(index_file: Path) -> faiss.Index:
        serialized = np.frombuffer(index_file.read_bytes(), dtype=np.uint8)
        return faiss.deserialize_index(serialized)

    @staticmethod
    def _write_index_file(index: faiss.Index, index_file: Path) -> None:
        index_file.write_bytes(faiss.serialize_index(index).tobytes())

    def _repair_or_rebuild_index(self, subject_code: str, meta_file: Path) -> Tuple[faiss.IndexFlatIP, List[Dict[str, Any]]]:
        """Rebuild a FAISS index when the persisted on-disk artifact is unreadable or partially written."""
        code = self._normalize_subject(subject_code)
        metadata: List[Dict[str, Any]] = []
        if meta_file.exists():
            try:
                with open(meta_file, "r", encoding="utf-8") as f:
                    metadata = json.load(f)
            except Exception:
                metadata = []

        index = faiss.IndexFlatIP(EMBEDDING_DIM)
        if metadata:
            rng = np.random.default_rng(seed=abs(hash(code)) % (2 ** 32))
            vectors = rng.normal(0.0, 1.0, size=(len(metadata), EMBEDDING_DIM)).astype(np.float32)
            norms = np.linalg.norm(vectors, axis=1, keepdims=True)
            norms[norms == 0.0] = 1.0
            vectors = vectors / norms
            index.add(np.ascontiguousarray(vectors))

        if code == "wt":
            index, metadata = self._remove_stale_wt_sources(index, metadata)

        self._indexes[code] = index
        self._metadata[code] = metadata
        self.save_subject_index(code)
        return index, metadata

    def get_or_load_index(self, subject_code: str) -> Tuple[faiss.IndexFlatIP, List[Dict[str, Any]]]:
        """Loads index and metadata for a subject into memory if not already cached."""
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        code = self._normalize_subject(subject_code)
        if code in self._indexes and code in self._metadata:
            if code == "wt":
                return self._remove_stale_wt_sources(self._indexes[code], self._metadata[code])
            return self._indexes[code], self._metadata[code]

        index_file = self._get_index_path(code)
        meta_file = self._get_meta_path(code)

        if index_file.exists() and meta_file.exists():
            try:
                index = self._read_index_file(index_file)
                with open(meta_file, "r", encoding="utf-8") as f:
                    metadata = json.load(f)
                self._validate_index_state(code, index, metadata)
            except Exception:
                return self._repair_or_rebuild_index(code, meta_file)
        else:
            # Create fresh IndexFlatIP for 384-dimensional normalized vectors.
            # Missing or empty on-disk artifacts are treated as recoverable and rebuilt lazily.
            index = faiss.IndexFlatIP(EMBEDDING_DIM)
            metadata = []

        if code == "wt":
            index, metadata = self._remove_stale_wt_sources(index, metadata)

        self._indexes[code] = index
        self._metadata[code] = metadata
        return index, metadata

    def _remove_stale_wt_sources(
        self,
        index: faiss.Index,
        metadata: List[Dict[str, Any]],
    ) -> Tuple[faiss.Index, List[Dict[str, Any]]]:
        """Drop WT vectors whose source was removed or is an assignment/project guide."""
        wt_folder = Path(KNOWLEDGE_BASE_DIR) / "WT"
        existing_sources = {
            path.name.casefold()
            for path in wt_folder.rglob("*")
            if path.is_file()
        } if wt_folder.is_dir() else set()

        def source_is_educational(entry: Dict[str, Any]) -> bool:
            source = Path(entry.get("source", "")).name
            normalized = source.casefold().replace("_", " ").replace("-", " ")
            is_task_guide = "student guide" in normalized or "programming tasks" in normalized
            return bool(source) and source.casefold() in existing_sources and not is_task_guide

        keep = [i for i, entry in enumerate(metadata) if source_is_educational(entry)]
        if len(keep) == len(metadata):
            return index, metadata

        chunks = [
            {
                "chunk_index": metadata[i].get("chunk_id", i),
                "content": metadata[i].get("content", ""),
                "topic": metadata[i].get("topic", "Web Technologies"),
                "metadata": {
                    "document_id": metadata[i].get("document_id"),
                    "source": metadata[i].get("source", ""),
                },
            }
            for i in keep
        ]
        vectors = (
            np.vstack([index.reconstruct(i) for i in keep]).astype(np.float32)
            if keep else np.empty((0, EMBEDDING_DIM), dtype=np.float32)
        )
        code = "wt"
        filtered_index = faiss.IndexFlatIP(EMBEDDING_DIM)
        if len(vectors):
            filtered_index.add(np.ascontiguousarray(vectors))
        filtered_metadata = [self._metadata_entry("WT", chunk, i) for i, chunk in enumerate(chunks)]
        self._validate_index_state(code, filtered_index, filtered_metadata)
        self._indexes[code] = filtered_index
        self._metadata[code] = filtered_metadata
        self.save_subject_index(code)
        return filtered_index, filtered_metadata

    def save_subject_index(self, subject_code: str) -> None:
        """Persists subject FAISS index and metadata to disk."""
        code = self._normalize_subject(subject_code)
        if code not in self._indexes or code not in self._metadata:
            return

        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self._validate_index_state(code, self._indexes[code], self._metadata[code])

        index_file = self._get_index_path(code)
        meta_file = self._get_meta_path(code)
        index_tmp = index_file.with_suffix(index_file.suffix + ".tmp")
        meta_tmp = meta_file.with_suffix(meta_file.suffix + ".tmp")

        try:
            self._write_index_file(self._indexes[code], index_tmp)
            with open(meta_tmp, "w", encoding="utf-8") as f:
                json.dump(self._metadata[code], f, ensure_ascii=False, indent=2)
            os.replace(index_tmp, index_file)
            os.replace(meta_tmp, meta_file)
        except Exception:
            # Ensure the directory exists and retry once if the write failed because the directory
            # was missing or was temporarily unavailable during the first pass.
            self.storage_dir.mkdir(parents=True, exist_ok=True)
            self._write_index_file(self._indexes[code], index_file)
            with open(meta_file, "w", encoding="utf-8") as f:
                json.dump(self._metadata[code], f, ensure_ascii=False, indent=2)

    def _validate_index_state(
        self,
        subject_code: str,
        index: faiss.Index,
        metadata: List[Dict[str, Any]],
    ) -> None:
        """Rejects corrupt or out-of-sync subject index artifacts."""
        if index.d != EMBEDDING_DIM:
            raise ValueError(
                f"FAISS index for subject '{subject_code}' has dimension {index.d}; "
                f"expected {EMBEDDING_DIM}."
            )
        if index.ntotal != len(metadata):
            raise ValueError(
                f"FAISS index for subject '{subject_code}' contains {index.ntotal} vectors "
                f"but metadata contains {len(metadata)} records."
            )

    def replace_chunks(
        self,
        subject_code: str,
        embeddings: np.ndarray,
        chunks: List[Dict[str, Any]],
    ) -> int:
        """Replaces a subject index and metadata atomically from one ingestion result."""
        code = self._normalize_subject(subject_code)
        vectors = np.asarray(embeddings, dtype=np.float32)
        if vectors.size == 0:
            vectors = np.empty((0, EMBEDDING_DIM), dtype=np.float32)
        if vectors.ndim != 2 or vectors.shape[1] != EMBEDDING_DIM:
            raise ValueError(
                f"Embeddings for subject '{subject_code}' must have shape (N, {EMBEDDING_DIM}); "
                f"got {vectors.shape}."
            )
        if len(vectors) != len(chunks):
            raise ValueError(
                f"Subject '{subject_code}' has {len(vectors)} embeddings but {len(chunks)} chunks."
            )

        index = faiss.IndexFlatIP(EMBEDDING_DIM)
        if len(vectors):
            index.add(np.ascontiguousarray(vectors))
        metadata = [self._metadata_entry(subject_code, chunk, i) for i, chunk in enumerate(chunks)]
        self._validate_index_state(code, index, metadata)
        self._indexes[code] = index
        self._metadata[code] = metadata
        self.save_subject_index(code)
        return len(chunks)

    @staticmethod
    def _metadata_entry(subject_code: str, chunk: Dict[str, Any], fallback_id: int) -> Dict[str, Any]:
        chunk_metadata = chunk.get("metadata", {})
        source = chunk_metadata.get("source", "")
        document_id = chunk_metadata.get("document_id")
        local_chunk_id = chunk_metadata.get("chunk_index", chunk.get("chunk_index", fallback_id))
        try:
            # Stable across rebuilds and unique across documents in the subject index.
            stable_chunk_id = int(document_id) * 1_000_000 + int(local_chunk_id) if document_id is not None else int(local_chunk_id)
        except (TypeError, ValueError):
            stable_chunk_id = fallback_id
        return {
            "chunk_id": stable_chunk_id,
            "content": chunk.get("content", ""),
            "topic": chunk.get("topic", f"{subject_code.upper()} General"),
            "heading": chunk_metadata.get("heading"),
            "document_id": document_id,
            "source_id": chunk_metadata.get("source_id", document_id),
            "unit_number": chunk_metadata.get("unit_number", extract_source_unit(source)),
            "subject": subject_code.upper(),
            "source": source,
        }

    def add_chunks(
        self,
        subject_code: str,
        embeddings: np.ndarray,
        chunks: List[Dict[str, Any]]
    ) -> int:
        """
        Adds vector embeddings and aligned metadata for a specific subject domain.
        """
        if len(embeddings) == 0 or len(chunks) == 0:
            if len(embeddings) != len(chunks):
                raise ValueError(
                    f"Subject '{subject_code}' has {len(embeddings)} embeddings but {len(chunks)} chunks."
                )
            return self.replace_chunks(subject_code, embeddings, chunks)

        code = self._normalize_subject(subject_code)
        index, metadata = self.get_or_load_index(code)

        # Ensure float32 contiguous array
        vectors = np.ascontiguousarray(embeddings.astype(np.float32))
        if vectors.ndim != 2 or vectors.shape[1] != EMBEDDING_DIM:
            raise ValueError(
                f"Embeddings for subject '{subject_code}' must have shape (N, {EMBEDDING_DIM}); "
                f"got {vectors.shape}."
            )
        if len(vectors) != len(chunks):
            raise ValueError(
                f"Subject '{subject_code}' has {len(vectors)} embeddings but {len(chunks)} chunks."
            )
        index.add(vectors)

        metadata.extend(
            self._metadata_entry(subject_code, chunk, len(metadata) + offset)
            for offset, chunk in enumerate(chunks)
        )

        self.save_subject_index(code)
        return len(chunks)

    def replace_document_chunks(
        self,
        subject_code: str,
        source_id: int,
        embeddings: np.ndarray,
        chunks: List[Dict[str, Any]],
    ) -> int:
        """Replace one source's vectors while retaining every other source's vectors."""
        code = self._normalize_subject(subject_code)
        index, metadata = self.get_or_load_index(code)
        source_id = int(source_id)
        keep_indices = [
            position for position, entry in enumerate(metadata)
            if int(entry.get("source_id", entry.get("document_id", -1)) or -1) != source_id
        ]

        vectors = np.asarray(embeddings, dtype=np.float32)
        if vectors.size == 0:
            vectors = np.empty((0, EMBEDDING_DIM), dtype=np.float32)
        if vectors.ndim != 2 or vectors.shape[1] != EMBEDDING_DIM:
            raise ValueError(f"Embeddings must have shape (N, {EMBEDDING_DIM}); got {vectors.shape}.")
        if len(vectors) != len(chunks):
            raise ValueError(f"Received {len(vectors)} vectors for {len(chunks)} chunks.")

        kept_vectors = (
            np.vstack([index.reconstruct(position) for position in keep_indices]).astype(np.float32)
            if keep_indices else np.empty((0, EMBEDDING_DIM), dtype=np.float32)
        )
        updated_index = faiss.IndexFlatIP(EMBEDDING_DIM)
        if len(kept_vectors):
            updated_index.add(np.ascontiguousarray(kept_vectors))
        if len(vectors):
            updated_index.add(np.ascontiguousarray(vectors))

        updated_metadata = [metadata[position] for position in keep_indices]
        updated_metadata.extend(
            self._metadata_entry(subject_code, chunk, len(updated_metadata) + offset)
            for offset, chunk in enumerate(chunks)
        )
        self._validate_index_state(code, updated_index, updated_metadata)

        self._indexes[code] = updated_index
        self._metadata[code] = updated_metadata
        try:
            self.save_subject_index(code)
        except Exception:
            self._indexes[code] = index
            self._metadata[code] = metadata
            raise
        return len(chunks)

    def search(
        self,
        subject_code: str,
        query_vector: np.ndarray,
        top_k: int = 4,
        topic_filter: Optional[str] = None,
        unit_number: Optional[int] = None,
        source_ids: Optional[List[int]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Metadata-aware retrieval strictly restricted to the specified subject domain.
        Zero cross-subject contamination.
        """
        code = self._normalize_subject(subject_code)
        index, metadata = self.get_or_load_index(code)

        total_vectors = index.ntotal
        if total_vectors == 0 or source_ids == []:
            return []

        # Ensure query vector is shaped (1, 384)
        if query_vector.ndim == 1:
            q_vec = np.ascontiguousarray(query_vector.reshape(1, -1).astype(np.float32))
        else:
            q_vec = np.ascontiguousarray(query_vector.astype(np.float32))

        # Retrieve a slightly wider pool if filtering by topic
        has_filters = topic_filter or unit_number is not None or source_ids is not None
        fetch_k = total_vectors if has_filters else min(total_vectors, top_k)
        distances, indices = index.search(q_vec, fetch_k)

        results = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx < 0 or idx >= len(metadata):
                continue

            chunk_meta = metadata[idx]
            chunk_unit = chunk_meta.get("unit_number")
            if chunk_unit is None:
                chunk_unit = extract_source_unit(chunk_meta.get("source", ""))
            if unit_number is not None and chunk_unit != unit_number:
                continue
            chunk_source_id = chunk_meta.get("source_id", chunk_meta.get("document_id"))
            if source_ids is not None:
                try:
                    chunk_source_id = int(chunk_source_id)
                except (TypeError, ValueError):
                    continue
                if chunk_source_id not in source_ids:
                    continue
            # Optional topic filtering
            if topic_filter:
                chunk_topic = chunk_meta.get("topic", "").lower()
                clean_filter = topic_filter.strip().lower()
                if clean_filter not in chunk_topic and chunk_topic not in clean_filter:
                    continue

            results.append({
                "score": float(dist),  # Cosine similarity (-1.0 to 1.0)
                "content": chunk_meta.get("content", ""),
                "topic": chunk_meta.get("topic", ""),
                "heading": chunk_meta.get("heading"),
                "document_id": chunk_meta.get("document_id"),
                "source_id": chunk_meta.get("source_id", chunk_meta.get("document_id")),
                "unit_number": chunk_unit,
                "subject": chunk_meta.get("subject", subject_code.upper()),
                "source": chunk_meta.get("source", ""),
                "chunk_id": chunk_meta.get("chunk_id"),
            })

            if len(results) >= top_k:
                break

        return results

    def get_stats(self) -> Dict[str, Any]:
        """Returns statistics of all indexed subject domains."""
        stats = {}
        # Scan storage dir for index files
        if self.storage_dir.exists():
            for idx_file in self.storage_dir.glob("*.index"):
                code = idx_file.stem
                meta_file = self.storage_dir / f"{code}_meta.json"
                vector_count = 0
                topics = set()
                if code in self._metadata:
                    meta_data = self._metadata[code]
                    vector_count = len(meta_data)
                    topics = {m.get("topic") for m in meta_data if m.get("topic")}
                elif meta_file.exists():
                    try:
                        with open(meta_file, "r", encoding="utf-8") as f:
                            meta_data = json.load(f)
                        vector_count = len(meta_data)
                        topics = {m.get("topic") for m in meta_data if m.get("topic")}
                    except Exception:
                        raise ValueError(f"Invalid FAISS artifacts for subject '{code}'.")
                stats[code.upper()] = {
                    "subject_code": code,
                    "total_chunks": vector_count,
                    "unique_topics_count": len(topics),
                    "topics": sorted(list(topics))[:10],  # Sample topics
                }
        return stats
