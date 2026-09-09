# Technical Seminar & Project Walkthrough Guide
## Project: Agentic RAG Swarm & Dual-Path Hybrid Search System

---

## 📌 1. Executive Summary & Seminar Introduction

Traditional Retrieval-Augmented Generation (RAG) relies on a simplistic, brittle assumption: **"Embed fixed-size text chunks, compute cosine similarity against a query vector, and stuff the top-K chunks into an LLM context."**

While this works for simple lookups, it fails in enterprise environments and technical documents due to:
1. **Loss of Structure:** Fixed 500-token slicing cuts paragraphs mid-thought and destroys section hierarchies.
2. **Keyword Blindness / Semantic Drift:** Vector search alone struggles with explicit outline queries like *"What does Section 4 say about pricing?"* or *"List all topics in Unit 2"*.
3. **Unchecked Hallucinations:** Traditional RAG blindly passes retrieved noise to the LLM without verifying if the retrieved evidence is sufficient, leading to ungrounded answers.

### The Proposed Solution: 6-Agent Swarm with Dual-Path Hybrid Search
Our project implements an **Agentic RAG Swarm** that introduces **structural awareness**, **dual-path hybrid retrieval (Dense Vector + Vectorless JSON Outline)**, and **automated quality validation gates with self-healing retry loops**.

```
[Raw Document (.md/.pdf/.txt)]
            │
            ▼
┌───────────────────────────────────────────────┐
│ Phase 1: Ingestion & Document Preparation     │
│  Agent 1: Ingestion & Structural Parser       │  -> Builds Vectorless JSON Outline Tree
│  Agent 2: Semantic & Structural Chunker       │  -> Preserves Outline Breadcrumbs
│  Agent 3: Chunk Quality Validation Gate       │  -> Verifies Coherence & Boundary Quality
└───────────────────────────────────────────────┘
            │
            ▼ (Indexed into Vector Store + Outline Index)
┌───────────────────────────────────────────────┐
│ Phase 2: Dual-Path Hybrid Retrieval & Answer  │
│  Agent 4: Hybrid Retrieval Engine             │  -> Dense Vector Path + Vectorless Tree Path
│       └─ Reciprocal Rank Fusion (RRF)         │  -> Fuses candidates
│  Agent 5: Context Validation Quality Gate     │  -> Sufficiency, Groundedness Risk, Rel-Share
│       └─ Feedback Retry Loop                  │  -> Self-corrects query & search depth on fail
│  Agent 6: Grounded Synthesis & Citation Engine│  -> Generates response with chunk citations
└───────────────────────────────────────────────┘
```

---

## 📊 2. Traditional RAG vs. Agentic Hybrid RAG Comparison

| Feature | Traditional Naive RAG | Our Proposed Agentic RAG |
|---|---|---|
| **Chunking Method** | Arbitrary fixed character/token count (e.g. 500 tokens). | **Deterministic structural chunking** mapped to document outline and sentence boundaries. |
| **Document Hierarchy** | Completely lost after chunking. | Preserved as **Vectorless JSON Outline Tree** with parent/child paths. |
| **Retrieval Modes** | Dense vector search only. | **Dual-Path Hybrid Search** (Dense Vector + Structural Outline Reasoning). |
| **Structural / Index Queries** | ❌ Fails on queries like *"What does Section 4 cover?"*. | ✅ **Instantly resolved** via Vectorless Tree traversal. |
| **Evidence Validation** | ❌ None. Passes whatever matches to LLM. | ✅ **Agent 5 Context Gate** evaluates sufficiency & groundedness risk. |
| **Failure Recovery** | ❌ Returns hallucinated or blank answer. | ✅ **Feedback Retry Loop** reformulates query and expands search depth. |
| **Citations** | Vague or non-existent. | **Explicit inline citations** tied to chunk IDs and section breadcrumbs. |

---

## 🧠 3. Detailed Architecture: The 6-Agent Swarm

