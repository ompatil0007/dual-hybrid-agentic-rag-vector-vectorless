# 🚀 Agentic RAG Swarm & Dual-Path Hybrid Search — Vercel Deployment Guide

This guide provides step-by-step instructions for deploying the **Agentic RAG Swarm & Dual-Path Hybrid Search** application to **Vercel** with **Supabase PostgreSQL / pgvector** and **NVIDIA NIM**.

---

## 1. System Architecture

```
User Browser
    │
    ▼ (HTTPS)
┌─────────────────────────────────────────────────────────────┐
│                      Vercel Platform                        │
│  ┌─────────────────────────┐   ┌──────────────────────────┐ │
│  │   Static Frontend UI    │   │  FastAPI ASGI Serverless │ │
│  │  (HTML5 / CSS3 / ES6)   │◄──┤  (api/index.py / server) │ │
│  └─────────────────────────┘   └─────────────┬────────────┘ │
└──────────────────────────────────────────────┼──────────────┘
                                               │
                       ┌───────────────────────┴───────────────────────┐
                       │                                               │
                       ▼ (TLS / SSL)                                   ▼ (HTTPS)
      ┌─────────────────────────────────┐             ┌─────────────────────────────────┐
      │   Supabase PostgreSQL DB        │             │        NVIDIA NIM Cloud         │
      │   - pgvector 384-d Cosine Index │             │   - Nemotron / Llama-3.2 Judge  │
      │   - Document JSONB Outline Tree │             │   - Grounded Answer Synthesis   │
      │   - Persistent Chunk Records    │             │   - Quality Gate Evaluation     │
      └─────────────────────────────────┘             └─────────────────────────────────┘
```

### 6-Agent Swarm Flow:
1. **Agent 1 (Ingestion & Structural Parser):** Reads Markdown (`.md`), PDF (`.pdf`), and Text (`.txt`). Builds hierarchical JSON Outline Tree with heading levels & offsets.
2. **Agent 2 (Semantic Chunker):** Segments content along structural boundaries while preserving section breadcrumbs.
3. **Agent 3 (Chunk Validation Gate):** Evaluates coherence & boundary metrics before persisting to database.
4. **Agent 4 (Dual-Path Hybrid Retrieval):** Concurrently executes **Dense Semantic Vector Search** (via pgvector) and **Vectorless Structural Outline Reasoning**.
5. **Agent 5 (Context Validation Gate):** Evaluates evidence sufficiency and groundedness risk via LLM Judge (NVIDIA NIM).
6. **Agent 6 (Answer Synthesis Engine):** Produces a grounded technical answer with explicit inline chunk citations.

---

## 2. Prerequisites & Accounts

