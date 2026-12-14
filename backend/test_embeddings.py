import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from qdrant_client import QdrantClient

from backend.services import embeddings as enc
from backend.services.ingestion import index_passages


class EmbeddingTests(unittest.TestCase):
    # Reject malformed or incomplete embedding batches.
    def test_vector_validation(self):
        for rows in ([], [[0., 0.]], [[float("nan"), 1]], [[1., 2., 3.]]):
            with self.assertRaises(ValueError):
                enc.validate(rows, 1, 2)
        self.assertEqual(enc.validate([[1., 2.]], 1), 2)

    # Send model-specific requests without Snowflake prefixes.
    def test_query_format(self):
        calls = []

        # Return a deterministic mock embedding.
        def handler(request):
            calls.append(json.loads(request.content))
            return httpx.Response(200, json={"result": {"data": [[1., 2.]]}})

        with patch.object(enc.llm, "connection", return_value=("https://example.invalid", "dummy")):
            for name in ("qwen3", "bge_m3"):
                encoder = enc.Encoder(name)
                encoder.client = httpx.Client(transport=httpx.MockTransport(handler))
                self.assertEqual(encoder.embed_documents(["passage"]), [[1., 2.]])
                self.assertEqual(encoder.embed_query("mercy"), [1., 2.])
                encoder.close()
        self.assertEqual(calls, [{"documents": ["passage"]}, {"queries": ["mercy"], "instruction": enc.INSTRUCTION},
                                 {"text": ["passage"]}, {"text": ["mercy"]}])

    # Resume indexing without mixing model vectors.
    def test_recovery_and_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "index"
            rows = {"00000000-0000-0000-0000-000000000001": {"text": "passage"}}
            encoder = enc.Encoder("qwen3", 2)
            with patch.object(encoder, "embed_documents", return_value=[[1., 2.]]) as call:
                for _ in range(2):
                    index_passages(rows, embeddings=encoder, path=path, size=2)
                self.assertEqual(call.call_count, 1)
            client = QdrantClient(path=str(path))
            try:
                with patch.object(enc, "INDEX", path / "meta.json"):
                    state = {**enc.identity("qwen3"), "complete": True, "size": 2,
                             "payload_sha256": enc.fingerprint(rows)}
                    (path / "embedding.json").write_text(json.dumps(state))
                    self.assertEqual(enc.verify("qwen3", path, client).size, 2)
                    with self.assertRaises(ValueError):
                        enc.verify("bge_m3", path, client)
                    state["complete"] = False
                    (path / "embedding.json").write_text(json.dumps(state))
                    with self.assertRaises(ValueError):
                        enc.verify("qwen3", path, client)
            finally:
                client.close()
