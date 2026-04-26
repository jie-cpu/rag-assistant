"""Application configuration"""

import os
from pathlib import Path

class Settings:
    """Application settings"""
    
    # App
    APP_NAME = "RAG Document Q&A System"
    APP_VERSION = "1.0.0"
    DEBUG = os.getenv("DEBUG", "False").lower() == "true"
    
    # Paths
    PROJECT_ROOT = Path(os.getenv("PROJECT_ROOT", Path(__file__).resolve().parents[2]))
    UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(PROJECT_ROOT / "uploaded_files")))
    EMBEDDINGS_CACHE = Path(os.getenv("EMBEDDINGS_CACHE", str(PROJECT_ROOT / "embeddings_cache")))
    
    # API Keys
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
    
    # CORS Origins
    CORS_ORIGINS = [
        "https://rag-frontend-z3ojs3azpa-ey.a.run.app",
        "http://localhost:3000",
    ]
    
    # RAG Config
    EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
    CHUNK_SIZE = 2048  # Increased to reduce number of chunks
    CHUNK_OVERLAP = 100
    SIMILARITY_TOP_K = 5

    # Vector Database (Weaviate)
    WEAVIATE_HOST = os.getenv("WEAVIATE_HOST", "localhost")
    WEAVIATE_PORT = int(os.getenv("WEAVIATE_PORT", 8080))
    WEAVIATE_URL = f"http://{WEAVIATE_HOST}:{WEAVIATE_PORT}"
    USE_WEAVIATE = os.getenv("USE_WEAVIATE", "False").lower() == "true"

    # Vector Database (PostgreSQL with pgvector)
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
