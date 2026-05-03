"""Evaluator — metrics, LLM-as-judge, and golden dataset management

Consolidated from evaluation/ subpackage into one file.
Does NOT depend on pydantic, so it can be imported in test environments
without the full FastAPI stack.
"""

import json
import uuid
import logging
from dataclasses import dataclass, field
from typing import List, Optional, Set

from ..config import settings

logger = logging.getLogger(__name__)


@dataclass
class GoldenQAPair:
    id: str
    question: str
    answer: str
    relevant_doc_ids: List[str] = field(default_factory=list)
    category: str = "general"
    notes: Optional[str] = None


@dataclass
class GoldenDataset:
    name: str = "default"
    description: str = ""
    qa_pairs: List[GoldenQAPair] = field(default_factory=list)


# ═══════════════════════════════════════════════════════════════
#  Retrieval Metrics (precision@k, recall@k, MRR, MAP, nDCG)
# ═══════════════════════════════════════════════════════════════

class RetrievalMetrics:
    """Information retrieval metrics against a golden dataset"""

    @staticmethod
    def compute_all(
        retrieved_ids: List[str],
        relevant_ids: Set[str],
        k_values: Optional[List[int]] = None,
    ) -> dict:
        """Compute precision@k, recall@k, MRR, MAP across multiple k values"""
        if k_values is None:
            k_values = [1, 3, 5, 10]

        metrics = {}
        for k in k_values:
            metrics[f"precision@{k}"] = _precision_at_k(retrieved_ids, relevant_ids, k)
            metrics[f"recall@{k}"] = _recall_at_k(retrieved_ids, relevant_ids, k)

        metrics["mrr"] = _mean_reciprocal_rank(retrieved_ids, relevant_ids)
        metrics["map"] = _average_precision(retrieved_ids, relevant_ids)
        metrics["ndcg@10"] = _ndcg_at_k(retrieved_ids, relevant_ids, 10)
        return metrics


def _precision_at_k(retrieved: List[str], relevant: Set[str], k: int) -> float:
    if k <= 0 or not retrieved:
        return 0.0
    return sum(1 for rid in retrieved[:k] if rid in relevant) / k


def _recall_at_k(retrieved: List[str], relevant: Set[str], k: int) -> float:
    if not relevant:
        return 0.0
    return sum(1 for rid in retrieved[:k] if rid in relevant) / len(relevant)


def _mean_reciprocal_rank(retrieved: List[str], relevant: Set[str]) -> float:
    for i, rid in enumerate(retrieved, start=1):
        if rid in relevant:
            return 1.0 / i
    return 0.0


def _average_precision(retrieved: List[str], relevant: Set[str]) -> float:
    if not relevant:
        return 0.0
    score, hits = 0.0, 0
    for k, rid in enumerate(retrieved, start=1):
        if rid in relevant:
            hits += 1
            score += hits / k
    return score / len(relevant)


def _ndcg_at_k(retrieved: List[str], relevant: Set[str], k: int) -> float:
    dcg = sum(1.0 / (i + 1).bit_length() for i, rid in enumerate(retrieved[:k], start=1) if rid in relevant)
    ideal = min(k, len(relevant))
    idcg = sum(1.0 / (i + 1).bit_length() for i in range(1, ideal + 1))
    return dcg / idcg if idcg > 0 else 0.0


# ═══════════════════════════════════════════════════════════════
#  LLM-as-Judge
# ═══════════════════════════════════════════════════════════════

