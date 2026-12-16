from tests import ScriptureFixture
import io
from contextlib import redirect_stdout
from unittest.mock import patch

from backend.main import chat


class ChatServiceTests(ScriptureFixture):
    def test_semantic_ranks_match_actual_prompt(self):
        from langchain_core.messages import AIMessage
        from langchain_core.runnables import RunnableLambda
        from unittest.mock import Mock

        client = self.scripture_index()
        model = Mock(return_value=AIMessage(content="A cited answer. [1]"))
        embeddings = Mock()
        embeddings.embed_query.return_value = [1.0, 0.0]
        scoring = Mock(side_effect=lambda pairs: [1, 1, 2, 3])
        with patch("builtins.input", side_effect=["Compare the Gita and Quran", "/exit"]), \
                redirect_stdout(io.StringIO()) as output:
            chat(client, embeddings, RunnableLambda(lambda prompt: model(prompt)), {}, score=scoring)
        prompt = model.call_args.args[0].to_messages()[-1].content
        self.assertLess(prompt.index("[1] Gita 1:7"), prompt.index("[2] Gita 16:6"))
        self.assertLess(prompt.index("[3] Quran 2:2"), prompt.index("[4] Quran 2:1"))
        self.assertIn("Gita 1:7–8 (Purohit) | Qdrant #1 | MiniLM #1 | Llama #1", output.getvalue())
        self.assertIn("Quran 2:2 (Pickthall) | Qdrant #2 | MiniLM #1 | Llama #3", output.getvalue())
        self.assertEqual(scoring.call_count, 1)
