# Production RAG System — Architecture & Technical Design

**Version 2.0** — Hybrid Search, Cross-Encoder Reranking, Dual-Model Routing, Evaluation, Monitoring

> Skills demonstrated: document ingestion pipeline, vector/text search (pgvector, PostgreSQL FTS), retrieval and reranking strategies, evaluation with golden datasets, LLM-as-judge for answer quality, production monitoring (retrieval quality, latency, cost).

---

## Table of Contents

- [System Overview](#system-overview)
- [Query Pipeline (End-to-End)](#query-pipeline-end-to-end)
- [Backend Architecture](#backend-architecture)
- [Hybrid Retrieval](#hybrid-retrieval)
- [Cross-Encoder Reranking](#cross-encoder-reranking)
- [Confidence Scoring](#confidence-scoring)
- [Dual-Model Query Routing](#dual-model-query-routing)
- [Evaluation Framework](#evaluation-framework)
- [Production Monitoring](#production-monitoring)
- [Infrastructure Cost](#infrastructure-cost)
- [API Reference](#api-reference)
- [Design Decisions](#design-decisions)

---

## System Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           Client Layer                                    │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │  Next.js Frontend  │  cURL  │  API Clients  │  Integration Tests │   │
│  └──────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
                                    │ HTTP
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                      API Layer (FastAPI)                                 │
│  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌──────────────────┐ │
│  │  /api/query │  │ /api/build │  │ /api/files │  │ /api/evaluate     │ │
│  │  (RAG/Sem)  │  │ (Indexing) │  │  (Upload)  │  │ (Eval + Judge)    │ │
│  └────────────┘  └────────────┘  └────────────┘  └──────────────────┘ │
│  ┌──────────────────┐  ┌──────────────────┐                            │
│  │  /api/health     │  │  /api/monitoring  │                            │
│  └──────────────────┘  └──────────────────┘                            │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                     RAG Service Layer                                    │
│                                                                          │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                    Query Pipeline                                  │   │
│  │                                                                  │   │
│  │  Query ──► Hybrid Retriever ──► Cross-Encoder ──► Confidence ──► │   │
│  │                (pgvector +     │   Reranker         Scorer       │   │
│  │                PostgreSQL FTS) │                                   │   │
│  │                                ▼                                   │   │
│  │                    ┌──────────────────────┐                       │   │
│  │                    │   Query Router       │                       │   │
│  │                    │  (Complexity Score)   │                       │   │
│  │                    └──────────┬───────────┘                       │   │
│  │                               ▼                                   │   │
│  │                    ┌──────────────────────┐                       │   │
│  │                    │  Cheap LLM (DeepSeek) │  ← simple queries    │   │
│  │                    │  Powerful LLM (Gemini)│  ← complex queries   │   │
│  │                    └──────────────────────┘                       │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│  ┌──────────────┐  ┌────────────────┐  ┌──────────────────────────┐   │
│  │  Monitor     │  │  Golden Dataset │  │  LLM-as-Judge            │   │
│  │  (Latency,   │  │  Manager        │  │  (Answer Quality Eval)   │   │
│  │   Cost,      │  │  (QA Pairs)     │  │                           │   │
│  │   Retrieval) │  └────────────────┘  └──────────────────────────┘   │
│  └──────────────┘                                                      │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                       Data Layer                                         │
│                                                                          │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │  PostgreSQL 16 + pgvector                                          │   │
│  │  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────┐   │   │
│  │  │  rag_documents   │  │  data_rag_        │  │  FTS Index   │   │   │
│  │  │  (embeddings +   │  │  documents        │  │  (tsvector    │   │   │
│  │  │   metadata)      │  │  (raw text)       │  │   column)     │   │   │
│  │  └──────────────────┘  └──────────────────┘  └──────────────┘   │   │
│  │                                                                  │   │
│  │  Indexes: IVFFlat (cosine), GIN (ts_query), BTREE (metadata)     │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────┐     │
│  │  File System  │  │  Embeddings  │  │  Monitoring Logs         │     │
│  │  (Uploaded    │  │  Cache       │  │  (JSONL, Daily Rotation) │     │
│  │   Documents)  │  └──────────────┘  └──────────────────────────┘     │
│  └──────────────┘                                                       │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Query Pipeline (End-to-End)

Every query goes through a 6-phase pipeline:

```
Phase 1: Retrieval              Phase 2: Reranking            Phase 3: Confidence
┌──────────────────┐           ┌──────────────────────┐      ┌────────────────┐
│ Vector Search     │           │ Cross-Encoder        │      │ Score: 0.00-1.0│
│ (pgvector cosine) │───┐       │ BAAI/bge-reranker    │───┐  │ Label:          │
│                   │   │       │ -v2-m3               │   │  │ High ≥ 0.7     │
│ FTS Keyword       │   │───►   │                      │   │──► Medium ≥ 0.35│
│ (PostgreSQL       │   │       │ Scores query–doc     │   │  │ Low < 0.35     │
│  ts_query)        │───┘       │ pairs jointly        │   │  └────────────────┘
└──────────────────┘           └──────────────────────┘      └────────────────┘
         │                               │                           │
         ▼                               ▼                           ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ Phase 4: Routing                         Phase 5: Generation            │
│ ┌──────────────────────────┐            ┌───────────────────────────┐  │
│ │ Complexity Score: 0-1    │            │ Context + Question → LLM  │  │
│ │ Analytical indicators    │──route──►  │                           │  │
│ │ Entity count             │            │ DeepSeek (simple)         │  │
│ │ Domain-specific terms    │            │ Gemini/Claude (complex)   │  │
│ │ Multi-part structure     │            │                           │  │
│ └──────────────────────────┘            └───────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ Phase 6: Monitoring                                                      │
│ ┌──────────────────────────────────────────────────────────────────┐   │
│ │ Log: timestamp, latency, tokens, cost, confidence, model used    │   │
│ │ Aggregate: p50/p95/p99 latency, avg cost, model distribution     │   │
│ │ Store: JSONL files rotated daily                                  │   │
│ └──────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Backend Architecture

### Project Structure (Updated)

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py                   # FastAPI app, health, monitoring endpoints
│   ├── config.py                 # Production settings with all tunables
│   ├── api/
│   │   ├── __init__.py
│   │   ├── router.py             # Centralized route registration
│   │   └── endpoints/
│   │       ├── __init__.py
│   │       ├── upload.py         # File upload/delete (unchanged)
│   │       ├── build.py          # Index building (updated progress)
│   │       ├── query.py          # Production query with all features
│   │       └── evaluate.py       # NEW: eval + LLM-as-judge endpoints
│   ├── services/
│   │   ├── __init__.py
│   │   ├── rag_service.py        # Core pipeline: retrieve → rerank → route → generate → monitor
│   │   ├── file_service.py       # File management
│   │   ├── hybrid_retriever.py   # NEW: vector + keyword search with RRF fusion
│   │   ├── cross_encoder.py      # NEW: cross-encoder reranking (BAAI/bge-reranker-v2-m3)
│   │   ├── query_router.py       # NEW: complexity scoring + dual-model routing + confidence
│   │   └── monitor.py            # NEW: cost tracking, latency, retrieval quality
│   ├── models/
│   │   └── schemas.py            # Enhanced: confidence, latency, cost, eval schemas
│   ├── evaluation/
│   │   ├── __init__.py
│   │   ├── golden_dataset.py     # NEW: golden Q&A dataset management
│   │   ├── metrics.py            # NEW: precision@k, recall@k, MRR, MAP, nDCG
│   │   └── llm_judge.py          # NEW: LLM-as-judge for answer quality
│   └── utils/
│       ├── __init__.py
│       └── pdf_processor.py      # PDF extraction with fallback chain
├── data/
│   ├── golden_dataset.json       # Sample golden Q&A pairs (10 eval questions)
│   └── monitoring/               # Auto-created: query log files
├── Dockerfile
├── requirements.txt              # Updated with cross-encoder dependencies
└── run.py
```

### Key Design Patterns

| Pattern | Location | Purpose |
|---------|----------|---------|
| **Pipeline** | `rag_service.py` | 6-phase query pipeline (retrieve → rerank → score → route → generate → monitor) |
| **Strategy** | `rag_service.py` | Unified LLM interface for DeepSeek, Gemini, Claude |
| **Factory** | `rag_service.py` | Lazy initialization of embed model, retriever, reranker |
| **RFF Fusion** | `hybrid_retriever.py` | Reciprocal Rank Fusion for combining vector + keyword results |
| **Singleton** | `build.py` | Global RAG index and service state |
| **Repository** | `golden_dataset.py` | Golden dataset CRUD operations |
| **Observer** | `monitor.py` | Query telemetry logging and aggregation |

---

## Hybrid Retrieval

### Architecture

```
┌──────────────────────────────────────────────┐
│              HybridRetriever                   │
│                                                │
│  Query Text ──┬──► Vector Search ──┐         │
│                │    (pgvector,      │          │
│                │     cosine dist)   │          │
│                │                    │──► RRF  │
│                │                    │    Fusion │
│                └──► Keyword Search ─┘   │    │
│                     (PostgreSQL FTS,   │    │
│                      ts_rank)          │    │
│                                         │    │
│  Returns: RetrievalResult[] sorted      │    │
│  by RRF score (desc)                    │    │
└──────────────────────────────────────────────┘
```

### Vector Search

- **Engine:** PostgreSQL 16 + pgvector extension
- **Index:** IVFFlat with cosine distance (`<=>` operator)
- **Model:** `BAAI/bge-small-en-v1.5` (384 dimensions)
- **Similarity:** `1 - cosine_distance` (normalized to 0-1)
- **Top-K (initial):** 20 candidates from each pipeline

### Keyword Search

- **Engine:** PostgreSQL full-text search (`tsvector` / `ts_query`)
- **Ranking:** `ts_rank()` with English dictionary
- **Preprocessing:** Stop-word removal, stemming, sanitization

### Reciprocal Rank Fusion (RRF)

```
RRF Score(d) = Σ_weight * (1 / (k + rank_i(d)))
             i∈{vector,keyword}

Where:
  k = 60 (RRF constant, prevents high rank domination)
  vector_weight = 0.7 (favour semantic understanding)
  keyword_weight = 0.3 (boost exact matches)
```

---

## Cross-Encoder Reranking

### Why Cross-Encoders?

Bi-encoders (embedding models) encode query and document independently, losing interaction information. Cross-encoders process the query and document together through a transformer, producing a much more accurate relevance score.

| Aspect | Bi-Encoder (Embedding) | Cross-Encoder (Reranker) |
|--------|----------------------|------------------------|
| **Speed** | Fast (batch encode, O(n)) | Slow (pairwise, O(n)) |
| **Accuracy** | Good | Excellent |
| **Use** | First-pass retrieval (100s) | Second-pass reranking (10s) |
| **Model** | bge-small-en-v1.5 | bge-reranker-v2-m3 |

### Implementation

```python
# Batch processing with GPU acceleration
batch_size = 32
for batch in chunk(pairs, batch_size):
    inputs = tokenizer(queries, docs, padding=True, truncation=True, max_length=512)
    with torch.no_grad():
        logits = model(**inputs).logits
        scores = softmax(logits, dim=-1)[:, 1]  # Relevance probability
```

### Normalization

Raw cross-encoder scores are min-max normalized to [0, 1] for consistent confidence scoring:
```
normalized = (score - min(scores)) / (max(scores) - min(scores))
```

---

## Confidence Scoring

### Formula

```
Confidence = 0.40 × top_score
           + 0.20 × score_gap
           + 0.20 × source_count_score
           + 0.20 × consistency_score
```

Where:
- **top_score** = top-1 reranker score [0, 1]
- **score_gap** = min(1.0, (score₁ - score₂) × 2) — gap between top-1 and top-2
- **source_count_score** = min(1.0, num_sources / 5) — enough supporting evidence?
- **consistency_score** = max(0, 1 - variance × 5) — are top scores consistent?

### Thresholds

| Label | Range | Action |
|-------|-------|--------|
| **High** | ≥ 0.70 | Return answer with full confidence |
| **Medium** | ≥ 0.35 | Return answer with source citations |
| **Low** | < 0.35 | Return answer caveated; route to powerful model |

---

## Dual-Model Query Routing

### Routing Decision Tree

```
                    ┌──────────────┐
                    │  User Request │
                    │  Provider?    │
                    └──────┬───────┘
                           │
                    ┌──────▼───────┐
                    │  Complexity  │
                    │  Score       │
                    └──────┬───────┘
                           │
              ┌────────────┼────────────┐
              │            │            │
         < 0.3        0.3–0.6      > 0.6
              │            │            │
        ┌─────▼────┐ ┌────▼────┐ ┌─────▼─────┐
        │  Simple  │ │Medium+  │ │ Complex   │
        │  query   │ │Low conf?│ │  query    │
        └────┬─────┘ └────┬────┘ └─────┬─────┘
             │            │            │
             ▼            ▼            ▼
        ┌─────────┐ ┌─────────┐ ┌──────────┐
        │ DeepSeek│ │ Gemini  │ │  Gemini  │
        │ $0.14/M │ │ $0.15/M │ │  $0.15/M │
        └─────────┘ └─────────┘ └──────────┘
```

### Complexity Scoring Factors

| Factor | Weight | Example |
|--------|:------:|---------|
| Query length | +0.1–0.5 per length | "What is X?" = 0.1, long multi-part = 0.5 |
| Analytical indicators | +0.2 each | "why", "how", "explain", "compare" |
| Code/structured data | +0.15 | Contains `{}`, `()`, or "function"/"API" |
| Multi-part structure | +0.15 | Contains "and/or" joining clauses |
| Domain-specific terms | +0.05 each | "algorithm", "compliance", "architecture" |

---

## Evaluation Framework

### Golden Dataset

A curated set of question-answer pairs with ground-truth relevant document IDs:

```json
{
  "default": {
    "name": "default",
    "description": "Default golden dataset for RAG evaluation",
    "qa_pairs": [
      {
        "id": "eval-001",
        "question": "What is the main purpose of this document?",
        "answer": "The document describes a production-ready RAG system...",
        "relevant_doc_ids": ["README.md"],
        "category": "overview"
      }
    ]
  }
}
```

### Metrics

| Metric | Formula | Range | Description |
|--------|---------|:-----:|-------------|
| **Precision@k** | `|relevant ∩ retrieved[:k]| / k` | [0, 1] | Fraction of retrieved docs that are relevant |
| **Recall@k** | `|relevant ∩ retrieved[:k]| / |relevant|` | [0, 1] | Fraction of relevant docs that are retrieved |
| **MRR** | `1 / rank(first_relevant)` | [0, 1] | Inverse rank of first relevant document |
| **MAP** | `mean(∑ precision@k × rel(k) / |relevant|)` | [0, 1] | Average precision across recall levels |
| **nDCG@k** | DCG / IDCG | [0, 1] | Normalized discounted cumulative gain |

### LLM-as-Judge

Uses a separate LLM (DeepSeek) to evaluate generated answers on 4 aspects:

| Aspect | Weight | Description |
|--------|:------:|-------------|
| **Correctness** | High | Is the answer factually correct? |
| **Completeness** | High | Does it cover all important points? |
| **Conciseness** | Medium | Is it well-structured and not verbose? |
| **Grounding** | High | Is it grounded in the provided context? |

Overall score: 0-10. Pass threshold: ≥ 6.0.

---

## Production Monitoring

### Telemetry Collected Per Query

```python
@dataclass
class QueryTelemetry:
    timestamp: str            # ISO 8601
    question: str             # Raw query text (for debugging)
    mode: str                 # "rag" or "semantic_search"
    model_used: str           # "deepseek", "gemini", "claude"
    confidence: float         # 0.0 – 1.0
    confidence_label: str     # "high", "medium", "low"
    latency_ms: float         # Total end-to-end
    retrieval_time_ms: float  # Phase 1+2
    llm_time_ms: float        # Phase 5
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_usd: float
    num_sources: int
    retrieval_scores: List[float]
    reranker_scores: List[float]
    complexity_score: float
    route_reason: str
```

### Aggregation Endpoints

```
GET /api/monitoring/summary?hours=24
  → total_queries, avg/p50/p95/p99 latency, avg cost, model usage

GET /api/monitoring/models?hours=24
  → model_usage_distribution, total_cost, avg_cost_per_query

GET /api/monitoring/latency?hours=24
  → avg/p50/p95/p99_latency_ms
```

### Alerting Thresholds (Recommended)

| Metric | Warning | Critical | Action |
|--------|:-------:|:--------:|--------|
| p95 latency | > 5s | > 10s | Scale up, check LLM provider |
| Avg confidence | < 0.4 | < 0.2 | Check retrieval quality |
| Error rate | > 1% | > 5% | Check LLM API, DB connectivity |
| Cost per query | > $0.02 | > $0.05 | Review routing strategy |

### Data Retention

- **Query logs:** JSONL files rotated daily, compressed after 7 days, deleted after 30 days
- **Metrics:** Computed on-demand from log files (no separate storage needed)
- **Sensitive data:** Query text logged for debugging; PII masking is recommended for production

---

## Infrastructure Cost

### Monthly Summary ($2,070/month @ 10K queries/day)

| Category | Cost | % |
|----------|:----:|:-:|
| Compute (EKS + GPU) | $287 | 14% |
| Database (RDS PostgreSQL) | $71 | 3% |
| Storage & Networking | $44 | 2% |
| LLM API calls (dual routing) | $131 | 6% |
| Monitoring & Observability | $8 | <1% |
| **Total** | **$2,070** | 100% |

> See [INFRASTRUCTURE_COST.md](INFRASTRUCTURE_COST.md) for full breakdown, scaling projections, and optimization strategies.

### Cost Per Query

```
Dual routing:     $0.0069/query
DeepSeek only:    $0.0014/query (infra only) + $0.0003/query (LLM)
Gemini only:      $0.0014/query (infra only) + $0.0006/query (LLM)
```

---

## API Reference

### Query Endpoint

```json
POST /api/query
{
  "question": "What is this document about?",
  "mode": "rag",                       // "rag" or "semantic_search"
  "llm_provider": null,                // null = auto-route
  "top_k": 5,                          // final sources to return
  "confidence_threshold": 0.35,        // minimum confidence
  "hybrid_search": true                // enable hybrid vector+keyword
}

// Response
{
  "answer": "The document describes...",
  "sources": [
    {
      "content": "The system features...",
      "score": 0.89,
      "file_name": "README.md",
      "page_label": "2",
      "rank": 1,
      "retrieval_method": "hybrid",
      "reranker_score": 0.92
    }
  ],
  "confidence": 0.87,
  "confidence_label": "high",
  "model_used": "deepseek",
  "latency_ms": 1234.5,
  "retrieval_time_ms": 234.1,
  "llm_time_ms": 980.2,
  "total_tokens": 1245,
  "cost_usd": 0.00038
}
```

### Evaluation Endpoints

```json
GET  /api/evaluate/datasets                     // List golden datasets
GET  /api/evaluate/datasets/{name}              // Get dataset Q&A pairs
POST /api/evaluate/datasets/add                 // Add Q&A pair
POST /api/evaluate/run                          // Run full evaluation
POST /api/evaluate/judge                        // LLM-as-judge single answer
```

### Monitoring Endpoints

```json
GET  /api/monitoring/summary?hours=24           // Aggregated metrics
GET  /api/monitoring/models?hours=24            // Model usage breakdown
GET  /api/monitoring/latency?hours=24           // Latency percentiles
```

---

## Design Decisions

### Why pgvector over Pinecone/Weaviate?

| Factor | pgvector | Pinecone | Weaviate |
|--------|:--------:|:--------:|:---------:|
| **Cost** | Free (included in RDS) | $0.20/GB/hr | Self-hosted overhead |
| **ACID compliance** | Yes | No | Partial |
| **Full-text search** | Built-in (FTS) | Separate index | Built-in |
| **Operations** | Managed RDS | Managed SaaS | Self-managed |
| **Maturity** | Production | Production | Production |

### Why RRF over weighted sum?

Reciprocal Rank Fusion is rank-based rather than score-based, making it robust to score distributions between two very different scoring methods (cosine similarity vs. ts_rank). Weighted sum would require careful calibration across score scales.

### Why not LangChain?

The existing LlamaIndex integration provides a solid foundation for index management and document loading. The new capabilities (hybrid retriever, reranker, router) are implemented as independent services to avoid framework lock-in and provide full control over the inference pipeline.

### Why chunk at 512 tokens?

- 512 tokens provides enough context for most Q&A scenarios
- Cross-encoder max_position_embeddings = 512
- Overlap of 50 tokens (10%) ensures no information loss at chunk boundaries
- Smaller chunks improve retrieval granularity (more precise matches)

---

## Future Improvements

- [ ] **Query caching** (Redis) for repeated questions
- [ ] **Streaming responses** for better UX
- [ ] **Self-hosted LLM** (Llama 3 70B) on GPU for cost reduction at scale
- [ ] **Online learning** from user feedback (thumbs up/down)
- [ ] **Multi-modal** support (images in documents)
- [ ] **PII redaction** in query logs
- [ ] **A/B testing** framework for routing strategies
- [ ] **Automated retraining** based on evaluation metrics drift
