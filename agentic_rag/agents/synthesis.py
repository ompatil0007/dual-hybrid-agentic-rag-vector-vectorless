"""
Agent 6: Answer Synthesis & Citation Engine.
Formulates grounded answers strictly backed by retrieved evidence chunks.
Embeds explicit inline citations and generates structured source attribution.
"""

import time
from typing import List
from agentic_rag.contracts import Chunk, AnswerResult
from agentic_rag.llm import get_brain


def synthesize_final_answer(query: str, chunks: List[Chunk]) -> AnswerResult:
    """Generate cited answer from validated chunks."""
    start_time = time.time()
    brain = get_brain()
    result = brain.synthesize_answer(query, chunks)
    result.execution_time_ms = round((time.time() - start_time) * 1000, 2)
    return result
