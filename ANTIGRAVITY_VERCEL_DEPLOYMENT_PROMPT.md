# ANTIGRAVITY — AGENTIC RAG VERCEL DEPLOYMENT TASK

## ROLE

You are the senior software engineer responsible for converting the EXISTING project in this repository into a production-ready deployment for Vercel.

Do NOT rebuild the application from scratch.
Do NOT replace the Agentic RAG architecture with a simpler demo.
Do NOT remove agents, validation gates, hybrid retrieval, citations, or the existing frontend.

Your job is to inspect the repository first, understand the current implementation, make the minimum necessary deployment-safe changes, test everything, and leave the repository ready for GitHub → Vercel deployment.

The project is an Agentic RAG / Hybrid Search application with:
- FastAPI backend
- HTML/CSS/JavaScript frontend
- 6-agent RAG pipeline
- PyMuPDF PDF ingestion
- sentence-transformers / all-MiniLM-L6-v2 embeddings
- NVIDIA NIM API
- PostgreSQL + pgvector support
- in-memory fallback
- sample documents
- REST endpoints under /api/*

The final user experience must remain:

Browser
  -> Vercel
  -> frontend
  -> FastAPI /api/*
  -> 6-agent Agentic RAG pipeline
  -> pgvector/PostgreSQL
  -> NVIDIA NIM
  -> grounded answer + citations

---

# 1. IMPORTANT PROJECT RULES

1. FIRST inspect the entire repository before modifying anything.
2. Do not assume a file's contents. Read the actual files.
3. Preserve existing functionality unless a change is required for Vercel.
4. Prefer small, targeted changes.
5. Do not silently remove functionality to make deployment easier.
6. Do not hard-code secrets.
7. Never commit .env or expose API keys to frontend JavaScript.
8. Never put NVIDIA_API_KEY, DATABASE_URL, OPENAI_API_KEY, or database credentials in HTML/CSS/JS.
9. Use environment variables for all secrets and deployment configuration.
10. Do not introduce unnecessary dependencies.
11. Do not change the six-agent logic unless required to fix a deployment/runtime problem.
12. Do not replace NVIDIA NIM with another LLM provider.
13. Keep the existing offline/heuristic fallback where practical.
14. Keep the existing pgvector implementation.
15. Do not make the application depend on local Windows paths.
16. Use pathlib / environment-based paths instead of hard-coded absolute paths.
17. Make the application work both locally and on Vercel.
18. Do not claim deployment is successful until the project has been tested.
19. If a Vercel limitation cannot be solved without an architectural change, document it clearly and implement the safest practical solution.
20. Never fabricate Vercel configuration or unsupported runtime features. If needed, verify current Vercel Python/FastAPI documentation.

---

# 2. CURRENT REPOSITORY STRUCTURE

The uploaded project currently contains approximately:

Tech Seminar/
├── .env
├── .env.example
├── agentic_rag/
│   ├── __init__.py
│   ├── config.py
│   ├── contracts.py
│   ├── embeddings.py
│   ├── llm.py
│   ├── orchestrator.py
│   ├── pipeline.py
│   ├── store.py
│   └── agents/
│       ├── __init__.py
│       ├── chunking.py
│       ├── chunk_validator.py
│       ├── ingestion.py
│       ├── retrieval.py
│       ├── retrieval_validator.py
│       └── synthesis.py
├── demo/
│   ├── run_demo.py
│   └── sample_docs/
│       ├── acme_ai_platform.md
│       ├── agentic_rag_seminar_guide.pdf
│       ├── machine_learning_syllabus.md
│       └── technical_seminar_spec.txt
├── hybrid_search_viz/
│   ├── index.html
│   ├── script.js
│   └── style.css
├── PROJECT_GUIDE.md
├── requirements.txt
├── run_tests.py
├── server.py
├── walkthrough.md
└── other seminar/presentation files

There are also __pycache__ directories. They must NOT be committed/deployed.

---

# 3. IMPORTANT CURRENT IMPLEMENTATION DETAILS

## server.py

The current FastAPI application:
- creates FastAPI app
- enables CORS
- creates a global AgenticRAG instance
- exposes:
  GET  /api/status
  POST /api/reset
  POST /api/ingest
  POST /api/ask
  GET  /api/samples
  GET  /api/sample-content
- mounts hybrid_search_viz/ at /
- runs uvicorn only under if __name__ == "__main__"

The existing application object is:

app = FastAPI(...)

Vercel must be able to import the ASGI application reliably.

Preserve the existing API contract unless there is a strong deployment reason to change it.

## Current upload behavior

/server.py currently receives an UploadFile, reads the complete file into memory, writes it to a temporary file, passes that path to rag.ingest(), then deletes the temporary file.

This is acceptable for small files but must be reviewed for Vercel request-size/serverless constraints.

Do NOT simply increase a limit that Vercel controls.

If large file support requires object storage/direct upload, implement a sensible design OR, if that would be an excessive change for this task, enforce a clear maximum and return a useful error explaining the limit.

The application must continue to support:
- .md
- .txt
- .pdf
- raw text ingestion

## Current embedding implementation

agentic_rag/embeddings.py uses:
- sentence-transformers
- all-MiniLM-L6-v2 by default
- 384-dimensional vectors
- deterministic fallback embedding if SentenceTransformer cannot load

The fallback is important. Preserve it.

However, inspect whether loading SentenceTransformer at runtime is safe/practical for Vercel. Do NOT delete it merely because it is large.

If necessary:
- make model loading lazy
- avoid loading it during module import
- avoid repeated model initialization
- cache the loaded model within a warm function instance
- make the embedding dimension configurable only if the database/vector schema can safely support it

IMPORTANT:
all-MiniLM-L6-v2 produces 384-dimensional embeddings. Do not accidentally create a pgvector schema with a different dimension.

## Current storage

agentic_rag/store.py contains:
- InMemoryStore
- PgVectorStore
- get_store()

PgVectorStore uses psycopg2 and pgvector.

Current configuration defaults USE_PGVECTOR to true.

Inspect the actual implementation carefully before changing it.

Serverless concerns to review:
- global DB connection reuse
- stale connections
- connection errors after function freeze/resume
- concurrent requests
- transaction handling
- connection cleanup
- schema initialization on every cold start
- whether a connection is created during module import
- whether a single psycopg2 connection is unsafe across concurrent requests

Prefer a robust reconnect-per-operation or safe connection lifecycle where appropriate.

Do not create a huge connection pool inside each Vercel Function.

The production database must be external to Vercel.

The code should use DATABASE_URL where available.

Do not require a local PostgreSQL server in production.

## Current orchestrator

agentic_rag/orchestrator.py contains:
- SwarmOrchestrator
- six-agent ingestion/query flow
- global _GLOBAL_ORCHESTRATOR

The six agents are logically:

Ingestion:
1. Agent 1 — Ingestion
2. Agent 2 — Semantic Chunker
3. Agent 3 — Chunk Validation Gate

Query:
4. Agent 4 — Hybrid Retrieval
5. Agent 5 — Context Validation Gate
6. Agent 6 — Answer Synthesis

Preserve this architecture.

IMPORTANT SERVERLESS ISSUE:
Do not rely on the in-memory store/global state for persistent application data.

If USE_PGVECTOR=true, data must survive function restarts through PostgreSQL/pgvector.

The in-memory mode may remain as a development/fallback mode, but production documentation/configuration should clearly prefer pgvector.

Do not pretend that a Python global variable is persistent storage on Vercel.

---

# 4. DEPLOYMENT TARGET

Target:

Vercel
  -> Python/FastAPI ASGI backend
  -> static frontend
  -> external PostgreSQL/pgvector
  -> NVIDIA NIM

Preferred production environment variables:

NVIDIA_API_KEY
NIM_BASE_URL
NIM_MODEL
NIM_JUDGE_MODEL
EMBEDDING_MODEL
DATABASE_URL
USE_PGVECTOR
PGVECTOR_SSLMODE
MAX_RETRIEVAL_RETRIES
MAX_CHUNK_TOKENS
RELEVANT_SHARE_THRESHOLD
SUFFICIENCY_FLOOR
GROUNDEDNESS_RISK_CEILING

Only include variables actually used by the code.

Do NOT require unnecessary OpenAI variables if NVIDIA is the intended provider.

---

# 5. FIRST TASK — FULL AUDIT

Before editing:

A. Read:
- server.py
- requirements.txt
- agentic_rag/config.py
- agentic_rag/embeddings.py
- agentic_rag/store.py
- agentic_rag/orchestrator.py
- agentic_rag/pipeline.py
- agentic_rag/llm.py
- all files under agentic_rag/agents/
- frontend script.js
- frontend index.html
- frontend style.css
- PROJECT_GUIDE.md
- walkthrough.md
- run_tests.py

B. Search for:
- hard-coded localhost URLs
- hard-coded absolute Windows paths
- file writes
- temporary directories
- global mutable state
- database connections
- environment variable usage
- API keys
- CORS
- fetch()
- API endpoint URLs
- static paths
- import-time model loading
- import-time database initialization
- subprocess calls
- unsupported packages
- package versions
- references to uvicorn
- references to local ports
- references to __file__

C. Create a short internal deployment checklist before changing files.

Do not ask the user to manually inspect files that you can inspect yourself.

---

# 6. CREATE/UPDATE VERCEL DEPLOYMENT STRUCTURE

Determine the cleanest CURRENT Vercel-supported FastAPI structure for this repository.

Prefer the simplest supported structure.

If current Vercel FastAPI zero-config works with the root-level server.py/app object, use it.

If Vercel requires a specific Python entrypoint structure for the chosen deployment, create the smallest adapter necessary, for example:

api/index.py

but ONLY if actually needed.

Do not create duplicate FastAPI applications.

If creating an adapter, it should import the existing app rather than duplicating routes.

Example concept only — adapt to actual current Vercel requirements:

from server import app

Do not blindly copy this if Vercel's current deployment model makes it unnecessary.

---

# 7. FRONTEND DEPLOYMENT

The frontend currently lives in:

hybrid_search_viz/

It is mounted in server.py using FastAPI StaticFiles.

Goal:
https://YOUR_PROJECT.vercel.app/
should display the existing UI.

The API must remain available at:

/api/status
/api/reset
/api/ingest
/api/ask
/api/samples
/api/sample-content

Inspect script.js for API URL construction.

Prefer relative URLs such as:

/api/status

instead of:

http://localhost:8080/api/status

The same frontend must work:
- locally
- on Vercel

Do not hard-code the future Vercel domain.

Do not break the existing visual design.

Do not rewrite the frontend unless necessary.

---

# 8. CONFIGURATION FIXES

Review agentic_rag/config.py carefully.

Current settings load .env automatically.

This is fine for local development but production must rely on Vercel Environment Variables.

Make configuration robust so:
- .env is optional
- missing .env does not crash production
- Vercel environment variables take precedence
- boolean parsing is safe
- integer/float parsing has sensible validation
- paths are based on repository location, not current working directory

DEBUG should default to false for production.

HOST and PORT should not be required for Vercel request handling.

Keep local uvicorn support for development.

Do not break local execution.

---

# 9. SECRETS / .ENV SECURITY

VERY IMPORTANT.

The repository currently contains .env.

Do NOT commit it.

Create or update .gitignore to exclude:

.env
.env.*
!.env.example

Also exclude:

__pycache__/
*.pyc
.venv/
venv/
.env.local
.DS_Store
.pytest_cache/
.mypy_cache/

If .env.example currently contains secret-looking values, replace them with placeholders.

Example:

NVIDIA_API_KEY=your_nvidia_api_key_here
DATABASE_URL=postgresql://username:password@host:5432/database

Never copy a real secret into .env.example.

Do NOT print any real secret into logs, source code, README, or generated files.

---

# 10. DATABASE / PGVECTOR HARDENING

Inspect store.py in detail.

Production requirements:

1. DATABASE_URL should be supported.
2. SSL should work with managed PostgreSQL providers.
3. Connections must recover from stale serverless connections.
4. Do not depend on localhost.
5. Avoid an always-open connection created at import time.
6. Avoid unsafe global DB state where possible.
7. Handle database exceptions gracefully.
8. Keep schema creation idempotent.
9. Keep pgvector extension creation idempotent where permissions allow it.
10. Preserve existing document/chunk data model.
11. Preserve 384-dimensional embedding compatibility.
12. Ensure JSON/metadata fields serialize correctly.
13. Ensure transactions commit correctly.
14. Ensure rollback occurs on errors.
15. Ensure reset/clear works.
16. Ensure retrieval works after a new serverless invocation.

If a managed database provider does not allow CREATE EXTENSION automatically, document the required one-time SQL:

CREATE EXTENSION IF NOT EXISTS vector;

Do not run destructive SQL.

NEVER automatically DROP tables in deployment code.

---

# 11. MODEL / EMBEDDING HARDENING

Inspect all-MiniLM-L6-v2 usage.

Required:

- lazy-load SentenceTransformer
- cache the model for warm invocations
- avoid loading it on every request
- do not load it during unrelated API imports
- retain deterministic fallback
- keep vector dimension 384
- handle model initialization failures cleanly

If the Vercel Python runtime cannot reasonably package or initialize SentenceTransformer, DO NOT silently replace semantic embeddings with the fallback.

Instead implement a controlled configuration option and document the tradeoff.

Example concept:

EMBEDDING_PROVIDER=local

Possible values should only be introduced if genuinely supported by the implementation.

Do not add a paid external embedding API unless explicitly necessary and implemented securely.

---

# 12. PDF PROCESSING

Keep PyMuPDF support.

Inspect ingestion.py for:
- temporary files
- file paths
- PDF parsing
- text extraction
- errors

Make PDF processing safe for serverless /tmp usage.

Use tempfile.gettempdir() or tempfile.NamedTemporaryFile as appropriate.

Do not assume the project can write permanently to its source directory on Vercel.

Any temporary file must be deleted after processing.

Handle malformed PDFs gracefully.

Enforce a practical upload size limit compatible with the platform.

Do not advertise unlimited PDF uploads.

If the project needs larger PDFs later, document an optional future object-storage/direct-upload architecture.

---

# 13. SAMPLE DOCUMENTS

The current project has:

demo/sample_docs/

with markdown, text, and PDF sample files.

Do not delete them.

The /api/sample-content endpoint currently uses settings.sample_docs_dir.

Ensure this path works on Vercel.

Static/read-only sample assets should be read from the deployed filesystem, not written to.

Do not convert sample documents into a database unless there is a strong reason.

---

# 14. CORS

Review current CORS:

allow_origins=["*"]
allow_credentials=True

This combination may be undesirable in production.

Because frontend and backend are intended to be served from the same Vercel origin, prefer same-origin requests and a restrictive CORS configuration.

If CORS is still needed for local development:
- allow localhost development origins
- allow a configurable production origin via environment variable
- avoid unrestricted credentialed CORS

Do not break local development.

---

# 15. REQUIREMENTS.TXT

Review every dependency.

Keep only packages actually imported/required.

Make versions compatible with the current Python runtime supported by Vercel.

Be careful with:
- torch
- sentence-transformers
- numpy
- scikit-learn
- psycopg2-binary
- pymupdf

Do not pin arbitrary versions without checking compatibility.

Do not unnecessarily upgrade the whole project.

If Vercel has a Python version setting that must be specified, configure it explicitly in the appropriate project file only if required.

If a dependency creates a deployment-size problem, find the smallest safe solution without removing core functionality.

---

# 16. VERCEL CONFIGURATION

Create/update only the configuration files that are genuinely needed.

Possible files:
- vercel.json
- pyproject.toml
- requirements.txt
- .gitignore
- runtime/version configuration
- api/index.py if required

Do not add unnecessary rewrites.

If vercel.json is needed, ensure:
- API routes reach FastAPI
- frontend root reaches the FastAPI static mount OR the appropriate static frontend
- no rewrite causes /api/* to be swallowed by the frontend
- no circular rewrites exist

Test:

GET /
GET /api/status
GET /api/samples

and POST:
POST /api/ask
POST /api/ingest
POST /api/reset

---

# 17. IMPORTANT SERVERLESS STATE RULE

The application currently has global objects such as:

rag = AgenticRAG()

and a global orchestrator.

Do not automatically delete them.

They can be useful for warm-instance caching.

But make sure they are NOT treated as persistent storage.

Correct model:

Global Python objects:
- okay for cached model/client/config
- okay for performance optimization
- NOT okay for permanent documents/chunks

Persistent data:
- PostgreSQL + pgvector

This distinction must be preserved.

---

# 18. API ERROR HANDLING

Improve error handling where necessary.

API should return useful JSON errors instead of stack traces.

Examples:

400:
invalid request

413:
file too large

422:
invalid input

500:
internal processing failure

503:
database or external AI service unavailable

Do not expose:
- API keys
- database passwords
- internal filesystem secrets
- full stack traces in production responses

Server logs may contain technical diagnostics, but never secrets.

---

# 19. NVIDIA NIM

The project currently uses OpenAI-compatible client configuration with:

base_url=settings.nim_base_url
api_key=settings.nvidia_api_key

Preserve this design.

Ensure:
- NVIDIA_API_KEY comes from environment
- NIM_BASE_URL is configurable
- NIM_MODEL is configurable
- NIM_JUDGE_MODEL is configurable
- missing NVIDIA key falls back to the existing heuristic brain if that is current behavior
- API failures do not crash module import

Do not put the key in frontend code.

Do not make browser-side calls directly to NVIDIA.

All NIM calls must remain server-side.

---

# 20. HEALTH / STATUS ENDPOINT

Keep:

GET /api/status

It should remain useful after deployment.

It should report safe information such as:
- store type
- document count
- chunk count
- model mode
- embedding model
- health status

Do not expose:
- API keys
- DATABASE_URL
- passwords
- connection strings

If database is unavailable, return a useful degraded status instead of crashing import.

---

# 21. LOCAL DEVELOPMENT MUST STILL WORK

After changes, verify local usage.

Expected concept:

python server.py

or an equivalent uvicorn command.

Expected local URL:

http://localhost:8080/

The frontend should load.

Test:
1. Open UI.
2. Check status.
3. Ingest a markdown sample.
4. Ask a question.
5. Verify citations.
6. Reset.
7. Ingest PDF.
8. Ask a PDF-related question.

Do not require Vercel just to test basic functionality.

---

# 22. TESTING REQUIREMENTS

Run existing tests:

python run_tests.py

If pytest is appropriate and already configured, run it too.

Add focused deployment tests if useful.

At minimum verify:

### Import test
Can Python import the FastAPI app without crashing?

### Route test
Verify all API routes exist.

### Static frontend
Verify GET / returns the UI.

### Status
GET /api/status returns JSON.

### Samples
GET /api/samples returns expected sample list.

### Text ingestion
POST /api/ingest with raw text works.

### Query
POST /api/ask works after ingestion.

### Reset
POST /api/reset works.

### PDF
PDF sample ingestion works.

### Database mode
If DATABASE_URL is unavailable, local fallback behavior should remain understandable.

### Environment behavior
Application starts without .env.

### Security
No secrets appear in frontend assets or tracked files.

---

# 23. GIT CLEANUP

Before finishing:

Remove generated/cache files from the repository if they are tracked/unwanted:

__pycache__/
*.pyc

Do NOT delete source files.

Do NOT delete sample documents.

Do NOT delete presentation/documentation files unless they are clearly irrelevant generated artifacts and you explain the change.

Do NOT delete .env from the user's machine silently.

Instead ensure it is ignored by Git.

If possible, check:

git status
git diff

and summarize every changed file.

---

# 24. DO NOT MAKE THESE MISTAKES

NEVER:

- convert FastAPI to Flask
- rewrite the project in Node.js
- replace the six agents with one function
- remove pgvector
- remove PDF support
- remove embeddings
- expose NVIDIA_API_KEY
- hard-code DATABASE_URL
- hard-code Vercel domain
- store uploaded documents permanently on local disk
- rely on Python memory for persistent documents
- use SQLite as a production substitute for pgvector
- automatically create a local PostgreSQL server
- add a huge database connection pool per function
- load the ML model at every request
- return fake "deployment successful" messages
- claim a feature works without testing it
- silently swallow all errors
- silently change API response formats
- remove existing UI features

---

# 25. DOCUMENTATION TO CREATE

Create or update:

DEPLOYMENT.md

It must contain:

## A. Architecture

Browser
→ Vercel
→ FastAPI
→ 6-agent RAG
→ pgvector
→ NVIDIA NIM

## B. Local setup

Commands to install dependencies and run the server.

## C. Environment variables

Explain every required variable.

Do not include real secrets.

## D. PostgreSQL/pgvector setup

Explain:
- PostgreSQL requirement
- pgvector requirement
- extension setup
- DATABASE_URL

## E. GitHub setup

Explain what should be committed.

Explicitly say .env must not be committed.

## F. Vercel deployment

Step-by-step:
1. Push repository to GitHub.
2. Import repository into Vercel.
3. Select the appropriate framework/runtime settings.
4. Configure environment variables.
5. Deploy.
6. Open the deployment URL.
7. Test /api/status.
8. Test the UI.
9. Ingest a sample.
10. Ask a question.

## G. Troubleshooting

Include likely errors:
- function import error
- dependency/build failure
- model loading issue
- database connection error
- pgvector extension missing
- PDF upload too large
- NVIDIA API failure
- 404 on /api/status
- frontend API path failure
- cold start/timeouts

## H. Production limitations

Clearly explain:
- serverless execution
- upload limits
- cold starts
- external database requirement
- external NVIDIA API dependency
- model startup cost

---

# 26. OPTIONAL VERCEL-SPECIFIC IMPROVEMENTS

Only implement these if they are safe and supported:

- lazy model initialization
- cached model/client instances
- robust DB reconnect
- request timeout handling
- production logging
- health checks
- configurable upload size
- configurable CORS
- deployment metadata

Do not add complexity just for the sake of it.

---

# 27. FINAL VALIDATION CHECKLIST

Before declaring completion, verify ALL of these:

[ ] Existing six-agent architecture preserved
[ ] FastAPI app imports successfully
[ ] Root UI loads
[ ] /api/status works
[ ] /api/samples works
[ ] /api/sample-content works
[ ] /api/ingest works with text
[ ] /api/ingest works with PDF
[ ] /api/ask works
[ ] /api/reset works
[ ] NVIDIA key remains server-side
[ ] DATABASE_URL remains server-side
[ ] .env is ignored
[ ] .env.example contains no real secrets
[ ] no hard-coded localhost API URL in production frontend
[ ] sample document paths work
[ ] temporary PDF files are cleaned up
[ ] SentenceTransformer loading is lazy/cached
[ ] fallback embedding remains available
[ ] pgvector remains supported
[ ] serverless DB connection behavior is safe
[ ] no persistent dependence on local filesystem
[ ] existing tests pass or failures are documented
[ ] deployment configuration is valid
[ ] requirements are compatible
[ ] DEPLOYMENT.md exists
[ ] git diff has been reviewed

---

# 28. REQUIRED OUTPUT FROM YOU AFTER IMPLEMENTATION

When you finish, DO NOT just say "done".

Return a structured report:

## 1. Files changed
List every created/modified/deleted file.

## 2. What changed
Explain each important modification.

## 3. Vercel architecture
Show the final architecture.

## 4. Environment variables
List required Vercel variables WITHOUT VALUES.

## 5. Database requirements
State exactly what PostgreSQL/pgvector setup is required.

## 6. Local test results
Show the commands run and results.

## 7. Deployment test results
If you actually deployed to Vercel and have access, show the deployment result and URLs.
If you did NOT deploy, explicitly say:
"Vercel deployment not performed; repository is prepared for deployment."

Never fabricate a deployment URL.

## 8. Remaining manual steps
List ONLY the steps that the human user must perform, such as:
- create/configure external PostgreSQL database
- add Vercel environment variables
- connect GitHub repository
- click Deploy

Do not tell the user to manually edit code if you can edit it yourself.

## 9. Known limitations
List any remaining technical limitations.

---

# 29. IMPORTANT EXECUTION STYLE

Work directly on the repository.

Use this sequence:

PHASE 1 — Inspect
↓
PHASE 2 — Audit deployment blockers
↓
PHASE 3 — Modify code/config
↓
PHASE 4 — Add deployment documentation
↓
PHASE 5 — Run tests
↓
PHASE 6 — Fix failures
↓
PHASE 7 — Re-run tests
↓
PHASE 8 — Review git diff
↓
PHASE 9 — Give final report

Do not stop after identifying problems.

If a problem can be safely fixed in the repository, FIX IT.

If something requires an external service/account/secret, prepare the code and clearly tell the user what they must configure.

If you encounter ambiguity, inspect the existing code and current official Vercel documentation before making a destructive assumption.

The goal is NOT merely "make it deploy."

The goal is:

"Make this exact existing Agentic RAG project deployable on Vercel while preserving its six-agent behavior, frontend, PDF ingestion, embeddings, NVIDIA NIM integration, pgvector persistence, and local development workflow."
