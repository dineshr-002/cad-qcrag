"""Qdrant vector store (Steps 4-5, 8 of rag.md).

Uses qdrant-client in embedded/local mode (persisted to ./qdrant_data) so no
separate server or Docker is required. Stores rich metadata payloads to enable
filtered + hybrid retrieval.
"""
from __future__ import annotations

import uuid
from pathlib import Path

from qdrant_client import QdrantClient, models

from app.rag.embeddings import EMBED_DIM

from app.config import settings

COLLECTION = "cad_qc_knowledge"
QDRANT_PATH = settings.glypad_qdrant_path


def get_client(path: str = QDRANT_PATH) -> QdrantClient:
    Path(path).mkdir(parents=True, exist_ok=True)
    return QdrantClient(path=path)


def _point_id(doc_id: str) -> str:
    # Qdrant needs UUID/int ids; derive a stable UUID from the doc id.
    return str(uuid.uuid5(uuid.NAMESPACE_URL, doc_id))


def recreate_collection(client: QdrantClient) -> None:
    client.recreate_collection(
        collection_name=COLLECTION,
        vectors_config=models.VectorParams(size=EMBED_DIM, distance=models.Distance.COSINE),
    )


def upsert(client: QdrantClient, docs, vectors: list[list[float]]) -> None:
    points = [
        models.PointStruct(
            id=_point_id(doc.id),
            vector=vec,
            payload={"doc_id": doc.id, "text": doc.text, **doc.metadata},
        )
        for doc, vec in zip(docs, vectors)
    ]
    client.upsert(collection_name=COLLECTION, points=points)


def collection_exists(client: QdrantClient) -> bool:
    try:
        client.get_collection(COLLECTION)
        return True
    except Exception:
        return False


def search(
    client: QdrantClient,
    query_vector: list[float],
    limit: int = 4,
    source: str | None = None,
    standards: list[str] | None = None,
) -> list[dict]:
    """Vector search with optional metadata filtering (hybrid retrieval)."""
    conditions = []
    if source:
        conditions.append(models.FieldCondition(key="source", match=models.MatchValue(value=source)))
    if standards:
        conditions.append(
            models.FieldCondition(key="standards", match=models.MatchAny(any=standards))
        )
    flt = models.Filter(must=conditions) if conditions else None

    hits = client.search(
        collection_name=COLLECTION,
        query_vector=query_vector,
        query_filter=flt,
        limit=limit,
        with_payload=True,
    )
    return [{"score": h.score, **(h.payload or {})} for h in hits]


def get_by_rule_id(client: QdrantClient, rule_id: str) -> dict | None:
    """Deterministic retrieval by rule_id metadata (Step 7) — no vector needed."""
    hits, _ = client.scroll(
        collection_name=COLLECTION,
        scroll_filter=models.Filter(
            must=[models.FieldCondition(key="rule_id", match=models.MatchValue(value=rule_id))]
        ),
        limit=1,
        with_payload=True,
    )
    if hits:
        return dict(hits[0].payload or {})
    return None
