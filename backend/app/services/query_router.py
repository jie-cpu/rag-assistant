"""Query router — dual-model routing with confidence scoring

Routes queries to either a cheap/fast LLM (DeepSeek) or a powerful/expensive
LLM (Claude, Gemini) based on:
1. Query complexity (length, entity count, ambiguity indicators)
2. Retrieval confidence (reranker scores, score consistency)
3. Domain-specific rules

Also computes a confidence score for each query response.
"""

import re
import math
import time
import logging
from typing import List, Optional, Tuple

from ..config import settings

logger = logging.getLogger(__name__)


class ConfidenceScorer:
    """Computes confidence scores for RAG responses

    Combines:
    - Reranker score of top result
    - Score distribution (gap between top-1 and top-2)
    - Number of relevant sources
    - Consistency across top-K results
    """

    @staticmethod
    def compute(
        reranker_scores: List[float],
        num_sources: int,
    ) -> Tuple[float, str]:
        """Compute overall confidence score and label

        Args:
            reranker_scores: Reranker scores for top candidates (sorted desc)
            num_sources: Number of retrieved sources used

        Returns:
            (confidence_score: 0.0-1.0, label: "high", "medium", "low")
        """
        if not reranker_scores:
            return 0.0, "low"

        # 1. Top-1 score contribution (most important)
        top_score = reranker_scores[0]

        # 2. Score gap between top-1 and top-2 (larger gap = more confident)
        score_gap = 0.0
        if len(reranker_scores) >= 2:
            score_gap = reranker_scores[0] - reranker_scores[1]
        gap_score = min(1.0, score_gap * 2.0)  # Scale: 0.5 gap → 1.0

        # 3. Number of sources contribution
        source_count_score = min(1.0, num_sources / 5.0)  # 5+ sources → 1.0

        # 4. Score consistency (variance among top-K)
        if len(reranker_scores) >= 3:
            mean = sum(reranker_scores[:3]) / 3
            variance = sum((s - mean) ** 2 for s in reranker_scores[:3]) / 3
            consistency_score = max(0.0, 1.0 - variance * 5)  # Low variance = high consistency
        else:
            consistency_score = 0.5

        # Weighted combination
        confidence = (
            0.40 * top_score +
            0.20 * gap_score +
            0.20 * source_count_score +
            0.20 * consistency_score
        )

        # Clamp to [0, 1]
        confidence = max(0.0, min(1.0, confidence))

        # Label
        if confidence >= settings.HIGH_CONFIDENCE_THRESHOLD:
            label = "high"
        elif confidence >= settings.CONFIDENCE_THRESHOLD:
            label = "medium"
        else:
            label = "low"

        return confidence, label


class QueryComplexityScorer:
    """Scores query complexity to determine which LLM to route to

    Factors:
    - Query length (longer = more complex)
    - Number of entities (named entities, domain terms)
    - Question type (factoid vs. analytical)
    - Ambiguity indicators (vague terms, multiple interpretations)
    """

    @staticmethod
    def score(query: str) -> float:
        """Compute complexity score from 0.0 (simple) to 1.0 (complex)"""
        score = 0.0

        # 1. Length factor
        word_count = len(query.split())
        if word_count <= 5:
            score += 0.1
        elif word_count <= 10:
            score += 0.2
        elif word_count <= 20:
            score += 0.35
        else:
            score += 0.5

        # 2. Question type indicators
        analytical_indicators = [
            r"\bwhy\b", r"\bhow\b", r"\bexplain\b", r"\bcompare\b",
            r"\bdifference\b", r"\bcontrast\b", r"\banalyze\b",
            r"\bsummarize\b", r"\belaborate\b",
        ]
        factoid_indicators = [
            r"\bwhat\b", r"\bwhen\b", r"\bwhere\b", r"\bwho\b",
            r"\bhow\s+(many|much|long)\b", r"\bdefine\b",
        ]

        analytical_count = sum(
            1 for p in analytical_indicators if re.search(p, query.lower())
        )
        factoid_count = sum(
            1 for p in factoid_indicators if re.search(p, query.lower())
        )

        if analytical_count > 0:
            score += 0.2 * min(analytical_count, 3)

        # 3. Query has code or structured data
        if re.search(r"[{}();\[\]]", query) or re.search(r"\b(code|function|api)\b", query.lower()):
            score += 0.15

        # 4. Multi-part queries (contains "and", "or", commas joining clauses)
        if re.search(r"\b(and|or)\b", query.lower()) and len(query.split("and")) > 2:
            score += 0.15

        # 5. Domain-specific terms (indicating specialized knowledge needed)
        domain_terms = [
            r"\balgorithm\b", r"\bprotocol\b", r"\barchitecture\b",
            r"\bregression\b", r"\bclassification\b",
            r"\boptimization\b", r"\bdeployment\b",
            r"\bcompliance\b", r"\bregulation\b", r"\bauthentication\b",
        ]
        domain_count = sum(
            1 for p in domain_terms if re.search(p, query.lower())
        )
        score += 0.05 * min(domain_count, 3)

        return min(1.0, score)


class QueryRouter:
    """Routes queries to the appropriate LLM based on complexity and confidence"""

    def __init__(self):
        self.complexity_scorer = QueryComplexityScorer()
        self.confidence_scorer = ConfidenceScorer()

    def route(
        self,
        query: str,
        requested_provider: Optional[str] = None,
        reranker_scores: Optional[List[float]] = None,
    ) -> Tuple[str, float, str]:
        """Determine which LLM to use for this query

        Args:
            query: The user's question
            requested_provider: If set, bypass routing and use this provider
            reranker_scores: Reranker scores for retrieved documents

        Returns:
            (provider_name, complexity_score, route_reason)
        """
        # Override: user-specified provider
        if requested_provider and requested_provider:
            if requested_provider in settings.LLM_COST:
                logger.info(f"Route: user requested provider={requested_provider}")
                return requested_provider, 0.0, "user_requested"
            else:
                logger.warning(f"Unknown provider '{requested_provider}', falling back to auto-route")

        if not settings.ROUTING_ENABLED:
            # Default to cheap model when routing is disabled
            return settings.CHEAP_LLM, 0.0, "routing_disabled"

        # Score query complexity
        complexity = self.complexity_scorer.score(query)
        logger.info(f"Query complexity score: {complexity:.2f}")

        # Compute retrieval confidence
        if reranker_scores and len(reranker_scores) > 0:
            confidence, _ = self.confidence_scorer.compute(reranker_scores, len(reranker_scores))
        else:
            confidence = 0.0

        # Routing logic
        if complexity >= settings.COMPLEXITY_THRESHOLD:
            # Complex query → powerful model
            logger.info(
                f"Route: complex query (complexity={complexity:.2f}) → "
                f"{settings.POWERFUL_LLM}"
            )
            return settings.POWERFUL_LLM, complexity, "complex_query"

        if confidence < settings.CONFIDENCE_THRESHOLD and complexity > 0.3:
            # Low confidence on a moderately complex query → powerful model
            logger.info(
                f"Route: low confidence (conf={confidence:.2f}, complex={complexity:.2f}) → "
                f"{settings.POWERFUL_LLM}"
            )
            return settings.POWERFUL_LLM, complexity, "low_confidence_complex"

        # Default: cheap model
        logger.info(
            f"Route: simple query (complexity={complexity:.2f}, conf={confidence:.2f}) → "
            f"{settings.CHEAP_LLM}"
        )
        return settings.CHEAP_LLM, complexity, "simple_query"
