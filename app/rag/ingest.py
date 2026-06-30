"""Build the Qdrant index from the QC reference + rule corpus.

Run once (re-run to rebuild):
    python -m app.rag.ingest

Requires GOOGLE_API_KEY for embeddings. The deterministic rule_id references
work without this index; the index only powers supporting-passage retrieval.
"""
from __future__ import annotations

import sys

from app.rag import store
from app.rag.embeddings import EmbeddingUnavailable, embed_documents
from app.rag.knowledge import build_corpus


def build_index() -> int:
    docs = build_corpus()
    print(f"Corpus: {len(docs)} documents "
          f"({sum(d.id.startswith('rule::') for d in docs)} rule, "
          f"{sum(d.id.startswith('pdf::') for d in docs)} passage)")

    try:
        vectors = embed_documents([d.text for d in docs])
    except EmbeddingUnavailable as exc:
        print(f"\n[!] {exc}")
        print("[!] Skipping vector index build. Set GOOGLE_API_KEY and re-run "
              "`python -m app.rag.ingest` to enable hybrid retrieval.")
        return 0

    client = store.get_client()
    store.recreate_collection(client)
    store.upsert(client, docs, vectors)
    count = client.count(store.COLLECTION).count
    print(f"Indexed {count} vectors into Qdrant collection '{store.COLLECTION}'.")
    return count


if __name__ == "__main__":
    n = build_index()
    sys.exit(0 if n >= 0 else 1)