class LLMJudge:
    """LLM-as-judge for answer quality scoring

    Evaluates generated answers against golden answers on:
    - correctness, completeness, conciseness, grounding
    - Overall score 0-10 (pass >= 6)
    Falls back to word-overlap heuristic when LLM unavailable.
    """

    def __init__(self):
        self._client = None
        self._judge_model = settings.EVAL_LLM

    def _get_client(self):
        if self._client is None and settings.DEEPSEEK_API_KEY:
            from openai import OpenAI as OpenAI_Client
            self._client = OpenAI_Client(
                api_key=settings.DEEPSEEK_API_KEY,
                base_url="https://api.deepseek.com/v1",
            )
        return self._client

    def evaluate(
        self,
        question: str,
        generated: str,
        golden: str,
        context: Optional[str] = None,
    ) -> dict:
        """Score a generated answer vs golden answer. Returns {score, explanation, passed, aspects}."""
        client = self._get_client()
        if not client:
            return _fallback_eval(generated, golden)

        prompt = _build_eval_prompt(question, generated, golden, context)
        try:
            response = client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                response_format={"type": "json_object"},
            )
            result = json.loads(response.choices[0].message.content)
            score = max(0.0, min(10.0, float(result.get("score", 5.0))))
            return {
                "score": score,
                "explanation": result.get("explanation", ""),
                "passed": score >= 6.0,
                "aspects": result.get("aspects", {}),
            }
        except Exception as e:
            logger.warning(f"LLM judge failed: {e}, using fallback")
            return _fallback_eval(generated, golden)


def _build_eval_prompt(question: str, generated: str, golden: str, context: Optional[str] = None) -> str:
    ctx = f"\n## Retrieved Context\n{context[:2000]}\n" if context else ""
    return f"""You are an expert evaluator of RAG answers.

## Question
{question}

## Generated Answer
{generated}

## Golden Answer (Expected)
{golden}{ctx}

Score each aspect 0-10:
- correctness: factually correct vs golden?
- completeness: covers all key points?
- conciseness: well-structured, not verbose?
- grounding: grounded in context (if provided)?

Return JSON: {{"score": <0-10>, "explanation": "...", "passed": true/false, "aspects": {{...}}}}
"""


def _fallback_eval(generated: str, golden: str) -> dict:
    """Simple word-overlap heuristic when LLM judge is unavailable"""
    if not generated or not golden:
        return {"score": 0.0, "explanation": "empty answer", "passed": False, "aspects": {}}

    gen_w = set(generated.lower().split())
    gold_w = set(golden.lower().split())
    if not gold_w:
        return {"score": 5.0, "explanation": "golden empty", "passed": False, "aspects": {}}

    overlap = len(gen_w & gold_w) / len(gold_w)
    length_ratio = min(1.0, len(generated) / max(1, len(golden) * 1.5))
    score = (overlap * 0.6 + length_ratio * 0.4) * 10

    return {
        "score": round(score, 1),
        "explanation": f"fallback eval (no LLM judge): word overlap {overlap:.0%}",
        "passed": score >= 6.0,
        "aspects": {"correctness": round(overlap * 10, 1), "completeness": round(overlap * 10, 1)},
    }


# ═══════════════════════════════════════════════════════════════
#  Golden Dataset Manager
# ═══════════════════════════════════════════════════════════════

class GoldenDatasetManager:
    """Loads and manages golden Q&A datasets from a JSON file"""

    def __init__(self):
        self._datasets: dict = {}
        self._load()

    def _load(self):
        path = settings.GOLDEN_DATASET_PATH
        if not path.exists():
            logger.warning(f"No golden dataset found at {path}")
            return

        try:
            with open(path) as f:
                data = json.load(f)

            datasets = data if isinstance(data, dict) else {"default": data}
            for name, ds_data in datasets.items():
                if isinstance(ds_data, dict):
                    qa_pairs = [
                        GoldenQAPair(
                            id=qa.get("id", str(uuid.uuid4())),
                            question=qa["question"],
                            answer=qa.get("answer", ""),
                            relevant_doc_ids=qa.get("relevant_doc_ids", []),
                            category=qa.get("category", "general"),
                        )
                        for qa in ds_data.get("qa_pairs", [])
                    ]
                    self._datasets[name] = GoldenDataset(name=name, description=ds_data.get("description", ""), qa_pairs=qa_pairs)
                    logger.info(f"Loaded dataset '{name}' with {len(qa_pairs)} Q&A pairs")
        except Exception as e:
            logger.error(f"Failed to load golden dataset: {e}")

    def get(self, name: str = "default") -> Optional[GoldenDataset]:
        return self._datasets.get(name)

    def list_names(self) -> List[str]:
        return list(self._datasets.keys())
