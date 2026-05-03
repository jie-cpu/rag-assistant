"""Tests for retrieval metrics (precision@k, recall@k, MRR, MAP, nDCG)"""

import sys
sys.path.insert(0, "..")

from app.rag.evaluator import (
    _precision_at_k,
    _recall_at_k,
    _mean_reciprocal_rank,
    _average_precision,
    _ndcg_at_k,
    RetrievalMetrics,
)


def test_precision_at_k_all_relevant():
    """When all retrieved docs are relevant, precision = 1.0"""
    retrieved = ["a", "b", "c", "d"]
    relevant = {"a", "b", "c", "d"}
    assert _precision_at_k(retrieved, relevant, 4) == 1.0
    assert _precision_at_k(retrieved, relevant, 2) == 1.0


def test_precision_at_k_none_relevant():
    assert _precision_at_k(["a", "b"], {"c", "d"}, 2) == 0.0


def test_precision_at_k_partial():
    assert _precision_at_k(["a", "b", "c"], {"a", "d"}, 3) == 1 / 3


def test_recall_at_k():
    """Recall = fraction of relevant docs found in top-k"""
    retrieved = ["a", "b", "c", "d", "e"]
    relevant = {"a", "e", "x"}
    assert _recall_at_k(retrieved, relevant, 5) == 2 / 3  # a and e found
    assert _recall_at_k(retrieved, relevant, 1) == 1 / 3  # only a found


def test_recall_at_k_empty_relevant():
    assert _recall_at_k(["a"], set(), 5) == 0.0


def test_mrr_first_relevant_at_rank_1():
    assert _mean_reciprocal_rank(["a", "b"], {"a"}) == 1.0


def test_mrr_first_relevant_at_rank_3():
    assert _mean_reciprocal_rank(["x", "y", "a"], {"a"}) == 1 / 3


def test_mrr_no_relevant():
    assert _mean_reciprocal_rank(["a", "b"], {"c"}) == 0.0


def test_average_precision():
    """AP = sum of precision@k when relevant / total_relevant"""
    retrieved = ["a", "b", "c", "d"]
    relevant = {"a", "c"}
    # k=1: prec=1 (a is relevant), k=3: prec=2/3 (a and c in top-3)
    # AP = (1 + 2/3) / 2 = 0.8333
    assert abs(_average_precision(retrieved, relevant) - 0.8333) < 0.01


def test_ndcg_at_k():
    """nDCG = DCG / IDCG. With binary relevance, DCG = sum(1/log2(i+1)) for relevant items"""
    retrieved = ["a", "b", "c"]
    relevant = {"a", "c"}  # both found, but a is rank 1, c is rank 3
    ndcg = _ndcg_at_k(retrieved, relevant, 3)
    assert 0 < ndcg <= 1.0


def test_compute_all_returns_expected_keys():
    metrics = RetrievalMetrics.compute_all(["a", "b"], {"a"})
    for key in ["precision@1", "precision@3", "recall@1", "recall@3", "mrr", "map", "ndcg@10"]:
        assert key in metrics, f"Missing {key}"


def test_compute_all_perfect_retrieval():
    metrics = RetrievalMetrics.compute_all(["a", "b"], {"a", "b"}, k_values=[2])
    assert metrics["precision@2"] == 1.0
    assert metrics["recall@2"] == 1.0
    assert metrics["mrr"] == 1.0


def test_compute_all_empty_retrieved():
    metrics = RetrievalMetrics.compute_all([], {"a", "b"})
    assert metrics["precision@1"] == 0.0
    assert metrics["recall@1"] == 0.0


def test_compute_all_custom_k_values():
    metrics = RetrievalMetrics.compute_all(["a", "b", "c", "d"], {"a"}, k_values=[1, 4])
    assert "precision@1" in metrics
    assert "precision@4" in metrics
    assert "precision@3" not in metrics
