"""Build or update the embedded Snowflake collection."""
import json
from collections import Counter

from qdrant_client import models

from backend.config import COLLECTION, DIMENSIONS, INDEX, QDRANT, SETTINGS, models as active_models, write_bytes
from ..shared.db_service import open_client, upsert
from ..shared.embedding_service import Encoder
from .chunking_service import load_token_counter, prepare_passages
from .data_processing_service import GITA_RESTORATIONS


# Embed and upsert changed passages.
def index_passages(passages, *, embeddings=None, path=QDRANT, size=DIMENSIONS):
    embeddings = embeddings or Encoder()
    client = open_client(path, create=True, size=size)
    try:
        ids = list(passages)
        for start in range(0, len(ids), 32):
            batch = ids[start:start + 32]
            stored = {str(point.id): point.payload for point in
                      client.retrieve(COLLECTION, ids=batch, with_payload=True)}
            pending = [point_id for point_id in batch
                       if stored.get(point_id) != passages[point_id]]
            if not pending:
                continue
            vectors = embeddings.embed_documents([passages[point_id]["text"] for point_id in pending])
            if len(vectors) != len(pending) or any(len(vector) != size for vector in vectors):
                raise ValueError("Unexpected embedding dimensions.")
            upsert(client, passages, pending, vectors)
            print(f"Indexed through {start + len(batch):,}/{len(ids):,} passages.", flush=True)
        # Retire chunks shifted by restorations.
        if path == QDRANT and client.count(COLLECTION, exact=True).count > len(passages):
            chapters = sorted({chapter for chapter, _ in GITA_RESTORATIONS})
            scope = models.Filter(must=[
                models.FieldCondition(key="corpus", match=models.MatchValue(value="gita")),
                models.FieldCondition(key="chapter", match=models.MatchAny(any=chapters)),
                models.FieldCondition(key="source_url", match=models.MatchValue(value=SETTINGS["gita"][3])),
            ])
            previous, _ = client.scroll(COLLECTION, scroll_filter=scope, limit=100, with_payload=False)
            stale = [point.id for point in previous if str(point.id) not in passages]
            if stale:
                client.delete(COLLECTION, points_selector=models.PointIdsList(points=stale), wait=True)
                print(f"Retired {len(stale)} superseded Gita passages.")
        if client.count(COLLECTION, exact=True).count != len(passages):
            raise RuntimeError("Qdrant passage count differs from the source data.")
    finally:
        client.close()


# Build the local scripture index.
def main():
    active_models()
    passages = prepare_passages(load_token_counter())
    index_passages(passages)
    counts = Counter(payload["corpus"] for payload in passages.values())
    books = {payload["book_name"]: payload["book"] for payload in passages.values()
             if payload["corpus"] == "bible"}
    write_bytes(INDEX, json.dumps({"counts": counts, "books": books}).encode("utf-8"))
    print(f"Ready: {sum(counts.values()):,} passages in local Qdrant at {QDRANT}.")


if __name__ == "__main__":
    try:
        main()
    except ImportError as error:
        raise SystemExit(f"Install requirements first: python -m pip install -r backend/requirements.txt\n{error}")
    except Exception as error:
        raise SystemExit(f"Ingestion failed: {error}") from error
