import threading
from typing import List, TYPE_CHECKING
import numpy as np

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer


class EmbeddingService:
    """
    Singleton service managing the all-MiniLM-L6-v2 embedding model on CPU.
    Produces L2-normalized 384-dimensional embeddings for exact cosine similarity via FAISS IndexFlatIP.
    """
    _instance = None
    _lock = threading.Lock()
    MODEL_NAME = "all-MiniLM-L6-v2"
    EMBEDDING_DIM = 384

    def __init__(self):
        # Lazy load model on CPU
        self._model = None

    @classmethod
    def get_instance(cls) -> "EmbeddingService":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    @property
    def model(self) -> "SentenceTransformer":
        if self._model is None:
            with self._lock:
                if self._model is None:
                    import os
                    os.environ.setdefault("HF_HUB_OFFLINE", "1")
                    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
                    from sentence_transformers import SentenceTransformer

                    # Explicitly load on CPU; prefer local cached weights to avoid network timeouts
                    try:
                        self._model = SentenceTransformer(self.MODEL_NAME, device="cpu", local_files_only=True)
                    except Exception:
                        self._model = SentenceTransformer(self.MODEL_NAME, device="cpu")
        return self._model

    def embed_text(self, text: str) -> np.ndarray:
        """Embed a single text string into a normalized 1D float32 vector."""
        if not text or not text.strip():
            # Return zero vector if empty
            return np.zeros(self.EMBEDDING_DIM, dtype=np.float32)
        vec = self.model.encode(text.strip(), convert_to_numpy=True, normalize_embeddings=True)
        return vec.astype(np.float32)

    def embed_texts(self, texts: List[str], batch_size: int = 32) -> np.ndarray:
        """Embed a batch of text strings into a 2D float32 array (N, 384)."""
        if not texts:
            return np.empty((0, self.EMBEDDING_DIM), dtype=np.float32)
        clean_texts = [t.strip() if t and t.strip() else "empty" for t in texts]
        vectors = self.model.encode(
            clean_texts,
            batch_size=batch_size,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return vectors.astype(np.float32)
