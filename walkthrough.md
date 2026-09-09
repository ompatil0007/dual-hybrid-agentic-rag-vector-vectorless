# Agentic RAG Swarm & Dual-Path Hybrid Search System

## 🌟 Project Overview
We have built an enterprise-grade **Agentic RAG Swarm with Dual-Path Hybrid Retrieval and Quality Gates** based on the architectural contracts and design discussions in `Visualizing RAG And Hybrid Search (1) (1).md` and `Agentic_RAG_Professional_Introduction_FIXED (1).pptx`.

---

## 🏗️ 6-Agent Swarm Architecture

```mermaid
flowchart TD
    subgraph Ingestion_Stage ["Phase 1: Ingestion & Document Preparation"]
        Doc[Raw Document .md / .pdf / .txt] --> Agent1["Agent 1: Ingestion & Structural Parser"]
        Agent1 --> DocContract["Document Contract (JSON Outline Tree + Blocks)"]
        DocContract --> Agent2["Agent 2: Semantic & Structural Chunker"]
        Agent2 --> Chunks["Chunk Pool (Hierarchical Section Paths)"]
        Chunks --> Agent3["Agent 3: Chunk Validation Gate"]
        Agent3 -- "Fail" --> FixChunk["Auto-Boundary Adjustment"]
        FixChunk --> Chunks
        Agent3 -- "Pass" --> Store["Vector Store & Structural Index"]
    end

    subgraph Retrieval_Stage ["Phase 2: Hybrid Retrieval & Synthesis"]
        Query[User Query] --> Agent4["Agent 4: Dual-Path Hybrid Retrieval"]
        Store --> Agent4
        Agent4 --> Path1["Dense Vector Path (Cosine Similarity)"]
        Agent4 --> Path2["Vectorless Path (JSON Outline Traversal)"]
        Path1 --> Fusion["Reciprocal Rank Fusion (RRF) & Reranker"]
        Path2 --> Fusion
        Fusion --> RetResult["Retrieval Match Pool"]
        RetResult --> Agent5["Agent 5: Context Validation Gate"]
        Agent5 -- "Fail / Insufficient" --> RetryLoop["Feedback Loop (Query Reformulation & Depth Boost)"]
        RetryLoop --> Agent4
        Agent5 -- "Pass / Verified" --> Agent6["Agent 6: Answer Synthesis & Citation Engine"]
        Agent6 --> FinalOutput["Grounded Synthesized Answer with Exact Citations"]
    end
```

---

## 📁 Key Components Built

1. **Core Swarm Architecture (`agentic_rag/`)**:
   - [`contracts.py`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/agentic_rag/contracts.py): Pydantic contracts for `Document`, `OutlineNode`, `Block`, `Chunk`, `ChunkValidationResult`, `RetrievalMatch`, `RetrievalResult`, `RetrievalValidationResult`, `Citation`, `AnswerResult`, `PipelineResult`.
   - [`config.py`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/agentic_rag/config.py): Environment and dynamic quality threshold manager.
   - [`embeddings.py`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/agentic_rag/embeddings.py): `SentenceTransformer` (`all-MiniLM-L6-v2`) with fast deterministic local embedding fallback.
   - [`store.py`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/agentic_rag/store.py): In-memory vector store with cosine distance + hierarchical outline tree index (with optional `pgvector` adapter).
   - [`llm.py`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/agentic_rag/llm.py): NVIDIA NIM (`nemotron-3-ultra-550b-a55b` + `llama-3.1-8b-instruct` judge) and offline `HeuristicBrain` for zero-dependency local execution.
   - [`agents/ingestion.py`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/agentic_rag/agents/ingestion.py): Agent 1 parser supporting Markdown, Plain Text, and PyMuPDF font-size heading clustering ($H_1-H_4$).
   - [`agents/chunking.py`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/agentic_rag/agents/chunking.py): Agent 2 semantic chunker preserving section breadcrumbs and sentence boundaries.
   - [`agents/chunk_validator.py`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/agentic_rag/agents/chunk_validator.py): Agent 3 quality gate calculating coherence and boundary metrics.
   - [`agents/retrieval.py`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/agentic_rag/agents/retrieval.py): Agent 4 dual-path retrieval executing Dense Vector search + Vectorless JSON Outline reasoning + Reciprocal Rank Fusion (RRF).
   - [`agents/retrieval_validator.py`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/agentic_rag/agents/retrieval_validator.py): Agent 5 context validation gate with feedback retry loop.
   - [`agents/synthesis.py`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/agentic_rag/agents/synthesis.py): Agent 6 grounded synthesis engine attaching explicit citations.
   - [`orchestrator.py`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/agentic_rag/orchestrator.py): Coordinates multi-agent lifecycle and error recovery.
   - [`pipeline.py`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/agentic_rag/pipeline.py): High-level public facade.

