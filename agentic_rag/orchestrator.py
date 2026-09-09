"""
Multi-Agent Swarm Orchestrator.
Manages the end-to-end lifecycle of document ingestion, quality gates,
dual-path hybrid retrieval, automated retry loops, and answer synthesis.
"""

import time
from typing import List, Optional
from agentic_rag.contracts import (
    Document,
    Chunk,
    ChunkValidationResult,
    RetrievalResult,
    RetrievalValidationResult,
    AnswerResult,
    PipelineResult,
)
from agentic_rag.agents.ingestion import ingest_file, ingest_text
from agentic_rag.agents.chunking import chunk_document
from agentic_rag.agents.chunk_validator import validate_chunk_pool
from agentic_rag.agents.retrieval import retrieve_hybrid
from agentic_rag.agents.retrieval_validator import validate_retrieved_context
from agentic_rag.agents.synthesis import synthesize_final_answer
from agentic_rag.store import get_store
from agentic_rag.config import settings


class SwarmOrchestrator:
    """Coordinates the 6-agent swarm pipeline."""

    def __init__(self):
        self.store = get_store()

    def run_ingestion_pipeline(
        self,
        file_path: Optional[str] = None,
        raw_text: Optional[str] = None,
        filename: str = "document.md",
    ) -> PipelineResult:
        """
        Executes Ingestion Workflow:
        Agent 1 (Ingestion) -> Agent 2 (Chunking) -> Agent 3 (Chunk Validation Gate) -> Store Indexing.
        """
        start_time = time.time()
        logs: List[str] = []

        logs.append("[Orchestrator] Initializing Document Ingestion Pipeline...")

        # Stage 1: Ingestion & Structural Parser
        logs.append(f"[Agent 1: Ingestion] Parsing structure and building JSON outline for '{filename}'...")
        try:
            if file_path:
                document: Document = ingest_file(file_path)
            elif raw_text:
                document: Document = ingest_text(raw_text, filename=filename)
            else:
                raise ValueError("Either file_path or raw_text must be provided.")
        except Exception as e:
            logs.append(f"[Agent 1: Ingestion] ERROR: {str(e)}")
            return PipelineResult(
                stage="Agent 1: Ingestion",
                status="error",
                logs=logs,
                execution_time_ms=round((time.time() - start_time) * 1000, 2),
            )

        logs.append(
            f"[Agent 1: Ingestion] Extracted {len(document.outline)} outline headings and {len(document.blocks)} blocks. Document ID: {document.doc_id}"
        )

        # Stage 2: Semantic Chunker
        logs.append("[Agent 2: Semantic Chunker] Dividing document along hierarchical section boundaries...")
        chunks: List[Chunk] = chunk_document(document)
        logs.append(f"[Agent 2: Semantic Chunker] Generated {len(chunks)} semantic chunks with outline breadcrumbs.")

        # Stage 3: Chunk Validation Gate
        logs.append("[Agent 3: Chunk Validator] Validating chunk coherence and boundary integrity...")
        chunk_val: ChunkValidationResult = validate_chunk_pool(document, chunks)
        logs.append(
            f"[Agent 3: Chunk Validator] Gate Status: {chunk_val.status.upper()} (Coherence: {chunk_val.coherence_score:.2f}, Boundary Quality: {chunk_val.boundary_quality:.2f})"
        )

        if chunk_val.status == "fail":
            logs.append("[Agent 3: Chunk Validator] Document failed chunk quality gate.")
            return PipelineResult(
                stage="Agent 3: Chunk Validation Gate",
                status="validation_failed",
                document=document,
                chunks=chunks,
                chunk_validation=chunk_val,
                logs=logs,
                execution_time_ms=round((time.time() - start_time) * 1000, 2),
            )

        # Index into Store
        logs.append("[Orchestrator] Storing document outline and indexing chunk embeddings...")
        self.store.add_document(document)
        self.store.add_chunks(chunks)
        status = self.store.get_status()
        logs.append(f"[Orchestrator] Pipeline Ingestion Complete. Active Store Records: {status.get('chunk_count', 0)} ({status.get('store_type', 'in_memory')})")

        return PipelineResult(
            stage="Ingestion Complete",
            status="success",
            document=document,
            chunks=chunks,
            chunk_validation=chunk_val,
            logs=logs,
            execution_time_ms=round((time.time() - start_time) * 1000, 2),
        )

    def run_query_pipeline(self, query: str) -> PipelineResult:
        """
        Executes Query Workflow:
        Agent 4 (Hybrid Retrieval) -> Agent 5 (Context Validator) -> [Feedback Retry Loop] -> Agent 6 (Synthesis).
        """
        start_time = time.time()
        logs: List[str] = []

        logs.append(f"[Orchestrator] Received Query: \"{query}\"")

        # Check Store Status
        store_status = self.store.get_status()
        if not store_status["has_data"]:
            logs.append("[Orchestrator] Store is currently empty! Please ingest a document first.")
            return PipelineResult(
                stage="Store Check",
                status="error",
                logs=logs,
                execution_time_ms=round((time.time() - start_time) * 1000, 2),
            )

        current_query = query
        retries = 0
        max_retries = settings.max_retrieval_retries

        retrieval_res: Optional[RetrievalResult] = None
        val_res: Optional[RetrievalValidationResult] = None

        while retries <= max_retries:
            # Stage 4: Dual-Path Hybrid Retrieval
            logs.append(
                f"[Agent 4: Hybrid Retrieval] Executing Dense Vector + Vectorless Outline Search (Attempt {retries+1}/{max_retries+1})..."
            )
            top_k_boost = min(8, 4 + retries * 2)
            retrieval_res = retrieve_hybrid(
                query=current_query,
                top_k_vector=top_k_boost,
                top_k_vectorless=top_k_boost,
                top_k_final=min(6, 4 + retries),
            )
            logs.append(
                f"[Agent 4: Hybrid Retrieval] Retrieved {len(retrieval_res.vector_matches)} vector matches, "
                f"{len(retrieval_res.vectorless_matches)} vectorless outline matches -> {len(retrieval_res.combined_chunks)} fused candidates."
            )

            # Stage 5: Context Validation Gate
            logs.append("[Agent 5: Context Validator] Inspecting sufficiency, groundedness risk, and relevance share...")
            val_res = validate_retrieved_context(
                query=query, chunks=retrieval_res.combined_chunks, retry_count=retries
            )
            logs.append(
                f"[Agent 5: Context Validator] Verdict: {val_res.status.upper()} | Sufficiency: {val_res.sufficiency:.2f} | Groundedness Risk: {val_res.groundedness_risk:.2f} | Relevant Share: {val_res.relevant_share:.2f}"
            )

            if val_res.status == "pass":
                logs.append("[Agent 5: Context Validator] Context Gate Passed! Proceeding to Synthesis.")
                break
            else:
                retries += 1
                if retries <= max_retries:
                    logs.append(
                        f"[Agent 5: Context Validator] Gate Rejected: {val_res.reason}. Actionable Feedback: \"{val_res.retry_feedback}\""
                    )
                    logs.append(f"[Orchestrator] Triggering Feedback Loop: Expanding search depth & reformulating query...")
                else:
                    logs.append(
                        f"[Agent 5: Context Validator] Retrieval could not satisfy validator after {max_retries} retries: {val_res.reason}"
                    )

        if val_res and val_res.status != "pass":
            return PipelineResult(
                stage="Agent 5: Context Validation Gate",
                status="validation_failed",
                retrieval=retrieval_res,
                retrieval_validation=val_res,
                logs=logs,
                execution_time_ms=round((time.time() - start_time) * 1000, 2),
            )

        # Stage 6: Answer Synthesis
        logs.append("[Agent 6: Answer Synthesis] Synthesizing grounded response with source chunk citations...")
        answer_res: AnswerResult = synthesize_final_answer(
            query=query, chunks=retrieval_res.combined_chunks if retrieval_res else []
        )
        logs.append(
            f"[Agent 6: Answer Synthesis] Generated response with {len(answer_res.citations)} explicit citations (Confidence: {answer_res.confidence*100:.0f}%)."
        )

        return PipelineResult(
            stage="Query Pipeline Complete",
            status="success",
            retrieval=retrieval_res,
            retrieval_validation=val_res,
            answer=answer_res,
            logs=logs,
            execution_time_ms=round((time.time() - start_time) * 1000, 2),
        )


# Global Orchestrator instance
_GLOBAL_ORCHESTRATOR = SwarmOrchestrator()


def get_orchestrator() -> SwarmOrchestrator:
    """Get global orchestrator instance."""
    return _GLOBAL_ORCHESTRATOR
