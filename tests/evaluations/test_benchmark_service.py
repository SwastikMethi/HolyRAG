import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import api
from evals import evaluate, metrics
from evals.benchmark_service import BenchmarkRuns


class BenchmarkApiTests(unittest.TestCase):
    # Use isolated local report files.
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name) / "legacy.json"
        self.verse = {"corpus": "gita", "book": "Gita", "chapter": 1, "verses": [7]}
        self.cases = [{"id": name, "category": category, "question": name,
                       "targets": ["gita"], "expected_facts": ["A fact"], "gold": [[self.verse]]}
                      for name, category in [("first", "theme"), ("second", "theme"), ("lookup", "exact")]]

    # Wait for a persisted job status.
    def wait_for_status(self, client, run_id, status):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            data = client.get(f"/api/evals/{run_id}").json()
            if data["status"] == status:
                return data
            time.sleep(0.02)
        self.fail(f"Expected {status}, received {data}")

    # Return results with one real rank.
    def turn(self, question, *, generate):
        row = {"corpus": "gita", "book": "Gita", "chapter": 1, "verse_numbers": [7],
               "point_id": "verse-point", "llama_position": 1, "reference": "Gita 1:7", "text": "A fact",
               "qdrant_rank": 1, "fused_rank": 1, "minilm_rank": 1}
        result = {"answer": "A fact [1]" if generate else "", "citations": [{"number": 1}] if generate else [],
                  "evidence": [row], "seconds": {"generation": 3 if generate else 0, "retrieval": 1}}
        if question == "lookup":
            self.assertFalse(generate)
            return {**result, "mode": "exact"}
        return {"mode": "comparison", "results": {method: result.copy() for method in metrics.METHODS}}

    # Exercise checkpoints through the API.
    def test_stop_resume_retry_and_grade(self):
        entered, release = threading.Event(), threading.Event()
        attempts = []

        # Hold a case during stopping.
        def compare(question, _history, *, generate=True, hybrid_first=False, **_options):
            if question not in {case["id"] for case in self.cases}:
                return self.turn(question, generate=generate)
            attempts.append((question, hybrid_first))
            if question == "first":
                entered.set()
                release.wait(5)
            if question == "second" and attempts.count((question, True)) == 1:
                raise RuntimeError("Temporary local model failure")
            turn = self.turn(question, generate=generate)
            if question == "lookup" and attempts.count((question, False)) == 1:
                turn["evidence"] = []
            return turn

        with (patch.object(api, "OUTPUT", self.output), patch.object(evaluate, "load_cases", return_value=self.cases),
              patch.object(api, "get_resources", return_value=((), None)),
              patch.object(BenchmarkRuns, "_settings", return_value={"chat_model": "Test Llama"}),
              patch.object(evaluate.chat, "compare_turn", side_effect=compare)):
            with TestClient(api.app) as client:
                run_id = client.post("/api/evals", json={}).json()["id"]
                self.assertTrue(entered.wait(5))
                try:
                    self.assertEqual(client.post("/api/evals", json={}).status_code, 409)
                    self.assertEqual(client.post("/api/chat", json={"question": "hello"}).status_code, 409)
                    self.assertEqual(client.post(f"/api/evals/{run_id}/stop").status_code, 202)
                finally:
                    release.set()
                paused = self.wait_for_status(client, run_id, "paused")
                self.assertEqual(paused["summary"]["cases_attempted"], 1)
            with TestClient(api.app) as client:
                self.assertEqual(client.get("/api/evals").json()["runs"][0]["id"], run_id)
                for status in ("completed_with_errors", "completed"):
                    self.assertEqual(client.post("/api/evals", json={"resume_id": run_id}).status_code, 202)
                    report = self.wait_for_status(client, run_id, status)
                    if status == "completed_with_errors":
                        self.assertEqual(report["summary"]["exact_lookup"], {"attempted": 1, "passed": 0})
                self.assertEqual(attempts, [("first", False), ("second", True), ("lookup", False),
                                            ("second", True), ("lookup", False)])
                self.assertEqual(report["summary"]["exact_lookup"], {"attempted": 1, "passed": 1})
                url = f"/api/evals/{run_id}/cases/first"
                detail = client.get(url).json()
                for method in metrics.METHODS:
                    payload = {"method": method, "answer_sha256": detail["reviews"][method]["answer_sha256"],
                               "scores": {key: {"score": 2, "reason": "The evidence supports the answer."}
                                          for key in metrics.RUBRIC}}
                    self.assertEqual(client.put(url, json={**payload, "answer_sha256": "stale"}).status_code, 409)
                    self.assertEqual(client.put(url, json=payload).status_code, 200)
                self.assertEqual(client.get(f"/api/evals/{run_id}").json()["manual"]["paired_reviewed"], 1)

    # Derive legacy precision without rewriting.
    def test_previous_run_is_read_only(self):
        case = self.cases[0]
        turn = self.turn("first", generate=True)
        evaluate.write_json(self.output, {"cases": [case], "results": {case["id"]: {"results": turn["results"]}},
                                          "settings": {"max_output_tokens": 128, "generate": True}})
        previous = self.output.read_bytes()
        with patch.object(api, "OUTPUT", self.output), TestClient(api.app) as client:
            summary = client.get("/api/evals/previous").json()
            self.assertTrue(summary["readonly"])
            stage = summary["summary"]["comparison"]["overall"]["stages"]["after_minilm"]
            self.assertEqual(stage["semantic"]["precision@5"], 1)
            self.assertEqual(client.post("/api/evals", json={"resume_id": "previous"}).status_code, 409)
        self.assertEqual(self.output.read_bytes(), previous)

    # Exclude fallback ranks from comparisons.
    def test_reranker_fallback_can_be_retried(self):
        fixture = self.cases[:1]
        calls = []

        # Fail only the first measured rerank.
        def compare(question, _history, *, generate=True, **_options):
            turn = self.turn(question, generate=generate)
            if question == "first":
                calls.append(question)
                if len(calls) == 1:
                    hybrid = turn["results"]["hybrid"]
                    hybrid["evidence"] = [{**hybrid["evidence"][0], "minilm_rank": None}]
            return turn

        with (patch.object(api, "OUTPUT", self.output), patch.object(evaluate, "load_cases", return_value=fixture),
              patch.object(api, "get_resources", return_value=((), None)),
              patch.object(BenchmarkRuns, "_settings", return_value={"chat_model": "Test Llama"}),
              patch.object(evaluate.chat, "compare_turn", side_effect=compare), TestClient(api.app) as client):
            run_id = client.post("/api/evals", json={}).json()["id"]
            failed = self.wait_for_status(client, run_id, "completed_with_errors")
            self.assertEqual(failed["summary"]["comparison"]["overall"]["paired"], 0)
            self.assertEqual(failed["manual"]["pending"], 0)
            self.assertEqual(client.post("/api/evals", json={"resume_id": run_id}).status_code, 202)
            passed = self.wait_for_status(client, run_id, "completed")
            self.assertEqual(passed["summary"]["comparison"]["overall"]["paired"], 1)
            self.assertEqual(passed["manual"]["pending"], 2)
