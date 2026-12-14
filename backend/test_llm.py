import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import httpx
from langchain_core.messages import AIMessage

from backend.services import llm


class ProviderTests(unittest.TestCase):
    # Keep keys separate across providers.
    def test_endpoint_binding_and_usage(self):
        secrets = {"GROQ_API_KEY": "groq-token", "CLOUDFLARE_API_TOKEN": "worker-token",
                   "CLOUDFLARE_ACCOUNT_ID": "account"}
        with patch.object(llm, "setting", side_effect=secrets.get), patch("langchain_openai.ChatOpenAI") as factory:
            factory.return_value.invoke.return_value = AIMessage(content="Answer [1]", usage_metadata={
                "input_tokens": 10, "output_tokens": 3, "total_tokens": 13})
            for name in llm.MODELS:
                groq = name == "gpt_oss_120b"
                with llm.measure() as events:
                    model = llm.create_chat(name)
                    self.assertEqual(model.invoke("question"), "Answer [1]")
                args = factory.call_args.kwargs
                self.assertEqual(args["api_key"], "groq-token" if groq else "worker-token")
                self.assertEqual("api.groq.com" in args["base_url"], groq)
                self.assertNotIn("token", str(events).replace("_tokens", ""))
                self.assertEqual(events[0]["output_tokens"], 3)

    # Avoid retrying unauthorized API calls.
    def test_redaction(self):
        error = httpx.HTTPStatusError("sensitive", request=Mock(), response=httpx.Response(401))
        send = Mock(side_effect=error)
        with self.assertRaises(llm.ProviderError) as raised:
            llm.request("groq", send)
        self.assertNotIn("sensitive", str(raised.exception))
        send.assert_called_once()

    # Persist provider waits before retrying.
    def test_wait(self):
        response = httpx.Response(429, headers={"retry-after": "2"})
        send = Mock(side_effect=[httpx.HTTPStatusError("limit", request=Mock(), response=response), "done"])
        with tempfile.TemporaryDirectory() as tmp, llm.benchmark_waits(Path(tmp)), patch("time.sleep") as sleep:
            self.assertEqual(llm.request("groq", send), "done")
            self.assertTrue((Path(tmp) / "groq.retry").exists())
            sleep.assert_called_once()
            self.assertGreater(sleep.call_args.args[0], 1)
