"""Pydantic data models"""

from pydantic import BaseModel
from typing import Optional, List


class QueryRequest(BaseModel):
    """Query request model"""
    question: str
    mode: Optional[str] = "rag"  # "rag" or "semantic_search"
    llm_provider: Optional[str] = None
    model: Optional[str] = None

    def selected_llm_provider(self) -> str:
        return self.llm_provider or self.model or "claude"


class BuildRequest(BaseModel):
    """Build RAG request model"""
    pass


class FileResponse(BaseModel):
    """File response model"""
    status: str
    filename: str
    size: int


class BuildResponse(BaseModel):
    """Build response model"""
    status: str
    message: str


class SourceItem(BaseModel):
    """Source citation for a response"""
    content: str
    score: Optional[float] = None
    file_name: Optional[str] = None


class QueryResponse(BaseModel):
    """Query response model"""
    answer: str
    sources: List[SourceItem] = []


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    rag_ready: bool
