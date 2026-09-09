"""
Semantic Embedding Engine for Vector Retrieval.
Supports SentenceTransformers (all-MiniLM-L6-v2) with deterministic fallback.
"""

import math
import hashlib
import numpy as np
from typing import List, Optional
from agentic_rag.config import settings

_MODEL_INSTANCE = None
_USING_FALLBACK = False


def _get_sentence_transformer():
    global _MODEL_INSTANCE, _USING_FALLBACK
    if _MODEL_INSTANCE is not None or _USING_FALLBACK:
        return _MODEL_INSTANCE

    try:
        from sentence_transformers import SentenceTransformer
        _MODEL_INSTANCE = SentenceTransformer(settings.embedding_model)
        return _MODEL_INSTANCE
    except Exception as e:
        # Graceful fallback to deterministic local embedding
        _USING_FALLBACK = True
        return None


def get_embedding(text: str) -> List[float]:
    """Generate dense vector embedding for a given text."""
    model = _get_sentence_transformer()
    if model is not None:
        try:
            vec = model.encode(text, normalize_embeddings=True)
            return vec.tolist()
        except Exception:
            pass

    # High-dimension deterministic bag-of-words / character n-gram pseudo-embedding fallback
    return _deterministic_fallback_embedding(text, dim=384)


def get_embeddings_batch(texts: List[str]) -> List[List[float]]:
    """Batch embedding generation."""
    if not texts:
        return []
    model = _get_sentence_transformer()
    if model is not None:
        try:
            vecs = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            return [v.tolist() for v in vecs]
        except Exception:
            pass

    return [_deterministic_fallback_embedding(t, dim=384) for t in texts]


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    """Compute cosine similarity between two unit-normalized or raw vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    a = np.array(vec_a, dtype=np.float32)
    b = np.array(vec_b, dtype=np.float32)
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


def _deterministic_fallback_embedding(text: str, dim: int = 384) -> List[float]:
    """
    Deterministic pseudo-semantic vector representation based on term hashing & n-grams.
    Guarantees deterministic cosine similarity behavior even in zero-dependency environments.
    """
    words = text.lower().replace("\n", " ").split()
    vec = np.zeros(dim, dtype=np.float32)
    if not words:
        return vec.tolist()

    for i, word in enumerate(words):
        # Hash word
        h = int(hashlib.md5(word.encode("utf-8")).hexdigest(), 16)
        idx1 = h % dim
        idx2 = (h >> 8) % dim
        weight = 1.0 / (1.0 + 0.1 * min(i, 20))
        vec[idx1] += weight
        vec[idx2] += weight * 0.5

        # Bigram features
        if i > 0:
            bigram = f"{words[i-1]}_{word}"
            h_bi = int(hashlib.md5(bigram.encode("utf-8")).hexdigest(), 16)
            idx_bi = h_bi % dim
            vec[idx_bi] += 1.5

    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    return vec.tolist()
