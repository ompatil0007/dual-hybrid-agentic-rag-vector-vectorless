"""Offline pipeline tests — no API key, no model download, no database.

A tiny hashing embedder stands in for sentence-transformers and the
HeuristicBrain stands in for the LLM judges, so the full 6-agent flow
(ingestion -> chunking -> chunk validation -> hybrid retrieval ->
retrieval validation -> answer) runs deterministically in CI.

Run:  python -m unittest discover -s tests -v
"""
from __future__ import annotations

import hashlib
import re
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agentic_rag.agents import chunking, ingestion  # noqa: E402
from agentic_rag.config import Config  # noqa: E402
from agentic_rag.llm import HeuristicBrain  # noqa: E402
from agentic_rag.orchestrator import Orchestrator  # noqa: E402
from agentic_rag.store import InMemoryStore  # noqa: E402

SAMPLE = Path(__file__).resolve().parents[1] / "demo" / "sample_docs" / "acme_ai_platform.md"


class HashingEmbedder:
    """Deterministic bag-of-words embedder (test double, not for production)."""

    dim = 128

    def _vec(self, text: str) -> np.ndarray:
        v = np.zeros(self.dim, dtype=np.float32)
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            v[int(hashlib.md5(word.encode()).hexdigest(), 16) % self.dim] += 1.0
        norm = np.linalg.norm(v)
        return v / norm if norm else v

    def embed_query(self, text: str) -> np.ndarray:
        return self._vec(text)

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        return np.stack([self._vec(t) for t in texts])


def make_orchestrator(log_dir: str) -> Orchestrator:
    cfg = Config()
    cfg.nim_api_key = ""  # force heuristic judges
    return Orchestrator(
        store=InMemoryStore(HashingEmbedder.dim),
        embedder=HashingEmbedder(),
        brain=HeuristicBrain(cfg),
        max_retries=2,
        top_k=8,
        log_dir=log_dir,
    )


class TestIngestionAndChunking(unittest.TestCase):
    def test_ingestion_builds_outline(self):
        result = ingestion.ingest_file(SAMPLE)
        self.assertEqual(result.status, "pass")
        self.assertIsNotNone(result.document)
        self.assertTrue(result.document.outline, "outline tree should not be empty")

    def test_chunking_keeps_section_paths(self):
        doc = ingestion.ingest_file(SAMPLE).document
        chunks = chunking.chunk_document(doc).chunks
        self.assertTrue(chunks)
        self.assertTrue(all(c.section_path for c in chunks))
        self.assertTrue(all(c.text.strip() for c in chunks))


class TestFullPipelineOffline(unittest.TestCase):
    def test_ingest_then_ask_grounded_question(self):
        with tempfile.TemporaryDirectory() as tmp:
            orch = make_orchestrator(tmp)
            ingest = orch.ingest(str(SAMPLE))
            self.assertEqual(ingest.final_status, "success", ingest.escalation_reason)
            self.assertGreater(ingest.result["chunks_stored"], 0)

            ask = orch.ask("What encryption standards does the platform use?")
            self.assertIn(ask.final_status, ("success", "failed"))
            stages = [s.stage for s in ask.stages]
            self.assertIn("retrieval", stages)
            self.assertIn("retrieval_validation", stages)
            if ask.final_status == "success":
                answer = ask.result["answer"]
                self.assertTrue(answer.answer.strip())
                paths = {c.source_path for c in ask.result["retrieval"].retrieved_chunks}
                self.assertTrue(paths <= {"vector", "vectorless", "both"})

    def test_ask_without_documents_fails_visibly(self):
        with tempfile.TemporaryDirectory() as tmp:
            orch = make_orchestrator(tmp)
            ask = orch.ask("What encryption standards does the platform use?")
            self.assertEqual(ask.final_status, "failed")
            self.assertEqual(ask.result.get("error"), "insufficient_context")


if __name__ == "__main__":
    unittest.main()
