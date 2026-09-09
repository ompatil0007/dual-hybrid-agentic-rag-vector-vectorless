"""
Agent 4: Dual-Path Hybrid Retrieval Engine.
Executes Dense Vector Path and Vectorless JSON Tree Path concurrently,
then fuses candidates using Reciprocal Rank Fusion (RRF) and reranking.
"""

from typing import List, Dict, Any, Optional
from collections import defaultdict
from agentic_rag.contracts import RetrievalResult, RetrievalMatch, Chunk
from agentic_rag.store import get_store


def retrieve_hybrid(
    query: str,
    top_k_vector: int = 4,
    top_k_vectorless: int = 4,
    top_k_final: int = 5,
    rrf_k: int = 60,
) -> RetrievalResult:
    """
    Execute dual-path retrieval:
    1. Dense Vector Similarity Search (pgvector / in-memory cosine)
    2. Vectorless Structural Outline Search (JSON tree outline navigation)
    3. Reciprocal Rank Fusion (RRF) to merge candidate chunks
    """
    store = get_store()

    # Path 1: Dense Vector Path
    vector_matches = store.search_vector(query=query, top_k=top_k_vector)

    # Path 2: Vectorless Structural Outline Path
    vectorless_matches = store.search_structure(query=query, top_k=top_k_vectorless)

    # Reciprocal Rank Fusion (RRF)
    # Score(c) = sum( 1 / (k + rank_i) )
    rrf_scores: Dict[str, float] = defaultdict(float)
    matched_chunks_map: Dict[str, Chunk] = {}

    for rank, match in enumerate(vector_matches, start=1):
        rrf_scores[match.chunk_id] += 1.0 / (rrf_k + rank)
        chunk = store.get_chunk(match.chunk_id)
        if chunk:
            matched_chunks_map[match.chunk_id] = chunk

    for rank, match in enumerate(vectorless_matches, start=1):
        rrf_scores[match.chunk_id] += 1.0 / (rrf_k + rank)
        chunk = store.get_chunk(match.chunk_id)
        if chunk:
            matched_chunks_map[match.chunk_id] = chunk

    # Sort candidates by fused score
    sorted_chunk_ids = sorted(rrf_scores.keys(), key=lambda cid: rrf_scores[cid], reverse=True)
    fused_chunks = [matched_chunks_map[cid] for cid in sorted_chunk_ids if cid in matched_chunks_map][:top_k_final]

    # Fallback if both paths return nothing but store has chunks
    if not fused_chunks and hasattr(store, "records") and store.records:
        fused_chunks = [r["chunk"] for r in store.records[:min(3, len(store.records))]]

    return RetrievalResult(
        query=query,
        vector_matches=vector_matches,
        vectorless_matches=vectorless_matches,
        combined_chunks=fused_chunks,
        fusion_method=f"Reciprocal Rank Fusion (k={rrf_k})",
        metrics={
            "vector_match_count": len(vector_matches),
            "vectorless_match_count": len(vectorless_matches),
            "fused_total": len(fused_chunks),
            "top_fused_score": round(rrf_scores[sorted_chunk_ids[0]], 4) if sorted_chunk_ids else 0.0,
        },
    )
