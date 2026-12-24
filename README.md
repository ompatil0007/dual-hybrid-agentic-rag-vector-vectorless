<div align="center">

<img src="docs/assets/hero.svg" alt="Dual-Hybrid Agentic RAG — 6-agent pipeline" width="100%">

**A 6-agent, self-validating RAG pipeline that retrieves two ways at once — dense vectors *and* document-structure reasoning — and refuses to answer when the evidence isn't there.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-server-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![pgvector](https://img.shields.io/badge/PostgreSQL-pgvector-336791?logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector)
[![NVIDIA NIM](https://img.shields.io/badge/NVIDIA%20NIM-optional-76B900?logo=nvidia&logoColor=white)](https://build.nvidia.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

[Quickstart](#quickstart) · [How it works](#how-it-works) · [Why two retrieval paths](#why-two-retrieval-paths) · [API](#rest-api) · [Tests](#tests) · [Author](#author)

</div>

---

## What makes it different

Most RAG demos do one thing: embed, search, stuff context into a prompt, hope. This pipeline treats every stage as an agent with a **quality gate**:

| | |
|---|---|
| 🧭 **Dual-hybrid retrieval** | Dense vector search (MiniLM + pgvector) runs *alongside* vectorless outline reasoning — the system reads the document's structure like a table of contents, so structural questions ("what does section 4 conclude?") work too |
| ✅ **Validation gates** | Chunk quality and retrieval sufficiency are judged before anything is stored or answered; failures retry with actionable feedback |
| 🚫 **Honest refusal** | If validated context can't support an answer, you get an explicit `insufficient_context` result — not a hallucination |
| 📎 **Cited answers** | Every claim maps back to chunk IDs, with unanswered parts listed separately |
| 🔌 **Runs offline** | No API key? Deterministic heuristic judges take over. No database? An in-memory vector store takes over. Zero-config demo, production path when you want it |

## How it works

<div align="center">
<img src="docs/assets/architecture.svg" alt="Architecture: documents to cited answer" width="100%">
</div>

```mermaid
flowchart LR
    D[📄 Document<br/>PDF · Markdown · text] --> A1[1 · Ingestion<br/>outline tree]
    A1 --> A2[2 · Chunking<br/>semantic boundaries]
    A2 --> A3{3 · Chunk<br/>validator}
    A3 -- feedback, retry ≤ 2 --> A2
    A3 -- pass --> S[(Chunk store<br/>pgvector / in-memory)]
    A3 -. failing chunks .-> Q[Quarantine log]
    Q -.-> H[Human review]
    S --> A4[4 · Hybrid retrieval]
    A4 --> A5{5 · Retrieval<br/>validator}
    A5 -- broaden & retry --> A4
    A5 -- pass --> A6[6 · Answer<br/>citations + gaps]
    A5 -. exhausted .-> R[Honest refusal<br/>insufficient_context]
```

An **orchestrator** routes between the six agents, owns the retry budgets, and writes an audit trail (`logs/stage_log.jsonl`) so every decision is inspectable after the fact.

## Why two retrieval paths

```mermaid
flowchart TB
    Q[User query] --> V[Path A · Vector<br/>MiniLM embeddings → cosine search]
    Q --> VL[Path B · Vectorless<br/>reason over the outline tree,<br/>descend into whole sections]
    V --> M[Merge + de-duplicate<br/>tag each chunk: vector / vectorless / both]
    VL --> M
    M --> G{Retrieval validator<br/>relevant? sufficient?}
    G -- no --> B[Broaden sections, retry]
    B --> VL
    G -- yes --> A[Cited answer]
```

- **Vector search** is great at *"what encryption algorithm is used?"* — pure semantic similarity.
- **Vectorless search** is what saves you on *"compare the Q2 revenue table with the audit findings"* or *"what does section 4 say?"* — questions about **structure**, where the right answer is a whole section, not the nearest chunk.
- Chunks found by **both** paths get a relevance boost; every chunk keeps its provenance tag so you can see *why* it was retrieved.

## Quickstart

```bash
git clone https://github.com/ompatil0007/dual-hybrid-agentic-rag-vector-vectorless.git
cd dual-hybrid-agentic-rag-vector-vectorless
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # optional: add NVIDIA_API_KEY for LLM judges
python server.py            # → http://localhost:8080
```

That's it. With no `.env` changes at all, the pipeline runs fully offline (heuristic judges + in-memory store). Add keys/infrastructure only when you want them:

| Upgrade | How | What it changes |
|---|---|---|
| **LLM judges + reasoning answers** | Set `NVIDIA_API_KEY` in `.env` ([free key](https://build.nvidia.com)) | Quality gates run on a fast judge model; answers on a reasoning model with a thinking budget |
| **Persistent vector store** | `docker compose up -d` | PostgreSQL 16 + pgvector instead of the in-memory fallback |

### Try the scripted demo

```bash
python demo/run_demo.py     # ingests 3 sample docs, asks 4 query types
```

The four demo questions each exercise a different strength: a semantic **vector** query, a **structural** "section 4" query, a **multi-hop** cross-document comparison, and an **honest-failure** query about information that isn't in the docs — watch it refuse instead of inventing.

### Or use it as a library

```python
from agentic_rag import AgenticRAG

rag = AgenticRAG()
rag.ingest_document("demo/sample_docs/acme_ai_platform.md")
result = rag.ask("What encryption standards does the platform use?")
AgenticRAG.print_result(result, verbose=True)
```

## The six agents

| # | Agent | Job | On failure |
|---|---|---|---|
| 1 | **Ingestion** | Parse PDF/Markdown/text, build the heading outline tree, preserve tables & lists | Hard stop with reason |
| 2 | **Chunking** | Semantic, structure-aware chunks — never splits a table or list mid-boundary | Re-chunks using validator feedback |
| 3 | **Chunk validator** | Scores coherence, boundary quality, completeness | Retry ≤ `MAX_RETRIES`, then quarantine failing chunks for human audit |
| 4 | **Retrieval** | Vector + vectorless paths in parallel, merged with provenance tags | — |
| 5 | **Retrieval validator** | Is the context relevant *and* sufficient? | Broaden sections and retry, else honest refusal |
| 6 | **Answer** | Grounded synthesis with per-claim citations and explicit unanswered parts | Escalates, never guesses |

## REST API

| Endpoint | Method | Body | Returns |
|---|---|---|---|
| `/api/health` | `GET` | — | `{"status": "ok"}` |
| `/api/status` | `GET` | — | Store type, indexed chunk count, readiness |
| `/api/ingest` | `POST` | multipart `file` (`.md` / `.txt` / `.pdf`) | Ingestion + chunking + validation result with outline tree |
| `/api/ask` | `POST` | form `query` | Answer, citations, retrieval provenance, stage audit |

The same server hosts the **interactive visualizer** (`hybrid_search_viz/`) at `/` — upload a document, watch the outline tree and chunks form, then query and see both retrieval paths merge live.

## Project structure

```text
├── agentic_rag/
│   ├── agents/            # the 6 specialist agents
│   │   ├── ingestion.py           # 1 · parse + outline tree
│   │   ├── chunking.py            # 2 · semantic chunker
│   │   ├── chunk_validator.py     # 3 · chunk quality gate
│   │   ├── retrieval.py           # 4 · vector + vectorless merge
│   │   ├── retrieval_validator.py # 5 · sufficiency gate
│   │   └── answer.py              # 6 · cited answer
│   ├── orchestrator.py    # state machine, retries, quarantine, audit log
│   ├── llm.py             # NIMBrain (NVIDIA NIM) + HeuristicBrain (offline)
│   ├── store.py           # PgVectorStore + InMemoryStore
│   ├── embeddings.py      # local MiniLM embeddings (384-dim)
│   ├── contracts.py       # typed stage-boundary schemas
│   ├── config.py          # environment-driven config
│   └── pipeline.py        # AgenticRAG facade
├── server.py              # FastAPI API + visualizer hosting
├── hybrid_search_viz/     # web dashboard (vanilla HTML/CSS/JS)
├── demo/                  # scripted demo + sample documents
├── tests/                 # offline test suite (no key, no DB, no downloads)
├── scripts/nim_smoke.py   # optional live NVIDIA NIM check
├── docker-compose.yml     # PostgreSQL + pgvector
└── docs/assets/           # README artwork
```

## Tests

The full pipeline is testable offline — a hashing embedder and the heuristic judges stand in for the model and LLM, so CI needs no key, database, or downloads:

```bash
python -m unittest discover -s tests -v
```

Covered: outline extraction, section-aware chunking, end-to-end ingest → grounded ask with both retrieval paths, and visible `insufficient_context` failure when nothing is indexed.

## Configuration

All settings live in `.env` (see [`.env.example`](.env.example)): NIM models and reasoning budget, `PG_DSN`, embedding model, `MAX_RETRIES`, `RETRIEVAL_TOP_K`, `LOG_DIR`. Defaults are chosen so an empty `.env` still runs.

## Roadmap

- [ ] Reranking stage (cross-encoder) after the hybrid merge
- [ ] Streaming answers in the visualizer
- [ ] Evaluation harness (faithfulness / answer-relevance scoring on a labelled set)
- [ ] Multi-document outline reasoning across a corpus, not per document

## Author

**Om K. Patil** — AI/ML & Full-Stack Developer, B.Tech CSE (AI & ML), Pimpri Chinchwad University, Pune.
SIH 2026 Internal Hackathon Winner.

[GitHub](https://github.com/ompatil0007) · [LinkedIn](https://www.linkedin.com/in/om-patil-okp02) · [Portfolio](https://om-patil-dev.vercel.app) · [om709528@gmail.com](mailto:om709528@gmail.com)

## Licence & attribution

[MIT](LICENSE) © 2026 Om K. Patil. This project builds on the original
[`techinical-seminar`](https://github.com/vedant91/techinical-seminar) by
**vedant91**, also MIT-licensed; the original copyright notice is retained in
[LICENSE](LICENSE) as the licence requires.
