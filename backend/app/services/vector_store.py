"""
Vector store service for semantic retrieval.

Uses pgvector (PostgreSQL vector extension) for storing and querying
document embeddings. Falls back to in-memory storage when pgvector
is not available, so the system works without a database extension.
"""

from __future__ import annotations

import hashlib
import logging
import os
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from backend.app.models.document import Document
from backend.app.services.llm import (
    EMBEDDING_MODEL_DIM,
    embeddings_available,
    get_llm_client,
    is_llm_available,
)

logger = logging.getLogger(__name__)


class VectorStore:
    """
    Manages document embeddings in PostgreSQL with pgvector.

    If pgvector is not installed, falls back to a deterministic
    in-memory store so the system remains functional.
    """

    EMBEDDING_DIM = EMBEDDING_MODEL_DIM  # text-embedding-3-small (real LLM)

    def __init__(self, db: Session) -> None:
        self._db = db
        self._use_pgvector = self._check_pgvector()

    def _check_pgvector(self) -> bool:
        """Check if the pgvector extension is available."""
        try:
            result = self._db.execute(
                text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
            )
            return result.fetchone() is not None
        except Exception:
            return False

    def _has_embeddings_backend(self) -> bool:
        """True when an LLM is available AND an embeddings-capable provider is
        configured. Providers like Groq serve chat but not text embeddings, so
        ``is_llm_available()`` alone is insufficient."""
        return bool(is_llm_available() and embeddings_available())

    def _ensure_vector_column(self) -> None:
        """Ensure the documents table has a vector column of the right dims."""
        if not self._use_pgvector:
            return

        dim = self.EMBEDDING_DIM
        try:
            # Detect the current dimension of an existing embedding column.
            current_dim: int | None = None
            col_type = self._db.execute(
                text(
                    "SELECT format_type(a.atttypid, a.atttypmod) "
                    "FROM pg_attribute a "
                    "JOIN pg_class c ON c.oid = a.attrelid "
                    "JOIN pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE c.relname = 'documents' AND a.attname = 'embedding'"
                )
            ).fetchone()

            if col_type and col_type[0]:
                raw = col_type[0]
                if "(" in raw and ")" in raw:
                    try:
                        current_dim = int(raw[raw.index("(") + 1 : raw.index(")")])
                    except ValueError:
                        current_dim = None

            # The column exists but at an incompatible dimension (e.g. the old
            # 384-dim deterministic schema). Drop it (and its index) so it can
            # be recreated at the active dimension; old embeddings are
            # provider-incompatible and get regenerated on the next run.
            if current_dim is not None and current_dim != dim:
                self._db.execute(
                    text("DROP INDEX IF EXISTS ix_documents_embedding")
                )
                self._db.execute(
                    text("ALTER TABLE documents DROP COLUMN IF EXISTS embedding")
                )

            self._db.execute(
                text(
                    f"ALTER TABLE documents ADD COLUMN IF NOT EXISTS "
                    f"embedding vector({dim})"
                )
            )
            self._db.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_documents_embedding "
                    "ON documents USING hnsw (embedding vector_l2_ops)"
                )
            )
            self._db.commit()
        except Exception as exc:
            logger.warning("Could not ensure vector column: %s", exc)
            self._use_pgvector = False

    def embed_text(self, text: str) -> list[float]:
        """Generate an embedding for a single text."""
        if not self._has_embeddings_backend():
            raise RuntimeError(
                "No embeddings backend is configured. Set EMBEDDING_API_KEY/ "
                "EMBEDDING_BASE_URL/EMBEDDING_MODEL, or use an "
                "embeddings-capable chat provider (OpenAI/Copilot)."
            )
        client = get_llm_client()
        embeddings = client.embed([text])
        return embeddings[0]

    def embed_documents(self, documents: list[Document]) -> list[list[float]]:
        """Generate embeddings for multiple documents."""
        if not self._has_embeddings_backend():
            raise RuntimeError(
                "No embeddings backend is configured. Set EMBEDDING_API_KEY/ "
                "EMBEDDING_BASE_URL/EMBEDDING_MODEL, or use an "
                "embeddings-capable chat provider (OpenAI/Copilot)."
            )
        client = get_llm_client()
        texts = [
            doc.extracted_text or doc.summary or ""
            for doc in documents
        ]
        return client.embed(texts)

    def index_document(self, document: Document) -> None:
        """Index a single document's embedding."""
        if not document.extracted_text:
            return

        # No usable embeddings backend (e.g. Groq chat without a dedicated
        # EMBEDDING_* provider). Skip semantic indexing gracefully so the run
        # still completes instead of failing on a 404/permission error.
        if not self._has_embeddings_backend():
            logger.info(
                "Skipping vector indexing for document %s: no embeddings "
                "backend configured",
                document.id,
            )
            return

        self._ensure_vector_column()

        if self._use_pgvector:
            embedding = self.embed_text(document.extracted_text)
            self._db.execute(
                text(
                    "UPDATE documents SET embedding = :embedding "
                    "WHERE id = :doc_id"
                ),
                {
                    "embedding": str(embedding),
                    "doc_id": str(document.id),
                },
            )
            self._db.commit()
        else:
            # Fallback: store embedding in metadata_json
            import json

            metadata = {}
            if document.metadata_json:
                try:
                    metadata = json.loads(document.metadata_json)
                except json.JSONDecodeError:
                    metadata = {}

            embedding = self.embed_text(document.extracted_text)
            metadata["embedding"] = embedding
            document.metadata_json = json.dumps(metadata)
            self._db.commit()

    def index_run_documents(self, run_id: Any) -> int:
        """Index all documents in a run. Returns count of indexed docs."""
        documents = (
            self._db.query(Document)
            .filter(Document.run_id == run_id)
            .all()
        )

        count = 0
        for doc in documents:
            if doc.extracted_text:
                self.index_document(doc)
                count += 1

        return count

    def similarity_search(
        self,
        query: str,
        run_id: Any,
        limit: int = 5,
    ) -> list[tuple[Document, float]]:
        """
        Find documents most similar to the query text.

        Returns a list of (document, similarity_score) tuples.
        """
        if not self._use_pgvector or not self._has_embeddings_backend():
            return self._similarity_search_fallback(query, run_id, limit)

        self._ensure_vector_column()

        query_embedding = self.embed_text(query)

        result = self._db.execute(
            text(
                "SELECT id, 1 - (embedding <=> :query_vec) AS similarity "
                "FROM documents "
                "WHERE run_id = :run_id AND embedding IS NOT NULL "
                "ORDER BY similarity DESC "
                "LIMIT :limit"
            ),
            {
                "query_vec": str(query_embedding),
                "run_id": str(run_id),
                "limit": limit,
            },
        )

        rows = result.fetchall()
        doc_ids = [row[0] for row in rows]
        scores = {str(row[0]): row[1] for row in rows}

        documents = (
            self._db.query(Document)
            .filter(Document.id.in_(doc_ids))
            .all()
        )

        return [
            (doc, scores.get(str(doc.id), 0.0))
            for doc in documents
        ]

    def _similarity_search_fallback(
        self,
        query: str,
        run_id: Any,
        limit: int = 5,
    ) -> list[tuple[Document, float]]:
        """Fallback similarity search using keyword matching."""
        import json

        documents = (
            self._db.query(Document)
            .filter(Document.run_id == run_id)
            .all()
        )

        query_terms = set(query.lower().split())
        results: list[tuple[Document, float]] = []

        for doc in documents:
            text = doc.extracted_text or doc.summary or ""
            doc_terms = set(text.lower().split())

            if not query_terms:
                continue

            overlap = len(query_terms & doc_terms)
            total = len(query_terms | doc_terms)
            score = overlap / total if total > 0 else 0.0

            if score > 0:
                results.append((doc, score))

        results.sort(key=lambda x: x[1], reverse=True)
        return results[:limit]

    def is_available(self) -> bool:
        """Check if vector search is available."""
        return self._use_pgvector or self._has_embeddings_backend()
