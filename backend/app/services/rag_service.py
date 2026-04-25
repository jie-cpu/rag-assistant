"""RAG (Retrieval-Augmented Generation) service"""

from pathlib import Path
from typing import Callable, Optional
from llama_index.core import VectorStoreIndex, SimpleDirectoryReader, Settings, StorageContext
from llama_index.llms.anthropic import Anthropic
from llama_index.llms.gemini import Gemini
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.vector_stores.weaviate import WeaviateVectorStore
import weaviate

from ..config import settings
from ..utils.pdf_processor import (
    extract_text_with_pdfplumber,
    extract_text_with_pymupdf,
    extract_text_with_pypdf,
)


class RAGService:
    """RAG Service for building and querying document indices"""
    
    def __init__(self):
        """Initialize RAG service"""
        self._embed_model = None
        self._init_settings()
    
    def _init_settings(self):
        """Initialize global settings"""
        Settings.embed_model = self._get_embed_model()
        Settings.chunk_size = settings.CHUNK_SIZE
        Settings.chunk_overlap = settings.CHUNK_OVERLAP
    
    def _get_embed_model(self):
        """Get or initialize embedding model (lazy load)"""
        if self._embed_model is None:
            self._embed_model = HuggingFaceEmbedding(
                model_name=settings.EMBEDDING_MODEL,
                cache_folder=str(settings.EMBEDDINGS_CACHE),
                trust_remote_code=True,
            )
        return self._embed_model
    
    def _get_llm(self, llm_provider: str = "claude"):
        """Get an LLM instance
        
        Args:
            llm_provider: Choice of model - "claude" or "gemini"
        
        Returns:
            LLM instance
        """
        if llm_provider.lower() == "gemini":
            return Gemini(
                api_key=settings.GEMINI_API_KEY,
                model_name="gemini-2.5-flash-lite",
            )
        else:  # Default to Claude
            return Anthropic(
                api_key=settings.ANTHROPIC_API_KEY,
                model="claude-opus-4-5-20251101"
            )
    
    @staticmethod
    def _report_progress(
        progress_callback: Optional[Callable[[int, str], None]],
        percent: int,
        message: str
    ):
        if progress_callback:
            progress_callback(max(0, min(100, int(percent))), message)

    def build(
        self,
        documents_path: str,
        progress_callback: Optional[Callable[[int, str], None]] = None
    ):
        """Build a RAG index from documents

        Args:
            documents_path: Path to documents directory

        Returns:
            Vector index for RAG system
        """
        documents_path = Path(documents_path)
        self._report_progress(progress_callback, 5, "Preparing documents")

        # Pre-process PDFs to TXT
        pdf_files = list(documents_path.glob("*.pdf"))
        for i, pdf_file in enumerate(pdf_files, start=1):
            txt_file = pdf_file.with_suffix(".txt")
            if not txt_file.exists():
                print(f"Converting {pdf_file.name} to TXT...")
                for extract_func in [
                    extract_text_with_pdfplumber,
                    extract_text_with_pymupdf,
                    extract_text_with_pypdf,
                ]:
                    text = extract_func(str(pdf_file))
                    if text and len(text.strip()) > 50:
                        with open(txt_file, "w", encoding="utf-8") as f:
                            f.write(text)
                        print(f"✅ Converted {pdf_file.name} → {txt_file.name}")
                        break
            if pdf_files:
                progress = 10 + int((i / len(pdf_files)) * 30)
                self._report_progress(
                    progress_callback,
                    progress,
                    f"Preprocessed {i}/{len(pdf_files)} PDF files"
                )

        # Load documents
        self._report_progress(progress_callback, 45, "Loading documents")
        documents = SimpleDirectoryReader(
            str(documents_path), recursive=True, required_exts=[".txt", ".md", ".docx"]
        ).load_data()

        if not documents:
            raise ValueError(f"No documents found in {documents_path}")

        # Create vector index
        self._init_settings()
        self._report_progress(progress_callback, 65, "Building vector index")

        if settings.USE_WEAVIATE:
            # Use Weaviate as vector store
            weaviate_client = weaviate.Client(settings.WEAVIATE_URL)
            vector_store = WeaviateVectorStore(weaviate_client=weaviate_client, index_name="RagDocuments")
            storage_context = StorageContext.from_defaults(vector_store=vector_store)
            index = VectorStoreIndex.from_documents(
                documents,
                storage_context=storage_context,
                embed_model=self._get_embed_model(),
                show_progress=True
            )
        else:
            # Use in-memory vector store
            index = VectorStoreIndex.from_documents(
                documents, embed_model=self._get_embed_model(), show_progress=True
            )

        self._report_progress(progress_callback, 100, "Build complete")
        return index
    
    def query(self, index, question: str, mode: str = "rag", llm_provider: str = "claude"):
        """Query the RAG system

        Args:
            index: RAG vector index
            question: Question to ask
            mode: Query mode - "rag" (with LLM) or "semantic_search" (retrieval only)
            llm_provider: LLM choice - "claude" or "gemini" (only used in rag mode)

        Returns:
            Answer and source metadata from RAG system
        """
        # Semantic search mode - retrieval only, no LLM
        if mode == "semantic_search":
            retriever = index.as_retriever(similarity_top_k=settings.SIMILARITY_TOP_K)
            nodes = retriever.retrieve(question)
            sources = []
            for node_with_score in nodes:
                node = node_with_score.node
                content = ""
                if hasattr(node, "get_content"):
                    content = node.get_content()
                elif hasattr(node, "text"):
                    content = node.text
                content = (content or "").strip()
                if len(content) > 800:
                    content = content[:800] + "..."
                metadata = getattr(node, "metadata", {}) or {}
                file_name = metadata.get("file_name") or metadata.get("filename") or metadata.get("source")
                sources.append(
                    {
                        "content": content,
                        "score": node_with_score.score,
                        "file_name": file_name,
                    }
                )
            return {"answer": "", "sources": sources}

        # RAG mode - retrieval + generation with LLM
        query_engine = index.as_query_engine(
            llm=self._get_llm(llm_provider),
            similarity_top_k=settings.SIMILARITY_TOP_K,
        )
        response = query_engine.query(question)
        answer_text = str(response) if hasattr(response, '__str__') else str(response)
        sources = []
        for node_with_score in getattr(response, "source_nodes", []) or []:
            node = node_with_score.node
            content = ""
            if hasattr(node, "get_content"):
                content = node.get_content()
            elif hasattr(node, "text"):
                content = node.text
            content = (content or "").strip()
            if len(content) > 800:
                content = content[:800] + "..."
            metadata = getattr(node, "metadata", {}) or {}
            file_name = metadata.get("file_name") or metadata.get("filename") or metadata.get("source")
            sources.append(
                {
                    "content": content,
                    "score": node_with_score.score,
                    "file_name": file_name,
                }
            )
        return {"answer": answer_text, "sources": sources}
