"""Run the paired local scripture benchmark and collect human grades."""

import argparse
import hashlib
import json
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path
from uuid import uuid4

from . import main as chat
from .services.ingestion import write_bytes
from .services import embeddings as encoders, llm


SUITE = Path(__file__).with_name("evals") / "scripture_v1.jsonl"
OUTPUT = chat.DATA / "evals" / "scripture_v1.json"
CATEGORIES = ("lexical", "paraphrase", "theme", "comparison", "exact", "followup", "negative")
METHODS = ("semantic", "hybrid")
SPLITS = ("development", "holdout")
NO_GOLD = ("scope", "abstain", "invalid_reference", "clarify")
BEHAVIOR_CHECKS = (*NO_GOLD, "correct_premise")
REVIEW_OUTCOMES = (*BEHAVIOR_CHECKS, "unsupported_answer", "other")
CUTOFFS = (1, 3, 5, 10)
RUBRIC = {
    "correctness": {
        "0": "Materially incorrect, unresponsive, or missing the main requested point.",
        "1": "Partly correct, with a material error, omission, or incomplete comparison.",
        "2": "Accurately covers the important requested points and preserves the editions and distinctions.",
    },
    "citation_support": {
        "0": "Missing citations or citations that do not support the main claims.",
        "1": "Citations support some substantive claims, with a material gap or mismatch.",
        "2": "Cited passages directly support the substantive claims and cover each requested work.",
    },
}


def verse_keys(ref, numbers_field):
    return {(ref["corpus"], ref["book"].casefold(), ref["chapter"], verse)
            for verse in ref[numbers_field]}


def requirements(case):
    return [[verse_keys(ref, "verses") for ref in group] for group in case["gold"]]


def expected_behavior(case):
    return case.get("expected_behavior", "lookup" if case["category"] == "exact" else "answer")


def recall(groups, seen):
    return sum(any(ref <= seen for ref in group) for group in groups) / len(groups)


def stage_metrics(case, rows, rank_field, cutoffs=CUTOFFS):
    groups = requirements(case)
    allowed = set().union(*(ref for group in groups for ref in group))
    buckets = defaultdict(list)
    for row in rows:
        rank = row.get(rank_field)
        if rank is not None:
            buckets[rank].append(row)
    seen, corpora, chunks = set(), set(), set()
    hits = 0
    targets = set(case["targets"])
    ranks = {}
    for rank, passages in sorted(buckets.items()):
        for passage in passages:
            verses = verse_keys(passage, "verse_numbers")
            point_id = passage.get("point_id")
            chunk = point_id if point_id is not None else frozenset(verses)
            if chunk in chunks:
                continue
            chunks.add(chunk)
            hits += bool(verses & allowed)
            seen.update(verses)
            corpora.add(passage["corpus"])
        ranks[rank] = (recall(groups, seen), len(targets & corpora) / len(targets), hits / len(chunks))

    scores = {}
    for cutoff in cutoffs:
        rank = max((rank for rank in ranks if rank <= cutoff), default=0)
        ratio, coverage, precision = ranks.get(rank, (0, 0, 0))
        scores[f"recall@{cutoff}"] = ratio
        scores[f"target_corpus_coverage@{cutoff}"] = coverage
        scores[f"precision@{cutoff}"] = precision
    scores["recall_all"], scores["target_corpus_coverage_all"], scores["precision_all"] = ranks.get(
        max(ranks, default=0), (0, 0, 0))
    scores["reciprocal_rank"] = next((1 / rank for rank, (ratio, _, _) in ranks.items() if ratio), 0)
    return scores


def exact_metrics(case, result):
    groups = requirements(case)
    seen = set().union(*(verse_keys(row, "verse_numbers") for row in result.get("evidence", ())))
    allowed = set().union(*(ref for group in groups for ref in group))
    coverage = recall(groups, seen)
    return {"passed": result["mode"] == "exact" and coverage == 1 and not seen - allowed,
            "gold_recall": coverage, "extra_verses": sorted(seen - allowed)}


