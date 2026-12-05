from __future__ import annotations

import threading
import time

from sqlalchemy import text
from sqlalchemy.orm import Session

from .embeddings import embedding_to_json

_CACHE_TTL_SECONDS = 300.0
_CACHE_LOCK = threading.Lock()
_COLUMN_EXISTS_CACHE: dict[tuple[int, str], tuple[float, bool]] = {}
_PGVECTOR_ENABLED_CACHE: dict[tuple[int, str], tuple[float, bool]] = {}


def _cache_key(db: Session) -> tuple[int, str]:
    bind = db.get_bind()
    return (id(bind), str(getattr(bind, "url", "")))


def is_postgres(db: Session) -> bool:
    bind = db.get_bind()
    return bind.dialect.name == "postgresql"


def pgvector_column_exists(db: Session) -> bool:
    if not is_postgres(db):
        return False
    key = _cache_key(db)
    now = time.monotonic()
    with _CACHE_LOCK:
        cached = _COLUMN_EXISTS_CACHE.get(key)
        if cached is not None and (now - cached[0]) < _CACHE_TTL_SECONDS:
            return cached[1]
    try:
        exists = db.execute(
            text(
                """
                SELECT 1
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = 'document_embeddings'
                  AND column_name = 'embedding'
                LIMIT 1
                """
            )
        ).first()
        result = exists is not None
        with _CACHE_LOCK:
            _COLUMN_EXISTS_CACHE[key] = (now, result)
        return result
    except Exception:
        return False


def pgvector_enabled(db: Session) -> bool:
    if not is_postgres(db):
        return False
    key = _cache_key(db)
    now = time.monotonic()
    with _CACHE_LOCK:
        cached = _PGVECTOR_ENABLED_CACHE.get(key)
        if cached is not None and (now - cached[0]) < _CACHE_TTL_SECONDS:
            return cached[1]
    if not pgvector_column_exists(db):
        return False
    try:
        ext = db.execute(text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")).first()
        result = ext is not None
        with _CACHE_LOCK:
            _PGVECTOR_ENABLED_CACHE[key] = (now, result)
        return result
    except Exception:
        return False


def store_embedding_vector(db: Session, row_id: int, vector: list[float]) -> None:
    if not pgvector_column_exists(db):
        return
    payload = embedding_to_json(vector)
    db.execute(
        text("UPDATE document_embeddings SET embedding = CAST(:payload AS vector) WHERE id = :row_id"),
        {"payload": payload, "row_id": row_id},
    )


def similarity_search_pgvector(
    db: Session,
    query_vector: list[float],
    *,
    top_k: int,
    model_name: str,
) -> list[dict]:
    rows = db.execute(
        text(
            """
            SELECT
                source_type,
                source_id,
                title,
                content,
                embedding_model,
                1 - (embedding <=> CAST(:query_vec AS vector)) AS score
            FROM document_embeddings
            WHERE embedding IS NOT NULL
            ORDER BY embedding <=> CAST(:query_vec AS vector)
            LIMIT :limit
            """
        ),
        {"query_vec": embedding_to_json(query_vector), "limit": top_k},
    ).mappings().all()

    output: list[dict] = []
    for row in rows:
        output.append(
            {
                "score": round(float(row["score"]), 4),
                "source_type": row["source_type"],
                "source_id": row["source_id"],
                "title": row["title"],
                "content": (row["content"] or "")[:1200],
                "embedding_model": row["embedding_model"] or model_name,
            }
        )
    return output


def store_embedding_vector_v2(db: Session, row_id: int, vector: list[float]) -> None:
    """Persist the 512-D versioned vector while preserving the legacy 768-D column."""
    if not is_postgres(db):
        return
    payload = embedding_to_json(vector)
    db.execute(
        text("UPDATE document_embeddings SET embedding_v2 = CAST(:payload AS vector) WHERE id = :row_id"),
        {"payload": payload, "row_id": row_id},
    )


def similarity_search_pgvector_v2(
    db: Session,
    query_vector: list[float],
    *,
    top_k: int,
    model_name: str,
) -> list[dict]:
    rows = db.execute(
        text(
            """
            SELECT source_type, source_id, title, content, embedding_v2_model AS embedding_model,
                   1 - (embedding_v2 <=> CAST(:query_vec AS vector)) AS score
            FROM document_embeddings
            WHERE embedding_v2 IS NOT NULL AND embedding_v2_model = :model_name
            ORDER BY embedding_v2 <=> CAST(:query_vec AS vector)
            LIMIT :limit
            """
        ),
        {"query_vec": embedding_to_json(query_vector), "limit": top_k, "model_name": model_name},
    ).mappings().all()
    return [
        {
            "score": round(float(row["score"]), 4),
            "source_type": row["source_type"],
            "source_id": row["source_id"],
            "title": row["title"],
            "content": (row["content"] or "")[:1200],
            "embedding_model": row["embedding_model"],
        }
        for row in rows
    ]
