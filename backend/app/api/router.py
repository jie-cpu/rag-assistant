"""API router — production RAG system endpoints"""

from fastapi import APIRouter
from .endpoints import upload, build, query, evaluate

router = APIRouter(prefix="/api", tags=["api"])

# Include endpoint routers
router.include_router(upload.router)
router.include_router(build.router)
router.include_router(query.router)
router.include_router(evaluate.router)
