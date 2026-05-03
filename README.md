# RAG System — QA over Company Documents

A retrieval-augmented generation system that answers questions over uploaded documents. Designed to demonstrate production ML engineering patterns: **hybrid search**, **confidence scoring**, **dual-model routing**, **evaluation with golden datasets**, and **cost monitoring**.

> **Skills demonstrated:** Document ingestion pipeline, hybrid vector+keyword search, cross-encoder reranking, golden-dataset evaluation, LLM-as-judge, production monitoring (latency, cost, retrieval quality), Docker + Kubernetes, CI/CD.

---

## Quick Start

```bash
git clone https://github.com/<your-username>/rag-k8s
cd rag-k8s
docker compose up -d --build

# Upload a document
curl -X POST -F "file=@docs/report.pdf" http://localhost:8000/api/files/upload

# Build the vector index
curl -X POST http://localhost:8000/api/build

# Ask a question (semantic search = retrieval only)
curl http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{"question":"What is this document about?","mode":"semantic_search"}'
```

Response includes sources, confidence score, latency, and cost:

```json
{
  "answer": "The RAG system features hybrid search...",
  "sources": [{"content": "...", "score": 0.89, "file_name": "report.pdf"}],
  "confidence": 0.87,
  "latency_ms": 234,
  "cost_usd": 0.00038
}
```

---

## Architecture

```
Upload PDF → Build Index (pgvector) → Query Pipeline:
             Embed → Hybrid Search → Rerank → Confidence → Route → LLM → Monitor
             (bge)   (pgvector+FTS)  (cross-   (score)    (DeepSeek or
                                      encoder)              Gemini)
```

**Project structure:**
```
backend/app/rag/
├── pipeline.py    — orchestrates the 6-phase query flow (~130 lines)
├── generator.py   — LLM calls (DeepSeek, Gemini, Claude)
├── evaluator.py   — precision@k, recall@k, MRR, LLM-as-judge, golden dataset
└── ...            — retriever, reranker, router, monitoring (separated by concern)
```

Each module has a single responsibility. No god objects.

---

## Key Features

| Feature | Details |
|---------|---------|
| **Hybrid search** | pgvector (cosine) + PostgreSQL FTS fused via Reciprocal Rank Fusion (70/30 weight) |
| **Confidence scoring** | 4-factor model (top score, gap, source count, consistency) → high/medium/low labels |
| **Dual-model routing** | Auto-classify query complexity → simple queries go to DeepSeek ($0.14/M tok), complex to Gemini/Claude |
| **Golden dataset eval** | `POST /api/evaluate/run` → precision@k, recall@k, MRR, MAP, nDCG |
| **LLM-as-judge** | Scores generated answers 0–10 on correctness, completeness, conciseness, grounding |
| **Cost monitoring** | Per-query cost, p50/p95/p99 latency, model usage bar chart in Settings panel |
| **Chunking** | Smart splitting at document structure markers (e.g., "DAY X:" boundaries) |
| **Snippet extraction** | Highlights query terms and answer keywords in source citations |

---

## Evaluation

The project includes a [golden dataset](data/golden_dataset.json) of 10 curated Q&A pairs covering system features, architecture questions, and cost analysis:

```bash
curl -X POST http://localhost:8000/api/evaluate/run \
  -H "Content-Type: application/json" \
  -d '{"dataset_name":"default","metrics":["precision@k","recall@k","mrr","answer_relevance"]}'
```

Returns aggregate metrics and per-query breakdown (latency, cost, judge score).

**27 unit tests** (metrics, confidence scoring, query complexity):
```bash
cd backend && python -m pytest tests/ -v
```

---

## Infrastructure Cost

| Component | Monthly | Notes |
|-----------|:-------:|-------|
| EKS nodes (2x t3.medium) | $287 | 2 vCPU, 4 GB each |
| RDS PostgreSQL + pgvector | $71 | db.t3.medium, 20 GB |
| LLM APIs (dual routing) | $131 | 10K queries/day, 70% DeepSeek / 30% Gemini |
| Storage, networking, misc | $52 | ECR, EBS, ALB, data transfer |
| **Total** | **$2,070** | Cost per query: ~$0.0069 |

Full breakdown and optimization strategies: [INFRASTRUCTURE_COST.md](INFRASTRUCTURE_COST.md).

---

## API Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `POST` | `/api/query` | RAG query (hybrid search, routing, confidence, cost tracking) |
| `POST` | `/api/build` | Build pgvector index from uploaded files |
| `POST` | `/api/evaluate/run` | Run golden dataset evaluation |
| `GET` | `/api/monitoring/summary` | Aggregated latency, cost, model usage |
| `GET` | `/api/monitoring/queries` | Recent query log (debugging) |
| `GET` | `/api/monitoring/trends` | Time-bucketed latency and confidence |
| `GET` | `/api/health` | System status |

---

## What Makes This Production-Ready

- **Tests** — 27 unit tests run on every PR via GitHub Actions
- **Golden dataset** — 10 Q&A pairs with ground-truth relevant documents for offline evaluation
- **LLM-as-judge** — Automated answer quality scoring without human annotation
- **Monitoring** — JSONL query logs with per-query cost, latency, and retrieval quality; frontend dashboard panel
- **Infrastructure** — Docker Compose for local dev, Kubernetes manifests for production deployment
- **Config file** — All tunable parameters in `backend/app/config.py` (chunk size, thresholds, API keys)

---

## Tech Stack

**Backend:** FastAPI, LlamaIndex, PostgreSQL 16 + pgvector, HuggingFace (bge-small-en-v1.5), Transformers (cross-encoder, optional)  
**LLMs:** DeepSeek, Gemini, Claude (via OpenAI-compatible APIs)  
**Infrastructure:** Docker Compose, Kubernetes (AWS EKS), GitHub Actions CI  
**Tests:** pytest (27 unit tests)
