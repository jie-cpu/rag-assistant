"""API router"""

from fastapi import APIRouter
from .endpoints import upload, build, query

router = APIRouter(prefix="/api", tags=["api"])

# Include endpoint routers
router.include_router(upload.router)
router.include_router(build.router)
router.include_router(query.router)