### **Agent 1: Ingestion & Structural Parser (`ingestion.py`)**
- **Input:** `.md`, `.txt`, or `.pdf` file.
- **Functionality:** 
  - For Markdown: Parses `#`, `##`, `###` headers, code blocks, lists, and tables into `OutlineNode` contracts with offsets.
  - For PDF: Uses PyMuPDF (`pymupdf`) to analyze font-size distributions across all pages, computes median body text font size, identifies spans $\ge 1.15\times$ body size as headings, and assigns heading levels ($H_1$ to $H_4$).
- **Output:** Pydantic `Document` contract containing the **Vectorless JSON Outline Tree**.

### **Agent 2: Semantic Chunker (`chunking.py`)**
- **Functionality:** Groups structural blocks strictly by their `section_path` (e.g. `Acme > Security > Encryption Standards`). Slices large prose sections at sentence boundaries up to `MAX_CHUNK_TOKENS = 500`.
- **Output:** `List[Chunk]` tagged with hierarchical section breadcrumbs.

### **Agent 3: Chunk Validation Gate (`chunk_validator.py`)**
- **Functionality:** Evaluates chunk pool quality before storage.
- **Formulas & Metrics:**
  $$\text{Coherence Score} = \frac{\text{Passed Chunks}}{\text{Total Chunks}}$$
  $$\text{Boundary Quality} = \min(1.0, \text{Coherence} + 0.10)$$
- **Outcome:** If $\ge 0.70$, gate passes document to vector store indexing.

### **Agent 4: Dual-Path Hybrid Retrieval Engine (`retrieval.py`)**
- **Path 1 (Dense Vector Path):** Computes cosine similarity between query embedding $\vec{q}$ and chunk embeddings $\vec{d}$:
  $$\text{Sim}(\vec{q}, \vec{d}) = \frac{\vec{q} \cdot \vec{d}}{\|\vec{q}\| \|\vec{d}\|}$$
- **Path 2 (Vectorless Structure Path):** Directly searches the JSON Outline Tree for section names, numbered units, parent headings, and keyword breadcrumbs.
- **Reciprocal Rank Fusion (RRF):** Fuses candidates from both paths with constant $k = 60$:
  $$\text{RRF\_Score}(d) = \sum_{m \in \{\text{Vector}, \text{Vectorless}\}} \frac{1}{k + \text{rank}_m(d)}$$

### **Agent 5: Context Validation Gate (`retrieval_validator.py`)**
- **Functionality:** Evaluates whether retrieved chunks contain enough factual evidence to answer the query safely without hallucination.
- **Metrics Evaluated:**
  1. $\text{Relevant Share} \ge 0.35$ (adjusted to handle real-world PDF headers).
  2. $\text{Sufficiency Score} \ge 0.40$.
  3. $\text{Groundedness Risk} \le 0.65$.
- **Automated Feedback Loop:** If the gate fails, it generates `retry_feedback`, triggers an automatic query expansion and depth boost (up to 2 retries).

### **Agent 6: Answer Synthesis & Citation Engine (`synthesis.py`)**
- **Functionality:** Formulates grounded answers using NVIDIA NIM LLM, OpenAI, or local deterministic HeuristicBrain. Attaches structured citations with source chunk IDs and snippet evidence.

---

## 🚀 4. How to Run the Project (Step-by-Step)

### Step 1: Open Terminal & Verify Python Environment
Ensure you are in the project folder:
```powershell
cd "p:\Sem 3 Study Material AIML\5th sem\Tech Seminar"
```

### Step 2: Run Automated Tests
Run the test suite to verify that all 6 agents, data contracts, and hybrid search mechanisms are functioning properly:
```powershell
python run_tests.py
```
*(All 6 unit tests should output `[PASS]`).*

