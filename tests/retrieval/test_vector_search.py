from unittest.mock import Mock

from backend.services.retrieval.vector_search import vector_search
from tests import ScriptureFixture


class VectorTests(ScriptureFixture):
    def test_one_embedding_for_all_filters(self):
        encoder = Mock()
        encoder.embed_query.return_value = [1., 0.]
        groups = vector_search(self.scripture_index(), encoder, "kindness", ["gita", "bible"])
        encoder.embed_query.assert_called_once_with("kindness")
        self.assertEqual([len(hits) for _, hits in groups], [2, 3])
        for scope, hits in groups:
            self.assertEqual({hit.payload["corpus"] for hit in hits}, {scope})
