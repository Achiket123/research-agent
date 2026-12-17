"""
Vector store backed by PostgreSQL + pgvector.

Replaces the previous Qdrant-based implementation.  The public API
(ensure_collection, add_evidence, search_evidence, find_supporting_evidence)
is intentionally identical so no callers need to change.
"""

import hashlib
import math
import re

import psycopg

import config

# Fixed embedding dimension used throughout the project.
_VECTOR_SIZE = 384

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _connect():
    return psycopg.connect(
        host=config.RESEARCH_DB_HOST,
        port=config.RESEARCH_DB_PORT,
        dbname=config.RESEARCH_DB_NAME,
        user=config.RESEARCH_DB_USER,
        password=config.RESEARCH_DB_PASSWORD,
    )


def _hash_embed(text: str) -> list[float]:
    """Pure-Python fallback embedder based on token hashing."""
    vector = [0.0] * _VECTOR_SIZE
    for token in re.findall(r"\w+", text.lower()):
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=16).digest()
        index = int.from_bytes(digest[:4], "little") % _VECTOR_SIZE
        weight = 1.0 + (digest[4] / 255.0)
        sign = 1.0 if digest[5] & 1 else -1.0
        vector[index] += sign * weight

    norm = math.sqrt(sum(v * v for v in vector)) or 1.0
    return [v / norm for v in vector]


class _HashingEmbedder:
    def encode(self, text: str) -> list[float]:
        return _hash_embed(text)


_model = None


def get_model():
    global _model
    if _model is None:
        try:
            print("  [VectorStore] Loading embedding model (sentence-transformers/all-MiniLM-L6-v2)...")
            from sentence_transformers import SentenceTransformer

            _model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        except ImportError:
            print("  [VectorStore] sentence-transformers unavailable; using hashing embeddings")
            _model = _HashingEmbedder()
    return _model


def _to_list(vec) -> list[float]:
    """Normalise numpy arrays / lists to plain Python list."""
    if hasattr(vec, "tolist"):
        return vec.tolist()
    return list(vec)


# ---------------------------------------------------------------------------
# Schema bootstrap
# ---------------------------------------------------------------------------


def ensure_collection():
    """
    Creates the pgvector extension and the evidence_chunks table if they do not
    already exist. Safe to call multiple times (idempotent).
    """
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
            cur.execute(
                f"""
                CREATE TABLE IF NOT EXISTS evidence_chunks (
                    id          BIGSERIAL PRIMARY KEY,
                    source_url  TEXT NOT NULL,
                    content     TEXT NOT NULL,
                    embedding   vector({_VECTOR_SIZE}) NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS evidence_chunks_embedding_idx
                    ON evidence_chunks
                    USING ivfflat (embedding vector_cosine_ops)
                    WITH (lists = 100)
                """
            )
        conn.commit()


# ---------------------------------------------------------------------------
# Write
# ---------------------------------------------------------------------------


def add_evidence(source_url: str, content: str):
    """
    Stores chunks of scraped evidence with their source URL so that later claims
    can be checked against what was actually scraped.
    """
    if not content:
        return

    model = get_model()
    # Split content into ~1000-char chunks
    chunks = [content[i : i + 1000] for i in range(0, min(len(content), 4000), 1000)]

    rows = []
    for chunk in chunks:
        vec = _to_list(model.encode(chunk))
        rows.append((source_url, chunk, vec))

    with _connect() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO evidence_chunks (source_url, content, embedding) VALUES (%s, %s, %s::vector)",
                rows,
            )
        conn.commit()


# ---------------------------------------------------------------------------
# Read
# ---------------------------------------------------------------------------


def search_evidence(query: str, top_k: int = 5, score_threshold: float = 0.15) -> list[dict]:
    """
    Searches stored evidence for anything relevant to a free-form question.
    Returns a list of dicts with keys: source_url, content, score.
    Used by the chat interface to ground its answers.
    """
    model = get_model()
    vec = _to_list(model.encode(query))

    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT source_url,
                       content,
                       1 - (embedding <=> %s::vector) AS score
                FROM   evidence_chunks
                ORDER  BY embedding <=> %s::vector
                LIMIT  %s
                """,
                (vec, vec, top_k),
            )
            rows = cur.fetchall()

    return [
        {"source_url": r[0], "content": r[1], "score": float(r[2])}
        for r in rows
        if float(r[2]) >= score_threshold
    ]


def find_supporting_evidence(
    claim: str, top_k: int = 3, score_threshold: float = 0.15
) -> list[tuple]:
    """
    Searches stored evidence for anything that supports the given claim.
    Returns a list of (source_url, score) pairs. An empty list means the
    claim has no traceable support in what was actually scraped.
    """
    model = get_model()
    vec = _to_list(model.encode(claim))

    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT source_url,
                       1 - (embedding <=> %s::vector) AS score
                FROM   evidence_chunks
                ORDER  BY embedding <=> %s::vector
                LIMIT  %s
                """,
                (vec, vec, top_k),
            )
            rows = cur.fetchall()

    return [
        (r[0], float(r[1]))
        for r in rows
        if float(r[1]) >= score_threshold
    ]
