"""Compare common cases using reviewed answers and observed timings."""
from collections import Counter
import argparse
import math
from pathlib import Path
from statistics import mean, median

from backend import config
from backend.services.shared import llm_service as llm
from . import evaluate as ev
from .metrics import CATEGORIES, METHODS, RUBRIC, completed, rescore_report


# Select common successful answer pairs.
def pairs(report):
    return {key: row for key, row in report["results"].items()
            if row.get("expected_behavior", "answer") == "answer" and "results" in row and completed(row)}


# Read grades only for matching answers.
def reviewed(path, report):
    if not report["settings"].get("generate") or not ev.rubric_path(path).exists():
        return {}, {"pending": 0 if not report["settings"].get("generate") else len(pairs(report)) * 2}
    rubric = ev.read_json(ev.rubric_path(path))
    reviews = rubric["reviews"]
    if rubric["run_id"] != report["run_id"] or ev.rubric_entries(report["results"], reviews) != reviews:
        raise ValueError(f"Grades no longer match {path}.")
    return reviews, ev.manual_summary(reviews)


# Compute measured cost without assuming discounts.
def usage(report, name):
    events = [e for row in report["results"].values() for e in row.get("usage", [])]
    model_id = report.get("settings", {}).get("chat_model")
    name = next((alias for alias, (_, identifier) in llm.MODELS.items() if identifier == model_id), name)
    tokens = [e for e in events if e.get("model") == name]
    inputs = sum(e.get("input_tokens") or 0 for e in tokens)
    outputs = sum(e.get("output_tokens") or 0 for e in tokens)
    rates = (.0605, .40) if name == config.DEFAULT_CHAT else None
    return {"calls": len(tokens), "input_tokens": inputs, "output_tokens": outputs,
            "missing_usage": sum(e.get("input_tokens") is None or e.get("output_tokens") is None for e in tokens),
            "truncated": sum(e.get("finish") == "length" for e in tokens),
            "retries": sum("failure" in e for e in events),
            "quota_wait": sum(e.get("wait_seconds", 0) for e in events),
            "list_price_usd": (inputs * rates[0] + outputs * rates[1]) / 1e6 if rates and tokens else None}


# Require both grades for each method.
def reviewed_ids(reviews, common):
    return [key for key in common if all(
        reviews.get(key, {}).get(m, {}).get("scores", {}).get(dim, {}).get("score") is not None
        for m in METHODS for dim in RUBRIC)]


# Compare complete pairs on common cases.
def metrics(report, reviews, common):
    rows = pairs(report)
    wall = sorted(rows[key]["wall_seconds"] for key in common)
    if not wall:
        raise ValueError("No common completed pairs.")
    paired = reviewed_ids(reviews, common)
    result = {"median": median(wall), "p95": wall[math.ceil(.95 * len(wall)) - 1],
              "pairs": len(common), "reviewed": len(paired), "methods": {}}
    for method in METHODS:
        branches = [rows[key]["results"][method] for key in common]
        times = [b["seconds"] for b in branches]
        stats = {"retrieval": median(t["retrieval"] for t in times),
                 "generation": median(t["generation"] for t in times),
                 "total": median(t["generation"] + t["retrieval"] for t in times)}
        for group, suffix in (("after_minilm", "@5"), ("llama_context", "_all")):
            for dimension in ("precision", "recall"):
                values = [b["metrics"][group][dimension + suffix] for b in branches if b["metrics"][group]]
                stats[dimension + suffix] = mean(values) if values else None
        for dim in RUBRIC:
            stats[dim] = mean(reviews[k][method]["scores"][dim]["score"] for k in paired) if paired else None
        for key in ("verse_precision", "recall", "f1", "complete", "redundancy"):
            values = [b["metrics"]["context"][key] for b in branches if "context" in b["metrics"]]
            stats[key] = mean(values) if values else None
        result["methods"][method] = stats
    result["quality"] = mean(s[d] for s in result["methods"].values() for d in RUBRIC) if paired else None
    outcomes = {m: Counter(entry["outcome"] for methods in reviews.values()
                           for key, entry in methods.items() if key == m and entry.get("outcome")
                           and all(rating["score"] is not None for rating in entry["scores"].values()))
                for m in (*METHODS, "direct")}
    result["negative"] = outcomes
    result["unsupported"] = sum(v["unsupported_answer"] for v in outcomes.values())
    result["eligible"] = len(rows)
    for field in ("embedding", "rewrite", "semantic_rerank", "hybrid_rerank"):
        values = [rows[key]["trace"][field] for key in common if field in rows[key].get("trace", {})]
        result[field] = median(values) if values else None
    return result


