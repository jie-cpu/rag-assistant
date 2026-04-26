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
        print(f"DEBUG: Query request received - mode: {request.mode}, question: {request.question}, llm_provider: {request.llm_provider}")
        if build._rag_index is None:
            print("DEBUG: Index is None, raising 400 error")
            raise HTTPException(
                status_code=400,
                detail="RAG index not built yet. Please build first."
            )

        print("DEBUG: Index exists, proceeding with query")
        # Determine mode (default to "rag")
        mode = request.mode if request.mode in ["rag", "semantic_search"] else "rag"
        print(f"DEBUG: Mode determined: {mode}")

        # Only pass llm_provider if mode is "rag"
        llm_provider = request.llm_provider if mode == "rag" else None
        print(f"DEBUG: LLM provider to use: {llm_provider}")

        # Query using selected mode and LLM provider
        print("DEBUG: Calling rag_service.query")
        result = rag_service.query(
            build._rag_index,
            request.question,
            mode=mode,
            llm_provider=llm_provider,
        )

        return QueryResponse(**result)
    except HTTPException:
        raise
    except Exception as e:
        # Keep full stack trace in logs for Cloud Run debugging.
        print(traceback.format_exc())
        error_msg = str(e) if str(e) else type(e).__name__
        raise HTTPException(status_code=500, detail=error_msg)
