"""Tests for query complexity scoring"""

import sys
sys.path.insert(0, "..")

from app.services.query_router import QueryComplexityScorer


def test_simple_factoid():
    """Short what/who questions = low complexity"""
    scorer = QueryComplexityScorer()
    assert scorer.score("What is RAG?") < 0.4


def test_complex_analytical():
    """Why/explain questions = high complexity"""
    scorer = QueryComplexityScorer()
    assert scorer.score("Why does the hybrid search approach perform better than pure vector search?") > 0.4


def test_multi_part():
    """Queries with 'and' joining clauses = higher complexity"""
    scorer = QueryComplexityScorer()
    assert scorer.score("Compare the advantages and disadvantages of using pgvector vs Pinecone") > 0.3


def test_code_in_query():
    scorer = QueryComplexityScorer()
    assert scorer.score("How does the function create_engine() work in SQLAlchemy?") > 0.25


def test_domain_terms():
    scorer = QueryComplexityScorer()
    assert scorer.score("Explain the deployment architecture with Kubernetes auto-scaling") > 0.2


def test_short_query():
    scorer = QueryComplexityScorer()
    assert scorer.score("Hi") <= scorer.score("What is the architecture of this RAG system?")


def test_max_one():
    """Complexity never exceeds 1.0"""
    scorer = QueryComplexityScorer()
    long_query = "Why should we consider " + "and ".join(["factor " + str(i) for i in range(20)])
    assert scorer.score(long_query) <= 1.0
