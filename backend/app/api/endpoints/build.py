"""Build RAG index endpoints"""

import asyncio
from fastapi import APIRouter, HTTPException, Depends
from ...models.schemas import BuildResponse
from ...services.rag_service import RAGService
from ...config import settings

router = APIRouter(prefix="/build", tags=["build"])

# Global RAG state
_rag_index = None
_rag_service = None
_build_status = "idle"
_build_progress = 0
_build_message = "Idle"


def get_rag_service():
    """Get RAG service instance"""
    global _rag_service
    if _rag_service is None:
        _rag_service = RAGService()
    return _rag_service


@router.post("", response_model=BuildResponse)
async def build_rag_index(rag_service: RAGService = Depends(get_rag_service)):
    """Build RAG index from uploaded documents"""
    global _rag_index, _build_status, _build_progress, _build_message

    try:
        _build_status = "building"
        _build_progress = 0
        _build_message = "Starting build"

        # Get list of files
        files = list(settings.UPLOAD_DIR.glob("*"))
        if not files:
            raise HTTPException(status_code=400, detail="No files uploaded")

        # Build RAG
        def _on_progress(percent: int, message: str):
            global _build_progress, _build_message
            _build_progress = percent
            _build_message = message

        # Run build in thread pool and ensure index is stored
        index = await asyncio.to_thread(
            rag_service.build,
            str(settings.UPLOAD_DIR),
            _on_progress,
        )
        _rag_index = index  # Explicitly store the index

        _build_status = "idle"
        _build_progress = 100
        _build_message = "Build complete"
        print(f"DEBUG: Index built and stored in global variable")
        return BuildResponse(
            status="success",
            message=f"RAG index built with {len(files)} file(s)"
        )
    except HTTPException:
        _build_status = "idle"
        _build_message = "Build failed"
        raise
    except Exception as e:
        _build_status = "idle"
        _build_message = f"Build failed: {str(e)}"
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status")
async def get_build_status():
    """Get RAG building status"""
    return {
        "status": _build_status,
        "progress": _build_progress,
        "message": _build_message,
    }
