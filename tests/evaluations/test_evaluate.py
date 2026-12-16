import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch


from backend.services.shared import llm_service as llm
from evals import evaluate, metrics


def passage(corpus, book, chapter, verses, rank=1):
    return {"corpus": corpus, "book": book, "chapter": chapter, "verse_numbers": verses,
            "qdrant_rank": rank, "minilm_rank": rank, "llama_position": rank}


class EvaluationTests(unittest.TestCase):
    def test_reference_explanation_generates_and_gets_one_review(self):
        case = {"id": "comparison", "category": "comparison", "expected_behavior": "reference_answer",
                "question": "Explain Matt 5:44", "gold": [[{"corpus": "bible", "book": "Matt",
                                                            "chapter": 5, "verses": [44]}]]}
        turn = {"mode": "exact", "answer": "Love your enemies [1]", "citations": [{"number": 1}],
                "evidence": [passage("bible", "Matt", 5, [44])]}
        with patch.object(evaluate.chat, "compare_turn", return_value=turn) as compare:
            row = evaluate.run_case(case, (), None)
        self.assertTrue(compare.call_args.kwargs["generate"])
        self.assertTrue(row["metrics"]["passed"])
        reviews = evaluate.rubric_entries({case["id"]: row}, {})[case["id"]]
        self.assertEqual(set(reviews), {"direct"})
        self.assertEqual(evaluate.summarize([case], {case["id"]: row})["reference_answers"]["matched"], 1)

    def test_loader_accepts_empty_gold_only_for_unanswerable_cases(self):
        args = Namespace(suite=Path("unused.jsonl"), case=[], category=[], limit=None, split="development")
        rows = ('{"id":"a","category":"negative","split":"development","question":"What time is it?",'
                '"expected_behavior":"scope","expected_facts":["Redirect to scripture"],"targets":[],"gold":[]}\n'
                '{"id":"b","category":"negative","split":"holdout","question":"Write a spreadsheet formula",'
                '"expected_behavior":"scope","expected_facts":["Redirect to scripture"],"targets":[],"gold":[]}')
        self.assertEqual([case["id"] for case in evaluate.load_cases(args, text=rows)], ["a"])
        with self.assertRaisesRegex(ValueError, "Invalid fixture case a"):
            evaluate.load_cases(args, text=rows.replace('"scope"', '"correct_premise"', 1))

    def test_run_case_evaluates_exact_lookup_with_generation_disabled(self):
        case = {"category": "exact", "question": "Matt 5:44", "history": [["user", "Earlier"]],
                "gold": [[{"corpus": "bible", "book": "Matt", "chapter": 5, "verses": [44]}]]}
        turn = {"mode": "exact", "evidence": [passage("bible", "Matt", 5, [44])]}
        resources = (object(), object(), object(), object())
        emit = object()
        with patch.object(evaluate.chat, "compare_turn", return_value=turn) as compare:
            row = evaluate.run_case(case, resources, None, emit=emit)
        self.assertTrue(row["metrics"]["passed"])
        self.assertGreaterEqual(row["wall_seconds"], 0)
        compare.assert_called_once_with("Matt 5:44", [("user", "Earlier")], *resources,
                                        bm25=None, generate=False, emit=emit)

    def test_quota_timing(self):
        def turn(*args, emit, **kwargs):
            emit({"phase": "answering", "method": "semantic"})
            llm.record(wait_seconds=1)
            return {"mode": "comparison", "results": {
                m: {"seconds": {"generation": 3., "retrieval": 1.}, "evidence": []}
                for m in metrics.METHODS}}
        case = {"category": "negative", "expected_behavior": "scope", "question": "Weather?"}
        with patch.object(evaluate.chat, "compare_turn", side_effect=turn), patch("time.perf_counter", side_effect=[0, 7]):
            result = evaluate.run_case(case, (), None)
        self.assertEqual(result["wall_seconds"], 6.)
        self.assertEqual(result["results"]["semantic"]["seconds"]["generation"], 2.)
        self.assertEqual(result["results"]["hybrid"]["seconds"]["generation"], 3.)

    def test_frozen_queries_need_no_chat_model(self):
        from unittest.mock import Mock
        from tests import ScriptureFixture
        fixture = ScriptureFixture()
        self.addCleanup(fixture.doCleanups)
        encoder = Mock()
        encoder.embed_query.return_value = [1., 0.]
        with (patch.object(evaluate.chat, "chat_prompts", side_effect=AssertionError),
              patch.object(evaluate.chat, "resolve_query", side_effect=AssertionError)):
            result = evaluate.chat.compare_turn(
                "And that?", [("human", "Earlier")], fixture.scripture_index(), encoder, None, {},
                generate=False, frozen_query=["Rescue", "rescue", ["bible"], False],
                score=lambda pairs: [1.] * len(pairs))
        for branch in result["results"].values():
            self.assertEqual(branch["answer"], "")
            self.assertTrue(branch["evidence"])

    def test_cli_retries_only_failed_frozen_cases(self):
        from unittest.mock import Mock
        from backend import config
        from tests import ScriptureFixture

        fixture = ScriptureFixture()
        self.addCleanup(fixture.doCleanups)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "progress.json"
            suite = root / "cases.jsonl"
            queries = root / "frozen.json"
            storage = root / "collection" / config.COLLECTION / "storage.sqlite"
            storage.parent.mkdir(parents=True)
            storage.touch()
            index = root / "index.json"
            evaluate.write_json(index, {"counts": {"bible": 3}, "books": {}})
            cases = [{"id": key, "question": "Help?", "expected_facts": ["Rescue"],
                      "category": "theme", "targets": ["bible"], "expected_behavior": "answer",
                      "split": "development", "gold": [[{"corpus": "bible", "book": "John",
                                                          "chapter": 3, "verses": [17]}]]}
                     for key in ["one", "two"]]
            suite.write_text("\n".join(map(json.dumps, cases)), encoding="utf8")
            evaluate.write_json(queries, {c["id"]: ["Help?", "rescue", ["bible"], False] for c in cases})
            args = ["--suite", str(suite), "--output", str(output), "--queries", str(queries),
                    "--retrieval-only", "--qdrant-path", str(root)]
            first = fixture.scripture_index()
            second = fixture.scripture_index()
            encoder = Mock()
            encoder.embed_query.return_value = [1., 0.]
            ranker = Mock()
            ranker.predict.side_effect = lambda pairs, **kwargs: [1.] * len(pairs)
            real = evaluate.run_case
            attempts = []

            def run_case(case, *resources, **options):
                attempts.append(case["id"])
                if case["id"] == "two" and len(attempts) == 2:
                    return {"error": "temporary", "wall_seconds": 0.1}
                return real(case, *resources, **options)

            with (patch.object(config, "INDEX", index),
                  patch.object(config, "models", return_value=("snowflake", config.DEFAULT_CHAT)),
                  patch.object(evaluate.chat, "open_client", side_effect=[first, second]),
                  patch.object(evaluate.chat, "Encoder", return_value=encoder),
                  patch.object(llm, "create_chat", side_effect=AssertionError),
                  patch("backend.services.retrieval.reranker_service.load_reranker", return_value=ranker),
                  patch.object(evaluate, "run_case", side_effect=run_case)):
                self.assertEqual(evaluate.cli(args), 1)
                self.assertEqual(evaluate.cli(args + ["--resume"]), 0)
                self.assertEqual(attempts, ["one", "two", "two"])
                self.assertEqual(evaluate.read_json(output)["summary"]["comparison"]["overall"]["paired"], 2)
                evaluate.write_json(queries, {})
                self.assertEqual(evaluate.cli(args + ["--resume"]), 1)
