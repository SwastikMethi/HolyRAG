from tests import ScriptureFixture
from backend.services.chat_service import answer_turn


class AnswerServiceTests(ScriptureFixture):
    def test_comparison_requires_citation_coverage(self):
        from langchain_core.messages import AIMessage
        from langchain_core.runnables import RunnableLambda
        from unittest.mock import Mock

        embeddings = Mock()
        embeddings.embed_query.return_value = [1.0, 0.0]
        model = Mock(return_value=AIMessage(content="Gita-only claim. [1]"))
        result = answer_turn("Compare the Gita and Quran", [], self.scripture_index(), embeddings,
                             RunnableLambda(model), {}, score=lambda pairs: [0] * len(pairs))
        self.assertIn("each requested scripture", result["answer"])
        self.assertEqual(result["citations"], [])
        self.assertEqual({row["corpus"] for row in result["evidence"]}, {"gita", "quran"})

    def test_turn_returns_selected_evidence_and_citations(self):
        from langchain_core.messages import AIMessage
        from langchain_core.runnables import RunnableLambda
        from unittest.mock import Mock

        client = self.scripture_index()
        embeddings = Mock()
        embeddings.embed_query.return_value = [1.0, 0.0]
        events = []
        model = Mock(return_value=AIMessage(content="A cited answer. [2]"))
        result = answer_turn("What does scripture teach?", [], client, embeddings,
                             RunnableLambda(model), {}, score=lambda pairs: list(range(len(pairs))),
                             emit=events.append)
        self.assertEqual(len(result["evidence"]), 7)
        selected = [row for row in result["evidence"] if row["llama_position"] is not None]
        self.assertEqual([r["llama_position"] for r in selected], [1, 2, 3, 4])
        self.assertEqual(selected[0]["qdrant_rank"], 7)
        self.assertEqual([c["reference"] for c in result["citations"]], [selected[1]["reference"]])
        reference = selected[1]["reference"].rsplit(" (", 1)[0]
        self.assertIn(f"[2] {reference}", model.call_args.args[0].to_messages()[-1].content)
        self.assertEqual([e["phase"] for e in events if e["type"] == "status"],
                         ["lookup", "reranking", "answering"])
