"""
Data Contracts and Schema Definitions for Agentic RAG Swarm.
Uses Pydantic V2 for strict validation, serialization, and JSON tree schemas.
"""

from typing import List, Dict, Any, Optional, Literal
from pydantic import BaseModel, Field


class OutlineNode(BaseModel):
    """Represents a node in the vectorless hierarchical document outline."""
    heading: str = Field(..., description="Heading title text")
    level: int = Field(..., ge=1, le=6, description="Heading level (1=H1, 2=H2, etc.)")
    start_offset: int = Field(default=0, ge=0, description="Character offset in normalized text")
    end_offset: int = Field(default=0, ge=0, description="Ending character offset")
    section_path: str = Field(..., description="Hierarchical breadcrumb path e.g. Root > Sec 1 > Sub 1")
    parent_heading: Optional[str] = Field(default=None, description="Immediate parent heading")


class Block(BaseModel):
    """Represents a structural block of content (heading, paragraph, table, list)."""
    block_id: str = Field(..., description="Unique block identifier")
    type: Literal["heading", "paragraph", "table", "list", "code", "meta"] = Field(
        default="paragraph", description="Type of document block"
    )
    content: str = Field(..., description="Raw text content of the block")
    section_path: str = Field(..., description="Full section hierarchy breadcrumb")
    heading_level: Optional[int] = Field(default=None, description="Level if type is heading")
    page_number: Optional[int] = Field(default=None, description="Page number for PDF documents")


class Document(BaseModel):
    """Structured Document Contract produced by Agent 1 (Ingestion)."""
    doc_id: str = Field(..., description="Unique document ID (hash or slug)")
    title: str = Field(..., description="Document title extracted from metadata or first H1")
    filename: str = Field(default="untitled.md", description="Original filename")
    file_type: Literal["markdown", "pdf", "text"] = Field(default="markdown")
    outline: List[OutlineNode] = Field(default_factory=list, description="Vectorless JSON outline tree")
    blocks: List[Block] = Field(default_factory=list, description="Parsed structural blocks")
    normalized_text: str = Field(default="", description="Cleaned normalized document text")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Metadata dictionary (e.g. pages, author)")


class Chunk(BaseModel):
    """Semantic Chunk produced by Agent 2 (Chunking)."""
    chunk_id: str = Field(..., description="Globally unique chunk identifier (e.g. doc-c001)")
    doc_id: str = Field(..., description="Parent document identifier")
    section_path: str = Field(..., description="Hierarchical breadcrumb linking back to outline tree")
    heading: str = Field(default="", description="Section heading context")
    text: str = Field(..., description="Full prose content of chunk")
    token_count: int = Field(..., ge=0, description="Approximate or exact token count")
    embedding: Optional[List[float]] = Field(default=None, description="Dense vector embedding")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional chunk attributes")


class ChunkValidationResult(BaseModel):
    """Quality gate result produced by Agent 3 (Chunk Validation Gate)."""
    status: Literal["pass", "fail", "warning"] = Field(..., description="Validation outcome")
    coherence_score: float = Field(..., ge=0.0, le=1.0, description="Semantic coherence metric (0-1)")
    boundary_quality: float = Field(..., ge=0.0, le=1.0, description="Structural boundary score (0-1)")
    total_chunks: int = Field(..., ge=0)
    passed_chunks: int = Field(..., ge=0)
    issues: List[str] = Field(default_factory=list, description="Diagnostic list of detected issues")
    metrics: Dict[str, Any] = Field(default_factory=dict, description="Detailed breakdown metrics")


class RetrievalMatch(BaseModel):
    """Individual retrieved chunk candidate from either Vector or Vectorless path."""
    chunk_id: str = Field(..., description="Matched chunk ID")
    text: str = Field(..., description="Chunk content")
    section_path: str = Field(..., description="Hierarchical section path")
    heading: str = Field(default="", description="Section heading")
    source_type: Literal["vector", "vectorless", "hybrid"] = Field(
        ..., description="Retrieval mechanism used"
    )
    score: float = Field(..., description="Similarity score or rank score")
    rank: int = Field(..., ge=1, description="Rank position in specific path")
    reason: str = Field(default="", description="Explanation of why this match was retrieved")


class RetrievalResult(BaseModel):
    """Dual-path retrieval result produced by Agent 4 (Hybrid Retrieval)."""
    query: str = Field(..., description="User query executed")
    vector_matches: List[RetrievalMatch] = Field(default_factory=list, description="Matches from Dense Vector path")
    vectorless_matches: List[RetrievalMatch] = Field(default_factory=list, description="Matches from JSON Tree path")
    combined_chunks: List[Chunk] = Field(default_factory=list, description="Fused candidate chunks for validation")
    fusion_method: str = Field(default="reciprocal_rank_fusion", description="Fusion algorithm used")
    metrics: Dict[str, Any] = Field(default_factory=dict, description="Retrieval statistics")


class RetrievalValidationResult(BaseModel):
    """Context validation gate result produced by Agent 5 (Context Validator)."""
    status: Literal["pass", "fail"] = Field(..., description="Validation gate verdict")
    sufficiency: float = Field(..., ge=0.0, le=1.0, description="Evidence sufficiency score (0-1)")
    groundedness_risk: float = Field(..., ge=0.0, le=1.0, description="Risk of hallucination (0-1)")
    relevant_share: float = Field(..., ge=0.0, le=1.0, description="Proportion of relevant chunks (0-1)")
    reason: str = Field(..., description="Detailed diagnostic rationale")
    retry_feedback: Optional[str] = Field(
        default=None, description="Actionable query reformulation feedback if gate fails"
    )
    retry_count: int = Field(default=0, ge=0, description="Number of retries attempted")


class Citation(BaseModel):
    """Explicit citation linking generated statement back to source chunk."""
    citation_id: int = Field(..., ge=1)
    chunk_id: str = Field(...)
    section_path: str = Field(...)
    snippet: str = Field(..., description="Key supporting text quote")
    relevance_note: str = Field(default="")


class AnswerResult(BaseModel):
    """Synthesized response produced by Agent 6 (Answer Synthesis)."""
    answer: str = Field(..., description="Grounded synthesized response")
    citations: List[Citation] = Field(default_factory=list, description="Explicit chunk citations")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score")
    sources_used: List[str] = Field(default_factory=list, description="List of chunk IDs cited")
    model_used: str = Field(default="Heuristic/NIM", description="LLM model or brain used")
    execution_time_ms: float = Field(default=0.0)


class PipelineResult(BaseModel):
    """Unified result container returned by the Orchestrator."""
    stage: str = Field(..., description="Current or completed stage name")
    status: Literal["success", "error", "validation_failed"] = Field(...)
    document: Optional[Document] = Field(default=None)
    chunks: Optional[List[Chunk]] = Field(default=None)
    chunk_validation: Optional[ChunkValidationResult] = Field(default=None)
    retrieval: Optional[RetrievalResult] = Field(default=None)
    retrieval_validation: Optional[RetrievalValidationResult] = Field(default=None)
    answer: Optional[AnswerResult] = Field(default=None)
    logs: List[str] = Field(default_factory=list, description="Execution terminal logs")
    execution_time_ms: float = Field(default=0.0)
