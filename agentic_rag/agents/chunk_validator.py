"""
Agent 3: Chunk Validation Quality Gate.
Evaluates chunk boundary integrity, semantic coherence, and outline coverage.
Ensures document preparation meets quality standards before vector indexing.
"""

from typing import List
from agentic_rag.contracts import Document, Chunk, ChunkValidationResult
from agentic_rag.llm import get_brain


def validate_chunk_pool(document: Document, chunks: List[Chunk]) -> ChunkValidationResult:
    """Run Chunk Validation Gate using the active LLM or heuristic brain."""
    brain = get_brain()
    return brain.validate_chunks(document, chunks)