def comparison_metrics(case, method, result, generate):
    rows = result["evidence"]
    prior_rank = "qdrant_rank" if method == "semantic" else "fused_rank"
    stages = {
        "before_minilm": stage_metrics(case, rows, prior_rank),
        "after_minilm": stage_metrics(case, rows, "minilm_rank"),
        "llama_context": stage_metrics(case, rows, "llama_position"),
    }
    if rows and all(row.get("minilm_rank") is None for row in rows):
        stages["after_minilm"] = None
    if generate:
        cited = {citation["number"] for citation in result["citations"]}
        selected = [row for row in rows if row.get("llama_position") in cited]
        cited_metrics = stage_metrics(case, selected, "llama_position", ())
        stages["citations"] = {"gold_recall": cited_metrics["recall_all"],
                               "gold_precision": cited_metrics["precision_all"],
                               "target_corpus_coverage": cited_metrics["target_corpus_coverage_all"],
                               "count": len(cited)}
    return stages


def evaluate_case(case, turn, generate):
    behavior = expected_behavior(case)
    paired = turn["mode"] == "comparison"
    row = {"results": turn["results"]} if paired else {"result": turn}
    if "trace" in turn:
        row["trace"] = turn["trace"]
    if "expected_behavior" in case:
        row["expected_behavior"] = behavior
    if behavior in {"lookup", "reference_answer"}:
        if "expected_behavior" in case:
            row["route_matches"] = not paired
        return {**row, "metrics": exact_metrics(case, turn)}
    if behavior in BEHAVIOR_CHECKS:
        branches = row["results"] if paired else {"direct": turn}
        row["citation_counts"] = {method: len(result.get("citations", ())) for method, result in branches.items()}
        return row
    if not paired:
        if "expected_behavior" in case:
            return {**row, "route_matches": False}
        return {**row, "error": f"Expected paired retrieval, received {turn['mode']}."}

    results = turn["results"]
    for method in METHODS:
        result = results[method]
        if not result.get("error"):
            result["metrics"] = comparison_metrics(case, method, result, generate)
    return row


def run_case(case, resources, bm25, *, generate=True, **turn_options):
    started = time.perf_counter()
    try:
        history = [tuple(message) for message in case.get("history", [])]
        generate_answer = generate and expected_behavior(case) != "lookup"
        with llm.measure() as events:
            # Track waits within each generation call.
            def stage(event):
                if event.get("phase") == "answering":
                    events.append({"branch": event.get("method", "direct")})
            turn = chat.compare_turn(case["question"], history, *resources, bm25=bm25,
                                     generate=generate_answer, emit=turn_options.pop("emit", stage), **turn_options)
        row = evaluate_case(case, turn, generate)
        row["usage"] = [e for e in events if "branch" not in e]
        branch = None
        for event in events:
            branch = event.get("branch", branch)
            delay = event.get("wait_seconds", 0)
            if not delay:
                continue
            branches = row.get("results", {"direct": row.get("result")})
            for method, result in branches.items():
                if result and "seconds" in result and branch in (None, method):
                    field = "generation" if branch else "retrieval"
                    result["seconds"][field] = max(0, result["seconds"][field] - delay)
        if any(b["evidence"] and not any(e.get("minilm_rank") for e in b["evidence"])
               for b in row.get("results", {}).values() if not b.get("error")):
            row["error"] = "Reranker unavailable. Retry this case."
    except llm.ProviderError as error:
        row = {"error": str(error), "provider_failure": True, "usage": events}
    except Exception as error:
        row = {"error": f"{type(error).__name__}: {error}"}
    row["quota_wait"] = sum(e.get("wait_seconds", 0) for e in row.get("usage", []))
    row["wall_seconds"] = time.perf_counter() - started - row["quota_wait"]
    return row


def completed(row):
    return not row.get("error") and all(not result.get("error") for result in row.get("results", {}).values())


def means(rows):
    return {key: statistics.fmean(row[key] for row in rows) for key in rows[0]} if rows else {}


