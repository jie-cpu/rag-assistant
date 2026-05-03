"""Query endpoints — RAG pipeline with hybrid search, confidence, and routing"""

import traceback
import logging
from fastapi import APIRouter, HTTPException, Depends

from ...models.schemas import QueryRequest, QueryResponse
from ...rag.pipeline import RAGPipeline
from . import build

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/query", tags=["query"])


@router.post("", response_model=QueryResponse)
async def query_rag(
    request: QueryRequest,
    pipeline: RAGPipeline = Depends(build.get_pipeline),
):
    """Query documents using the RAG pipeline

    Features:
    - Hybrid vector + keyword search (when enabled)
    - Confidence scoring (high/medium/low)
    - Dual-model routing (cheap vs. powerful LLM)
    - Cost and latency tracking
    """
    try:
        if build._rag_index is None:
            raise HTTPException(400, detail="Index not built. POST /api/build first.")

        mode = request.mode if request.mode in ("rag", "semantic_search") else "rag"

        result = pipeline.query(
            build._rag_index,
            request.question,
            mode=mode,
            llm_provider=request.llm_provider,
            top_k=request.top_k,
            confidence_threshold=request.confidence_threshold,
            hybrid_search=request.hybrid_search,
        )

        logger.info(
            f"Query: mode={mode} model={result.get('model_used')} "
            f"conf={result.get('confidence')} lat={result.get('latency_ms'):.0f}ms"
        )
        return QueryResponse(**result)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(traceback.format_exc())
        raise HTTPException(500, str(e) or type(e).__name__)
