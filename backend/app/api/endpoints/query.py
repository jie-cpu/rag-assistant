"""Query endpoints"""

import traceback
from fastapi import APIRouter, HTTPException, Depends
from ...models.schemas import QueryRequest, QueryResponse
from ...services.rag_service import RAGService
from . import build

router = APIRouter(prefix="/query", tags=["query"])


@router.post("", response_model=QueryResponse)
async def query_rag(request: QueryRequest, rag_service: RAGService = Depends(build.get_rag_service)):
    """Query the RAG system"""
    try:
        if build._rag_index is None:
            raise HTTPException(
                status_code=400,
                detail="RAG index not built yet. Please build first."
            )

        # Determine mode (default to "rag")
        mode = request.mode if request.mode in ["rag", "semantic_search"] else "rag"

        # Query using selected mode and LLM provider
        result = rag_service.query(
            build._rag_index,
            request.question,
            mode=mode,
            llm_provider=request.selected_llm_provider(),
        )

        return QueryResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        # Keep full stack trace in logs for Cloud Run debugging.
        print(traceback.format_exc())
        error_msg = str(e) if str(e) else type(e).__name__
        raise HTTPException(status_code=500, detail=error_msg)