def paired_summary(rows):
    paired = [row["results"] for row in rows if completed(row) and "results" in row]
    summary = {"attempted": len(rows), "paired": len(paired), "stages": {}, "seconds": {}, "durations": {}}
    if not paired:
        return summary
    for stage in paired[0]["semantic"]["metrics"]:
        eligible = [row for row in paired if all(row[method]["metrics"][stage] is not None for method in METHODS)]
        scores = {method: means([row[method]["metrics"][stage] for row in eligible]) for method in METHODS}
        summary["stages"][stage] = {"paired": len(eligible), **scores, "hybrid_minus_semantic": {
            key: scores["hybrid"][key] - value for key, value in scores["semantic"].items()
        }}
    timed = [row for row in paired if all(row[method].get("seconds") for method in METHODS)]
    for method in METHODS:
        times = [row[method]["seconds"] for row in timed]
        if times:
            summary["seconds"][method] = means(times)
            summary["durations"][method] = {
                "retrieval": statistics.median(row["retrieval"] for row in times),
                "generation": statistics.median(row["generation"] for row in times),
                "total": statistics.median(row["retrieval"] + row["generation"] for row in times),
            }
    return summary


def summarize(cases, rows):
    attempted = [(case, rows[case["id"]]) for case in cases if case["id"] in rows]
    exact = [row for case, row in attempted if expected_behavior(case) == "lookup"]
    versioned = any("expected_behavior" in case for case in cases)
    paired_categories = (*CATEGORIES[:4], "followup") if versioned else CATEGORIES[:4]
    by_category = {category: [row for case, row in attempted
                              if case["category"] == category and expected_behavior(case) == "answer"]
                   for category in paired_categories}
    pairs = [row for group in by_category.values() for row in group]
    summary = {
        "cases_selected": len(cases), "cases_attempted": len(rows),
        "cases_with_errors": sum(not completed(row) for row in rows.values()),
        "exact_lookup": {"attempted": len(exact), "passed": sum(row.get("metrics", {}).get("passed", False)
                                                               for row in exact)},
        "comparison": {"overall": paired_summary(pairs),
                       "by_category": {category: paired_summary(group) for category, group in by_category.items()}},
    }
    if versioned:
        reference_answers = [row for case, row in attempted if expected_behavior(case) == "reference_answer"]
        checks = {behavior: [row for case, row in attempted if expected_behavior(case) == behavior]
                  for behavior in BEHAVIOR_CHECKS}
        summary.update(reference_answers={"attempted": len(reference_answers),
                                          "matched": sum(row.get("metrics", {}).get("passed", False)
                                                         for row in reference_answers)},
                       route_mismatches=sum(row.get("route_matches") is False for _, row in attempted),
                       behavior_checks={behavior: {"attempted": len(results),
                                                  "completed": sum(completed(row) for row in results)}
                                        for behavior, results in checks.items()})
    return summary