2. **Enterprise Visualizer Frontend (`hybrid_search_viz/`)**:
   - [`index.html`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/hybrid_search_viz/index.html): Modern SaaS dark dashboard with 4-stage pipeline stepper, live dropzone, JSON outline viewer, chunk pool grid, dual-path comparison cards, context gate metrics, citations, and terminal logs.
   - [`style.css`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/hybrid_search_viz/style.css): Dark theme styling with glassmorphism, responsive grid, and glowing status indicators.
   - [`script.js`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/hybrid_search_viz/script.js): Dynamic client-side controller communicating with REST APIs and rendering JSON trees.

3. **Backend API Server**:
   - [`server.py`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/server.py): FastAPI web server with endpoints (`/api/status`, `/api/ingest`, `/api/ask`, `/api/reset`, `/api/samples`, `/api/sample-content`) and static file serving at `/`.

4. **Demonstrations & Sample Data**:
   - [`demo/sample_docs/acme_ai_platform.md`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/demo/sample_docs/acme_ai_platform.md): Enterprise AI platform specification markdown.
   - [`demo/sample_docs/machine_learning_syllabus.md`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/demo/sample_docs/machine_learning_syllabus.md): University Machine Learning syllabus and lecture notes.
   - [`demo/run_demo.py`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/demo/run_demo.py): CLI live demonstration script.

5. **Exhaustive Seminar & Technical Guide**:
   - [`PROJECT_GUIDE.md`](file:///p:/Sem%203%20Study%20Material%20AIML/5th%20sem/Tech%20Seminar/PROJECT_GUIDE.md): Complete guide with mathematical formulations (RRF, Cosine Similarity, Sufficiency), comparison tables, step-by-step presentation script, and examiner Q&A cheat sheet.

---

## 🧪 Verification Results

### Automated Unit & Integration Tests (`run_tests.py`)
```
[Test 1] Testing Agent 1: Ingestion & Structural Parser... -> Passed!
[Test 2] Testing Agent 2: Semantic Chunker... -> Passed!
[Test 3] Testing Agent 3: Chunk Validation Gate... -> Passed!
[Test 4] Testing Agent 4: Dual-Path Hybrid Retrieval... -> Passed!
[Test 5] Testing Agent 5 (Context Gate) and Agent 6 (Synthesis)... -> Passed!
[Test 6] Testing End-to-End Pipeline Interface... -> Passed!

ALL 6 TESTS PASSED SUCCESSFULLY! (100%)
```

### CLI Demonstration (`demo/run_demo.py`)
- Ingested `acme_ai_platform.md` (6 outline headings, 8 semantic chunks).
- Executed dense vector query (`"What encryption standards does the platform use?"`) -> Matched section 3.1 with score $0.90+$.
- Executed vectorless structural query (`"What does section 4 say about pricing?"`) -> Matched section 4 via JSON outline hierarchy.
- Executed cross-section query (`"How do security controls compare to data plane architecture?"`) -> Merged and synthesized with 4 explicit inline citations.
