"""
Automated Test Suite for Agentic RAG Swarm.
Validates all 6 agents, data contracts, and dual-path hybrid retrieval.
"""

import sys
from pathlib import Path

# Add root directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agentic_rag.pipeline import AgenticRAG
from agentic_rag.contracts import Document, Chunk
from agentic_rag.agents.ingestion import ingest_text
from agentic_rag.agents.chunking import chunk_document
from agentic_rag.agents.chunk_validator import validate_chunk_pool
from agentic_rag.agents.retrieval import retrieve_hybrid
from agentic_rag.agents.retrieval_validator import validate_retrieved_context
from agentic_rag.agents.synthesis import synthesize_final_answer
from agentic_rag.store import get_store


def test_agent_1_ingestion():
    print("[Test 1] Testing Agent 1: Ingestion & Structural Parser...")
    sample_md = """# Acme Cloud AI
## 1. Introduction
This is the intro paragraph.
## 2. Security
All data is encrypted using AES-256-GCM.
"""
    doc: Document = ingest_text(sample_md, "test.md")
    assert doc.title == "Acme Cloud AI"
    assert len(doc.outline) == 3
    assert doc.outline[1].heading == "1. Introduction"
    assert doc.outline[2].heading == "2. Security"
    print("  -> Passed! Title:", doc.title, "Headings:", len(doc.outline))


def test_agent_2_chunking():
    print("[Test 2] Testing Agent 2: Semantic Chunker...")
    sample_md = """# Product Manual
## Section A: Setup
Step 1: Unbox device.
Step 2: Connect to power.
## Section B: Configuration
Configure network settings and port 8080.
"""
    doc: Document = ingest_text(sample_md, "test.md")
    chunks = chunk_document(doc)
    assert len(chunks) >= 2
    for c in chunks:
        assert c.token_count > 0
        assert c.section_path != ""
    print("  -> Passed! Total Chunks Generated:", len(chunks))


def test_agent_3_chunk_validator():
    print("[Test 3] Testing Agent 3: Chunk Validation Gate...")
    sample_md = """# Valid Doc
## Heading 1
Proper content here.
"""
    doc = ingest_text(sample_md, "valid.md")
    chunks = chunk_document(doc)
    val_res = validate_chunk_pool(doc, chunks)
    assert val_res.status in ("pass", "warning")
    assert val_res.coherence_score >= 0.5
    print("  -> Passed! Gate Status:", val_res.status, "Coherence:", val_res.coherence_score)


def test_agent_4_hybrid_retrieval():
    print("[Test 4] Testing Agent 4: Dual-Path Hybrid Retrieval...")
    store = get_store()
    store.clear()

    sample_md = """# Enterprise System
## 1. Storage
We use distributed PostgreSQL with pgvector.
## 2. Encryption
All vectors are encrypted using customer-managed AWS KMS keys with AES-256.
## 3. Pricing
Developer tier is free, Enterprise tier is $2500/month.
"""
    doc = ingest_text(sample_md, "sys.md")
    chunks = chunk_document(doc)
    store.add_document(doc)
    store.add_chunks(chunks)

    # Test Vector Path (semantic search)
    ret_vec = retrieve_hybrid("What cryptography ciphers are used for security?")
    assert len(ret_vec.vector_matches) > 0
    assert "encryption" in ret_vec.vector_matches[0].section_path.lower()

    # Test Vectorless Path (outline lookup)
    ret_struct = retrieve_hybrid("What does section 3 say about pricing?")
    assert len(ret_struct.vectorless_matches) > 0
    assert "pricing" in ret_struct.vectorless_matches[0].section_path.lower()

    print("  -> Passed! Vector Matches:", len(ret_vec.vector_matches), "Vectorless Matches:", len(ret_struct.vectorless_matches))


def test_agent_5_and_6_validation_and_synthesis():
    print("[Test 5] Testing Agent 5 (Context Gate) and Agent 6 (Synthesis)...")
    store = get_store()
    ret = retrieve_hybrid("What cryptography ciphers are used for security?")
    
    val_res = validate_retrieved_context("What cryptography ciphers are used for security?", ret.combined_chunks)
    assert val_res.status == "pass"
    assert val_res.sufficiency > 0.3

    ans = synthesize_final_answer("What cryptography ciphers are used for security?", ret.combined_chunks)
    assert len(ans.answer) > 20
    assert len(ans.citations) > 0
    print("  -> Passed! Context Gate:", val_res.status, "Citations:", len(ans.citations))


def test_end_to_end_pipeline():
    print("[Test 6] Testing End-to-End Pipeline Interface...")
    rag = AgenticRAG()
    sample_file = Path(__file__).resolve().parent / "demo" / "sample_docs" / "acme_ai_platform.md"
    
    ingest_res = rag.ingest(file_path=str(sample_file), filename=sample_file.name)
    assert ingest_res.status == "success"
    assert len(ingest_res.chunks) > 0

    query_res = rag.ask("What encryption standards does the platform use?")
    assert query_res.status == "success"
    assert query_res.answer is not None
    assert len(query_res.answer.citations) > 0
    print("  -> Passed! Pipeline End-to-End Execution Succeeded in", query_res.execution_time_ms, "ms")


if __name__ == "__main__":
    print("\n==================================================")
    print("      RUNNING AGENTIC RAG SYSTEM TEST SUITE")
    print("==================================================\n")
    try:
        test_agent_1_ingestion()
        test_agent_2_chunking()
        test_agent_3_chunk_validator()
        test_agent_4_hybrid_retrieval()
        test_agent_5_and_6_validation_and_synthesis()
        test_end_to_end_pipeline()
        print("\n==================================================")
        print("      ALL 6 TESTS PASSED SUCCESSFULLY! (100%)")
        print("==================================================\n")
    except Exception as e:
        print(f"\n[FAIL] Test encountered error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