1. **GitHub Account:** To host the repository.
2. **Vercel Account:** [vercel.com](https://vercel.com) (Free / Hobby or Pro plan).
3. **NVIDIA NIM API Key:** Obtain from [build.nvidia.com](https://build.nvidia.com).
4. **PostgreSQL Database with pgvector:** Free Supabase project ([supabase.com](https://supabase.com)) or Neon/AWS RDS.

---

## 3. Database Setup (Supabase / PostgreSQL)

1. Create a project at [supabase.com](https://supabase.com).
2. Go to **Project Settings** → **Database** → **Connection String (URI)**.
3. Select **Session Pooler (Port 5432)** or **Transaction Pooler (Port 6543)**.
4. Note your `DATABASE_URL`:
   ```
   postgresql://postgres.[YOUR-PROJECT-REF]:[YOUR-PASSWORD]@aws-0-[REGION].pooler.supabase.com:6543/postgres
   ```
   *(Note: If your password contains special characters like `@` or `#`, URL-encode them, e.g., `@` becomes `%40`)*.
5. In the **SQL Editor** tab of Supabase, ensure the `vector` extension is active:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
   *(Tables `documents` and `chunks` are auto-migrated with indices by the application upon first connection).*

---

## 4. Environment Variables Reference

Configure these in your **Vercel Project Settings** → **Environment Variables** (and in local `.env`):

| Variable Name | Required | Default Value | Description |
| :--- | :---: | :--- | :--- |
| `NVIDIA_API_KEY` | **Yes** | — | NVIDIA NIM API Key (`nvapi-...`) |
| `NIM_BASE_URL` | No | `https://integrate.api.nvidia.com/v1` | NVIDIA NIM endpoint URL |
| `NIM_MODEL` | No | `meta/llama-3.2-11b-vision-instruct` | Main LLM model for synthesis |
| `NIM_JUDGE_MODEL` | No | `meta/llama-3.2-11b-vision-instruct` | Model for Quality Gate validation |
| `DATABASE_URL` | **Yes** | — | Supabase / PostgreSQL connection URI |
| `USE_PGVECTOR` | No | `true` | Enables persistent pgvector storage |
| `PGVECTOR_SSLMODE`| No | `require` | SSL mode for database connections |
| `EMBEDDING_MODEL` | No | `all-MiniLM-L6-v2` | Dense embedding model name (384 dimensions) |
| `MAX_RETRIEVAL_RETRIES` | No | `2` | Max swarm retry loops on low confidence |
| `MAX_CHUNK_TOKENS`| No | `500` | Target token limit per chunk |
| `RELEVANT_SHARE_THRESHOLD` | No | `0.35` | Minimum relevant chunk ratio |
| `SUFFICIENCY_FLOOR` | No | `0.40` | Gate sufficiency threshold |
| `GROUNDEDNESS_RISK_CEILING` | No | `0.65` | Maximum allowable hallucination risk |
| `DEBUG` | No | `false` | Enable verbose FastAPI logs |

> ⚠️ **Security Warning:** NEVER commit real secrets or `.env` to GitHub. The included `.gitignore` protects your `.env` file automatically.

---

## 5. Local Development Workflow

To run the application locally on your machine:

1. **Clone the repository and install dependencies:**
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # macOS/Linux:
   source venv/bin/activate

   pip install -r requirements.txt
   ```

2. **Configure local `.env` file:**
   Copy `.env.example` to `.env` and fill in your keys:
   ```bash
   cp .env.example .env
   ```

3. **Run test suites:**
   ```bash
   python run_tests.py
   python test_deployment.py
   ```

4. **Start the local server:**
   ```bash
   python server.py
   ```
   Open your browser to: **[http://localhost:8080](http://localhost:8080)**

---

## 6. Deploying to Vercel (Step-by-Step)

### Step 1: Push to GitHub
Initialize git and push your repository to GitHub:
```bash
git init
git add .
git commit -m "feat: Agentic RAG Swarm with Vercel deployment configuration"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPOSITORY.git
git push -u origin main
```

### Step 2: Import into Vercel
1. Log in to [vercel.com](https://vercel.com) and click **"Add New..."** → **"Project"**.
2. Select your GitHub repository from the list.
3. In **Project Settings**:
   - **Framework Preset:** Leave as *Other* (or *FastAPI*).
   - **Root Directory:** `./` (default).

### Step 3: Add Environment Variables in Vercel
In the **Environment Variables** section, add:
- `NVIDIA_API_KEY` = `nvapi-your-key-here`
- `DATABASE_URL` = `postgresql://postgres...`
- `USE_PGVECTOR` = `true`
- `PGVECTOR_SSLMODE` = `require`
- `NIM_MODEL` = `meta/llama-3.2-11b-vision-instruct`
- `NIM_JUDGE_MODEL` = `meta/llama-3.2-11b-vision-instruct`

### Step 4: Deploy & Verify
1. Click **"Deploy"**.
2. Once the build completes, visit your live Vercel URL:
   - **UI:** `https://your-project.vercel.app/`
   - **Health API:** `https://your-project.vercel.app/api/status`
3. Test ingestion and hybrid search in the UI.

---

## 7. Troubleshooting & FAQ

| Symptom | Cause | Solution |
| :--- | :--- | :--- |
| **Status API returns 500 or DB error** | Special characters in DB password or incorrect SSL mode | URL-encode password (e.g. `@` → `%40`) and ensure `PGVECTOR_SSLMODE=require`. |
| **`pgvector` extension error** | Database user lacks superuser permissions | Run `CREATE EXTENSION IF NOT EXISTS vector;` in Supabase SQL editor once. |
| **PDF upload returns HTTP 413** | File exceeds maximum upload size | Keep files under 10 MB for serverless payload limits. |
| **NIM API times out or 404** | Invalid model identifier or quota issue | Use verified model `meta/llama-3.2-11b-vision-instruct` and verify API key at `build.nvidia.com`. |
| **Cold Start Latency on first query** | Serverless container spin-up & embedding initialization | Normal on free tier cold starts (~3-5s initial download, instant on subsequent warm invocations). |

---

## 8. Production Serverless Characteristics

- **Stateless Ephemeral Compute:** Vercel functions are stateless; all persistent document outlines and vector embeddings are stored in Supabase PostgreSQL (`pgvector`), guaranteeing data retention across cold starts.
- **In-Memory Caching:** Active model weights and client sessions are cached within warm serverless workers for fast inference.
- **Zero-Dependency Fallback:** If NVIDIA NIM or Supabase is temporarily unreachable, the system automatically falls back to the deterministic local Heuristic Engine without crashing.
