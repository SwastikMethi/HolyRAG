import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import httpx
from langchain_core.messages import AIMessage

from backend.services.shared import llm_service as llm


class ProviderTests(unittest.TestCase):
    # Keep keys separate across providers.
    def test_endpoint_binding_and_usage(self):
        secrets = {"CLOUDFLARE_API_TOKEN": "worker-token",
                   "CLOUDFLARE_ACCOUNT_ID": "account"}
        with patch.object(llm, "setting", side_effect=secrets.get), patch("langchain_openai.ChatOpenAI") as factory:
            factory.return_value.invoke.return_value = AIMessage(content="Answer [1]", usage_metadata={
                "input_tokens": 10, "output_tokens": 3, "total_tokens": 13})
            for name in llm.MODELS:
                with llm.measure() as events:
                    model = llm.create_chat(name)
                    self.assertEqual(model.invoke("question"), "Answer [1]")
                args = factory.call_args.kwargs
                self.assertEqual(args["api_key"], "worker-token")
                self.assertIn("api.cloudflare.com", args["base_url"])
                self.assertNotIn("token", str(events).replace("_tokens", ""))
                self.assertEqual(events[0]["output_tokens"], 3)

    # Avoid retrying unauthorized API calls.
    def test_redaction(self):
        error = httpx.HTTPStatusError("sensitive", request=Mock(), response=httpx.Response(401))
        send = Mock(side_effect=error)
        with self.assertRaises(llm.ProviderError) as raised:
            llm.request("cloudflare", send)
        self.assertNotIn("sensitive", str(raised.exception))
        send.assert_called_once()

    # Persist provider waits before retrying.
    def test_wait(self):
        response = httpx.Response(429, headers={"retry-after": "2"})
        send = Mock(side_effect=[httpx.HTTPStatusError("limit", request=Mock(), response=response), "done"])
        with tempfile.TemporaryDirectory() as tmp, llm.benchmark_waits(Path(tmp)), patch("time.sleep") as sleep:
            self.assertEqual(llm.request("cloudflare", send), "done")
            self.assertTrue((Path(tmp) / "cloudflare.retry").exists())
            sleep.assert_called_once()
            self.assertGreater(sleep.call_args.args[0], 1)

    def test_missing_cloud_key_does_not_start_llama(self):
        with patch.object(llm, "setting", return_value=""), patch("langchain_ollama.ChatOllama") as local:
            with self.assertRaises(llm.ProviderError):
                llm.create_chat(llm.DEFAULT_CHAT)
            local.assert_not_called()

    def test_local_option_does_not_require_cloud_account(self):
        with patch.object(llm, "connection", side_effect=AssertionError), patch("langchain_ollama.ChatOllama") as local:
            self.assertIs(llm.create_chat(llm.LOCAL), local.return_value)
