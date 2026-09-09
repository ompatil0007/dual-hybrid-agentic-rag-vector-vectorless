"""
Interactive CLI Demonstration Script for Agentic RAG Swarm.
Executes end-to-end multi-agent pipeline demonstration in terminal.
"""

import sys
import time
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agentic_rag.pipeline import AgenticRAG

CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
MAGENTA = "\033[95m"
BOLD = "\033[1m"
RESET = "\033[0m"


def print_banner():
    print(f"\n{CYAN}{BOLD}" + "=" * 70)
    print("      AGENTIC RAG & DUAL-PATH HYBRID SEARCH DEMONSTRATION")
    print("      6-Agent Multi-Stage Swarm with Ingestion & Quality Gates")
    print("=" * 70 + f"{RESET}\n")


def run_demo():
    print_banner()
    rag = AgenticRAG()

    # Step 1: Ingest Acme AI Platform
    sample_file = Path(__file__).resolve().parent / "sample_docs" / "acme_ai_platform.md"
    print(f"{BOLD}[Step 1] Ingesting Document:{RESET} {sample_file.name}")
    print(f"{YELLOW}Running Agents 1 -> 2 -> 3...{RESET}")

    ingest_result = rag.ingest(file_path=str(sample_file), filename=sample_file.name)

    if ingest_result.status != "success":
        print(f"{RED}[FAIL] Ingestion failed: {ingest_result.stage}{RESET}")
        return

    doc = ingest_result.document
    print(f"{GREEN}[PASS] Ingestion Succeeded in {ingest_result.execution_time_ms} ms{RESET}")
    print(f"  * Document Title: {doc.title}")
    print(f"  * Outline Headings Extracted: {len(doc.outline)}")
    print(f"  * Structural Chunks Generated: {len(ingest_result.chunks)}")
    print(f"  * Chunk Quality Gate Coherence Score: {ingest_result.chunk_validation.coherence_score:.2f}")

    # Step 2: Test Diverse Query Scenarios
    test_queries = [
        ("What encryption standards does the platform use?", "Dense Vector Semantic Match"),
        ("What does section 4 say about pricing tiers?", "Vectorless Structural JSON Tree Match"),
        ("How do the security controls compare to the data plane architecture?", "Dual-Path Cross-Section Fusion"),
    ]

    for idx, (query, query_type) in enumerate(test_queries, start=1):
        print(f"\n{CYAN}{BOLD}" + "-" * 70)
        print(f"Query {idx}: \"{query}\"")
        print(f"Goal: Demonstrating {query_type}")
        print("-" * 70 + f"{RESET}")

        time.sleep(0.5)
        print(f"{YELLOW}Running Agents 4 (Hybrid Retrieval) -> 5 (Context Gate) -> 6 (Synthesis)...{RESET}")

        result = rag.ask(query)

        if result.status == "success":
            print(f"{GREEN}[SUCCESS] Query Pipeline Finished in {result.execution_time_ms} ms{RESET}\n")

            # Retrieval Breakdown
            ret = result.retrieval
            print(f"{BOLD}1. Vector Path Matches ({len(ret.vector_matches)}):{RESET}")
            for m in ret.vector_matches[:2]:
                print(f"   - [{m.chunk_id}] (Score: {m.score:.3f}) {m.section_path}")

            print(f"\n{BOLD}2. Vectorless Path Matches ({len(ret.vectorless_matches)}):{RESET}")
            for m in ret.vectorless_matches[:2]:
                print(f"   - [{m.chunk_id}] (Score: {m.score:.3f}) {m.section_path}")

            # Validation Gate
            val = result.retrieval_validation
            print(f"\n{BOLD}3. Context Validation Gate:{RESET}")
            print(f"   - Status: {GREEN}{val.status.upper()}{RESET}")
            print(f"   - Sufficiency: {val.sufficiency:.2f} | Groundedness Risk: {val.groundedness_risk:.2f} | Relevant Share: {val.relevant_share:.2f}")

            # Final Synthesized Answer
            ans = result.answer
            print(f"\n{BOLD}4. Synthesized Answer ({ans.model_used}):{RESET}")
            print(f"{ans.answer}")

            print(f"\n{BOLD}5. Source Attribution / Citations ({len(ans.citations)}):{RESET}")
            for cit in ans.citations:
                print(f"   [{cit.citation_id}] Chunk {cit.chunk_id} -> {cit.section_path}")
        else:
            print(f"{RED}[FAIL] Query Failed at stage: {result.stage}{RESET}")
            if result.retrieval_validation:
                print(f"Reason: {result.retrieval_validation.reason}")

    print(f"\n{GREEN}{BOLD}" + "=" * 70)
    print("      ALL DEMONSTRATION QUERIES EXECUTED SUCCESSFULLY")
    print("=" * 70 + f"{RESET}\n")


if __name__ == "__main__":
    run_demo()
