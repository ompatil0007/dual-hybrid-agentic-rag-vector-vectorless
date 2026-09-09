"""
FastAPI Server for Agentic RAG Swarm & Dual-Path Hybrid Search.
Provides REST endpoints and serves the modern Enterprise SaaS visualizer.
Fully optimized for local development and Vercel Serverless deployment.
"""

import os
import tempfile
from pathlib import Path
from typing import Optional, Dict, Any

from fastapi import FastAPI, UploadFile, File, HTTPException, Body, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agentic_rag.pipeline import AgenticRAG
from agentic_rag.config import settings

# Initialize FastAPI Application
app = FastAPI(
    title="Agentic RAG & Hybrid Search API",
    description="6-Agent Multi-Stage Swarm with Dual-Path Retrieval and Quality Gates",
    version="1.0.0",
)

# Configure CORS safely
origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
if "*" in origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
else:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# Global Pipeline instance for warm-worker caching
rag = AgenticRAG()


class IngestTextRequest(BaseModel):
    content: str
    filename: Optional[str] = "document.md"


class AskRequest(BaseModel):
    query: str


# Global Exception Handler for structured JSON errors
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"status": "error", "message": "An internal processing error occurred.", "detail": str(exc)},
    )


# ==========================================
# REST API Endpoints
# ==========================================

@app.get("/api/status")
async def get_status() -> Dict[str, Any]:
    """Retrieve current store statistics, document metadata, and health."""
    try:
        status = rag.status()
        status["nim_model"] = settings.nim_model if settings.nvidia_api_key else "Heuristic Brain (Offline)"
        status["embedding_model"] = settings.embedding_model
        return status
    except Exception as e:
        return {
            "has_data": False,
            "chunk_count": 0,
            "document_count": 0,
            "store_type": "degraded",
            "error": str(e),
        }


@app.post("/api/reset")
async def reset_store() -> Dict[str, Any]:
    """Clear all ingested documents and chunks from the store."""
    try:
        rag.reset()
        return {"status": "success", "message": "Store reset successfully."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reset store: {e}")


@app.post("/api/ingest")
async def ingest_document(request: Request) -> Dict[str, Any]:
    """
    Ingest document via file upload (.md, .txt, .pdf) or raw text payload.
    Seamlessly supports both application/json and multipart/form-data.
    Executes Agents 1 -> 2 -> 3 (Ingestion, Chunking, Quality Gate).
    """
    content_type = request.headers.get("content-type", "").lower()

    if "application/json" in content_type:
        try:
            body = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON payload.")

        raw_text = body.get("content")
        filename = body.get("filename", "document.md")
        if not raw_text or not str(raw_text).strip():
            raise HTTPException(status_code=400, detail="Content cannot be empty.")

        result = rag.ingest(raw_text=str(raw_text), filename=filename)
        return result.model_dump()

    elif "multipart/form-data" in content_type:
        form = await request.form()
        uploaded_file = form.get("file")
        raw_text = form.get("content")
        filename = form.get("filename", "document.md")

        if uploaded_file and hasattr(uploaded_file, "filename") and uploaded_file.filename:
            file_name = uploaded_file.filename
            suffix = Path(file_name).suffix.lower()
            file_bytes = await uploaded_file.read()
            max_bytes = settings.max_upload_size_mb * 1024 * 1024
            if len(file_bytes) > max_bytes:
                raise HTTPException(
                    status_code=413,
                    detail=f"File exceeds maximum upload size of {settings.max_upload_size_mb} MB.",
                )

            tmp_dir = tempfile.gettempdir()
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=tmp_dir) as tmp:
                tmp.write(file_bytes)
                tmp_path = tmp.name

            try:
                result = rag.ingest(file_path=tmp_path, filename=file_name)
            finally:
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except Exception:
                        pass

            return result.model_dump()

        elif raw_text and str(raw_text).strip():
            result = rag.ingest(raw_text=str(raw_text), filename=str(filename))
            return result.model_dump()
        else:
            raise HTTPException(status_code=400, detail="No file or text provided in form data.")

    else:
        # Fallback: attempt to parse as JSON or raw text
        try:
            body = await request.json()
            raw_text = body.get("content")
            filename = body.get("filename", "document.md")
            if raw_text:
                result = rag.ingest(raw_text=str(raw_text), filename=filename)
                return result.model_dump()
        except Exception:
            pass
        raise HTTPException(status_code=400, detail="Unsupported Content-Type. Use multipart/form-data or application/json.")


@app.post("/api/ask")
async def query_pipeline(request: AskRequest) -> Dict[str, Any]:
    """
    Execute Query Workflow:
    Agents 4 -> 5 -> [Retry Loop] -> 6 (Hybrid Retrieval, Context Gate, Synthesis).
    """
    if not request.query or not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    result = rag.ask(query=request.query.strip())
    return result.model_dump()


@app.get("/api/samples")
async def get_samples() -> Dict[str, Any]:
    """List available sample documents."""
    return {
        "samples": [
            {"id": "pdf_guide", "name": "Agentic RAG Seminar Guide (.pdf)", "type": "pdf", "filename": "agentic_rag_seminar_guide.pdf"},
            {"id": "acme", "name": "Acme AI Platform Specification (.md)", "type": "markdown", "filename": "acme_ai_platform.md"},
            {"id": "ml", "name": "Machine Learning Syllabus (.md)", "type": "markdown", "filename": "machine_learning_syllabus.md"},
            {"id": "txt_spec", "name": "Technical Seminar Notes (.txt)", "type": "text", "filename": "technical_seminar_spec.txt"},
        ]
    }


@app.get("/api/sample-content")
async def get_sample_content(sample: str = "acme") -> Dict[str, Any]:
    """Fetch sample document content or ingest sample directly if binary (PDF)."""
    samples_dir = settings.sample_docs_dir
    file_map = {
        "pdf_guide": samples_dir / "agentic_rag_seminar_guide.pdf",
        "acme": samples_dir / "acme_ai_platform.md",
        "ml": samples_dir / "machine_learning_syllabus.md",
        "txt_spec": samples_dir / "technical_seminar_spec.txt",
    }

    target_path = file_map.get(sample, samples_dir / "acme_ai_platform.md")
    if not target_path.exists():
        raise HTTPException(status_code=404, detail="Sample file not found.")

    if target_path.suffix.lower() == ".pdf":
        result = rag.ingest(file_path=str(target_path), filename=target_path.name)
        return {
            "filename": target_path.name,
            "is_binary": True,
            "content": f"[PDF File Processed: {target_path.name} ({len(result.chunks)} chunks, {len(result.document.outline)} outline nodes)]",
            "ingest_result": result.model_dump(),
        }

    content = target_path.read_text(encoding="utf-8", errors="replace")
    return {"filename": target_path.name, "is_binary": False, "content": content}


# ==========================================
# Mount Static Visualizer Frontend at Root
# ==========================================
static_path = settings.static_dir
if static_path.exists():
    app.mount("/", StaticFiles(directory=str(static_path), html=True), name="static")


if __name__ == "__main__":
    import uvicorn
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    print(f"\n========================================================")
    print(f"  Agentic RAG & Hybrid Search Server Starting...")
    print(f"  URL: http://localhost:{settings.port}")
    print(f"========================================================\n")
    uvicorn.run("server:app", host=settings.host, port=settings.port, reload=True, app_dir=str(Path(__file__).resolve().parent))
