from tests import ScriptureFixture
from backend.services.chat_service import answer_turn


class QueryRephraseTests(ScriptureFixture):
    def test_thematic_question_does_not_add_verse_references(self):
        from langchain_core.messages import AIMessage
        from langchain_core.runnables import RunnableLambda
        from unittest.mock import Mock

        embeddings = Mock()
        embeddings.embed_query.return_value = [1.0, 0.0]
        model = Mock(side_effect=[AIMessage(content="Compare Gita 1:7 and Quran 2:2"),
                                  AIMessage(content="A cited comparison. [1] [3]")])
        question = "Compare what the Gita and Quran say about self-control."
        result = answer_turn(question, [("human", "What does Gita 1:7 mean?")],
                             self.scripture_index(), embeddings, RunnableLambda(model), {},
                             score=lambda pairs: [0] * len(pairs))
        self.assertEqual(result["mode"], "semantic")
        self.assertTrue(embeddings.embed_query.call_args.args[0].endswith(question))
        self.assertEqual([c["number"] for c in result["citations"]], [1, 3])

    def test_collective_comparison_after_gita_turn(self):
        from langchain_core.messages import AIMessage
        from langchain_core.runnables import RunnableLambda
        from unittest.mock import Mock

        embeddings = Mock()
        embeddings.embed_query.return_value = [1.0, 0.0]
        model = Mock(return_value=AIMessage(content="A comparison. [1] [3] [5]"))
        question = "What does these literature have in common"
        history = [("human", "Explain Gita 1:7"), ("ai", "Gita 1:7 (Purohit)")]
        result = answer_turn(question, history, self.scripture_index(), embeddings,
                             RunnableLambda(model), {}, score=lambda pairs: [0] * len(pairs))
        selected = [row for row in result["evidence"] if row["llama_position"] is not None]
        self.assertEqual([r["corpus"] for r in selected],
                         ["gita", "gita", "quran", "quran", "bible", "bible"])
        self.assertEqual([c["number"] for c in result["citations"]], [1, 3, 5])
        model.assert_called_once()
        prompt = model.call_args.args[0].to_messages()[-1].content
        self.assertIn("Bhagavad Gita, the Quran, and the Bible", prompt)
        self.assertNotIn("(Purohit)", prompt)
        self.assertTrue(result["citations"][0]["reference"].endswith("(Purohit)"))
