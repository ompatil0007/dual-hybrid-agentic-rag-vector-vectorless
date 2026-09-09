"""
High-Level Pipeline Interface for Agentic RAG Swarm.
"""

from typing import Optional
from agentic_rag.contracts import PipelineResult
from agentic_rag.orchestrator import get_orchestrator


class AgenticRAG:
    """Convenience wrapper for orchestrating Agentic RAG Swarm."""

    def __init__(self):
        self.orchestrator = get_orchestrator()

    def ingest(
        self,
        file_path: Optional[str] = None,
        raw_text: Optional[str] = None,
        filename: str = "document.md",
    ) -> PipelineResult:
        """Ingest document through Agents 1, 2, 3."""
        return self.orchestrator.run_ingestion_pipeline(
            file_path=file_path, raw_text=raw_text, filename=filename
        )

    def ask(self, query: str) -> PipelineResult:
        """Query ingested document through Agents 4, 5, 6 with feedback loops."""
        return self.orchestrator.run_query_pipeline(query=query)

    def status(self):
        """Get current store and pipeline status."""
        return self.orchestrator.store.get_status()

    def reset(self):
        """Reset the vector and structural store."""
        self.orchestrator.store.clear()
