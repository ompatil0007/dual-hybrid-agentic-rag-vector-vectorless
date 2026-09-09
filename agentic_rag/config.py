"""
Configuration Settings for Agentic RAG System.
Loads from environment variables or .env file with intelligent fallback defaults.
Optimized for both local development and Vercel Serverless deployment.
"""

import os
from pathlib import Path
from pydantic import BaseModel

# Try loading .env if python-dotenv is installed (optional for production)
try:
    from dotenv import load_dotenv
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if env_path.exists():
        load_dotenv(dotenv_path=env_path)
    else:
        load_dotenv()
except ImportError:
    pass

# Ensure writable cache directories for serverless environments (Linux /tmp)
if os.name != "nt":
    os.environ.setdefault("HF_HOME", "/tmp/hf_home")
    os.environ.setdefault("TORCH_HOME", "/tmp/torch_home")
    os.environ.setdefault("TRANSFORMERS_CACHE", "/tmp/hf_home")


def _get_bool(key: str, default: bool = False) -> bool:
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in ("true", "1", "yes", "on")


def _get_int(key: str, default: int) -> int:
    val = os.getenv(key)
    if val is None:
        return default
    try:
        return int(val.strip())
    except (ValueError, TypeError):
        return default


def _get_float(key: str, default: float) -> float:
    val = os.getenv(key)
    if val is None:
        return default
    try:
        return float(val.strip())
    except (ValueError, TypeError):
        return default


class Settings(BaseModel):
    """System settings and runtime configurations."""
    # API Keys & Cloud LLM
    nvidia_api_key: str = os.getenv("NVIDIA_API_KEY", "")
    nim_base_url: str = os.getenv("NIM_BASE_URL", "https://integrate.api.nvidia.com/v1")
    nim_model: str = os.getenv("NIM_MODEL", "meta/llama-3.2-11b-vision-instruct")
    nim_judge_model: str = os.getenv("NIM_JUDGE_MODEL", "meta/llama-3.2-11b-vision-instruct")

    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # Embeddings
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

    # Storage / Database (Supabase or Local PostgreSQL with pgvector)
    use_pgvector: bool = _get_bool("USE_PGVECTOR", True)
    database_url: str = os.getenv("DATABASE_URL") or os.getenv("SUPABASE_DB_URL", "")
    pgvector_host: str = os.getenv("PGVECTOR_HOST", "localhost")
    pgvector_port: int = _get_int("PGVECTOR_PORT", 5432)
    pgvector_db: str = os.getenv("PGVECTOR_DB", "postgres")
    pgvector_user: str = os.getenv("PGVECTOR_USER", "postgres")
    pgvector_password: str = os.getenv("PGVECTOR_PASSWORD", "postgres")
    pgvector_sslmode: str = os.getenv("PGVECTOR_SSLMODE", "require")

    # Server Settings
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = _get_int("PORT", 8080)
    debug: bool = _get_bool("DEBUG", False)
    cors_origins: str = os.getenv("CORS_ORIGINS", "*")
    max_upload_size_mb: int = _get_int("MAX_UPLOAD_SIZE_MB", 10)

    # Swarm Quality Gate Thresholds
    relevant_share_threshold: float = _get_float("RELEVANT_SHARE_THRESHOLD", 0.35)
    sufficiency_floor: float = _get_float("SUFFICIENCY_FLOOR", 0.40)
    groundedness_risk_ceiling: float = _get_float("GROUNDEDNESS_RISK_CEILING", 0.65)
    max_retrieval_retries: int = _get_int("MAX_RETRIEVAL_RETRIES", 2)
    max_chunk_tokens: int = _get_int("MAX_CHUNK_TOKENS", 500)

    # Paths
    base_dir: Path = Path(__file__).resolve().parent.parent
    sample_docs_dir: Path = base_dir / "demo" / "sample_docs"
    static_dir: Path = base_dir / "hybrid_search_viz"


settings = Settings()
