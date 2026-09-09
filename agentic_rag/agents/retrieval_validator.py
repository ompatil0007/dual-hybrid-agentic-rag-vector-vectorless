"""
Agent 5: Context Validation Quality Gate.
Evaluates sufficiency, groundedness risk, and relevant share of retrieved evidence.
Triggers feedback retry loop if retrieved context is insufficient or off-target.
"""

from typing import List
from agentic_rag.contracts import Chunk, RetrievalValidationResult
from agentic_rag.llm import get_brain


def validate_retrieved_context(
    query: str, chunks: List[Chunk], retry_count: int = 0
) -> RetrievalValidationResult:
    """Run Context Validation Gate using active LLM judge or heuristic brain."""
    brain = get_brain()
    return brain.validate_retrieval(query, chunks, retry_count=retry_count)