### Step 3: Launch the Enterprise Web Application
Start the FastAPI server:
```powershell
python server.py
```
Once started, open your web browser at:
👉 **[http://localhost:8080](http://localhost:8080)**

---

## 🎤 5. Live Seminar Presentation Walkthrough Script

Follow this script during your presentation to demonstrate the system:

### 🎬 Part 1: Introduction (Slide & Concept)
1. *"Respected evaluators and peers, today I present our Agentic RAG Swarm with Dual-Path Hybrid Search."*
2. *"Traditional RAG fails because it flattens structured documents into arbitrary slices. Our system preserves document hierarchy through a vectorless JSON tree and validates every step with dedicated AI agent quality gates."*

### 🎬 Part 2: Stage 1 — Document Ingestion (Live UI)
1. Navigate to **Stage 1 (Ingestion)** in the browser.
2. Click **Quick Samples: Acme AI Platform (.md)** or drag-and-drop any `.md` or `.pdf` file (e.g. `ML.pdf`).
3. Click **Process Document & Run Swarm**.
4. Point out the bottom **Orchestrator Terminal**:
   - Show how Agent 1 parsed headings, Agent 2 chunked sections, and Agent 3 verified boundary quality.

### 🎬 Part 3: Stage 2 — Vectorless JSON Outline Tree
1. Click **Stage 2 (JSON Tree)** tab.
2. Show the **Visual Outline Tree**:
   - Highlight the hierarchical indentation ($H_1, H_2, H_3$), character offsets, and breadcrumb paths.
3. Show the **Raw Document Contract (Pydantic Schema)**:
   - Explain to the examiners that this schema enables structural reasoning without computing heavy vector embeddings.

### 🎬 Part 4: Stage 3 — Semantic Chunker & Quality Gate
1. Click **Stage 3 (Semantic Chunker)** tab.
2. Highlight the **Chunk Quality Gate Card**:
   - Coherence Score ($1.00$), Boundary Quality, and Pass Status.
3. Show the **Chunk Cards**:
   - Point out how each chunk maintains its exact `section_path` back to the outline.

### 🎬 Part 5: Stage 4 — Live Hybrid Search & Swarm Synthesis
1. Click **Stage 4 (Hybrid Search)** tab.
2. **Demo Query 1 (Vector Path Focus):**
   - Click the sample chip: `What encryption standards does the platform use?`
   - Click **Run Hybrid Search**.
   - Show the examiners how the **Vector Path** matched the security chunk via semantic similarity ($0.88+$).
   - Point out the **Context Gate (PASS)** and the **Synthesized Answer** with explicit citation chips `[doc_c004]`.
3. **Demo Query 2 (Vectorless Path Focus):**
   - Click or type: `What does section 4 say about pricing?`
   - Click **Run Hybrid Search**.
   - Show how the **Vectorless Path** used JSON outline hierarchy reasoning to pinpoint the exact section.
4. **Demo Query 3 (PDF Demonstration):**
   - Upload any academic PDF (like `ML.pdf`).
   - Run: `What is supervised learning and what algorithms are covered?`
   - Show how the PyMuPDF font-size heading extractor accurately segmented the lecture notes.

---

## 🎯 6. Technical Q&A Cheat Sheet (For Evaluators)

**Q1: What is the difference between Vector Search and Vectorless Search in your project?**
> *Answer:* Vector search compares high-dimensional semantic embeddings to find conceptual similarity. Vectorless search reasons over the structured JSON Outline Tree extracted during ingestion (matching section numbers, parent/child headings, and document breadcrumbs). Combining both via Reciprocal Rank Fusion (RRF) ensures we never miss semantic nuance or structural references.

**Q2: Why did you implement quality validation gates (Agent 3 & Agent 5)?**
> *Answer:* In standard RAG, if retrieval fails or returns irrelevant chunks, the LLM hallucinates an answer. Agent 3 prevents bad chunks from being indexed in the first place. Agent 5 verifies evidence sufficiency and groundedness risk before synthesis; if evidence is weak, it triggers an autonomous retry loop with query reformulation instead of returning false information.

**Q3: How does your system handle PDFs?**
> *Answer:* Standard PDF extractors return unstructured text blobs. Our Agent 1 utilizes PyMuPDF font-size statistical clustering: it calculates the median body font size across the document, classifies spans larger than $1.15\times$ body size as headings, and constructs a structured $H_1-H_4$ outline tree identical to Markdown documents.

**Q4: Can this project run offline without internet or paid API keys?**
> *Answer:* Yes! The architecture implements an intelligent local HeuristicBrain and deterministic sentence-transformer embedding engine, allowing the entire 6-agent swarm, quality gates, and citation engine to run 100% offline with zero external dependencies. When an NVIDIA NIM or OpenAI API key is supplied in `.env`, it seamlessly upgrades to cloud reasoning models.