def rescore_report(report):
    generate = report["settings"]["generate"]
    cases, rows = report["cases"], report["results"]
    for case in cases:
        row = rows.get(case["id"], {})
        if row.get("results"):
            turn = {"mode": "comparison", "results": row["results"]}
            row.update(evaluate_case(case, turn, generate))
    report["summary"] = summarize(cases, rows)
    return report


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    write_bytes(path, (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def answer_digest(result):
    fields = (result["answer"], result["citations"],
              [row for row in result["evidence"] if row["llama_position"] is not None])
    return hashlib.sha256(json.dumps(fields, sort_keys=True).encode("utf-8")).hexdigest()


def rubric_entries(rows, previous):
    reviews = {}
    for case_id, row in rows.items():
        behavior = row.get("expected_behavior")
        if behavior == "lookup":
            continue
        branches = row.get("results", {})
        if behavior and "result" in row:
            branches = {"direct": row["result"]}
        for method, result in branches.items():
            if result.get("error"):
                continue
            checksum = answer_digest(result)
            old = previous.get(case_id, {}).get(method, {})
            same_answer = old.get("answer_sha256") == checksum
            dimensions = ("correctness",) if behavior in NO_GOLD else RUBRIC
            scores = old["scores"] if same_answer else {
                dimension: {"score": None, "reason": ""} for dimension in dimensions}
            entry = {"answer_sha256": checksum, "scores": scores}
            if behavior in BEHAVIOR_CHECKS:
                entry.update(expected_behavior=behavior, outcome=old.get("outcome") if same_answer else None)
            elif behavior and (method == "direct" or behavior == "reference_answer"):
                entry["expected_behavior"] = behavior
            reviews.setdefault(case_id, {})[method] = entry
    return reviews


def manual_summary(reviews):
    reviewed = {method: [] for method in METHODS}
    paired = {method: [] for method in METHODS}
    pending = 0
    outcomes = defaultdict(lambda: defaultdict(list))
    reference_scores = defaultdict(list)
    unpaired_scores = []
    for case, entries in reviews.items():
        reviewed_here = {}
        for method, entry in entries.items():
            ratings = entry["scores"]
            behavior = entry.get("expected_behavior")
            dimensions = ("correctness",) if behavior in NO_GOLD else RUBRIC
            if set(ratings) != set(dimensions):
                raise ValueError(f"{case}/{method}: expected scores for {', '.join(dimensions)}.")
            scores = {}
            for dimension, rating in ratings.items():
                value = rating["score"]
                if value is None:
                    continue
                if type(value) is not int or value not in (0, 1, 2):
                    raise ValueError(f"{case}/{method}/{dimension}: score must be an integer 0–2 or null.")
                if not isinstance(rating["reason"], str) or not rating["reason"].strip():
                    raise ValueError(f"{case}/{method}/{dimension}: include a brief reason for the score.")
                scores[dimension] = value
            if behavior in BEHAVIOR_CHECKS:
                outcome = entry.get("outcome")
                if outcome is not None and outcome not in REVIEW_OUTCOMES:
                    raise ValueError(f"{case}/{method}: invalid review outcome {outcome}.")
                if len(scores) == len(dimensions) and outcome is not None:
                    if scores["correctness"] == 2 and outcome != behavior:
                        raise ValueError(f"{case}/{method}: a correct response must match the expected behavior.")
                    outcomes[behavior][method].append(outcome)
                else:
                    pending += 1
            elif len(scores) != len(dimensions):
                pending += 1
            elif behavior == "reference_answer":
                reference_scores[method].append(scores)
            elif method == "direct":
                unpaired_scores.append(scores)
            else:
                reviewed[method].append(scores)
                reviewed_here[method] = scores
        if len(reviewed_here) == len(METHODS):
            for method, scores in reviewed_here.items():
                paired[method].append(scores)
    summary = {
        "pending": pending, "paired_reviewed": len(paired["semantic"]),
        "methods": {method: {"reviewed": len(rows), "means": means(rows) or dict.fromkeys(RUBRIC),
                             "paired_means": means(paired[method]) or dict.fromkeys(RUBRIC)}
                    for method, rows in reviewed.items()},
    }
    if any("expected_behavior" in entry for entries in reviews.values() for entry in entries.values()):
        summary.update(behavior_checks={behavior: {method: {"reviewed": len(labels),
                                    "outcomes": {label: labels.count(label) for label in sorted(set(labels))}}
                                    for method, labels in methods.items()} for behavior, methods in outcomes.items()},
                       reference_answers={method: {"reviewed": len(scores), "means": means(scores)}
                                          for method, scores in reference_scores.items()},
                       unexpected_direct_answers={"reviewed": len(unpaired_scores), "means": means(unpaired_scores)})
    return summary


def rubric_path(output):
    return output.with_name(output.stem + ".rubric.json")


def save_rubric(output, report):
    path = rubric_path(output)
    previous = read_json(path) if path.is_file() else {}
    if previous and previous.get("run_id") != report["run_id"]:
        raise ValueError(f"{path} belongs to another run. Choose a new output path.")
    reviews = rubric_entries(report["results"], previous.get("reviews", {}))
    data = {"run_id": report["run_id"], "results_file": str(output), "rubric": RUBRIC,
            "reviews": reviews, "summary": manual_summary(reviews)}
    if previous.get("reviewer"):
        data["reviewer"] = previous["reviewer"]
    if any("expected_behavior" in case for case in report["cases"]):
        data["review_outcomes"] = REVIEW_OUTCOMES
    write_json(path, data)
    return path


def ingest_grades(output, path):
    report, rubric = read_json(output), read_json(path)
    if rubric["run_id"] != report["run_id"] or not report["settings"]["generate"]:
        raise ValueError("Rubric must belong to the generated answers in this run.")
    reviews = rubric["reviews"]
    fresh = rubric_entries(report["results"], reviews)
    if fresh != reviews:
        raise ValueError("Rubric entries must match the answers in the results file.")
    rubric["summary"] = manual_summary(reviews)
    write_json(path, rubric)
    print(json.dumps(rubric["summary"], indent=2), flush=True)


def load_cases(args, *, text=None):
    source = args.suite.read_text(encoding="utf-8") if text is None else text
    cases = [json.loads(line) for line in source.splitlines() if line.strip()]
    ids = {case["id"] for case in cases}
    if len(ids) != len(cases):
        raise ValueError("Fixture case IDs must be unique.")
    if set(args.case) - ids:
        raise ValueError(f"Unknown case IDs: {', '.join(sorted(set(args.case) - ids))}.")
    for case in cases:
        behavior = expected_behavior(case)
        gold = requirements(case)
        needs_gold = behavior not in NO_GOLD
        if (case["category"] not in CATEGORIES or not case["expected_facts"] or not case["question"].strip()
                or behavior not in {"answer", "lookup", "reference_answer", *BEHAVIOR_CHECKS}
                or ("expected_behavior" in case and case.get("split") not in SPLITS)
                or (behavior in BEHAVIOR_CHECKS) != (case["category"] == "negative")
                or (behavior == "lookup") != (case["category"] == "exact")
                or (needs_gold and (not case["targets"] or not gold)) or (not needs_gold and gold)
                or any(not group or not all(group) for group in gold)):
            raise ValueError(f"Invalid fixture case {case['id']}.")
    split = getattr(args, "split", None)
    selected = [case for case in cases if (not args.case or case["id"] in args.case)
                and (not args.category or case["category"] in args.category)
                and (not split or case.get("split") == split)][:args.limit]
    if not selected:
        raise ValueError("No cases match the filters.")
    return selected


def run(args, cases):
    from .services.hybrid_search import BM25_B, BM25_K1, RRF_K, BM25Index

    encoder = args.encoder or llm.selected("EMBEDDING_MODEL", "snowflake")
    model_name = args.chat_model or llm.selected("CHAT_MODEL", chat.CHAT_MODEL)
    qdrant = (args.qdrant_path or encoders.directory(encoder)).resolve()
    frozen = read_json(args.queries) if args.queries else {}
    database = qdrant / "collection" / chat.COLLECTION / "storage.sqlite"
    settings = {
        "suite": str(args.suite.resolve()), "suite_sha256": digest(args.suite),
        "case_ids": [case["id"] for case in cases],
        "qdrant_path": str(qdrant), "qdrant_sha256": digest(database),
        "index_sha256": digest(chat.INDEX), "collection": chat.COLLECTION,
        "embedding_model": encoders.MODELS[encoder], "reranker_model": chat.RERANK_MODEL,
        "query_sha256": digest(args.queries) if args.queries else None,
        "prompt_sha256": digest(Path(chat.__file__)),
        **llm.chat_settings(model_name, args.max_output_tokens), "generate": not args.retrieval_only,
        "max_output_tokens": args.max_output_tokens,
        "context_window": args.context_window if model_name == llm.LOCAL else None,
        "threads": args.threads, "recall_cutoffs": list(CUTOFFS),
        "retrieval": {"candidates_single_scope": chat.CANDIDATE_LIMIT,
                      "candidates_per_comparison_scope": chat.SCOPED_CANDIDATE_LIMIT,
                      "llama_passages_single_scope": chat.PASSAGE_LIMIT,
                      "llama_passages_per_comparison_scope": chat.SCOPED_PASSAGE_LIMIT,
                      "bm25_k1": BM25_K1, "bm25_b": BM25_B, "rrf_k": RRF_K},
    }
    versioned = any("expected_behavior" in case for case in cases)
    method_order = {}
    if versioned:
        settings.update(method_order="alternating", warmup=True)
        counts = defaultdict(int)
        for case in cases:
            behavior = expected_behavior(case)
            group = "behavior_checks" if behavior in BEHAVIOR_CHECKS else behavior
            method_order[case["id"]] = counts[group] % 2 == 1
            counts[group] += 1
    output = args.output.resolve()
    if args.resume:
        report = read_json(output)
        if report["settings"] != settings:
            raise ValueError("Resume requires the same fixture, selected cases, index, and model settings.")
    else:
        if output.exists() or (settings["generate"] and rubric_path(output).exists()):
            raise ValueError("Output already exists. Use --resume or choose a new output path.")
        report = {"run_id": str(uuid4()), "settings": settings, "cases": cases, "results": {}}
    rows = report["results"]
    pending = [case for case in cases if case["id"] not in rows or not completed(rows[case["id"]])]
    rescore_report(report)
    write_json(output, report)

    if pending:
        client, embeddings, model, books = chat.open_resources(
            qdrant_path=qdrant, encoder=encoder, chat_model=model_name,
            limit=args.max_output_tokens, context=args.context_window, threads=args.threads)
        try:
            resources = (client, embeddings, model, books)
            bm25 = BM25Index(client) if any(case["category"] != "exact" for case in pending) else None
            if versioned and bm25 is not None:
                print("Warming up the local retrieval and answer pipeline.", flush=True)
                warmup = chat.compare_turn("What does the Gita say about staying calm?", [], *resources,
                                           bm25=bm25, generate=settings["generate"])
                if any(branch.get("error") for branch in warmup["results"].values()):
                    raise RuntimeError("Benchmark warm-up failed. Check the local model service and resume.")
            for number, case in enumerate(pending, 1):
                case_id = case["id"]
                print(f"[{number}/{len(pending)}] {case_id} ({case['category']})", flush=True)
                turn_options = {"hybrid_first": method_order[case_id], "include_query_time": True} if versioned else {}
                if frozen:
                    turn_options["frozen_query"] = frozen[case_id]
                row = run_case(case, resources, bm25, generate=settings["generate"], **turn_options)
                rows[case_id] = row
                report["summary"] = summarize(cases, rows)
                write_json(output, report)
                if row.get("provider_failure"):
                    raise llm.ProviderError(row["error"])
                print(f"  {'saved' if completed(row) else 'error recorded'} in {row['wall_seconds']:.2f}s",
                      flush=True)
        finally:
            embeddings.close()
            client.close()
            if settings["generate"]:
                print(f"Manual rubric: {save_rubric(output, report)}", flush=True)
    elif settings["generate"]:
        print(f"Manual rubric: {save_rubric(output, report)}", flush=True)

    print(f"Results: {output}", flush=True)
    if report["summary"]["cases_with_errors"]:
        return 1
    return int(report["summary"]["exact_lookup"]["passed"] != report["summary"]["exact_lookup"]["attempted"])


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def cli(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path, default=SUITE, help="JSONL question fixture")
    parser.add_argument("--output", type=Path, default=OUTPUT, help="checkpoint and final result JSON")
    parser.add_argument("--encoder", choices=encoders.MODELS)
    parser.add_argument("--chat-model", choices=[chat.CHAT_MODEL, *llm.MODELS])
    parser.add_argument("--queries", type=Path, help="Frozen query and scope JSON for retrieval comparisons")
    parser.add_argument("--qdrant-path", type=Path, help="local Qdrant directory or snapshot")
    parser.add_argument("--case", action="append", default=[], help="case ID to run (repeatable)")
    parser.add_argument("--category", action="append", choices=CATEGORIES, default=[], help="category (repeatable)")
    parser.add_argument("--split", choices=SPLITS, help="select one split of a versioned fixture")
    parser.add_argument("--limit", type=positive, help="run only the first N matching cases")
    parser.add_argument("--retrieval-only", action="store_true", help="skip answer generation")
    parser.add_argument("--max-output-tokens", type=positive, default=512, help="Answer token limit")
    parser.add_argument("--context-window", type=positive, default=8192, help="Llama context window")
    parser.add_argument("--threads", type=positive, help="Ollama CPU threads for Llama")
    parser.add_argument("--resume", action="store_true", help="continue an existing report and retry failed cases")
    parser.add_argument("--grade-rubric", type=Path, help="validate manual grades for --output and update rubric summary")
    args = parser.parse_args(argv)
    try:
        if args.queries and not args.retrieval_only:
            raise ValueError("Frozen queries require --retrieval-only.")
        if args.grade_rubric:
            ingest_grades(args.output, args.grade_rubric)
            return 0
        return run(args, load_cases(args))
    except (OSError, ImportError, RuntimeError, ValueError, KeyError, TypeError) as error:
        print(f"Evaluation failed: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted. Use the same options with --resume to continue.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(cli())
