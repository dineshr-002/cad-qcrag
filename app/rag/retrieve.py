"""Retrieval service (Steps 7-9 of rag.md).

Two-tier retrieval:
  1. Deterministic: rule_id -> authoritative standards references. Always works,
     no API/index required (built from the rule corpus in memory).
  2. Hybrid (optional): vector search over QC-reference passages, filtered by the
     rule's standards, to supply supporting context for the explanation step.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

from app.rag import standards as std
from app.rag import store
from app.rag.embeddings import EmbeddingUnavailable, embed_query
from app.rag.knowledge import build_rule_documents


@dataclass
class RetrievedContext:
    rule_id: str
    references: list[str] = field(default_factory=list)        # full standard titles
    reference_codes: list[str] = field(default_factory=list)   # short codes
    passages: list[str] = field(default_factory=list)          # supporting text
    rule_text: str = ""


@lru_cache(maxsize=1)
def _rule_index() -> dict[str, dict]:
    """rule_id -> {standards, text} from the in-memory rule corpus."""
    index = {}
    for doc in build_rule_documents():
        index[doc.metadata["rule_id"]] = {
            "standards": doc.metadata.get("standards", []),
            "text": doc.text,
        }
    return index


@lru_cache(maxsize=1)
def _client():
    try:
        client = store.get_client()
        if store.collection_exists(client):
            return client
    except Exception:
        pass
    return None


def retrieve(rule_id: str, issue_title: str = "", limit: int = 3) -> RetrievedContext:
    # --- Tier 1: deterministic references by rule_id ---
    rule_entry = _rule_index().get(rule_id, {})
    codes = list(rule_entry.get("standards", []))
    references = [std.title_for(c) for c in codes]
    ctx = RetrievedContext(
        rule_id=rule_id,
        references=references,
        reference_codes=codes,
        rule_text=rule_entry.get("text", ""),
    )

    # --- Tier 2: hybrid vector retrieval for supporting passages ---
    client = _client()
    if client is None:
        return ctx
    try:
        qvec = embed_query(f"{issue_title}. {rule_entry.get('text', '')}")
        hits = store.search(
            client,
            qvec,
            limit=limit,
            source="qc_reference",
            standards=codes or None,
        )
        # If filtering by standards returned nothing, fall back to unfiltered.
        if not hits:
            hits = store.search(client, qvec, limit=limit, source="qc_reference")
        ctx.passages = [h["text"] for h in hits if h.get("text")]
        # Surface any extra standards mentioned in the supporting passages.
        for h in hits:
            for c in h.get("standards", []) or []:
                if c not in ctx.reference_codes:
                    ctx.reference_codes.append(c)
                    ctx.references.append(std.title_for(c))
    except EmbeddingUnavailable:
        pass
    except Exception:
        pass
    return ctx


def retrieve_for_rule(rule_id: str) -> dict:
    """Shape used by the POST /retrieve-context API (Step 9)."""
    ctx = retrieve(rule_id)
    return {
        "rule_id": rule_id,
        "references": ctx.references,
        "reference_codes": ctx.reference_codes,
        "passages": ctx.passages,
    }
