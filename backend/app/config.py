"""Application configuration — production RAG system settings"""

import os
from pathlib import Path


class Settings:
    """Application settings"""

    # App
    APP_NAME = "Production RAG Q&A System"
    APP_VERSION = "2.0.0"
    DEBUG = os.getenv("DEBUG", "False").lower() == "true"

    # Paths
    PROJECT_ROOT = Path(os.getenv("PROJECT_ROOT", Path(__file__).resolve().parents[2]))
    UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(PROJECT_ROOT / "uploaded_files")))
    EMBEDDINGS_CACHE = Path(os.getenv("EMBEDDINGS_CACHE", str(PROJECT_ROOT / "embeddings_cache")))
    GOLDEN_DATASET_PATH = Path(os.getenv("GOLDEN_DATASET_PATH", str(PROJECT_ROOT / "data" / "golden_dataset.json")))
    MONITORING_DIR = Path(os.getenv("MONITORING_DIR", str(PROJECT_ROOT / "data" / "monitoring")))

    # API Keys
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")

    # CORS Origins
    CORS_ORIGINS = [
        "https://rag-frontend-z3ojs3azpa-ey.a.run.app",
        "http://localhost:3000",
    ]

    # ── Document Processing ──────────────────────────────────────
    CHUNK_SIZE = 512
    CHUNK_OVERLAP = 50
    # Semantic chunking: split at sentence boundaries when possible
    SEMANTIC_CHUNKING = os.getenv("SEMANTIC_CHUNKING", "True").lower() == "true"

    # ── Embedding Model ──────────────────────────────────────────
    EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"        # 384 dim, fast
    EMBEDDING_DIM = 384
    # Alternative: "BAAI/bge-base-en-v1.5" (768 dim, more accurate)
    CROSS_ENCODER_MODEL = os.getenv("CROSS_ENCODER_MODEL", "disabled")  # "BAAI/bge-reranker-v2-m3" to enable

    # ── Retrieval Settings ───────────────────────────────────────
    SIMILARITY_TOP_K = 20          # Initial retrieval from each pipeline
    RERANKER_TOP_K = 10            # After reranking
    FINAL_TOP_K = 5                # After confidence filtering
    HYBRID_SEARCH_ENABLED = os.getenv("HYBRID_SEARCH", "True").lower() == "true"
    KEYWORD_WEIGHT = 0.3           # Weight for keyword search in RRF
    VECTOR_WEIGHT = 0.7            # Weight for vector search in RRF

    # ── Confidence ───────────────────────────────────────────────
    CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.35"))
    HIGH_CONFIDENCE_THRESHOLD = float(os.getenv("HIGH_CONFIDENCE_THRESHOLD", "0.7"))
    CONFIDENCE_ENABLED = os.getenv("CONFIDENCE_ENABLED", "True").lower() == "true"

    # ── Dual-Model Routing ───────────────────────────────────────
    # "cheap" model for simple queries, "powerful" model for complex ones
    CHEAP_LLM = os.getenv("CHEAP_LLM", "deepseek")        # DeepSeek ($0.14/M tok)
    POWERFUL_LLM = os.getenv("POWERFUL_LLM", "gemini")     # Gemini / Claude ($3-15/M tok)
    ROUTING_ENABLED = os.getenv("ROUTING_ENABLED", "True").lower() == "true"
    # Route to powerful model if query complexity score > this
    COMPLEXITY_THRESHOLD = float(os.getenv("COMPLEXITY_THRESHOLD", "0.6"))

    # ── LLM Cost per 1K tokens (USD) ────────────────────────────
    LLM_COST = {
        "deepseek": {"input": 0.00014, "output": 0.00028},   # DeepSeek-V3
        "gemini": {"input": 0.00015, "output": 0.00060},     # Gemini 2.5 Flash
        "claude": {"input": 0.00300, "output": 0.01500},     # Claude Sonnet 4
        "gpt4o": {"input": 0.00250, "output": 0.01000},      # GPT-4o
    }

    # ── Evaluation ───────────────────────────────────────────────
    EVAL_LLM = os.getenv("EVAL_LLM", "deepseek")   # LLM used as judge
    EVAL_ENABLED = os.getenv("EVAL_ENABLED", "True").lower() == "true"

    # ── Monitoring ──────────────────────────────────────────────
    MONITORING_ENABLED = os.getenv("MONITORING_ENABLED", "True").lower() == "true"
    MONITORING_LOG_DIR = MONITORING_DIR / "query_logs"
    MONITORING_METRICS_DIR = MONITORING_DIR / "metrics"

    # Vector Database (PostgreSQL + pgvector)
    POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
    POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", 5432))
    POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
    POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "")
    POSTGRES_DB = os.getenv("POSTGRES_DB", "ragdb")
    POSTGRES_URL = f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
    USE_POSTGRES = os.getenv("USE_POSTGRES", "False").lower() == "true"

    # Server
    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = int(os.getenv("PORT", 8080))


settings = Settings()
