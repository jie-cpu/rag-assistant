"""Evaluation endpoints — golden dataset metrics and LLM-as-judge"""

import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends

from ...models.schemas import EvalRunRequest, EvalAddRequest, EvalRunResult, MetricResult
from ...rag.evaluator import GoldenDatasetManager, LLMJudge, RetrievalMetrics
from ...rag.pipeline import RAGPipeline
from . import build

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/evaluate", tags=["evaluation"])

_dataset_manager = GoldenDatasetManager()
_llm_judge = LLMJudge()


@router.get("/datasets")
async def list_datasets():
    return {"datasets": _dataset_manager.list_names()}


@router.get("/datasets/{name}")
async def get_dataset(name: str):
    ds = _dataset_manager.get(name)
    if not ds:
        raise HTTPException(404, f"Dataset '{name}' not found")
    return ds


@router.post("/run")
async def run_evaluation(request: EvalRunRequest, pipeline: RAGPipeline = Depends(build.get_pipeline)):
    """Run retrieval+generation evaluation against a golden dataset"""
    if build._rag_index is None:
        raise HTTPException(400, detail="Index not built. POST /api/build first.")

    dataset = _dataset_manager.get(request.dataset_name)
    if not dataset:
        raise HTTPException(404, f"Dataset '{request.dataset_name}' not found")

    qa_pairs = dataset.qa_pairs
    if request.limit and request.limit > 0:
        qa_pairs = qa_pairs[:request.limit]

    metrics_buckets = {"precision": {}, "recall": {}, "mrr": [], "map": [], "relevance": []}
    per_query = []

    for qa in qa_pairs:
        result = pipeline.query(build._rag_index, qa.question, mode="rag", llm_provider=None)
        retrieved_ids = [s.get("file_name", "") for s in result.get("sources", []) if s.get("file_name")]
        relevant_ids = set(qa.relevant_doc_ids)

        if relevant_ids:
            m = RetrievalMetrics.compute_all(retrieved_ids, relevant_ids)
            for k in [1, 3, 5, 10]:
                metrics_buckets["precision"].setdefault(k, []).append(m.get(f"precision@{k}", 0))
                metrics_buckets["recall"].setdefault(k, []).append(m.get(f"recall@{k}", 0))
            metrics_buckets["mrr"].append(m.get("mrr", 0))
            metrics_buckets["map"].append(m.get("map", 0))

        if "answer_relevance" in (request.metrics or []):
            judge = _llm_judge.evaluate(qa.question, result.get("answer", ""), qa.answer)
            metrics_buckets["relevance"].append(judge["score"])
        else:
            judge = {"score": None}

        per_query.append({
            "question": qa.question,
            "golden_answer": qa.answer[:200],
            "generated_answer": (result.get("answer") or "")[:300],
            "confidence": result.get("confidence"),
            "model_used": result.get("model_used"),
            "latency_ms": result.get("latency_ms"),
            "cost_usd": result.get("cost_usd"),
            "num_sources": len(result.get("sources", [])),
            "judge_score": judge["score"],
        })

    # Aggregate
    metrics_results = []
    for k in sorted(metrics_buckets["precision"]):
        vals = metrics_buckets["precision"][k]
        if vals:
            metrics_results.append(MetricResult(metric=f"precision@{k}", value=round(sum(vals) / len(vals), 4), description=""))
        vals = metrics_buckets["recall"][k]
        if vals:
            metrics_results.append(MetricResult(metric=f"recall@{k}", value=round(sum(vals) / len(vals), 4), description=""))
    if metrics_buckets["mrr"]:
        metrics_results.append(MetricResult(metric="mrr", value=round(sum(metrics_buckets["mrr"]) / len(metrics_buckets["mrr"]), 4), description=""))
    if metrics_buckets["map"]:
        metrics_results.append(MetricResult(metric="map", value=round(sum(metrics_buckets["map"]) / len(metrics_buckets["map"]), 4), description=""))
    if metrics_buckets["relevance"]:
        metrics_results.append(MetricResult(metric="answer_relevance", value=round(sum(metrics_buckets["relevance"]) / len(metrics_buckets["relevance"]), 2), description=""))

    return EvalRunResult(
        dataset_name=request.dataset_name,
        dataset_size=len(qa_pairs),
        metrics=metrics_results,
        per_query_results=per_query,
    )


@router.post("/judge")
async def judge_answer(question: str, generated_answer: str, golden_answer: str, context: Optional[str] = None):
    return _llm_judge.evaluate(question, generated_answer, golden_answer, context)
