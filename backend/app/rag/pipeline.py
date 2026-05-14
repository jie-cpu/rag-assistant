"""RAG pipeline — orchestrates retrieval, reranking, routing, generation, and monitoring"""

import re
import time
import logging
from pathlib import Path
from typing import Callable, Optional
from datetime import datetime

from llama_index.core import VectorStoreIndex, SimpleDirectoryReader, Settings
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.vector_stores.postgres import PGVectorStore
from llama_index.core.embeddings import resolve_embed_model
from llama_index.core import StorageContext

from ..config import settings
from ..utils.pdf_processor import (
    extract_text_with_pdfplumber, extract_text_with_pymupdf, extract_text_with_pypdf,
)
from ..services.hybrid_retriever import HybridRetriever
from ..services.cross_encoder import CrossEncoderReranker
from ..services.query_router import QueryRouter, ConfidenceScorer
from .generator import call_llm
from ..services.monitor import Monitor, QueryTelemetry

logger = logging.getLogger(__name__)


def _snippet_around(content: str, pos: int, window: int = 300) -> str:
    start = max(0, pos - window // 2)
    end = min(len(content), pos + window // 2)
    parts = []
    if start > 0:
        parts.append("...")
    parts.append(content[start:end])
    if end < len(content):
        parts.append("...")
    return "".join(parts)


def _split_at_day_markers(filepath: Path) -> None:
    """Insert '=== SPLIT ===' at DAY X: boundaries for chunking."""
    raw = filepath.read_text(encoding="utf-8")
    split_count = 0
    new_lines = []
    for line in raw.splitlines():
        if re.match(r"^\s*DAY\s+\d+", line, re.IGNORECASE):
            new_lines.append("=== SPLIT ===")
            split_count += 1
        new_lines.append(line)
    if split_count > 1:
        filepath.write_text("\n".join(new_lines), encoding="utf-8")
        logger.info(f"Split {filepath.name} at {split_count} DAY markers")


class RAGPipeline:
    """RAG pipeline — build index, then retrieve -> rerank -> route -> generate -> monitor"""

    def __init__(self):
        self._embed_model = None
        self._hybrid_retriever = None
        self._reranker = None
        self._query_router = None
        self._confidence_scorer = None
        self._monitor = None
        # Don't initialize settings here - do it lazily
        self._settings_initialized = False

    def _init_settings(self):
        if self._settings_initialized:
            return
        Settings.embed_model = resolve_embed_model(f"local:{settings.EMBEDDING_MODEL}")
        Settings.chunk_size = settings.CHUNK_SIZE
        Settings.chunk_overlap = settings.CHUNK_OVERLAP
        Settings.embed_batch_size = 256  # process 256 chunks per batch for ~10x faster embedding
        self._settings_initialized = True

    def _get_embed_model(self):
        if not self._embed_model:
            self._embed_model = HuggingFaceEmbedding(model_name=settings.EMBEDDING_MODEL)
        return self._embed_model

    def _get_hybrid_retriever(self):
        if not self._hybrid_retriever:
            self._init_settings()
            self._hybrid_retriever = HybridRetriever(embed_model=self._get_embed_model())
        return self._hybrid_retriever

    def _get_reranker(self):
        if not self._reranker:
            self._reranker = CrossEncoderReranker()
        return self._reranker

    def _get_query_router(self):
        if not self._query_router:
            self._query_router = QueryRouter()
        return self._query_router

    def _get_confidence_scorer(self):
        if not self._confidence_scorer:
            self._confidence_scorer = ConfidenceScorer()
        return self._confidence_scorer

    def _get_monitor(self):
        if not self._monitor:
            self._monitor = Monitor()
        return self._monitor

    # ── Build Index ─────────────────────────────────────────

    def build_index(
        self,
        documents_path: str,
        progress_callback: Optional[Callable[[int, str], None]] = None,
    ):
        def _report(pct, msg):
            if progress_callback:
                progress_callback(max(0, min(100, int(pct))), msg)

        docs_path = Path(documents_path)
        _report(5, "Preparing documents")

        # Pre-process PDFs -> TXT
        pdf_files = list(docs_path.glob("*.pdf"))
        for i, pdf_file in enumerate(pdf_files, start=1):
            txt_file = pdf_file.with_suffix(".txt")
            if not txt_file.exists():
                for fn in [extract_text_with_pdfplumber, extract_text_with_pymupdf, extract_text_with_pypdf]:
                    text = fn(str(pdf_file))
                    if text and len(text.strip()) > 50:
                        with open(txt_file, "w", encoding="utf-8") as f:
                            f.write(text)
                        break
            if pdf_files:
                _report(10 + int(i / len(pdf_files) * 30), f"PDF {i}/{len(pdf_files)}")

        # Split text files at DAY markers for precise chunking
        _report(40, "Splitting at DAY boundaries")
        for f in list(docs_path.glob("*.txt")) + list(docs_path.glob("*.md")):
            _split_at_day_markers(f)

        # Load documents
        _report(45, "Loading documents")
        documents = SimpleDirectoryReader(
            str(docs_path), recursive=True, required_exts=[".txt", ".md", ".docx"]
        ).load_data()
        if not documents:
            raise ValueError(f"No documents found in {docs_path}")

        # Clean structural markers
        for doc in documents:
            try:
                raw = doc.text
                if "=== SPLIT ===" in raw:
                    doc.text = raw.replace("=== SPLIT ===", "").strip()
            except Exception:
                pass

        # Skip files already indexed in the vector store
        try:
            indexed = self._get_hybrid_retriever().get_indexed_files()
            if indexed:
                before = len(documents)
                documents = [d for d in documents if d.metadata.get("file_name") not in indexed]
                skipped = before - len(documents)
                if skipped:
                    _report(50, f"Skipped {skipped} file(s) already indexed")
                if not documents:
                    _report(100, "All files already indexed")
                    return None
        except Exception:
            pass  # build everything if we can't check

        # Build vector index
        self._init_settings()
        _report(65, "Building vector index")

        if settings.USE_POSTGRES:
            # pgvector_store constructs the URL as user:pass@host:port/db
            # which doesn't work with Cloud SQL Unix sockets. Build the
            # proper connection string ourselves when using /cloudsql/ paths.
            if settings.POSTGRES_HOST.startswith("/cloudsql/"):
                conn_str = (
                    f"postgresql+psycopg2://{settings.POSTGRES_USER}:"
                    f"{settings.POSTGRES_PASSWORD}@/{settings.POSTGRES_DB}"
                    f"?host={settings.POSTGRES_HOST}"
                )
                async_conn_str = (
                    f"postgresql+asyncpg://{settings.POSTGRES_USER}:"
                    f"{settings.POSTGRES_PASSWORD}@/{settings.POSTGRES_DB}"
                    f"?host={settings.POSTGRES_HOST}"
                )
                vector_store = PGVectorStore.from_params(
                    connection_string=conn_str,
                    async_connection_string=async_conn_str,
                    table_name="rag_documents",
                    embed_dim=settings.EMBEDDING_DIM,
                )
            else:
                vector_store = PGVectorStore.from_params(
                    database=settings.POSTGRES_DB, host=settings.POSTGRES_HOST,
                    port=settings.POSTGRES_PORT, user=settings.POSTGRES_USER,
                    password=settings.POSTGRES_PASSWORD, table_name="rag_documents",
                    embed_dim=settings.EMBEDDING_DIM,
                )
            index = VectorStoreIndex.from_documents(
                documents,
                storage_context=StorageContext.from_defaults(vector_store=vector_store),
                show_progress=True, llm=None,
            )
        else:
            index = VectorStoreIndex.from_documents(documents, show_progress=True, llm=None)

        _report(100, "Build complete")
        return index

    # ── Query ───────────────────────────────────────────────

    def query(self, index, question: str, mode: str = "rag",
              llm_provider: Optional[str] = None, top_k: Optional[int] = None,
              confidence_threshold: Optional[float] = None,
              hybrid_search: Optional[bool] = None) -> dict:
        start = time.time()
        top_k = top_k or settings.FINAL_TOP_K
        hybrid = hybrid_search if hybrid_search is not None else settings.HYBRID_SEARCH_ENABLED

        # Phase 1: Embed + retrieve
        t0 = time.time()
        embed_model = self._get_embed_model()
        query_embedding = embed_model.get_text_embedding(question)

        results = self._get_hybrid_retriever().retrieve(
            query_text=question, query_embedding=query_embedding,
            top_k=settings.SIMILARITY_TOP_K, hybrid=hybrid,
        )
        retrieval_ms = (time.time() - t0) * 1000
        if not results:
            return self._empty("No relevant documents found.", retrieval_ms, start)

        # Phase 2: Rerank
        reranked = self._get_reranker().rerank(question, [{
            "content": r.content, "file_name": r.file_name, "page_label": r.page_label,
            "score": r.rrf_score if r.method == "hybrid" else r.vector_score,
        } for r in results], top_k=settings.RERANKER_TOP_K)
        reranker_scores = [r.get("reranker_score", 0.0) for r in reranked]

        # Phase 3: Confidence
        confidence, conf_label = self._get_confidence_scorer().compute(reranker_scores, len(reranked))

        # Phase 4: Route
        model_used, complexity, route_reason = self._get_query_router().route(
            query=question, requested_provider=llm_provider, reranker_scores=reranker_scores,
        )

        # Phase 5: Generate
        llm_ms = 0.0
        answer_text = ""
        prompt_tokens = completion_tokens = total_tokens = 0
        cost_usd = 0.0

        if mode == "rag":
            t1 = time.time()
            context = "\n\n".join(
                r.get("content", "").replace("=== SPLIT ===", "").strip()
                for r in reranked[:top_k]
            )
            try:
                answer_text, prompt_tokens, completion_tokens = call_llm(question, context, model_used)
                total_tokens = prompt_tokens + completion_tokens
                cost_usd = Monitor.calculate_cost(model_used, prompt_tokens, completion_tokens)
            except Exception as e:
                logger.error(f"LLM call failed: {e}")
                answer_text = f"Error generating answer: {e}"
            llm_ms = (time.time() - t1) * 1000

        total_ms = (time.time() - start) * 1000

        # Build sources (strip structural markers)
        def _clean(txt):
            return txt.replace("=== SPLIT ===", "").strip()

        source_items = [{
            "content": self._extract_snippet(_clean(r.get("content", "")), question),
            "score": round(r.get("reranker_score", 0.0), 4),
            "file_name": r.get("file_name"),
            "page_label": r.get("page_label"),
            "rank": i + 1,
            "reranker_score": round(r.get("reranker_score", 0.0), 4),
        } for i, r in enumerate(reranked[:top_k])]

        # Phase 6: Monitor
        self._get_monitor().log_query(QueryTelemetry(
            timestamp=datetime.utcnow().isoformat(),
            question=question, mode=mode, model_used=model_used,
            confidence=confidence, confidence_label=conf_label,
            latency_ms=total_ms, retrieval_time_ms=retrieval_ms, llm_time_ms=llm_ms,
            prompt_tokens=prompt_tokens, completion_tokens=completion_tokens,
            total_tokens=total_tokens, cost_usd=cost_usd,
            num_sources=len(source_items),
            retrieval_scores=[r.get("score", 0.0) for r in reranked],
            reranker_scores=reranker_scores,
            complexity_score=complexity, route_reason=route_reason,
        ))
        logger.info(f"Query: {mode} model={model_used} conf={confidence:.2f} lat={total_ms:.0f}ms")
        return {
            "answer": answer_text, "sources": source_items,
            "confidence": round(confidence, 3), "confidence_label": conf_label,
            "model_used": model_used, "latency_ms": round(total_ms, 1),
            "retrieval_time_ms": round(retrieval_ms, 1), "llm_time_ms": round(llm_ms, 1),
            "total_tokens": total_tokens, "cost_usd": round(cost_usd, 6),
        }

    def _empty(self, msg, retrieval_ms, start):
        return {"answer": msg, "sources": [], "confidence": 0.0, "confidence_label": "low",
                "model_used": None, "latency_ms": round((time.time() - start) * 1000, 1),
                "retrieval_time_ms": round(retrieval_ms, 1), "llm_time_ms": 0,
                "total_tokens": 0, "cost_usd": 0.0}

    # ── Snippet extraction ──────────────────────────────────

    @staticmethod
    def _extract_snippet(content: str, question: str, window: int = 300) -> str:
        if not content or len(content) <= window * 2:
            return content
        q = question.lower().strip()
        cl = content.lower()

        # Strategy 1: full query as substring
        pos = cl.find(q)
        if pos >= 0:
            return _snippet_around(content, pos, window)

        # Strategy 2: longest matching phrase
        words = q.split()
        for plen in range(min(len(words), 8), 1, -1):
            for i in range(len(words) - plen + 1):
                pos = cl.find(" ".join(words[i:i + plen]))
                if pos >= 0:
                    return _snippet_around(content, pos, window)

        # Strategy 3: score positions by query term density
        stop = {"the", "is", "at", "which", "on", "a", "an", "in", "to", "for", "of",
                "and", "or", "do", "does", "did", "what", "when", "where", "why",
                "how", "who", "we", "you", "i", "it", "its", "that", "this",
                "with", "be", "are", "was", "not", "no", "but"}
        terms = [w for w in words if len(w) > 1]
        numeric = [w for w in terms if any(c.isdigit() for c in w)]
        unique = [w for w in terms if w not in stop]

        best_pos, best_score = -1, -1
        for term in (numeric + sorted(unique, key=len, reverse=True))[:5]:
            search = 0
            while True:
                pos = cl.find(term, search)
                if pos < 0:
                    break
                region = cl[max(0, pos - window):min(len(cl), pos + window)]
                score = sum(2 for w in numeric if w in region) + sum(1 for w in unique if w in region and w not in numeric)
                if score > best_score:
                    best_score, best_pos = score, max(0, pos - window // 2)
                search = pos + 1
        if best_pos >= 0:
            return _snippet_around(content, best_pos, window)
        return content[:window * 2] + ("..." if len(content) > window * 2 else "")