# Format missing metrics without inventing scores.
def fmt(number, spec=".2f"):
    return format(number, spec) if number is not None else "pending"


# Format partial and full credit separately.
def correctness_cells(grades):
    count = len(grades)
    if not count:
        return ["pending", "pending"]
    full = grades.count(2)
    return [f"{sum(grades) / (2 * count):.1%}", f"{full / count:.1%} ({full}/{count})"]


# Keep percentages outside frozen selection summaries.
def answer_table(scores, reviews, keys):
    lines = ["| Model | Method | Mean correctness | Fully correct | Citation support (0–2) | Context P | Context R | Median for both (s) |",
             "|---|---|---:|---:|---:|---:|---:|---:|"]
    for name, score in scores.items():
        paired = reviewed_ids(reviews[name], keys)
        for method, stats in score["methods"].items():
            grades = [reviews[name][key][method]["scores"]["correctness"]["score"] for key in paired]
            values = correctness_cells(grades)
            values.extend([fmt(stats["citation_support"]), fmt(stats["precision_all"], ".1%"),
                           fmt(stats["recall_all"], ".1%"), fmt(score["median"])])
            lines.append(f"| {name} | {method} | " + " | ".join(values) + " |")
    return lines


# Group common questions by type and scripture.
def breakdown(split, reports, reviews, common):
    fixture = next(iter(reports.values()))
    cases = {case["id"]: case for case in fixture["cases"]}
    groups = {category: [key for key in common if cases[key]["category"] == category]
              for category in CATEGORIES}
    for book in ("gita", "quran", "bible"):
        groups[book] = [key for key in common if book in cases[key]["targets"]]
    lines = ["", f"### {split.title()} by question type and scripture", "",
             "Each group uses the same questions across models. A comparison contributes to each scripture it targets."]
    for group, keys in groups.items():
        if not keys:
            continue
        scores = {name: metrics(report, reviews[name], keys) for name, report in reports.items()}
        label = "Follow-up" if group == "followup" else group.title()
        unit = "pair" if len(keys) == 1 else "pairs"
        lines.extend(["", f"#### {label} ({len(keys)} {unit})", ""])
        lines.extend(answer_table(scores, reviews, keys))
    return lines


