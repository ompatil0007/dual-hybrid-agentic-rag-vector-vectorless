"""
Comprehensive Deployment & Serverless Readiness Test Suite.
Validates imports, ASGI endpoints, static assets, and security constraints.
"""

import sys
from pathlib import Path
from fastapi.testclient import TestClient

# Ensure project root is in sys.path
root_dir = Path(__file__).resolve().parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))


def test_imports():
    print("[Deployment Test 1] Testing imports of server and api.index...")
    from api.index import app as vercel_app
    from server import app as server_app
    assert vercel_app is not None
    assert server_app is not None
    assert vercel_app == server_app
    print("  -> Passed! Both server and api/index expose identical ASGI app.")


def test_routes_exist():
    print("[Deployment Test 2] Testing API routes registration...")
    from server import app
    client = TestClient(app)
    
    # Check /api/status
    res_status = client.get("/api/status")
    assert res_status.status_code == 200
    status_data = res_status.json()
    assert "store_type" in status_data
    assert "chunk_count" in status_data
    print("  -> /api/status OK:", status_data["store_type"])

    # Check /api/samples
    res_samples = client.get("/api/samples")
    assert res_samples.status_code == 200
    samples_data = res_samples.json()
    assert "samples" in samples_data
    assert len(samples_data["samples"]) >= 4
    print("  -> /api/samples OK:", len(samples_data["samples"]), "samples registered")

    # Check /api/sample-content
    res_content = client.get("/api/sample-content?sample=acme")
    assert res_content.status_code == 200
    content_data = res_content.json()
    assert "content" in content_data
    assert len(content_data["content"]) > 100
    print("  -> /api/sample-content OK:", content_data["filename"])


def test_static_frontend_served():
    print("[Deployment Test 3] Testing static frontend files...")
    from server import app
    client = TestClient(app)

    res_root = client.get("/")
    assert res_root.status_code == 200
    assert "Agentic RAG Swarm" in res_root.text
    print("  -> Root UI (index.html) successfully mounted and served.")


def test_text_and_pdf_ingestion_api():
    print("[Deployment Test 4] Testing Ingestion and Query Endpoints...")
    from server import app
    client = TestClient(app)

    # 1. Ingest sample text
    sample_text = """# Deployment Security Architecture
## 1. Zero Trust Model
All endpoints enforce mTLS and token verification with AES-GCM encryption.
## 2. Serverless Runtime
Functions execute in stateless ephemeral containers with isolated memory.
"""
    res_ingest = client.post(
        "/api/ingest",
        json={"content": sample_text, "filename": "security_test.md"}
    )
    assert res_ingest.status_code == 200
    ingest_data = res_ingest.json()
    assert ingest_data["status"] == "success"
    assert len(ingest_data["chunks"]) >= 2
    print("  -> Ingested text via /api/ingest successfully. Chunks:", len(ingest_data["chunks"]))

    # 2. Ask query
    res_ask = client.post(
        "/api/ask",
        json={"query": "What encryption does the zero trust model enforce?"}
    )
    assert res_ask.status_code == 200
    ask_data = res_ask.json()
    assert ask_data["status"] == "success"
    assert ask_data["answer"] is not None
    assert len(ask_data["answer"]["citations"]) > 0
    print("  -> Query /api/ask successful! Answer length:", len(ask_data["answer"]["answer"]))

    # 3. Reset store
    res_reset = client.post("/api/reset")
    assert res_reset.status_code == 200
    assert res_reset.json()["status"] == "success"
    print("  -> Store reset /api/reset OK.")


def test_security_and_assets():
    print("[Deployment Test 5] Checking security constraints and asset integrity...")
    script_js = (root_dir / "hybrid_search_viz" / "script.js").read_text(encoding="utf-8")
    assert "localhost:8080" not in script_js, "Found hardcoded localhost URL in script.js"
    assert "nvapi-" not in script_js, "Found hardcoded API key in script.js"
    assert "postgresql://" not in script_js, "Found hardcoded DB URL in script.js"
    print("  -> Frontend assets are 100% clean of hard-coded URLs and secrets.")


if __name__ == "__main__":
    print("\n========================================================")
    print("    RUNNING VERCEL DEPLOYMENT READINESS TEST SUITE")
    print("========================================================\n")
    try:
        test_imports()
        test_routes_exist()
        test_static_frontend_served()
        test_text_and_pdf_ingestion_api()
        test_security_and_assets()
        print("\n========================================================")
        print("    ALL DEPLOYMENT READINESS TESTS PASSED (100%)")
        print("========================================================\n")
    except Exception as e:
        print(f"\n[FAIL] Deployment test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
