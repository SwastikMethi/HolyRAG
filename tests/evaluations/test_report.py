import unittest
from unittest.mock import patch


from backend.services.shared import llm_service as llm
from evals import evaluate, metrics, report as eval_report


class ReportTests(unittest.TestCase):
    def test_usage_resolves_configured_model(self):
        report = {
            "settings": {"chat_model": llm.MODELS["glm_4_7_flash"][1]},
            "results": {"example": {"usage": [
                {"model": "glm_4_7_flash", "input_tokens": 900, "output_tokens": 100},
            ]}},
        }
        usage = eval_report.usage(report, "Run 3")
        self.assertEqual(usage["calls"], 1)
        self.assertEqual((usage["input_tokens"], usage["output_tokens"]), (900, 100))
        self.assertGreater(usage["list_price_usd"], 0)

    def test_correctness_percentages(self):
        for grade, expected in enumerate(("0.0%", "50.0%", "100.0%")):
            cells = eval_report.correctness_cells([grade])
            self.assertEqual(cells[0], expected)
            self.assertEqual(cells[1], "100.0% (1/1)" if grade == 2 else "0.0% (0/1)")
        self.assertEqual(eval_report.correctness_cells([]), ["pending", "pending"])
        grades = [0] * 37 + [1] * 53 + [2] * 47
        self.assertEqual(eval_report.correctness_cells(grades), ["53.6%", "34.3% (47/137)"])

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
               "results": {method: branch for method in metrics.METHODS}}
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
        for method in metrics.METHODS:
            self.assertIn(f"| model | {method} | pending | pending | pending |", groups.split("#### Bible")[1])
        self.assertEqual(scores["model"]["reviewed"], 2)
        self.assertEqual(scores["model"]["quality"], 1.0)
        saved = write.call_args.args[1]["scores"]["model"]
        self.assertEqual(saved["methods"]["hybrid"]["correctness"], 1.5)

    def test_legacy_precision_recomputed_without_overwriting(self):
        from pathlib import Path
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "legacy.json"
            verse = {"corpus": "gita", "book": "Gita", "chapter": 1}
            case = {"id": "a", "category": "theme", "targets": ["gita"],
                    "gold": [[{**verse, "verses": [7]}]]}
            evidence = {**verse, "verse_numbers": [7], "llama_position": 1,
                        "qdrant_rank": 1, "minilm_rank": 1, "fused_rank": 1}
            branch = {"metrics": {}, "evidence": [evidence],
                      "seconds": {"generation": 0, "retrieval": 1}}
            row = {"wall_seconds": 1, "results": {m: branch for m in metrics.METHODS}}
            evaluate.write_json(path, {"settings": {"generate": False, "suite_sha256": "same"},
                                       "cases": [case], "results": {"a": row}})
            before = path.read_bytes()
            scores, text = eval_report.compare({"old": path}, "smoke", output_dir=root)
            self.assertEqual(scores["old"]["methods"]["hybrid"]["precision@5"], 1)
            self.assertEqual(scores["old"]["methods"]["semantic"]["f1"], 1)
            self.assertIn("Hit@5", text)
            self.assertEqual(path.read_bytes(), before)
