import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

from backend import evaluate


def passage(corpus, book, chapter, verses, rank=1):
    return {"corpus": corpus, "book": book, "chapter": chapter, "verse_numbers": verses,
            "qdrant_rank": rank, "minilm_rank": rank, "llama_position": rank}


class EvaluationTests(unittest.TestCase):
    def test_negative_cases_do_not_enter_retrieval_averages(self):
        case = {"id": "scope", "category": "negative", "expected_behavior": "scope",
                "question": "How do I convert miles to kilometers?", "targets": [], "gold": []}
        turn = {"mode": "comparison", "results": {method: {"answer": "This app covers scripture.",
                 "citations": [], "evidence": []} for method in evaluate.METHODS}}
        row = evaluate.evaluate_case(case, turn, True)
        summary = evaluate.summarize([case], {case["id"]: row})
        self.assertEqual(summary["comparison"]["overall"]["attempted"], 0)
        self.assertEqual(summary["behavior_checks"]["scope"]["completed"], 1)
        review = evaluate.rubric_entries({case["id"]: row}, {})[case["id"]]["semantic"]
        self.assertEqual(set(review["scores"]), {"correctness"})
        self.assertIsNone(review["outcome"])
        review["scores"]["correctness"] = {"score": 2, "reason": "Redirected without a factual claim."}
        review["outcome"] = "scope"
        manual = evaluate.manual_summary({case["id"]: {"semantic": review}})
        self.assertEqual(manual["behavior_checks"]["scope"]["semantic"]["outcomes"], {"scope": 1})
        self.assertEqual(manual["methods"]["semantic"]["reviewed"], 0)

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

    def test_unexpected_routing_is_an_eval_miss(self):
        case = {"id": "follow", "category": "followup", "expected_behavior": "answer"}
        turn = {"mode": "exact", "answer": "A verse.", "citations": [], "evidence": []}
        row = evaluate.evaluate_case(case, turn, True)
        self.assertTrue(evaluate.completed(row))
        self.assertFalse(row["route_matches"])
        summary = evaluate.summarize([case], {case["id"]: row})
        self.assertEqual(summary["route_mismatches"], 1)
        self.assertEqual(summary["comparison"]["overall"]["paired"], 0)

    def test_loader_accepts_empty_gold_only_for_unanswerable_cases(self):
        args = Namespace(suite=Path("unused.jsonl"), case=[], category=[], limit=None, split="development")
        rows = ('{"id":"a","category":"negative","split":"development","question":"What time is it?",'
                '"expected_behavior":"scope","expected_facts":["Redirect to scripture"],"targets":[],"gold":[]}\n'
                '{"id":"b","category":"negative","split":"holdout","question":"Write a spreadsheet formula",'
                '"expected_behavior":"scope","expected_facts":["Redirect to scripture"],"targets":[],"gold":[]}')
        self.assertEqual([case["id"] for case in evaluate.load_cases(args, text=rows)], ["a"])
        with self.assertRaisesRegex(ValueError, "Invalid fixture case a"):
            evaluate.load_cases(args, text=rows.replace('"scope"', '"correct_premise"', 1))

    def test_gold_groups_use_verse_union_and_credit_alternatives_once(self):
        case = {
            "targets": ["bible", "quran"],
            "gold": [
                [{"corpus": "bible", "book": "Matt", "chapter": 5, "verses": [44, 45]},
                 {"corpus": "bible", "book": "Luke", "chapter": 6, "verses": [27]}],
                [{"corpus": "quran", "book": "quran", "chapter": 41, "verses": [34]}],
            ],
        }
        candidates = [passage("bible", "Matt", 5, [43, 44]),
                      passage("bible", "Matt", 6, [45]),
                      passage("bible", "Matt", 5, [45], 3),
                      passage("bible", "Luke", 6, [27], 4),
                      passage("quran", "quran", 41, [34], 5)]
        scores = evaluate.stage_metrics(case, candidates, "qdrant_rank", (1, 3, 5))
        self.assertEqual(scores["recall@1"], 0)
        self.assertEqual(scores["recall@3"], 0.5)
        self.assertEqual(scores["recall@5"], 1)
        self.assertAlmostEqual(scores["reciprocal_rank"], 1 / 3)
        self.assertEqual(scores["target_corpus_coverage@3"], 0.5)

    def test_scoped_ranks_count_each_scope_at_the_same_cutoff(self):
        case = {
            "targets": ["bible", "gita"],
            "gold": [[{"corpus": "bible", "book": "Matt", "chapter": 5, "verses": [44]}],
                     [{"corpus": "gita", "book": "gita", "chapter": 2, "verses": [47]}]],
        }
        rows = [passage("bible", "Matt", 5, [44]), passage("gita", "gita", 2, [47])]
        self.assertEqual(evaluate.stage_metrics(case, rows, "minilm_rank", (1,))["recall@1"], 1)

    def test_precision_counts_unique_points_with_gold_overlap_at_each_cutoff(self):
        case = {
            "targets": ["bible", "gita"],
            "gold": [[{"corpus": "bible", "book": "Matt", "chapter": 5, "verses": [44, 45]},
                      {"corpus": "bible", "book": "Luke", "chapter": 6, "verses": [27]}],
                     [{"corpus": "gita", "book": "gita", "chapter": 2, "verses": [47]}]],
        }
        rows = [
            dict(passage("bible", "Matt", 5, [43, 44]), point_id="partial"),
            dict(passage("gita", "gita", 2, [46]), point_id="miss"),
            dict(passage("gita", "gita", 2, [46], 2), point_id="miss"),
            dict(passage("bible", "Matt", 5, [43, 44], 3), point_id="different-chunk"),
            dict(passage("bible", "Luke", 6, [27], 4), point_id="alternative"),
            dict(passage("gita", "gita", 2, [47], None), point_id="unranked"),
        ]
        scores = evaluate.stage_metrics(case, rows, "qdrant_rank", (1, 2, 3))
        self.assertEqual(scores["precision@1"], 0.5)
        self.assertEqual(scores["precision@2"], 0.5)
        self.assertEqual(scores["precision@3"], 2 / 3)
        self.assertEqual(scores["precision_all"], 0.75)
        self.assertEqual(scores["recall@3"], 0)
        self.assertEqual(scores["recall_all"], 0.5)

    def test_legacy_precision_deduplicates_the_same_passage_and_ignores_missing_rank(self):
        case = {"targets": ["bible"],
                "gold": [[{"corpus": "bible", "book": "Matt", "chapter": 5, "verses": [44]}]]}
        rows = [passage("bible", "Matt", 5, [43, 44]),
                dict(passage("bible", "MATT", 5, [44, 43, 43], 2), point_id=None),
                passage("bible", "Matt", 6, [43, 44], 3),
                passage("bible", "Matt", 5, [44])]
        del rows[-1]["qdrant_rank"]
        scores = evaluate.stage_metrics(case, rows, "qdrant_rank", (0, 3))
        self.assertEqual(scores["precision@0"], 0)
        self.assertEqual(scores["precision@3"], 0.5)
        self.assertEqual(scores["precision_all"], 0.5)

    def test_summary_reports_paired_median_durations_by_category(self):
        cases = [{"id": case_id, "category": category}
                 for case_id, category in (("a", "theme"), ("b", "theme"), ("c", "lexical"), ("failed", "theme"))]

        def result(retrieval, generation):
            return {"metrics": {}, "seconds": {"retrieval": retrieval, "generation": generation}}

        rows = {
            "a": {"results": {"semantic": result(1, 19), "hybrid": result(2, 30)}},
            "b": {"results": {"semantic": result(5, 2), "hybrid": result(6, 1)}},
            "c": {"results": {"semantic": result(99, 4), "hybrid": result(60, 7)}},
            "failed": {"results": {"semantic": result(100, 100), "hybrid": {"error": "Failed"}}},
        }
        summary = evaluate.summarize(cases, rows)["comparison"]
        self.assertEqual(summary["overall"]["paired"], 3)
        self.assertEqual(summary["overall"]["durations"], {
            "semantic": {"retrieval": 5, "generation": 4, "total": 20},
            "hybrid": {"retrieval": 6, "generation": 7, "total": 32},
        })
        self.assertEqual(summary["by_category"]["theme"]["durations"]["semantic"],
                         {"retrieval": 3, "generation": 10.5, "total": 13.5})
        self.assertEqual(summary["overall"]["seconds"]["semantic"]["retrieval"], 35)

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

    def test_rescore_report_updates_legacy_scores_from_saved_evidence(self):
        case = {"id": "a", "category": "theme", "targets": ["bible"],
                "gold": [[{"corpus": "bible", "book": "Matt", "chapter": 5, "verses": [44]}]]}
        evidence = dict(passage("bible", "Matt", 5, [44]), fused_rank=1)

        def result():
            return {"metrics": {}, "evidence": [evidence], "seconds": {"retrieval": 1, "generation": 0}}

        report = {"settings": {"generate": False}, "cases": [case],
                  "results": {"a": {"wall_seconds": 2, "results": {"semantic": result(), "hybrid": result()}}}}
        rescored = evaluate.rescore_report(report)
        self.assertEqual(rescored["results"]["a"]["wall_seconds"], 2)
        stage = rescored["summary"]["comparison"]["overall"]["stages"]["before_minilm"]
        self.assertEqual(stage["hybrid"]["precision@1"], 1)
        self.assertEqual(stage["semantic"]["precision@1"], 1)

    def test_exact_match_rejects_extra_verses(self):
        case = {"gold": [[{"corpus": "bible", "book": "Matt", "chapter": 5, "verses": [44, 45]}]]}
        result = {"mode": "exact", "evidence": [passage("bible", "Matt", 5, [44, 45, 46])]}
        self.assertFalse(evaluate.exact_metrics(case, result)["passed"])
        result["evidence"] = [passage("bible", "Matt", 5, [44]), passage("bible", "Matt", 5, [45])]
        self.assertTrue(evaluate.exact_metrics(case, result)["passed"])

    def test_manual_review_counts_only_complete_scores_and_keeps_zero(self):
        partial = {"correctness": {"score": 2, "reason": "Accurate and complete."},
                   "citation_support": {"score": None, "reason": ""}}
        complete = {"correctness": {"score": 0, "reason": "The answer omitted the main claim."},
                    "citation_support": {"score": 1, "reason": "One claim was supported."}}
        reviews = {"sample": {"semantic": {"scores": partial}, "hybrid": {"scores": complete}}}
        summary = evaluate.manual_summary(reviews)
        self.assertEqual(summary["pending"], 1)
        self.assertEqual(summary["paired_reviewed"], 0)
        self.assertEqual(summary["methods"]["hybrid"]["means"]["correctness"], 0)
        self.assertIsNone(summary["methods"]["semantic"]["means"]["correctness"])
        partial["citation_support"] = {"score": 2, "reason": "All substantive claims are cited."}
        self.assertEqual(evaluate.manual_summary(reviews)["paired_reviewed"], 1)
        partial["citation_support"] = {"score": 2, "reason": ""}
        with self.assertRaisesRegex(ValueError, "reason"):
            evaluate.manual_summary(reviews)
