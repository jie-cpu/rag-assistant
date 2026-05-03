"""Tests for confidence scoring"""

import sys
sys.path.insert(0, "..")

from app.services.query_router import ConfidenceScorer


def test_high_confidence():
    """High reranker scores + large gap + many sources = high confidence"""
    scorer = ConfidenceScorer()
    conf, label = scorer.compute([0.95, 0.50, 0.45, 0.40, 0.35], 5)
    assert label == "high"
    assert conf >= 0.7


def test_low_confidence():
    """very low scores + small gap + few sources = low confidence"""
    scorer = ConfidenceScorer()
    conf, label = scorer.compute([0.1, 0.08, 0.05], 1)
    assert label == "low"
    assert conf < 0.35


def test_medium_confidence():
    """Middle of the range = medium"""
    scorer = ConfidenceScorer()
    conf, label = scorer.compute([0.55, 0.40, 0.38], 3)
    assert label == "medium"


def test_empty_scores():
    scorer = ConfidenceScorer()
    conf, label = scorer.compute([], 0)
    assert conf == 0.0
    assert label == "low"


def test_single_score():
    scorer = ConfidenceScorer()
    conf, label = scorer.compute([0.8], 1)
    assert conf > 0


def test_score_range():
    """Confidence is always clamped to [0, 1]"""
    scorer = ConfidenceScorer()
    for _ in range(10):
        conf, _ = scorer.compute([0.9, 0.6, 0.5], 5)
        assert 0.0 <= conf <= 1.0
