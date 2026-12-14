"""Keep each text encoder paired with its own local collection."""
import hashlib
import json
import math
import time
from pathlib import Path

import httpx
from langchain_core.embeddings import Embeddings

from . import llm
from .ingestion import COLLECTION, DATA, EMBED_MODEL, INDEX, QDRANT, QUERY_PREFIX, index_passages, write_bytes

MODELS = {"snowflake": EMBED_MODEL, "qwen3": "@cf/qwen/qwen3-embedding-0.6b", "bge_m3": "@cf/baai/bge-m3"}
INSTRUCTION = "Retrieve scripture passages addressing the meaning of the user's question."


# Resolve the configured embedding index.
def directory(name):
    if name not in MODELS:
        raise ValueError("Unknown EMBEDDING_MODEL. Check backend/.env.")
    return QDRANT if name == "snowflake" else DATA / ("qdrant_" + name)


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
    # Keep embedding configuration per instance.
    def __init__(self, name, size=None):
        self.name = name
        self.model = MODELS[name]
        self.size = size
        self.client = None
        self.seconds = 0
        self.tokens = 0

    # Embed one verified text batch.
    def encode(self, texts, query=False):
        if self.name == "snowflake":
            from langchain_ollama import OllamaEmbeddings
            if self.client is None:
                self.client = OllamaEmbeddings(model=EMBED_MODEL)
            vectors = self.client.embed_documents([QUERY_PREFIX + texts[0]] if query else texts)
        else:
            base, key = llm.connection("cloudflare")
            if self.client is None:
                self.client = httpx.Client(timeout=90)
            body = {"text": texts}
            if self.name == "qwen3":
                body = {"queries": texts, "instruction": INSTRUCTION} if query else {"documents": texts}
            url = base + "/run/" + self.model
            response = llm.request("cloudflare", lambda: self.client.post(
                url, headers={"Authorization": "Bearer " + key}, json=body).raise_for_status())
            result = response.json().get("result", {})
            vectors = result.get("data")
            usage = result.get("usage") or {}
            tokens = usage.get("prompt_tokens", usage.get("total_tokens"))
            self.tokens += tokens or 0
            llm.record(provider="cloudflare", embedding=self.name, tokens=tokens, texts=len(texts))
        self.size = validate(vectors, len(texts), self.size)
        return vectors

    # Preserve document order during indexing.
    def embed_documents(self, texts):
        return self.encode(texts)

    # Time query embedding independently from search.
    def embed_query(self, text):
        start = time.perf_counter()
        vector = self.encode([text], query=True)[0]
        self.seconds = time.perf_counter() - start
        return vector

    # Close hosted connections after each run.
    def close(self):
        if isinstance(self.client, httpx.Client):
            self.client.close()


# Read original chunks without re-tokenizing.
def payloads(client):
    rows, offset = {}, None
    while True:
        points, offset = client.scroll(COLLECTION, limit=256, offset=offset, with_vectors=False, with_payload=True)
        rows.update({str(p.id): p.payload for p in points})
        if offset is None:
            return rows


# Hash identifiers and complete citation payloads.
def fingerprint(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


# Bind each index to its encoder.
def identity(name):
    return {"name": name, "model": MODELS[name], "collection": COLLECTION,
            "format": INSTRUCTION if name == "qwen3" else "text",
            "index_sha256": hashlib.sha256(INDEX.read_bytes()).hexdigest()}


# Reject incorrect or incomplete index bindings.
def verify(name, path, client):
    path = Path(path)
    size = client.get_collection(COLLECTION).config.params.vectors.size
    if name == "snowflake":
        if (path / "embedding.json").exists() or size != 1024:
            raise ValueError("Expected the original Snowflake index.")
    else:
        metadata = json.loads((path / "embedding.json").read_text(encoding="utf8"))
        expected = {**identity(name), "complete": True, "size": size}
        if any(metadata.get(k) != v for k, v in expected.items()) or metadata["payload_sha256"] != fingerprint(payloads(client)):
            raise ValueError("The embedding index is incomplete or mismatched.")
    return Encoder(name, size)


# Resume only matching isolated index builds.
def build(name):
    from qdrant_client import QdrantClient
    if name == "snowflake":
        return
    target = directory(name)
    meta = target / "embedding.json"
    source = QdrantClient(path=str(QDRANT))
    try:
        rows = payloads(source)
    finally:
        source.close()
    if len(rows) != sum(json.loads(INDEX.read_bytes())["counts"].values()):
        raise ValueError("Incomplete source index.")
    expected = {**identity(name), "payload_sha256": fingerprint(rows), "count": len(rows)}
    state = json.loads(meta.read_bytes()) if meta.exists() else {}
    if target.exists() and any(state.get(k) != v for k, v in expected.items()):
        raise ValueError("Existing embedding directory has a different configuration.")
    if state.get("complete"):
        return
    encoder = Encoder(name, state.get("size"))
    start = time.monotonic()
    try:
        if not state:
            encoder.embed_documents([next(iter(rows.values()))["text"]])
            state = {**expected, "complete": False, "size": encoder.size}
            write_bytes(meta, json.dumps(state).encode())
        index_passages(rows, embeddings=encoder, path=target, size=encoder.size)
        client = QdrantClient(path=str(target))
        try:
            if fingerprint(payloads(client)) != state["payload_sha256"]:
                raise ValueError("Citation payloads differ from the source.")
        finally:
            client.close()
        state["complete"] = True
    finally:
        encoder.close()
        if state:
            state["build_seconds"] = state.get("build_seconds", 0) + time.monotonic() - start
            state["reported_tokens"] = (state.get("reported_tokens") or 0) + encoder.tokens or None
            write_bytes(meta, json.dumps(state, indent=2).encode())
