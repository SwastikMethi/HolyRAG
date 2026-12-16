"""Manage the embedded scripture collection."""
from pathlib import Path

from qdrant_client import QdrantClient, models

from backend.config import COLLECTION, DIMENSIONS, QDRANT, ConfigurationError

BUILD = "Run python -m backend.services.ingestion.data_ingestion_service."


# Open and verify one embedded collection.
def open_client(path=QDRANT, *, create=False, size=DIMENSIONS, expected=None):
    if (Path(path) / "embedding.json").exists():
        raise ConfigurationError("Expected a Snowflake index.")
    if not create and not Path(path).is_dir():
        raise RuntimeError("Missing scripture index. " + BUILD)
    client = QdrantClient(path=str(path))
    try:
        if not client.collection_exists(COLLECTION):
            if not create:
                raise RuntimeError("Missing Qdrant index. " + BUILD)
            client.create_collection(COLLECTION, vectors_config=models.VectorParams(
                size=size, distance=models.Distance.COSINE))
        vectors = client.get_collection(COLLECTION).config.params.vectors
        if vectors.size != size or vectors.distance != models.Distance.COSINE:
            raise RuntimeError("Incompatible Qdrant index. Check dimensions and distance.")
        if expected is not None and client.count(COLLECTION, exact=True).count != expected:
            raise RuntimeError("Incomplete Qdrant index. " + BUILD)
        return client
    except Exception:
        client.close()
        raise


# Store complete points in one batch.
def upsert(client, passages, ids, vectors):
    points = [models.PointStruct(id=key, vector=vector, payload=passages[key])
              for key, vector in zip(ids, vectors, strict=True)]
    client.upsert(COLLECTION, points=points, wait=True)


# Stream payloads without loading vectors.
def scroll(client):
    offset = None
    while True:
        points, offset = client.scroll(COLLECTION, offset=offset, limit=256,
                                       with_payload=True, with_vectors=False)
        yield from points
        if offset is None:
            return
