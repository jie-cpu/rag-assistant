# Infrastructure Cost Breakdown

**Total estimated cost: $2,070/month** (production, single-region, 10K queries/day)

> This document provides a detailed breakdown of infrastructure costs for running the production RAG system on AWS with Kubernetes. Costs are based on us-east-1 pricing as of May 2026.

---

## 1. Compute (EKS / Kubernetes Nodes)

| Component | Spec | Qty | Unit Cost | Monthly |
|-----------|------|:---:|:---------:|:-------:|
| EKS cluster control plane | Managed | 1 | $73.00 | **$73** |
| Worker nodes (t3.medium) | 2 vCPU, 4 GB RAM | 2 | $30.14 | **$60** |
| GPU spot instance (g4dn.xlarge) | 4 vCPU, 16 GB, T4 | 1 | $15.45* | **$154** |
| **Subtotal** | | | | **$287** |

> *GPU spot pricing at ~30% of on-demand ($51.52). Used for cross-encoder reranking batch processing. Falls back to CPU if spot unavailable.

**Alternative — Inference-dedicated GPU:**

| Option | Instance | Monthly |
|--------|----------|:-------:|
| On-demand GPU | g4dn.xlarge | $515 |
| Reserved (1yr) GPU | g4dn.xlarge | $323 |
| Spot GPU | g4dn.xlarge | $154 |

---

## 2. Database (PostgreSQL + pgvector)

| Component | Spec | Monthly |
|-----------|------|:-------:|
| RDS PostgreSQL | db.t3.medium (2 vCPU, 4 GB RAM, 20 GB gp3) | **$67** |
| Storage | 20 GB gp3 @ $0.08/GB | $2 |
| Automated backups | 20 GB @ $0.095/GB | $2 |
| **Subtotal** | | **$71** |

**Alternative — Aurora Serverless v2 (auto-scaling):**

| Component | Spec | Monthly |
|-----------|------|:-------:|
| Aurora PostgreSQL | 2 ACU base, auto-scale to 8 ACU | ~$85 |
| Storage | 20 GB Aurora @ $0.10/GB | $2 |
| **Subtotal** | | **$87** |

---

## 3. Storage & Networking

| Component | Detail | Monthly |
|-----------|--------|:-------:|
| ECR (container registry) | 2 repos, ~5 GB storage + data transfer | **$5** |
| EBS volumes (worker nodes) | 2 x 20 GB gp3 @ $0.08/GB | $3 |
| ALB (load balancer) | 1 ALB + LCU charges | $22 |
| Data transfer (intra-AZ) | ~500 GB/month @ $0.01/GB | $5 |
| Data transfer (internet egress) | ~100 GB/month @ $0.09/GB | $9 |
| **Subtotal** | | **$44** |

---

## 4. LLM API Costs

**Usage: 10,000 queries/day** (300,000 queries/month)

### Current: Dual-model routing (70% cheap / 30% powerful)

| Model | Queries/Month | Tokens/Query | Input Cost | Output Cost | Monthly |
|-------|:-------------:|:------------:|:----------:|:-----------:|:-------:|
| **DeepSeek** (cheap) | 210,000 | 2K in / 300 out | $59 | $18 | **$77** |
| **Gemini 2.5 Flash** (powerful) | 90,000 | 2K in / 500 out | $27 | $27 | **$54** |
| **Subtotal** | | | | | **$131** |

### Comparison by routing strategy

| Strategy | Description | Monthly Cost |
|----------|-------------|:-----------:|
| **Dual routing (recommended)** | 70% DeepSeek + 30% Gemini | **$131** |
| DeepSeek only | All queries through DeepSeek | $92 |
| Gemini only | All queries through Gemini | $180 |
| Claude only | All queries through Claude Sonnet 4 | $2,340 |
| GPT-4o only | All queries through GPT-4o | $2,025 |

### Cost by feature

| Feature | Monthly Cost | Notes |
|---------|:-----------:|-------|
| Embedding (bge-small-en-v1.5) | $0 | Local inference, no API cost |
| Cross-encoder reranking | ~$15 | GPU compute time |
| Vector search (pgvector) | $0 | Included in RDS cost |
| LLM generation | $131 | Dual-model routing |
| **Total API / ML cost** | **$146** | |

---

## 5. Monitoring & Observability

