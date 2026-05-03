"""Monitoring service — cost analysis, latency tracking, retrieval quality

Tracks per-query metrics:
- Latency (total, retrieval, LLM)
- Token usage and cost per query
- Retrieval quality (scores, reranker scores)
- Model usage distribution

Data is stored as JSON logs and can be aggregated for dashboarding.
"""

import os
import json
import time
import logging
import statistics
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional
from pathlib import Path

from ..config import settings

logger = logging.getLogger(__name__)


@dataclass
class QueryTelemetry:
    """Telemetry data for a single query"""
    timestamp: str
    question: str
    mode: str
    model_used: str
    confidence: float
    confidence_label: str
    latency_ms: float
    retrieval_time_ms: float
    llm_time_ms: float
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_usd: float
    num_sources: int
    retrieval_scores: List[float]
    reranker_scores: List[float]
    complexity_score: float
    route_reason: str


class Monitor:
    """Production monitoring for RAG system

    Logs every query and provides aggregation for:
    - Cost tracking per model
    - Latency percentiles (p50, p95, p99)
    - Retrieval quality metrics
    - Model usage distribution
    - Confidence distribution
    """

    def __init__(self):
        self._logs_dir = settings.MONITORING_LOG_DIR
        self._metrics_dir = settings.MONITORING_METRICS_DIR
        self._enabled = settings.MONITORING_ENABLED

        if self._enabled:
            self._logs_dir.mkdir(parents=True, exist_ok=True)
            self._metrics_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"Monitor: logging to {self._logs_dir}")

    # ── Logging ──────────────────────────────────────────────────

    def log_query(self, telemetry: QueryTelemetry):
        """Log a single query to the daily log file"""
        if not self._enabled:
            return

        try:
            today = datetime.utcnow().strftime("%Y-%m-%d")
            log_file = self._logs_dir / f"queries_{today}.jsonl"

            with open(log_file, "a") as f:
                f.write(json.dumps(telemetry.__dict__) + "\n")
        except Exception as e:
            logger.error(f"Failed to log query telemetry: {e}")

    # ── Aggregation ──────────────────────────────────────────────

    def get_summary(self, hours: float = 24.0) -> dict:
        """Aggregate metrics for the last N hours"""
        if not self._enabled:
            return {"enabled": False, "message": "Monitoring is disabled"}

        logs = self._read_recent_logs(hours)
        if not logs:
            return {
                "total_queries": 0,
                "message": f"No queries in the last {hours} hours",
            }

        latencies = [l["latency_ms"] for l in logs]
        costs = [l["cost_usd"] for l in logs]
        confidences = [l["confidence"] for l in logs]
        retrieval_scores_all = [
            s for l in logs for s in l.get("reranker_scores", []) if s is not None
        ]

        # Model usage
        model_usage = {}
        for l in logs:
            model = l.get("model_used", "unknown")
            model_usage[model] = model_usage.get(model, 0) + 1

        # Confidence distribution
        conf_labels = {}
        for l in logs:
            label = l.get("confidence_label", "unknown")
            conf_labels[label] = conf_labels.get(label, 0) + 1

        # Latency percentiles
        sorted_lat = sorted(latencies)

        summary = {
            "total_queries": len(logs),
            "avg_latency_ms": statistics.mean(latencies) if latencies else 0,
            "p50_latency_ms": self._percentile(sorted_lat, 50) if sorted_lat else 0,
            "p95_latency_ms": self._percentile(sorted_lat, 95) if sorted_lat else 0,
            "p99_latency_ms": self._percentile(sorted_lat, 99) if sorted_lat else 0,
            "avg_confidence": statistics.mean(confidences) if confidences else 0,
            "avg_cost_per_query": statistics.mean(costs) if costs else 0,
            "total_cost_usd": sum(costs),
            "model_usage": model_usage,
            "confidence_distribution": conf_labels,
            "avg_retrieval_score": (
                statistics.mean(retrieval_scores_all) if retrieval_scores_all else 0
            ),
            "time_period_hours": hours,
        }

        return summary

    def _read_recent_logs(self, hours: float) -> List[dict]:
        """Read query logs from the last N hours"""
        if not self._logs_dir.exists():
            return []

        cutoff = datetime.utcnow() - timedelta(hours=hours)
        logs = []

        for log_file in sorted(self._logs_dir.glob("queries_*.jsonl"), reverse=True):
            if len(logs) > 10000:  # Cap at 10k entries
                break
            try:
                with open(log_file) as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        entry = json.loads(line)
                        entry_time = datetime.fromisoformat(entry.get("timestamp", "2000-01-01"))
                        if entry_time >= cutoff:
                            logs.append(entry)
            except Exception as e:
                logger.warning(f"Failed to read {log_file}: {e}")

        return logs

    def get_recent_queries(self, limit: int = 20) -> List[dict]:
        """Return the most recent query logs"""
        if not self._enabled or not self._logs_dir.exists():
            return []
        logs = []
        for log_file in sorted(self._logs_dir.glob("queries_*.jsonl"), reverse=True):
            if len(logs) >= limit:
                break
            try:
                with open(log_file) as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        logs.append(json.loads(line))
                        if len(logs) >= limit:
                            break
            except Exception:
                continue
        return logs[:limit]

    def get_trends(self, hours: float = 24.0, bucket: str = "1h") -> dict:
        """Return time-bucketed trend data for latency and confidence"""
        logs = self._read_recent_logs(hours)
        if not logs:
            return {"buckets": [], "total_queries": 0}

        # Parse bucket size
        bucket_minutes = {"15m": 15, "30m": 30, "1h": 60, "6h": 360}[bucket]
        buckets = {}
        for entry in logs:
            t = datetime.fromisoformat(entry.get("timestamp", ""))
            # Round down to bucket
            rounded = t.replace(minute=(t.minute // bucket_minutes) * bucket_minutes, second=0, microsecond=0)
            key = rounded.isoformat()
            if key not in buckets:
                buckets[key] = {"latencies": [], "confidences": [], "costs": [], "count": 0}
            buckets[key]["latencies"].append(entry.get("latency_ms", 0))
            buckets[key]["confidences"].append(entry.get("confidence", 0))
            buckets[key]["costs"].append(entry.get("cost_usd", 0))
            buckets[key]["count"] += 1

        result = []
        for ts in sorted(buckets.keys()):
            b = buckets[ts]
            result.append({
                "timestamp": ts,
                "queries": b["count"],
                "avg_latency_ms": round(statistics.mean(b["latencies"]), 1),
                "avg_confidence": round(statistics.mean(b["confidences"]), 3),
                "total_cost": round(sum(b["costs"]), 6),
            })
        return {"buckets": result, "bucket_size": bucket, "total_queries": len(logs)}

    @staticmethod
    def _percentile(sorted_data: List[float], percentile: float) -> float:
        if not sorted_data:
            return 0.0
        k = (percentile / 100.0) * (len(sorted_data) - 1)
        f = int(k)
        c = f + 1
        if c >= len(sorted_data):
            return sorted_data[-1]
        return sorted_data[f] + (k - f) * (sorted_data[c] - sorted_data[f])

    # ── Cost Calculator ──────────────────────────────────────────

    @staticmethod
    def calculate_cost(
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
    ) -> float:
        """Calculate cost in USD for an LLM call"""
        cost_table = settings.LLM_COST
        if model not in cost_table:
            logger.warning(f"Unknown model '{model}', using DeepSeek pricing")
            model = "deepseek"

        pricing = cost_table[model]
        input_cost = (prompt_tokens / 1000) * pricing["input"]
        output_cost = (completion_tokens / 1000) * pricing["output"]
        return round(input_cost + output_cost, 6)
