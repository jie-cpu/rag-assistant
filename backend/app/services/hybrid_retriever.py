"""Hybrid retriever — vector + keyword search with RRF fusion

Combines dense vector embeddings (pgvector) with sparse keyword search
(PostgreSQL full-text search) using Reciprocal Rank Fusion (RRF).

Fixes:
- Uses websearch_to_tsquery instead of to_tsquery for robust non-English handling
- Auto-discovers table schema (handles LlamaIndex PGVectorStore column naming)
- Graceful fallback when tables don't exist or are empty

Reference: https://www.elastic.co/guide/en/elasticsearch/reference/current/rrf.html
"""

import re
import time
import json
import logging
from typing import List, Optional, Tuple
from dataclasses import dataclass, field

import sqlalchemy
from sqlalchemy import text

from ..config import settings

logger = logging.getLogger(__name__)


@dataclass
class RetrievalResult:
    """A single retrieved document chunk"""
    content: str
    file_name: Optional[str] = None
    page_label: Optional[str] = None
    vector_score: float = 0.0
    keyword_score: float = 0.0
    rrf_score: float = 0.0
    method: str = "vector"                       # "vector", "keyword", "hybrid"
    chunk_id: Optional[str] = None
    metadata: dict = field(default_factory=dict)


class HybridRetriever:
    """Hybrid retriever combining vector and keyword search"""

    # Candidate table names LlamaIndex PGVectorStore might create
    _TABLE_CANDIDATES = [
        "data_rag_documents",
        "rag_documents",
        "data_llama_index",
    ]

    # Column names for metadata (PGVectorStore uses "metadata_")
    _METADATA_COLUMN_CANDIDATES = ["metadata_", "metadata"]

    def __init__(self, embed_model=None):
        self._embed_model = embed_model
        self._engine = None
        self._table_name = None           # Will be auto-discovered
        self._metadata_column = None      # Will be auto-discovered
        self._table_ready = False

        if settings.USE_POSTGRES:
            try:
                self._engine = sqlalchemy.create_engine(settings.POSTGRES_URL)
                self._discover_schema()
                logger.info(
                    f"HybridRetriever: connected to PostgreSQL, "
                    f"table={self._table_name}, "
                    f"metadata_col={self._metadata_column}"
                )
            except Exception as e:
                logger.warning(f"HybridRetriever: could not connect to PostgreSQL: {e}")

    # ── Auto-Discovery ───────────────────────────────────────────

    def _discover_schema(self):
        """Auto-discover the correct table name and column names"""
        if not self._engine:
            return

        with self._engine.connect() as conn:
            # Step 1: Find the vector store table
            tables = conn.execute(
                text("""
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                      AND table_type = 'BASE TABLE'
                    ORDER BY table_name
                """)
            ).fetchall()

            table_names = [row[0] for row in tables]
            logger.info(f"Tables in public schema: {table_names}")

            # Try candidate names first, then look for any data_* or vector-related table
            self._table_name = None
            for candidate in self._TABLE_CANDIDATES:
                if candidate in table_names:
                    self._table_name = candidate
                    break

            if not self._table_name:
                # Look for any table with a vector column
                for tname in table_names:
                    cols = conn.execute(
                        text(f"""
                            SELECT column_name, data_type
                            FROM information_schema.columns
                            WHERE table_schema = 'public' AND table_name = :tname
                        """),
                        {"tname": tname},
                    ).fetchall()
                    col_names = [c[0] for c in cols]
                    if "embedding" in col_names:
                        self._table_name = tname
                        logger.info(f"Discovered vector table via embedding column: {tname}")
                        break

            if not self._table_name:
                logger.warning(
                    "No vector table found in PostgreSQL. "
                    "Run 'Build Index' first to create the pgvector store."
                )
                return

            # Step 2: Find the metadata column name
            cols = conn.execute(
                text(f"""
                    SELECT column_name, data_type
                    FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = :tname
                """),
                {"tname": self._table_name},
            ).fetchall()
            col_names = [c[0] for c in cols]
            logger.info(f"Columns in {self._table_name}: {col_names}")

            for candidate in self._METADATA_COLUMN_CANDIDATES:
                if candidate in col_names:
                    self._metadata_column = candidate
                    break
            if not self._metadata_column:
                self._metadata_column = "metadata"  # fallback

            # Step 3: Count rows
            row = conn.execute(
                text(f"SELECT COUNT(*) FROM {self._table_name}")
            ).fetchone()
            count = row[0] if row else 0
            logger.info(f"Table {self._table_name} has {count} rows")

            # Step 4: Check for pgvector IVFFlat index
            indexes = conn.execute(
                text(f"""
                    SELECT indexname, indexdef
                    FROM pg_indexes
                    WHERE tablename = :tname AND indexdef LIKE '%vector%'
                """),
                {"tname": self._table_name},
            ).fetchall()
            if indexes:
                logger.info(f"Vector indexes found: {[i[0] for i in indexes]}")
            else:
                logger.info("No vector-specific index found (IVFFlat will be created on first query if needed)")

            self._table_ready = count > 0

    # ── Vector Search ────────────────────────────────────────────

    def _vector_search(
        self,
        query_embedding: List[float],
        top_k: int = 20,
    ) -> List[RetrievalResult]:
        """Search by vector similarity using pgvector (cosine distance)"""
        if not self._engine or not self._table_name:
            logger.warning("Vector search unavailable: no DB/table configured")
            return []

        embedding_str = "[" + ",".join(str(v) for v in query_embedding) + "]"
        meta_col = self._metadata_column or "metadata"

        query = text(f"""
            SELECT
                node_id,
                text::text AS chunk_text,
                {meta_col}::text AS meta_json,
                1 - (embedding <=> '{embedding_str}'::vector) AS similarity
            FROM {self._table_name}
            ORDER BY embedding <=> '{embedding_str}'::vector
            LIMIT :top_k
        """)

        results = []
        try:
            with self._engine.connect() as conn:
                rows = conn.execute(query, {"top_k": top_k})
                for row in rows:
                    metadata = self._parse_metadata(row.meta_json)
                    score = float(row.similarity) if row.similarity is not None else 0.0
                    results.append(RetrievalResult(
                        content=row.chunk_text or "",
                        file_name=metadata.get("file_name"),
                        page_label=metadata.get("page_label"),
                        vector_score=max(0.0, min(1.0, score)),
                        method="vector",
                        chunk_id=str(row.node_id) if row.node_id else None,
                        metadata=metadata,
                    ))
        except Exception as e:
            logger.error(f"Vector search failed: {e}", exc_info=True)

        return results

    # ── Keyword Search (PostgreSQL FTS) ──────────────────────────

    def _keyword_search(
        self,
        query_text: str,
        top_k: int = 20,
    ) -> List[RetrievalResult]:
        """Search by keyword / full-text search using PostgreSQL websearch_to_tsquery

        Uses websearch_to_tsquery instead of to_tsquery because it:
        - Handles non-English characters gracefully (ignores unparseable tokens)
        - Supports plain text search with AND semantics
        - Doesn't require properly formatted tsquery operators
        """
        if not self._engine or not self._table_name:
            logger.warning("Keyword search unavailable: no DB/table configured")
            return []

        meta_col = self._metadata_column or "metadata"

        # Extract searchable tokens — alphanumeric words including numbers
        # Example: "Day 27" → ["Day", "27"] → FTS matches "Day" AND "27"
        tokens = re.findall(r"[a-zA-Z0-9]{1,}", query_text)
        # Also keep the original phrase for exact substring matching (fallback)
        tokens = [t for t in tokens if len(t) > 1 or t.isdigit()]
        if not tokens:
            logger.info(f"No searchable tokens found, skipping keyword search")
            return []

        # Combine both: websearch FTS for ranked search + plain substring
        # for exact number/ID matching that FTS may miss
        search_text = " ".join(tokens)

        query = text(f"""
            SELECT
                node_id,
                text::text AS chunk_text,
                {meta_col}::text AS meta_json,
                ts_rank(to_tsvector('english', coalesce(text, '')),
                        websearch_to_tsquery('english', :search_text)) AS fts_rank,
                (CASE WHEN text ILIKE '%' || :exact_match || '%'
                      THEN 0.5 ELSE 0 END) AS exact_bonus
            FROM {self._table_name}
            WHERE to_tsvector('english', coalesce(text, '')) @@
                  websearch_to_tsquery('english', :search_text)
            ORDER BY (fts_rank + exact_bonus) DESC
            LIMIT :top_k
        """)

        results = []
        try:
            with self._engine.connect() as conn:
                rows = conn.execute(query, {
                    "search_text": search_text,
                    "exact_match": query_text.strip(),
                    "top_k": top_k,
                })
                for row in rows:
                    metadata = self._parse_metadata(row.meta_json)
                    fts_score = float(row.fts_rank) if row.fts_rank is not None else 0.0
                    bonus = float(row.exact_bonus) if row.exact_bonus else 0.0
                    raw_score = fts_score + bonus
                    # Normalize to 0-1
                    keyword_score = min(1.0, raw_score / (raw_score + 1.0))
                    results.append(RetrievalResult(
                        content=row.chunk_text or "",
                        file_name=metadata.get("file_name"),
                        page_label=metadata.get("page_label"),
                        keyword_score=keyword_score,
                        method="keyword",
                        chunk_id=str(row.node_id) if row.node_id else None,
                        metadata=metadata,
                    ))
        except Exception as e:
            logger.error(f"Keyword search failed: {e}", exc_info=True)

        return results

    # ── RRF Fusion ───────────────────────────────────────────────

    @staticmethod
    def _reciprocal_rank_fusion(
        vector_results: List[RetrievalResult],
        keyword_results: List[RetrievalResult],
        vector_weight: float = 0.7,
        keyword_weight: float = 0.3,
        k: int = 60,
        top_k: int = 20,
    ) -> List[RetrievalResult]:
        """Combine vector and keyword results using RRF.

        RRF score = Σ (1 / (k + rank_i))
        """
        if not vector_results and not keyword_results:
            return []

        score_map = {}

        for rank, r in enumerate(vector_results, start=1):
            cid = r.chunk_id or r.content[:100]
            if cid not in score_map:
                score_map[cid] = r
                score_map[cid].rrf_score = 0.0
                score_map[cid].method = "hybrid"
            score_map[cid].rrf_score += vector_weight * (1.0 / (k + rank))
            score_map[cid].vector_score = r.vector_score

        for rank, r in enumerate(keyword_results, start=1):
            cid = r.chunk_id or r.content[:100]
            if cid not in score_map:
                score_map[cid] = r
                score_map[cid].rrf_score = 0.0
                score_map[cid].method = "hybrid"
            score_map[cid].rrf_score += keyword_weight * (1.0 / (k + rank))
            score_map[cid].keyword_score = r.keyword_score

        # Sort by RRF score descending
        fused = sorted(score_map.values(), key=lambda x: x.rrf_score, reverse=True)
        return fused[:top_k]

    # ── Main Retrieval ───────────────────────────────────────────

    def retrieve(
        self,
        query_text: str,
        query_embedding: Optional[List[float]] = None,
        top_k: int = 20,
        hybrid: bool = True,
    ) -> List[RetrievalResult]:
        """Main retrieval method.

        When hybrid is enabled and the table is populated, runs both
        vector and keyword search, then fuses results with RRF.
        Otherwise, runs vector search only.

        Falls back gracefully:
        - If keyword search fails or returns nothing → use vector-only results
        - If vector search is empty (empty table) → return empty gracefully
        """
        start_time = time.time()

        if not self._table_name:
            logger.warning("No vector table configured — run 'Build Index' first")
            return []

        if hybrid and self._engine:
            vector_results = self._vector_search(query_embedding, top_k) if query_embedding else []
            keyword_results = self._keyword_search(query_text, top_k)

            if not vector_results and not keyword_results:
                logger.warning("Both vector and keyword search returned no results")
                return []

            if not keyword_results:
                # Fall back to vector-only when keyword fails
                logger.info("Keyword search empty, falling back to vector-only")
                return vector_results[:top_k]

            if not vector_results:
                # Fall back to keyword-only when vector fails (unusual)
                logger.info("Vector search empty, using keyword-only results")
                return keyword_results[:top_k]

            fused = self._reciprocal_rank_fusion(
                vector_results,
                keyword_results,
                vector_weight=getattr(settings, 'VECTOR_WEIGHT', 0.7),
                keyword_weight=getattr(settings, 'KEYWORD_WEIGHT', 0.3),
                top_k=top_k,
            )
            logger.info(
                f"Hybrid retrieval: {len(vector_results)} vector + "
                f"{len(keyword_results)} keyword → {len(fused)} fused "
                f"in {time.time() - start_time:.3f}s"
            )
            return fused
        else:
            # Vector-only search
            vector_results = self._vector_search(query_embedding, top_k) if query_embedding else []
            logger.info(
                f"Vector-only retrieval: {len(vector_results)} results "
                f"in {time.time() - start_time:.3f}s"
            )
            return vector_results[:top_k]

    # ── Helpers ──────────────────────────────────────────────────

    @staticmethod
    def _parse_metadata(metadata_str: Optional[str]) -> dict:
        """Parse JSON metadata string to dict"""
        if not metadata_str:
            return {}
        try:
            return json.loads(metadata_str)
        except (json.JSONDecodeError, TypeError):
            return {}

    def get_indexed_files(self) -> set:
        """Get the set of file names that already have embeddings in the vector store."""
        if not self._engine or not self._table_name:
            return set()
        meta_col = self._metadata_column or "metadata"
        try:
            with self._engine.connect() as conn:
                rows = conn.execute(
                    text(f"SELECT DISTINCT {meta_col}->>'file_name' AS fn FROM {self._table_name} WHERE {meta_col}->>'file_name' IS NOT NULL")
                ).fetchall()
                return {row[0] for row in rows if row[0]}
        except Exception as e:
            logger.warning(f"Failed to get indexed files: {e}")
            return set()

    def get_table_info(self) -> dict:
        """Get info about the vector store table"""
        if not self._engine:
            return {"available": False}

        info = {"available": True}
        try:
            with self._engine.connect() as conn:
                if self._table_name:
                    row = conn.execute(
                        text(f"SELECT COUNT(*) AS cnt FROM {self._table_name}")
                    ).fetchone()
                    info["table_name"] = self._table_name
                    info["metadata_column"] = self._metadata_column
                    info["document_count"] = row[0] if row else 0
                else:
                    # No table found — list tables so the user knows what exists
                    tables = conn.execute(
                        text("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")
                    ).fetchall()
                    info["table_name"] = None
                    info["document_count"] = 0
                    info["available_tables"] = [t[0] for t in tables]
        except Exception as e:
            info["document_count"] = 0
            info["error"] = str(e)
        return info
