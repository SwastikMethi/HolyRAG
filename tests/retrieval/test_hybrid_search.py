from types import SimpleNamespace
from unittest.mock import Mock, patch

from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from backend.services.chat_service import compare_turn
from backend.services.retrieval.hybrid_search import fuse_hits
from tests import ScriptureFixture


class HybridRetrievalTests(ScriptureFixture):
    def setUp(self):
        self.client = self.scripture_index()
        self.embeddings = Mock()
        self.embeddings.embed_query.return_value = [1.0, 0.0]

    def test_fusion_keeps_original_rank_provenance(self):
        first, second, third = (SimpleNamespace(id=i, payload={}) for i in range(3))
        results = fuse_hits([first, second], [third, second], 3)
        self.assertEqual([hit.point_id for hit in results], ["1", "0", "2"])
        self.assertEqual([(r.qdrant_rank, r.bm25_rank, r.fused_rank) for r in results],
                         [(2, 2, 1), (1, None, 2), (None, 1, 3)])

    def test_comparison_streams_two_independent_answers(self):
        model = Mock(side_effect=[AIMessage(content="Semantic answer. [1]"),
                                  AIMessage(content="Hybrid answer. [1]")])
        events = []
        with patch.object(self.client, "query_points", wraps=self.client.query_points) as query:
            result = compare_turn("Where does the Bible discuss rescue?", [], self.client,
                                  self.embeddings, RunnableLambda(model), {},
                                  score=lambda pairs: [0] * len(pairs), emit=events.append)
        self.embeddings.embed_query.assert_called_once()
        query.assert_called_once()
        self.assertEqual(result["mode"], "comparison")
        self.assertEqual([event["method"] for event in events if event["type"] == "result"],
                         ["semantic", "hybrid"])
        self.assertEqual(result["results"]["semantic"]["answer"], "Semantic answer. [1]")
        self.assertEqual(result["results"]["hybrid"]["answer"], "Hybrid answer. [1]")
        for method, branch in result["results"].items():
            first = next(row for row in branch["evidence"] if row["llama_position"] == 1)
            self.assertEqual(branch["citations"][0]["reference"], first["reference"], method)
        self.assertTrue(any(r["bm25_rank"] for r in result["results"]["hybrid"]["evidence"]))

    def test_exact_comparison_route_returns_one_lookup(self):
        bm25 = Mock()
        model = Mock(return_value=AIMessage(content="Correct commanders. [1]"))
        result = compare_turn("Gita 1:7", [], self.client, self.embeddings,
                              RunnableLambda(model), {}, bm25=bm25, score=Mock())
        self.assertEqual(result["mode"], "exact")
        self.assertEqual(result["citations"][0]["reference"], "Gita 1:7 (Purohit)")
        self.assertEqual(result["evidence"][0]["verse_numbers"], [7])
        self.embeddings.embed_query.assert_not_called()
        bm25.search.assert_not_called()
        model.assert_called_once()

    def test_each_one_reuses_the_prior_scripture_scope(self):
        model = Mock()
        history = [("human", "Compare the Gita, Quran, and Bible on opponents."),
                   ("ai", "They describe different ways to treat opponents.")]
        result = compare_turn("Can you point to a passage in each one about enemies?", history,
                              self.client, self.embeddings, RunnableLambda(model), {},
                              score=lambda pairs: [0] * len(pairs), generate=False)
        self.assertEqual(result["mode"], "comparison")
        for branch in result["results"].values():
            self.assertEqual({row["corpus"] for row in branch["evidence"]}, {"gita", "quran", "bible"})
        model.assert_not_called()
