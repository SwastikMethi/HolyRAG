import unittest
from unittest.mock import patch

from backend import evaluate, compare_embeddings, eval_report, run_comparison
from backend.services import llm


class ComparisonTests(unittest.TestCase):
    # Separate partial credit from perfect answers.
    def test_correctness_percentages(self):
        for grade, expected in enumerate(("0.0%", "50.0%", "100.0%")):
            cells = eval_report.correctness_cells([grade])
            self.assertEqual(cells[0], expected)
            self.assertEqual(cells[1], "100.0% (1/1)" if grade == 2 else "0.0% (0/1)")
        self.assertEqual(eval_report.correctness_cells([]), ["pending", "pending"])
        grades = [0] * 37 + [1] * 53 + [2] * 47
        self.assertEqual(eval_report.correctness_cells(grades), ["53.6%", "34.3% (47/137)"])

    # Keep incomplete pairs outside both denominators.
    def test_report_grades_and_groups(self):
        # Build independent correctness and support grades.
        def review(correctness, support):
            return {"scores": {"correctness": {"score": correctness}, "citation_support": {"score": support}}}

        reviews = {
            "a": {"semantic": review(0, 2), "hybrid": review(1, 1)},
            "b": {"semantic": review(1, 1), "hybrid": review(2, 0)},
            "c": {"semantic": review(2, 2), "hybrid": review(2, None)},
        }
        branch = {"seconds": {"retrieval": 1, "generation": 2},
                  "metrics": {"after_minilm": None, "llama_context": {"precision_all": .4, "recall_all": .8}}}
        row = {"expected_behavior": "answer", "wall_seconds": 5,
               "results": {method: branch for method in evaluate.METHODS}}
        report = {
            "settings": {"suite_sha256": "test"},
            "cases": [{"id": "a", "category": "theme", "targets": ["gita"]},
                      {"id": "b", "category": "comparison", "targets": ["gita", "quran"]},
                      {"id": "c", "category": "followup", "targets": ["bible"]}],
            "results": {key: row for key in reviews},
            "summary": {"cases_with_errors": 0, "exact_lookup": {"passed": 0, "attempted": 0},
                        "reference_answers": {"matched": 0, "attempted": 0},
                        "comparison": {"by_category": {"followup": {"paired": 1}}}},
        }
        with (patch.object(evaluate, "read_json", return_value=report),
              patch.object(eval_report, "reviewed", return_value=(reviews, {"pending": 1})),
              patch.object(evaluate, "write_json") as write):
            scores, text = eval_report.compare({"model": "path"}, "holdout")
        main, groups = text.split("### Holdout by question type and scripture")
        self.assertIn("| model | semantic | 25.0% | 0.0% (0/2) | 1.50 |", main)
        self.assertIn("| model | hybrid | 75.0% | 50.0% (1/2) | 0.50 |", main)
        self.assertIn("Citation support (0–2)", main)
        self.assertIn("#### Gita (2 pairs)", groups)
        self.assertIn("#### Quran (1 pair)", groups)
        self.assertEqual(groups.count("| model | hybrid | 100.0% | 100.0% (1/1) | 0.00 |"), 2)
        for method in evaluate.METHODS:
            self.assertIn(f"| model | {method} | pending | pending | pending |", groups.split("#### Bible")[1])
        self.assertEqual(scores["model"]["reviewed"], 2)
        self.assertEqual(scores["model"]["quality"], 1.0)
        saved = write.call_args.args[1]["scores"]["model"]
        self.assertEqual(saved["methods"]["hybrid"]["correctness"], 1.5)

    # Keep the best encoder including Snowflake.
    def test_rank(self):
        def report(p, r, latency):
            branch = {"metrics": {"llama_context": {"precision_all": p, "recall_all": r}},
                      "seconds": {"retrieval": latency, "generation": 0}}
            row = {"expected_behavior": "answer", "trace": {"embedding": .1},
                   "results": {"semantic": branch, "hybrid": branch}}
            return {"results": {"test": row, "exact": {"expected_behavior": "lookup"}}}

        local = report(.4, .8, 2)
        cloud = report(.7, .2, 1)
        self.assertEqual(compare_embeddings.rank({"snowflake": local, "bge": cloud})["winner"], "snowflake")
        equal = report(.4, .8, 1)
        self.assertEqual(compare_embeddings.rank({"snowflake": local, "qwen": equal})["winner"], "qwen")

    # Exclude incomplete and slow candidates.
    def test_selection(self):
        score = dict(reviewed=3, pairs=3, pending=0, errors=0, median=6, quality=1.5, unsupported=1)
        other = dict(score, median=9, unsupported=0)
        self.assertEqual(eval_report.select({"a": score, "b": other}), "b")
        self.assertEqual(eval_report.select({"a": score, "b": dict(other, median=10)}), "a")
        self.assertIsNone(eval_report.select({"a": score, "b": dict(other, pending=1)}))
        self.assertIsNone(eval_report.select({"a": dict(score, median=11)}))

    # Include wait time only in quota totals.
    def test_quota_timing(self):
        def turn(*args, emit, **kwargs):
            emit({"phase": "answering", "method": "semantic"})
            llm.record(wait_seconds=1)
            return {"mode": "comparison", "results": {
                m: {"seconds": {"generation": 3., "retrieval": 1.}, "evidence": []}
                for m in evaluate.METHODS}}
        case = {"category": "negative", "expected_behavior": "scope", "question": "Weather?"}
        with patch.object(evaluate.chat, "compare_turn", side_effect=turn), patch("time.perf_counter", side_effect=[0, 7]):
            result = evaluate.run_case(case, (), None)
        self.assertEqual(result["wall_seconds"], 6.)
        self.assertEqual(result["results"]["semantic"]["seconds"]["generation"], 2.)
        self.assertEqual(result["results"]["hybrid"]["seconds"]["generation"], 3.)

    # Retry partial reports using existing checkpoints.
    def test_resume(self):
        with (patch.object(run_comparison.ev, "cli", side_effect=[1, 0]) as cli,
              patch("pathlib.Path.exists", return_value=True), patch("time.sleep"),
              patch.object(run_comparison.ev, "read_json", return_value={"results": list(range(50))})):
            run_comparison.generate("gemma_4_26b", "snowflake", "development")
        self.assertIn("--resume", cli.call_args.args[0])
