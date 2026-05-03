"""FastAPI app — RAG pipeline with hybrid search, eval, and monitoring"""

import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .api.router import router
from .api.endpoints import build as build_module
from .services.monitor import Monitor

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="RAG system — hybrid search, confidence scoring, dual-model routing, evaluation, monitoring",
    debug=settings.DEBUG,
)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])
app.include_router(router)

settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
_monitor = Monitor()


@app.get("/api/health")
async def health():
    from .api.endpoints.build import _rag_index
    pipeline = build_module.get_pipeline()

    retriever_info = {"hybrid_search": settings.HYBRID_SEARCH_ENABLED}
    try:
        hybrid = pipeline._get_hybrid_retriever()
        retriever_info["db_info"] = hybrid.get_table_info()
    except Exception as e:
        retriever_info["db_info"] = {"available": False, "error": str(e)}

    return {
        "status": "ok",
        "version": settings.APP_VERSION,
        "rag_ready": _rag_index is not None,
        "hybrid_search": settings.HYBRID_SEARCH_ENABLED,
        "routing_enabled": settings.ROUTING_ENABLED,
        "embedding_model": settings.EMBEDDING_MODEL,
        "confidence_threshold": settings.CONFIDENCE_THRESHOLD,
        "monitoring_enabled": settings.MONITORING_ENABLED,
        "retriever": retriever_info,
    }


@app.get("/api/monitoring/summary")
async def monitoring_summary(hours: float = 24.0):
    return _monitor.get_summary(hours=hours)


@app.get("/api/monitoring/models")
async def model_usage(hours: float = 24.0):
    s = _monitor.get_summary(hours=hours)
    return {"model_usage": s.get("model_usage", {}), "total_cost_usd": s.get("total_cost_usd", 0), "time_period_hours": hours}


@app.get("/api/monitoring/latency")
async def latency_metrics(hours: float = 24.0):
    s = _monitor.get_summary(hours=hours)
    return {"avg_latency_ms": s.get("avg_latency_ms"), "p50_latency_ms": s.get("p50_latency_ms"),
            "p95_latency_ms": s.get("p95_latency_ms"), "p99_latency_ms": s.get("p99_latency_ms"),
            "total_queries": s.get("total_queries"), "time_period_hours": hours}


@app.get("/api/monitoring/queries")
async def recent_queries(limit: int = 20):
    """Return the most recent query logs"""
    return {"queries": _monitor.get_recent_queries(limit=limit)}


@app.get("/api/monitoring/trends")
async def monitoring_trends(hours: float = 24.0, bucket: str = "1h"):
    """Return time-bucketed trend data"""
    return _monitor.get_trends(hours=hours, bucket=bucket)
