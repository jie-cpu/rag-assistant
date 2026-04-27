"""RAG (Retrieval-Augmented Generation) service"""

from pathlib import Path
from typing import Callable, Optional
from llama_index.core import VectorStoreIndex, SimpleDirectoryReader, Settings, StorageContext
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.vector_stores.postgres import PGVectorStore
from llama_index.core.embeddings import resolve_embed_model
from openai import OpenAI as OpenAI_Client
import sqlalchemy
import google.generativeai as genai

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
        Settings.embed_model = resolve_embed_model("local:BAAI/bge-small-en-v1.5")
        Settings.chunk_size = settings.CHUNK_SIZE
        Settings.chunk_overlap = settings.CHUNK_OVERLAP
        # LLM will be set per-query, not globally
    
    @staticmethod
    def _report_progress(
        progress_callback: Optional[Callable[[int, str], None]],
        percent: int,
        message: str
    ):
        if progress_callback:
            progress_callback(max(0, min(100, int(percent))), message)

    def _call_llm(self, question: str, context: str, provider: str = "deepseek") -> str:
        """Call LLM API directly without llama-index wrappers"""
        if provider == "deepseek":
            if not settings.DEEPSEEK_API_KEY:
                raise ValueError("DEEPSEEK_API_KEY not set")
            client = OpenAI_Client(
                api_key=settings.DEEPSEEK_API_KEY,
                base_url="https://api.deepseek.com/v1"
            )
            prompt = f"Context: {context}\n\nQuestion: {question}\n\nAnswer:"
            response = client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7
            )
            return response.choices[0].message.content
        elif provider == "gemini":
            if not settings.GEMINI_API_KEY:
                raise ValueError("GEMINI_API_KEY not set")
            genai.configure(api_key=settings.GEMINI_API_KEY)
            model = genai.GenerativeModel('gemini-2.5-flash-lite')
            prompt = f"Context: {context}\n\nQuestion: {question}\n\nAnswer:"
            response = model.generate_content(prompt)
            return response.text
        else:
            raise ValueError(f"Unknown LLM provider: {provider}. Supported: deepseek, gemini")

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

        if settings.USE_POSTGRES:
            # Use PostgreSQL with pgvector as vector store
            vector_store = PGVectorStore.from_params(
                database=settings.POSTGRES_DB,
                host=settings.POSTGRES_HOST,
                port=settings.POSTGRES_PORT,
                user=settings.POSTGRES_USER,
                password=settings.POSTGRES_PASSWORD,
                table_name="rag_documents",
                embed_dim=384,  # BAAI/bge-small-en-v1.5 dimension
            )
            storage_context = StorageContext.from_defaults(vector_store=vector_store)
            index = VectorStoreIndex.from_documents(
                documents,
                storage_context=storage_context,
                show_progress=True,
                llm=None  # Explicitly disable LLM during index creation
            )
        else:
            # Use in-memory vector store
            index = VectorStoreIndex.from_documents(
                documents, show_progress=True, llm=None
            )

        self._report_progress(progress_callback, 100, "Build complete")
        return index
    
    def query(self, index, question: str, mode: str = "semantic_search", llm_provider: str = None):
        """Query the RAG system

        Args:
            index: RAG vector index
            question: Question to ask
            mode: Query mode - "rag" (with LLM) or "semantic_search" (retrieval only)
            llm_provider: LLM choice - "deepseek" or "gemini" (only used in rag mode)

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
                page_label = metadata.get("page_label")
                # Handle score - ensure it's a valid number and normalize to 0-1 range
                score = getattr(node_with_score, "score", None)
                if score is None:
                    score = 0.0
                elif not isinstance(score, (int, float)):
                    score = float(score) if score else 0.0
                # Normalize score: cosine similarity can be negative, clamp to 0-1 range
                if score < 0:
                    score = max(0, score + 1)  # Shift negative scores to positive
                elif score > 1:
                    score = min(1, score)  # Cap scores above 1
                sources.append(
                    {
                        "content": content,
                        "score": score,
                        "file_name": file_name,
                        "page_label": page_label,
                    }
                )
            return {"answer": "", "sources": sources}

        # RAG mode - retrieval + generation with LLM using raw API calls
        if not llm_provider:
            llm_provider = "deepseek"
        
        # First retrieve ALL relevant documents for maximum accuracy in RAG mode
        # Use a large top_k to retrieve as many relevant documents as possible
        retriever = index.as_retriever(similarity_top_k=10000)
        nodes = retriever.retrieve(question)
        
        # Build context from retrieved documents
        # Use all retrieved documents for context to maximize accuracy
        context_parts = []
        sources = []
        for node_with_score in nodes:
            node = node_with_score.node
            content = ""
            if hasattr(node, "get_content"):
                content = node.get_content()
            elif hasattr(node, "text"):
                content = node.text
            content = (content or "").strip()
            # Don't truncate content for LLM context - use full content for accuracy
            context_parts.append(content)
            metadata = getattr(node, "metadata", {}) or {}
            file_name = metadata.get("file_name") or metadata.get("filename") or metadata.get("source")
            page_label = metadata.get("page_label")
            # Handle score - ensure it's a valid number and normalize to 0-1 range
            score = getattr(node_with_score, "score", None)
            if score is None:
                score = 0.0
            elif not isinstance(score, (int, float)):
                score = float(score) if score else 0.0
            # Normalize score: cosine similarity can be negative, clamp to 0-1 range
            if score < 0:
                score = max(0, score + 1)  # Shift negative scores to positive
            elif score > 1:
                score = min(1, score)  # Cap scores above 1
            sources.append(
                {
                    "content": content[:800] + "..." if len(content) > 800 else content,  # Truncate only for display
                    "score": score,
                    "file_name": file_name,
                    "page_label": page_label,
                }
            )
        
        # Combine all context for maximum accuracy
        context = "\n\n".join(context_parts)
        
        # Generate answer using raw LLM API call
        answer_text = self._call_llm(question, context, llm_provider)
        
        return {"answer": answer_text, "sources": sources}
