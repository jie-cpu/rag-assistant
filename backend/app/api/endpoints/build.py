"""Build RAG index endpoints"""

import asyncio
import logging
from fastapi import APIRouter, HTTPException

from ...config import settings
from ...rag.pipeline import RAGPipeline

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/build", tags=["build"])

# Global state — holds the built index and the pipeline singleton
_rag_index = None
_pipeline = None
_build_status = "idle"
_build_progress = 0
_build_message = ""


def get_pipeline() -> RAGPipeline:
    """Get or create the RAG pipeline singleton"""
    global _pipeline
    if _pipeline is None:
        _pipeline = RAGPipeline()
    return _pipeline


@router.post("")
async def build_rag_index():
    """Build RAG index from uploaded documents"""
    global _rag_index, _build_status, _build_progress, _build_message

    try:
        _build_status = "building"
        _build_progress = 0
        _build_message = "Starting build"

        files = list(settings.UPLOAD_DIR.glob("*"))
        if not files:
            raise HTTPException(status_code=400, detail="No files uploaded")

        def on_progress(pct: int, msg: str):
            global _build_progress, _build_message
            _build_progress, _build_message = pct, msg

        pipeline = get_pipeline()
        index = await asyncio.to_thread(pipeline.build_index, str(settings.UPLOAD_DIR), on_progress)

        if index is None:
            # All files already indexed — nothing new to build.
            # Set _rag_index to a truthy sentinel so queries work.
            # (The pipeline.query() uses the hybrid_retriever directly,
            #  not the LlamaIndex index object.)
            _rag_index = {"ready": True}
            _build_status = "idle"
            _build_progress = 100
            _build_message = "Already up to date"
            return {"status": "success", "message": "All files already indexed, nothing to build"}

        _rag_index = index
        _build_status = "idle"
        _build_progress = 100
        _build_message = "Build complete"

        return {"status": "success", "message": f"RAG index built with {len(files)} file(s)"}
    except HTTPException:
        _build_status, _build_message = "idle", "Build failed"
        raise
    except Exception as e:
        import traceback
        logger.error(f"Build failed: {e}\n{traceback.format_exc()}")
        _build_status, _build_message = "idle", f"Build failed: {e}"
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status")
async def get_build_status():
    return {"status": _build_status, "progress": _build_progress, "message": _build_message}
