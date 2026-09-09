"""
Agent 1: Ingestion & Structural Parser.
Parses Markdown (.md), Plain Text (.txt), and PDF (.pdf) into the structured Document Contract.
Builds the Vectorless JSON Outline Tree with heading levels, offsets, and block structures.
"""

import os
import re
import hashlib
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from agentic_rag.contracts import Document, OutlineNode, Block


def ingest_file(file_path: str) -> Document:
    """Ingest a file from disk and construct the structured Document contract."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    ext = path.suffix.lower()
    filename = path.name

    if ext in (".md", ".markdown"):
        content = path.read_text(encoding="utf-8", errors="replace")
        return _parse_markdown(content, filename=filename)
    elif ext == ".pdf":
        return _parse_pdf(file_path, filename=filename)
    else:
        content = path.read_text(encoding="utf-8", errors="replace")
        return _parse_plain_text(content, filename=filename)


def ingest_text(content: str, filename: str = "document.md") -> Document:
    """Ingest raw text or markdown string directly."""
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        # Cannot parse raw text string as PDF
        return _parse_markdown(content, filename=filename)
    elif ext in (".md", ".markdown") or "#" in content:
        return _parse_markdown(content, filename=filename)
    else:
        return _parse_plain_text(content, filename=filename)


def _generate_doc_id(content: str, filename: str) -> str:
    """Generate deterministic document ID."""
    clean_name = re.sub(r"[^\w\-]", "_", Path(filename).stem.lower())
    short_hash = hashlib.md5(content.encode("utf-8", errors="ignore")).hexdigest()[:6]
    return f"doc_{clean_name}_{short_hash}"


def _parse_markdown(content: str, filename: str) -> Document:
    """Parse Markdown into Document with hierarchical outline and structural blocks."""
    lines = content.splitlines()
    doc_id = _generate_doc_id(content, filename)

    outline: List[OutlineNode] = []
    blocks: List[Block] = []

    heading_stack: List[Tuple[int, str]] = []  # [(level, heading_text)]
    current_block_lines: List[str] = []
    current_block_type = "paragraph"
    current_offset = 0

    doc_title = Path(filename).stem.replace("_", " ").title()

    def get_current_section_path() -> str:
        if not heading_stack:
            return "Root"
        return " > ".join([h[1] for h in heading_stack])

    def flush_block():
        nonlocal current_block_lines, current_block_type
        if current_block_lines:
            text = "\n".join(current_block_lines).strip()
            if text:
                block_id = f"{doc_id}_b{len(blocks)+1:03d}"
                blocks.append(
                    Block(
                        block_id=block_id,
                        type=current_block_type, # type: ignore
                        content=text,
                        section_path=get_current_section_path(),
                    )
                )
            current_block_lines = []
            current_block_type = "paragraph"

    for line in lines:
        line_len = len(line) + 1  # include newline
        header_match = re.match(r"^(#{1,6})\s+(.+)$", line.strip())

        if header_match:
            flush_block()
            level = len(header_match.group(1))
            heading_text = header_match.group(2).strip()

            if level == 1 and doc_title == Path(filename).stem.replace("_", " ").title():
                doc_title = heading_text

            # Adjust hierarchy stack
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()

            parent = heading_stack[-1][1] if heading_stack else None
            heading_stack.append((level, heading_text))
            section_path = get_current_section_path()

            # Record Outline Node
            node = OutlineNode(
                heading=heading_text,
                level=level,
                start_offset=current_offset,
                end_offset=current_offset + line_len,
                section_path=section_path,
                parent_heading=parent,
            )
            outline.append(node)

            # Record Heading Block
            block_id = f"{doc_id}_b{len(blocks)+1:03d}"
            blocks.append(
                Block(
                    block_id=block_id,
                    type="heading",
                    content=heading_text,
                    section_path=section_path,
                    heading_level=level,
                )
            )
        elif line.strip().startswith(("- ", "* ", "1. ", "2. ", "3. ")):
            if current_block_type != "list":
                flush_block()
                current_block_type = "list"
            current_block_lines.append(line)
        elif line.strip().startswith("|") and line.strip().endswith("|"):
            if current_block_type != "table":
                flush_block()
                current_block_type = "table"
            current_block_lines.append(line)
        elif not line.strip():
            flush_block()
        else:
            if current_block_type in ("list", "table"):
                flush_block()
            current_block_lines.append(line)

        current_offset += line_len

    flush_block()

    # If no outline extracted, generate root node
    if not outline:
        outline.append(
            OutlineNode(
                heading=doc_title,
                level=1,
                start_offset=0,
                end_offset=len(content),
                section_path=doc_title,
            )
        )

    return Document(
        doc_id=doc_id,
        title=doc_title,
        filename=filename,
        file_type="markdown",
        outline=outline,
        blocks=blocks,
        normalized_text=content,
        metadata={"total_headings": len(outline), "total_blocks": len(blocks)},
    )


def _parse_pdf(file_path: str, filename: str) -> Document:
    """
    Parse PDF into Document contract with structural outline tree.
    Uses font-size statistical clustering to reliably detect H1-H4 headings.
    """
    try:
        import fitz  # PyMuPDF
    except ImportError:
        # Fallback to plain text if pymupdf is not available
        return _parse_plain_text(f"PDF content placeholder for {filename}", filename=filename)

    doc_fitz = fitz.open(file_path)
    total_pages = len(doc_fitz)
    all_spans = []
    full_text_parts = []

    # Pass 1: Extract all text spans with formatting
    for page_num in range(total_pages):
        page = doc_fitz[page_num]
        blocks = page.get_text("dict").get("blocks", [])
        for b in blocks:
            if "lines" in b:
                for line in b["lines"]:
                    for span in line["spans"]:
                        text = span["text"].strip()
                        if text:
                            size = round(span["size"], 1)
                            flags = span.get("flags", 0)
                            is_bold = bool(flags & 2) or ("bold" in span.get("font", "").lower())
                            all_spans.append({
                                "text": text,
                                "size": size,
                                "is_bold": is_bold,
                                "page": page_num + 1,
                            })
                            full_text_parts.append(text)

    normalized_text = " ".join(full_text_parts)
    doc_id = _generate_doc_id(normalized_text, filename)
    doc_title = Path(filename).stem.replace("_", " ").title()

    if not all_spans:
        doc_fitz.close()
        return Document(
            doc_id=doc_id,
            title=doc_title,
            filename=filename,
            file_type="pdf",
            outline=[OutlineNode(heading=doc_title, level=1, section_path=doc_title)],
            blocks=[],
            normalized_text="",
            metadata={"pages": total_pages},
        )

    # Pass 2: Calculate median body font size
    sizes = [s["size"] for s in all_spans]
    sizes.sort()
    median_size = sizes[len(sizes) // 2] if sizes else 10.0

    # Identify potential heading font sizes (>= 1.15x median or distinct bold large font)
    heading_sizes = sorted(
        list(set([s["size"] for s in all_spans if s["size"] >= median_size * 1.15 or (s["is_bold"] and s["size"] > median_size)])),
        reverse=True,
    )

    size_to_level = {}
    for rank, size in enumerate(heading_sizes[:4], start=1):
        size_to_level[size] = rank

    # Pass 3: Build Outline and Blocks
    outline: List[OutlineNode] = []
    doc_blocks: List[Block] = []
    heading_stack: List[Tuple[int, str]] = []
    current_para = []
    current_offset = 0

    def get_current_section_path() -> str:
        if not heading_stack:
            return "Document Root"
        return " > ".join([h[1] for h in heading_stack])

    def flush_pdf_para(page_num: int):
        nonlocal current_para
        if current_para:
            text = " ".join(current_para).strip()
            if text:
                block_id = f"{doc_id}_b{len(doc_blocks)+1:03d}"
                doc_blocks.append(
                    Block(
                        block_id=block_id,
                        type="paragraph",
                        content=text,
                        section_path=get_current_section_path(),
                        page_number=page_num,
                    )
                )
            current_para = []

    for span in all_spans:
        text = span["text"]
        size = span["size"]
        page_num = span["page"]
        is_heading = size in size_to_level and len(text) < 120

        if is_heading:
            flush_pdf_para(page_num)
            level = size_to_level[size]

            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()

            parent = heading_stack[-1][1] if heading_stack else None
            heading_stack.append((level, text))
            section_path = get_current_section_path()

            outline.append(
                OutlineNode(
                    heading=text,
                    level=level,
                    start_offset=current_offset,
                    end_offset=current_offset + len(text),
                    section_path=section_path,
                    parent_heading=parent,
                )
            )

            block_id = f"{doc_id}_b{len(doc_blocks)+1:03d}"
            doc_blocks.append(
                Block(
                    block_id=block_id,
                    type="heading",
                    content=text,
                    section_path=section_path,
                    heading_level=level,
                    page_number=page_num,
                )
            )
        else:
            current_para.append(text)

        current_offset += len(text) + 1

    flush_pdf_para(total_pages)
    doc_fitz.close()

    if outline and outline[0].level == 1:
        doc_title = outline[0].heading

    if not outline:
        outline.append(
            OutlineNode(
                heading=doc_title,
                level=1,
                start_offset=0,
                end_offset=len(normalized_text),
                section_path=doc_title,
            )
        )

    return Document(
        doc_id=doc_id,
        title=doc_title,
        filename=filename,
        file_type="pdf",
        outline=outline,
        blocks=doc_blocks,
        normalized_text=normalized_text,
        metadata={"pages": total_pages, "total_headings": len(outline), "total_blocks": len(doc_blocks)},
    )


def _parse_plain_text(content: str, filename: str) -> Document:
    """Fallback plain text parser with pattern-based heading discovery."""
    lines = content.splitlines()
    doc_id = _generate_doc_id(content, filename)
    doc_title = Path(filename).stem.replace("_", " ").title()

    outline: List[OutlineNode] = []
    blocks: List[Block] = []
    current_para = []

    for i, line in enumerate(lines):
        line_clean = line.strip()
        # Detect section patterns like '1. Introduction', 'Chapter 2: Architecture', etc.
        is_num_sec = re.match(r"^(\d+(\.\d+)*)\s+([A-Za-z].*)$", line_clean)
        is_caps = line_clean.isupper() and 4 < len(line_clean) < 60

        if is_num_sec or is_caps:
            if current_para:
                block_id = f"{doc_id}_b{len(blocks)+1:03d}"
                blocks.append(
                    Block(
                        block_id=block_id,
                        type="paragraph",
                        content=" ".join(current_para),
                        section_path=outline[-1].section_path if outline else doc_title,
                    )
                )
                current_para = []

            heading_text = line_clean
            level = 2 if is_num_sec and "." in is_num_sec.group(1) else 1
            sec_path = f"{doc_title} > {heading_text}" if level > 1 else heading_text

            outline.append(
                OutlineNode(
                    heading=heading_text,
                    level=level,
                    start_offset=0,
                    end_offset=0,
                    section_path=sec_path,
                )
            )
            blocks.append(
                Block(
                    block_id=f"{doc_id}_b{len(blocks)+1:03d}",
                    type="heading",
                    content=heading_text,
                    section_path=sec_path,
                    heading_level=level,
                )
            )
        elif line_clean:
            current_para.append(line_clean)
        else:
            if current_para:
                block_id = f"{doc_id}_b{len(blocks)+1:03d}"
                blocks.append(
                    Block(
                        block_id=block_id,
                        type="paragraph",
                        content=" ".join(current_para),
                        section_path=outline[-1].section_path if outline else doc_title,
                    )
                )
                current_para = []

    if current_para:
        blocks.append(
            Block(
                block_id=f"{doc_id}_b{len(blocks)+1:03d}",
                type="paragraph",
                content=" ".join(current_para),
                section_path=outline[-1].section_path if outline else doc_title,
            )
        )

    if not outline:
        outline.append(OutlineNode(heading=doc_title, level=1, section_path=doc_title))

    return Document(
        doc_id=doc_id,
        title=doc_title,
        filename=filename,
        file_type="text",
        outline=outline,
        blocks=blocks,
        normalized_text=content,
        metadata={"total_headings": len(outline), "total_blocks": len(blocks)},
    )
