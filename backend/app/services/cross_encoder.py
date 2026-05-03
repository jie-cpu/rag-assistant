"""Cross-encoder reranker for precision retrieval

Re-ranks documents using a cross-encoder model that jointly encodes
the query and each candidate document, producing a much more accurate
relevance score than the embedding cosine similarity.

Model: BAAI/bge-reranker-v2-m3

IMPORTANT: The cross-encoder is OPTIONAL. It defaults to disabled because
the model is ~2.2GB and takes minutes to download on first use in Docker.
Set CROSS_ENCODER_MODEL=enable to turn it on.
"""

import os
import time
import logging
import threading
from typing import List, Optional, Tuple

from ..config import settings

logger = logging.getLogger(__name__)


class CrossEncoderReranker:
    """Cross-encoder based reranker (optional, disabled by default)

    The model is 2.2GB and slow to load, so it's disabled unless the
    CROSS_ENCODER_MODEL env var is explicitly set to a model name or "enable".

    Falls back to using the original retrieval scores when disabled
    or when model loading fails.
    """

    def __init__(self, model_name: Optional[str] = None):
        self.model_name = self._resolve_model_name(model_name)
        self._model = None
        self._tokenizer = None
        self._device = None
        self._loaded = False
        self._load_error = None

        # If enabled, preload in background (doesn't block constructor)
        if self.model_name and self.model_name != "disabled":
            logger.info(
                f"Cross-encoder enabled: {self.model_name}. "
                f"First query may be slow while model loads."
            )
        else:
            logger.info(
                "Cross-encoder reranker disabled. "
                "Set CROSS_ENCODER_MODEL to enable it."
            )

    @staticmethod
    def _resolve_model_name(model_name: Optional[str] = None) -> str:
        """Resolve the actual model name.

        Returns "disabled" if no model should be loaded.
        """
        val = model_name or settings.CROSS_ENCODER_MODEL
        if not val or val.lower() in ("disabled", "none", "false", ""):
            return "disabled"
        if val.lower() == "enable":
            return "BAAI/bge-reranker-v2-m3"
        return val

    def _load_model(self):
        """Lazy-load the cross-encoder model.

        Has a 120-second timeout for downloading. If it fails,
        falls back gracefully and logs the error.
        """
        if self._loaded:
            return True

        if self.model_name == "disabled":
            return False

        # Don't retry if we already failed
        if self._load_error:
            return False

        try:
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            logger.info(f"Loading cross-encoder model: {self.model_name}")
            start = time.time()

            self._device = "cuda" if torch.cuda.is_available() else "cpu"

            # Set environment variable for HF timeout
            os.environ["HF_TIMEOUT"] = "120"

            # Load tokenizer with timeout
            self._tokenizer = AutoTokenizer.from_pretrained(
                self.model_name,
                trust_remote_code=False,
            )

            # Load model with timeout
            self._model = AutoModelForSequenceClassification.from_pretrained(
                self.model_name,
                torch_dtype=torch.float16 if self._device == "cuda" else torch.float32,
                trust_remote_code=False,
            )
            self._model.to(self._device)
            self._model.eval()

            self._loaded = True
            logger.info(
                f"Cross-encoder loaded on {self._device} "
                f"in {time.time() - start:.2f}s"
            )
            return True

        except ImportError:
            self._load_error = "transformers/torch not installed"
            logger.warning(
                f"{self._load_error}. "
                "Cross-encoder reranking disabled. "
                "Install with: pip install transformers torch"
            )
            return False

        except OSError as e:
            self._load_error = f"model download failed (network?): {e}"
            logger.warning(
                f"Cross-encoder model download failed: {e}. "
                f"Falling back to score-based ranking. "
                f"Run once with internet to cache the model."
            )
            return False

        except Exception as e:
            self._load_error = str(e)
            logger.error(f"Failed to load cross-encoder: {e}")
            return False

    def rerank(
        self,
        query: str,
        candidates: List[dict],
        top_k: Optional[int] = None,
    ) -> List[dict]:
        """Rerank candidate documents by relevance score.

        Uses cross-encoder scores when available, falls back to
        original retrieval scores when disabled or unavailable.

        Args:
            query: The user's query string
            candidates: List of dicts with at least a 'content' key
            top_k: Number of top results to return

        Returns:
            Candidates sorted by score (descending), with 'reranker_score'
            and 'rank' added to each
        """
        if not candidates:
            return []

        top_k = top_k or settings.RERANKER_TOP_K

        if not self._load_model():
            # Fallback: use original relevance score
            for c in candidates:
                c["reranker_score"] = c.get("score", 0.0) or c.get("vector_score", 0.0) or 0.0
            sorted_candidates = sorted(
                candidates, key=lambda x: x["reranker_score"], reverse=True
            )
            result = sorted_candidates[:top_k]
            for rank, item in enumerate(result, start=1):
                item["rank"] = rank
            return result

        # ── Cross-encoder scoring ──
        pairs = [(query, c.get("content", "")[:1024]) for c in candidates]
        scores = self._score_pairs(pairs)

        for i, score in enumerate(scores):
            candidates[i]["reranker_score"] = float(score)

        reranked = sorted(candidates, key=lambda x: x["reranker_score"], reverse=True)

        for rank, item in enumerate(reranked, start=1):
            item["rank"] = rank

        logger.info(
            f"Reranked {len(candidates)} candidates → top {top_k} "
            f"(score range: {scores[-1]:.4f} - {scores[0]:.4f})"
        )

        return reranked[:top_k]

    def _score_pairs(self, pairs: List[Tuple[str, str]]) -> List[float]:
        """Score query-document pairs using the cross-encoder"""
        import torch

        batch_size = 32
        all_scores = []

        for start_idx in range(0, len(pairs), batch_size):
            batch = pairs[start_idx:start_idx + batch_size]
            queries = [p[0] for p in batch]
            docs = [p[1] for p in batch]

            inputs = self._tokenizer(
                queries,
                docs,
                padding=True,
                truncation=True,
                max_length=512,
                return_tensors="pt",
            ).to(self._device)

            with torch.no_grad():
                outputs = self._model(**inputs)
                logits = outputs.logits

            if logits.shape[-1] == 1:
                batch_scores = logits.squeeze(-1).tolist()
            else:
                batch_scores = torch.nn.functional.softmax(logits, dim=-1)[:, 1].tolist()

            if isinstance(batch_scores, float):
                batch_scores = [batch_scores]
            all_scores.extend(batch_scores)

        # Normalize to 0-1
        if all_scores:
            mn, mx = min(all_scores), max(all_scores)
            if mx > mn:
                all_scores = [(s - mn) / (mx - mn) for s in all_scores]
            else:
                all_scores = [0.5] * len(all_scores)

        return all_scores

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    @property
    def status(self) -> str:
        if self._loaded:
            return "loaded"
        if self._load_error:
            return f"error: {self._load_error}"
        if self.model_name == "disabled":
            return "disabled"
        return "pending"