# Produce reproducible tables for each split.
def compare(paths, split, *, output_dir=None):
    reports = {name: ev.read_json(path) for name, path in paths.items()}
    if len({r["settings"]["suite_sha256"] for r in reports.values()}) != 1:
        raise ValueError("Different evaluation fixtures.")
    for report in reports.values():
        if "generate" in report["settings"]:
            rescore_report(report)
    common = sorted(set.intersection(*(set(pairs(r)) for r in reports.values())))
    scores = {}
    reviews = {}
    for name, report in reports.items():
        reviews[name], summary = reviewed(paths[name], report)
        score = metrics(report, reviews[name], common)
        score.update(pending=summary["pending"], errors=report["summary"]["cases_with_errors"],
                     usage=usage(report, name), summary=summary, exact=report["summary"]["exact_lookup"],
                     route_mismatches=report["summary"].get("route_mismatches", 0))
        scores[name] = score
    lines = [f"## {split.title()}", "", f"{len(common)} shared answerable pairs. All durations are seconds.", ""]
    lines.extend(answer_table(scores, reviews, common))
    lines.extend(["", "### Retrieval, timing and negative checks", "",
                  "| Model | Method | Search + rerank | Generation | Total | Median for both | P95 for both | P@5 | R@5 | Unsupported / reviewed negatives |",
                  "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"])
    for name, score in scores.items():
        for method, stats in score["methods"].items():
            negative = score["negative"][method]
            values = [fmt(stats[k]) for k in ("retrieval", "generation", "total")]
            values.extend(fmt(score[k]) for k in ("median", "p95"))
            values.extend(fmt(stats[k], ".1%") for k in ("precision@5", "recall@5"))
            values.append(f"{negative['unsupported_answer']}/{sum(negative.values())}")
            lines.append(f"| {name} | {method} | " + " | ".join(values) + " |")
    lines.extend(["", "### Review and usage", ""])
    for name, s in scores.items():
        u = s["usage"]
        cost = fmt(u["list_price_usd"], ".4f") if name != "llama_3.2" else "local"
        lines.append(f"- **{name}** — {s['reviewed']}/{s['pairs']} common pairs reviewed, {s['eligible']} eligible, "
                     f"{s['pending']} reviews pending, {s['exact']['passed']}/{s['exact']['attempted']} exact, "
                     f"{s['route_mismatches']} route mismatches, {s['errors']} errors. "
                     f"Recorded chat tokens in/out {u['input_tokens']}/{u['output_tokens']}, list price USD {cost}, "
                     f"{u['truncated']} calls at the output limit, quota wait {u['quota_wait']:.1f}s.")
    lines += ["", "### Detailed checks", "",
              "| Model | Rewrite | Embedding | Rerank S / H | Direct interpretations | Follow-up pairs | Negative outcomes (S / H / direct) |",
              "|---|---:|---:|---:|---:|---:|---|"]
    for name, score in scores.items():
        summary = reports[name]["summary"]
        refs = summary.get("reference_answers", {"matched": 0, "attempted": 0})
        followups = summary["comparison"]["by_category"].get("followup", {}).get("paired", 0)
        negative = " / ".join(", ".join(f"{k} {v}" for k, v in items.items()) or "—"
                              for items in score["negative"].values())
        lines.append(f"| {name} | {fmt(score['rewrite'])} | {fmt(score['embedding'])} | "
                     f"{fmt(score['semantic_rerank'])} / {fmt(score['hybrid_rerank'])} | "
                     f"{refs['matched']}/{refs['attempted']} | {followups} | {negative} |")
    lines += ["", "S denotes Semantic and H denotes Hybrid. Direct interpretations count matching references. "
              "A shared rewrite and dense search appear in both method totals and once in the wall time. "
              "Run 1 did not log individual rewrite and rerank timings or token usage."]
    lines.extend(["", "### Ranking after MiniLM", "",
                  "| Model | Method | MRR | Hit@5 |", "|---|---|---:|---:|"])
    for name, report in reports.items():
        rows = pairs(report)
        for method in METHODS:
            stages = [rows[key]["results"][method]["metrics"]["after_minilm"] for key in common]
            values = []
            for metric in ("reciprocal_rank", "hit@5"):
                available = [stage[metric] for stage in stages if stage and metric in stage]
                values.append(fmt(mean(available) if available else None, ".1%"))
            lines.append(f"| {name} | {method} | {values[0]} | {values[1]} |")
    lines.extend(["", "### Context and reviewed negative cases", "",
                  "| Model | Method | Verse precision | Recall | F1 | Complete | Redundancy | Unsupported / reviewed |",
                  "|---|---|---:|---:|---:|---:|---:|---:|"])
    for name, score in scores.items():
        for method, stats in score["methods"].items():
            counts = score["negative"][method]
            total = sum(counts.values())
            rate = fmt(counts["unsupported_answer"] / total if total else None, ".1%")
            values = [fmt(stats[key], ".1%") for key in ("verse_precision", "recall", "f1", "complete", "redundancy")]
            lines.append("| " + " | ".join([name, method, *values, rate]) + " |")
    lines.extend(breakdown(split, reports, reviews, common))
    ev.write_json((output_dir or ev.OUTPUT.parent) / f"{split}_summary.json", {"common_ids": common, "scores": scores})
    return scores, "\n".join(lines)



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path)
    parser.add_argument("--output-dir", type=Path, default=ev.OUTPUT.parent)
    parser.add_argument("--split", choices=("development", "holdout", "smoke"), default="development")
    args = parser.parse_args()
    names = Counter(path.stem for path in args.reports)
    paths = {(path.stem if names[path.stem] == 1 else path.parent.name + "/" + path.stem): path for path in args.reports}
    if len(paths) != len(args.reports):
        parser.error("Use distinct folder or file names for each report.")
    _, text = compare(paths, args.split, output_dir=args.output_dir)
    config.write_bytes(args.output_dir / f"{args.split}_comparison.md", (text + "\n").encode())
