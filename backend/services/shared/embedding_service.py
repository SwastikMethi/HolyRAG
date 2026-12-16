"""Snowflake embeddings for documents and queries."""
import math
from langchain_core.embeddings import Embeddings

from backend.config import DIMENSIONS, EMBED_MODEL, QUERY_PREFIX


# Validate every returned embedding vector.
def validate(vectors, count, size=None):
    if not isinstance(vectors, list) or len(vectors) != count:
        raise ValueError("Embedding batch count mismatch.")
    for v in vectors:
        if not isinstance(v, list) or not v or not any(v) or not all(math.isfinite(n) for n in v):
            raise ValueError("Invalid embedding vector.")
        size = size or len(v)
        if len(v) != size:
            raise ValueError("Embedding dimension mismatch.")
    return size


class Encoder(Embeddings):
    name = "snowflake"
    model = EMBED_MODEL

    # Initialize Ollama only when needed.
    def __init__(self):
        self.client = None

    # Preserve document order and dimensions.
    def embed_documents(self, texts):
        if self.client is None:
            from langchain_ollama import OllamaEmbeddings
            self.client = OllamaEmbeddings(model=self.model)
        vectors = self.client.embed_documents(texts)
        validate(vectors, len(texts), DIMENSIONS)
        return vectors

    # Apply Snowflake's retrieval query prefix.
    def embed_query(self, text):
        return self.embed_documents([QUERY_PREFIX + text])[0]