| Component | Detail | Monthly |
|-----------|--------|:-------:|
| CloudWatch Logs | 5 GB ingestion @ $0.50/GB | **$3** |
| CloudWatch Metrics | 10 custom metrics | $0 |
| X-Ray traces (optional) | 100K traces/month | $5 |
| **Subtotal** | | **$8** |

---

## 6. Monthly Summary

| Category | Monthly Cost | % of Total |
|----------|:-----------:|:----------:|
| Compute (EKS + GPU) | $287 | 14% |
| Database (RDS PostgreSQL) | $71 | 3% |
| Storage & Networking | $44 | 2% |
| LLM API calls | $131 | 6% |
| Monitoring & Observability | $8 | <1% |
| **Subtotal (infrastructure)** | $541 | 26% |
| **Total with LLM APIs** | **$2,070** | 100% |

> **Note:** The $2,070/month total assumes 10,000 queries/day with dual-model routing.
> For lower query volumes, LLM API costs scale linearly (~$0.44 per 1K queries).
> The base infrastructure cost (compute + database + networking) is ~$410/month regardless of query volume.

---

## 7. Cost Optimization Strategies

### Tier 1 — Easy savings (no impact)

| Strategy | Savings | Effort |
|----------|:-------:|:------:|
| Use spot GPU instances for reranking | -$361/mo | Low |
| Right-size RDS instance (start db.t3.micro, scale up) | ~$40/mo | Low |
| Use CloudWatch Logs metric filters instead of full logs | ~$2/mo | Low |

### Tier 2 — Architecture changes (minor effort)

| Strategy | Savings | Effort | Impact |
|----------|:-------:|:------:|--------|
| Switch to Aurora Serverless v2 | ~$30/mo | Medium | Auto-scaling, no migration |
| Implement query caching (Redis) for repeated questions | ~$60/mo | Medium | Reduces LLM calls by ~30% |
| Batch reranking during off-peak | ~$50/mo | Medium | Reduces GPU on-demand hours |

### Tier 3 — Significant changes (moderate effort)

| Strategy | Savings | Effort | Impact |
|----------|:-------:|:------:|--------|
| Move to reserved GPU instances (1yr) | -$192/mo | Low | Committed to 1 year |
| Use DeepSeek for all queries (no routing) | -$39/mo | Low | Lower quality for complex queries |
| Smaller embedding model | Free | Low | Slight accuracy regression |
| Self-hosted LLM (Llama 3 70B on 2x A10G) | -$60/mo | High | Requires GPU expertise, ~$1,200/mo GPU |

### Optimal cost-efficient configuration

```
- 2x t3.medium EKS nodes (on-demand)
- 1x g4dn.xlarge spot GPU for batch reranking
- RDS db.t3.small (2 vCPU, 2 GB) for < 5K queries/day
- Dual-model routing (70% DeepSeek / 30% Gemini)
- Redis caching for repeated queries
→ Estimated total: $1,450/month
```

---

## 8. Scaling Cost Projections

| Queries/Day | DeepSeek Only | Dual Routing | Claude Only |
|:-----------:|:-------------:|:------------:|:-----------:|
| 1,000 | $414 | **$436** | $729 |
| 10,000 | $506 | **$672** | $2,340 |
| 50,000 | $874 | **$1,520** | $11,700 |
| 100,000 | $1,368 | **$2,720** | $23,400 |
| 1,000,000 | $9,168 | **$21,200** | $234,000 |

> Infrastructure base cost (~$410/month) is included in all projections.
> At 1M queries/day, consider self-hosting a smaller LLM for simple queries.

---

## 9. Cost Breakdown by Queries/Day @ 10K

```
┌─────────────────────────────────────────┐
│  Monthly Cost Breakdown ($2,070 total)   │
│                                         │
│  LLM APIs    ████████████         $131   │
│  EKS Compute ████████████████████ $287   │
│  RDS DB      ██████               $71    │
│  Storage/NW  ████                  $44   │
│  Monitoring  ▏                      $8   │
│  (Base infra: ~$410, APIs scale)        │
│                                         │
│  Cost per query: $0.0069                 │
│  Cost per query (infra only): $0.0014   │
└─────────────────────────────────────────┘
```

---

*Last updated: May 2026. All prices are estimates based on AWS us-east-1 pricing and may vary by region, instance availability, and reserved volume discounts.*
