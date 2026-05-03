"""Pydantic data models — production RAG system schemas"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


# ── Request Schemas ─────────────────────────────────────────────

class QueryRequest(BaseModel):
    """Query request model"""
    question: str
    mode: Optional[str] = "rag"                   # "rag" or "semantic_search"
    llm_provider: Optional[str] = None            # Override auto-routing
    model: Optional[str] = None                   # Alias for llm_provider
    top_k: Optional[int] = None                   # Override default top_k
    confidence_threshold: Optional[float] = None   # Override default threshold
    hybrid_search: Optional[bool] = None           # Override hybrid toggle

    def selected_llm_provider(self) -> str:
        return self.llm_provider or self.model or "auto"


class BuildRequest(BaseModel):
    """Build RAG index request"""
    force_rebuild: Optional[bool] = False
    chunk_size: Optional[int] = None
    chunk_overlap: Optional[int] = None


class EvalRunRequest(BaseModel):
    """Run evaluation on golden dataset"""
    dataset_name: Optional[str] = "default"
    limit: Optional[int] = None                  # Limit number of eval queries
    metrics: Optional[List[str]] = Field(
        default_factory=lambda: ["precision@k", "recall@k", "mrr", "answer_relevance"]
    )


class EvalAddRequest(BaseModel):
    """Add a Q&A pair to the golden dataset"""
    question: str
    answer: str
    relevant_doc_ids: Optional[List[str]] = None
    category: Optional[str] = "general"
    notes: Optional[str] = None


# ── Response Schemas ────────────────────────────────────────────

class FileResponse(BaseModel):
    status: str
    filename: str
    size: int


class BuildResponse(BaseModel):
    status: str
    message: str


class SourceItem(BaseModel):
    """Source citation for a response"""
    content: str
    score: Optional[float] = None
    file_name: Optional[str] = None
    page_label: Optional[str] = None
    rank: Optional[int] = None                    # Rank after reranking
    retrieval_method: Optional[str] = None        # "vector", "keyword", "hybrid"
    reranker_score: Optional[float] = None         # Cross-encoder score


class QueryResponse(BaseModel):
    """Query response model"""
    answer: str
    sources: List[SourceItem] = []
    confidence: Optional[float] = None             # Overall confidence score
    confidence_label: Optional[str] = None         # "high", "medium", "low"
    model_used: Optional[str] = None               # Which LLM was routed
    latency_ms: Optional[float] = None             # Total query latency
    retrieval_time_ms: Optional[float] = None
    llm_time_ms: Optional[float] = None
    total_tokens: Optional[int] = None
    cost_usd: Optional[float] = None               # Cost of this query


class HealthResponse(BaseModel):
    status: str
    rag_ready: bool
    version: Optional[str] = None
    embedding_model: Optional[str] = None
    hybrid_search: Optional[bool] = None
    routing_enabled: Optional[bool] = None


# ── Evaluation Schemas ──────────────────────────────────────────

class GoldenQAPair(BaseModel):
    """A single golden Q&A pair for evaluation"""
    id: str
    question: str
    answer: str
    relevant_doc_ids: List[str] = []
    category: str = "general"
    notes: Optional[str] = None


class GoldenDataset(BaseModel):
    """Collection of golden Q&A pairs"""
    name: str = "default"
    description: str = ""
    qa_pairs: List[GoldenQAPair] = []


class MetricResult(BaseModel):
    metric: str
    value: float
    description: str = ""


class EvalRunResult(BaseModel):
    """Results of an evaluation run"""
    dataset_name: str
    dataset_size: int
    metrics: List[MetricResult]
    per_query_results: Optional[List[dict]] = None
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


class LLMJudgeResult(BaseModel):
    """LLM-as-judge evaluation of answer quality"""
    score: float                              # 0-10
    explanation: str
    passed: bool
    aspects: Optional[dict] = None            # Per-aspect scores


# ── Monitoring Schemas ──────────────────────────────────────────

class QueryLogEntry(BaseModel):
    """A single query log entry for monitoring"""
    timestamp: str
    question: str
    mode: str
    model_used: str
    confidence: float
    latency_ms: float
    retrieval_time_ms: float
    llm_time_ms: float
    total_tokens: int
    cost_usd: float
    num_sources: int
    retrieval_scores: List[float] = []
    reranker_scores: List[float] = []


class MonitoringSummary(BaseModel):
    """Aggregated monitoring metrics"""
    total_queries: int
    avg_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    avg_confidence: float
    avg_cost_per_query: float
    total_cost_usd: float
    model_usage: dict                         # {"deepseek": N, "gemini": N}
    retrieval_quality: Optional[dict] = None   # Avg scores by method
    time_period_hours: float
