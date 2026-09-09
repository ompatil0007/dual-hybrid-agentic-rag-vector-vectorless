"""
Agent 2: Semantic & Structural Chunker.
Splits Document contracts along hierarchical section boundaries.
Preserves outline breadcrumbs (section_path), respects sentence boundaries,
and avoids creating arbitrary fixed-size token splits.
"""

import re
from typing import List, Tuple
from agentic_rag.contracts import Document, Chunk, Block
from agentic_rag.config import settings


def chunk_document(document: Document) -> List[Chunk]:
    """
    Produce semantic structural chunks from parsed Document contract.
    Groups content by section_path and splits prose if token count exceeds max_tokens.
    """
    if not document.blocks and document.normalized_text:
        # Fallback if no blocks parsed
        return _chunk_raw_text(document)

    chunks: List[Chunk] = []
    chunk_counter = 1

    # Group blocks by their section_path
    section_groups: List[Tuple[str, str, List[Block]]] = []
    current_sec_path = None
    current_heading = ""
    current_blocks: List[Block] = []

    for block in document.blocks:
        if block.type == "heading":
            if current_blocks:
                section_groups.append((current_sec_path or "Root", current_heading, current_blocks))
                current_blocks = []
            current_sec_path = block.section_path
            current_heading = block.content
        else:
            if current_sec_path is None:
                current_sec_path = block.section_path or "Root"
            current_blocks.append(block)

    if current_blocks:
        section_groups.append((current_sec_path or "Root", current_heading, current_blocks))

    # Process each section group into one or more chunks
    for sec_path, heading, blocks in section_groups:
        combined_text = "\n\n".join([b.content for b in blocks]).strip()
        if not combined_text:
            continue

        tokens = _estimate_tokens(combined_text)

        if tokens <= settings.max_chunk_tokens:
            chunk_id = f"{document.doc_id}_c{chunk_counter:03d}"
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    doc_id=document.doc_id,
                    section_path=sec_path,
                    heading=heading,
                    text=combined_text,
                    token_count=tokens,
                    metadata={"source": document.filename, "block_count": len(blocks)},
                )
            )
            chunk_counter += 1
        else:
            # Split large sections into sub-chunks at sentence boundaries
            sub_chunks = _split_prose(combined_text, settings.max_chunk_tokens)
            for part_idx, part_text in enumerate(sub_chunks, start=1):
                part_tokens = _estimate_tokens(part_text)
                chunk_id = f"{document.doc_id}_c{chunk_counter:03d}"
                chunks.append(
                    Chunk(
                        chunk_id=chunk_id,
                        doc_id=document.doc_id,
                        section_path=sec_path,
                        heading=f"{heading} (Part {part_idx})" if heading else f"Part {part_idx}",
                        text=part_text,
                        token_count=part_tokens,
                        metadata={
                            "source": document.filename,
                            "part": part_idx,
                            "total_parts": len(sub_chunks),
                        },
                    )
                )
                chunk_counter += 1

    return chunks


def _estimate_tokens(text: str) -> int:
    """Approximate token count (1 token ≈ 4 chars or 0.75 words)."""
    words = text.split()
    return max(1, int(len(words) * 1.3))


def _split_prose(text: str, max_tokens: int) -> List[str]:
    """Split large prose at sentence boundaries preserving maximum context."""
    sentences = re.split(r"(?<=[.!?\n])\s+", text)
    chunks = []
    current_sentences = []
    current_tokens = 0

    for sent in sentences:
        sent_tokens = _estimate_tokens(sent)
        if current_tokens + sent_tokens > max_tokens and current_sentences:
            chunks.append(" ".join(current_sentences).strip())
            current_sentences = [sent]
            current_tokens = sent_tokens
        else:
            current_sentences.append(sent)
            current_tokens += sent_tokens

    if current_sentences:
        chunks.append(" ".join(current_sentences).strip())

    return chunks if chunks else [text]


def _chunk_raw_text(document: Document) -> List[Chunk]:
    """Fallback chunking for raw unstructured text."""
    sub_texts = _split_prose(document.normalized_text, settings.max_chunk_tokens)
    chunks = []
    for i, t in enumerate(sub_texts, start=1):
        chunks.append(
            Chunk(
                chunk_id=f"{document.doc_id}_c{i:03d}",
                doc_id=document.doc_id,
                section_path=document.title,
                heading=f"Section {i}",
                text=t,
                token_count=_estimate_tokens(t),
                metadata={"source": document.filename},
            )
        )
    return chunks
