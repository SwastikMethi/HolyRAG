import json
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from backend import api, config
from backend.services.retrieval.bm25_search import BM25Index
from backend.services.retrieval import reranker_service
from tests import ScriptureFixture


class ChatApiTests(ScriptureFixture):
    def test_streams_both_answers_and_evidence(self):
        db = self.scripture_index()
        encoder = Mock()
        encoder.embed_query.return_value = [1., 0.]
        model = RunnableLambda(lambda messages: AIMessage(content="Answer [1]"))
        resources = (db, encoder, model, {})
        ranker = Mock()
        ranker.predict.side_effect = lambda pairs, **kwargs: [1.] * len(pairs)
        with (patch.object(api, "get_resources", return_value=(resources, BM25Index(db))),
              patch.object(reranker_service, "load_reranker", return_value=ranker),
              TestClient(api.app) as client):
            response = client.post("/api/chat", json={"question": "What is rescue in the Bible?"})
            events = list(map(json.loads, response.text.splitlines()))
            self.assertEqual(events[-1]["type"], "answer")
            self.assertEqual([e["method"] for e in events if e["type"] == "result"], ["semantic", "hybrid"])
            for branch in events[-1]["results"].values():
                self.assertTrue(branch["citations"])
                self.assertTrue(branch["evidence"][0]["minilm_rank"])
                self.assertEqual(set(branch["seconds"]), {"generation", "retrieval"})
            encoder.embed_query.assert_called_once()

    def test_model_settings_are_independent_of_reports(self):
        with patch.object(config, "setting", side_effect=lambda _, default: default):
            self.assertEqual(config.models(), ("snowflake", "glm_4_7_flash"))
            self.assertEqual(config.models(chat_model=config.LOCAL)[1], config.LOCAL)
            for options in ({"encoder": "invalid"}, {"chat_model": "unknown"}):
                with self.assertRaises(ValueError):
                    config.models(**options)
