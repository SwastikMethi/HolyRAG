"""Score evidence and paired results independently of chat providers."""
import hashlib
import json
import statistics
from collections import defaultdict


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
    scores["hit@5"] = float(any(row.get(rank_field) is not None and row[rank_field] <= 5
                               and verse_keys(row, "verse_numbers") & allowed for row in rows))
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
    selected = [row for row in rows if row.get("llama_position") is not None]
    stages["context"] = retrieval_context_metrics(case, selected)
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


def retrieval_context_metrics(case, context, count_tokens=None):
    """Score the exact selected context against the annotated verse groups."""
    metrics = stage_metrics(case, context, "llama_position", ())
    groups = requirements(case)
    allowed = set().union(*(ref for group in groups for ref in group))
    verse_sets = [verse_keys(row, "verse_numbers") for row in context]
    seen = set().union(*verse_sets)
    total = sum(map(len, verse_sets))
    precision = len(seen & allowed) / len(seen) if seen else 0.0
    coverage = metrics["recall_all"]
    chunk_precision = metrics["precision_all"]
    scores = {
        "chunk_precision": chunk_precision, "verse_precision": precision, "recall": coverage,
        "f1": 2 * precision * coverage / (precision + coverage) if precision + coverage else 0.0,
        "chunk_f1": 2 * chunk_precision * coverage / (chunk_precision + coverage)
        if chunk_precision + coverage else 0.0,
        "complete": float(coverage == 1), "scripture_coverage": metrics["target_corpus_coverage_all"],
        "redundancy": (total - len(seen)) / total if total else 0.0,
    }
    if count_tokens:
        scores["tokens"] = count_tokens("\n\n".join(row["text"] for row in context))
    return scores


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
        eligible = [row for row in paired if all(row[method]["metrics"].get(stage) is not None for method in METHODS)]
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
