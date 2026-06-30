"""Gemini embeddings wrapper (Step 3 of rag.md).

Uses Google's text-embedding-004 (768-dim). Batches requests and surfaces a
clear error when the API key is missing so callers can degrade gracefully.
"""
from __future__ import annotations

import google.generativeai as genai

from app.config import settings

EMBED_MODEL = "models/text-embedding-004"
EMBED_DIM = 768


class EmbeddingUnavailable(RuntimeError):
    """Raised when embeddings cannot be produced (e.g. no API key)."""


def _ensure_key() -> None:
    if not settings.resolved_api_key:
        raise EmbeddingUnavailable(
            "GOOGLE_API_KEY not set — vector retrieval disabled, "
            "falling back to deterministic rule_id references."
        )
    genai.configure(api_key=settings.resolved_api_key)


def embed_documents(texts: list[str]) -> list[list[float]]:
    _ensure_key()
    out: list[list[float]] = []
    for text in texts:
        resp = genai.embed_content(
            model=EMBED_MODEL,
            content=text,
            task_type="retrieval_document",
        )
        out.append(resp["embedding"])
    return out


def embed_query(text: str) -> list[float]:
    _ensure_key()
    resp = genai.embed_content(
        model=EMBED_MODEL,
        content=text,
        task_type="retrieval_query",
    )
    return resp["embedding"]
