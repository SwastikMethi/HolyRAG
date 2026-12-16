import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from backend.services.ingestion.data_ingestion_service import index_passages


class IngestionTests(unittest.TestCase):
    def test_unchanged_payloads_skip_embedding(self):
        encoder = Mock()
        encoder.embed_documents.return_value = [[1., 2.]]
        rows = {"00000000-0000-0000-0000-000000000001": {"text": "passage"}}
        with tempfile.TemporaryDirectory() as tmp:
            for _ in range(2):
                index_passages(rows, embeddings=encoder, path=Path(tmp), size=2)
            encoder.embed_documents.assert_called_once_with(["passage"])

    def test_invalid_vector_dimensions_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            encoder = Mock()
            encoder.embed_documents.return_value = [[1.]]
            with self.assertRaisesRegex(ValueError, "dimensions"):
                index_passages({1: {"text": "verse"}}, embeddings=encoder, path=Path(tmp), size=2)
