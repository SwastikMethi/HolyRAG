import unittest
from unittest.mock import Mock

from backend.config import DIMENSIONS, QUERY_PREFIX
from backend.services.shared import embedding_service as enc


class EmbeddingTests(unittest.TestCase):
    def test_vector_validation(self):
        for rows in ([], [[0., 0.]], [[float("nan"), 1]], [[1., 2., 3.]]):
            with self.assertRaises(ValueError):
                enc.validate(rows, 1, 2)
        self.assertEqual(enc.validate([[1., 2.]], 1), 2)

    def test_only_queries_receive_prefix(self):
        encoder = enc.Encoder()
        encoder.client = Mock()
        embed = encoder.client.embed_documents
        embed.return_value = [[1.] * DIMENSIONS]
        encoder.embed_documents(["passage"])
        embed.assert_called_once_with(["passage"])
        encoder.embed_query("mercy")
        embed.assert_called_with([QUERY_PREFIX + "mercy"])
