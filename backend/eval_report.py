"""Compare common cases using reviewed answers and observed timings."""
from collections import Counter
import math
from statistics import mean, median

from . import evaluate as ev
from .compare_embeddings import pairs
from .services import llm


# Read grades only for matching answers.
def reviewed(path, report):
    rubric = ev.read_json(ev.rubric_path(path))
    reviews = rubric["reviews"]
    if rubric["run_id"] != report["run_id"] or ev.rubric_entries(report["results"], reviews) != reviews:
        raise ValueError(f"Grades no longer match {path}.")
    return reviews, ev.manual_summary(reviews)


# Compute measured cost without assuming discounts.
def usage(report, name):
    events = [e for row in report["results"].values() for e in row.get("usage", [])]
    tokens = [e for e in events if e.get("model") == name]
    inputs = sum(e.get("input_tokens") or 0 for e in tokens)
    outputs = sum(e.get("output_tokens") or 0 for e in tokens)
    rates = llm.RATES.get(name)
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
        for m in ev.METHODS for dim in ev.RUBRIC)]


# Compare complete pairs on common cases.
def metrics(report, reviews, common):
    rows = pairs(report)
    wall = sorted(rows[key]["wall_seconds"] for key in common)
    if not wall:
        raise ValueError("No common completed pairs.")
    paired = reviewed_ids(reviews, common)
    result = {"median": median(wall), "p95": wall[math.ceil(.95 * len(wall)) - 1],
              "pairs": len(common), "reviewed": len(paired), "methods": {}}
    for method in ev.METHODS:
        branches = [rows[key]["results"][method] for key in common]
        times = [b["seconds"] for b in branches]
        stats = {"retrieval": median(t["retrieval"] for t in times),
                 "generation": median(t["generation"] for t in times),
                 "total": median(t["generation"] + t["retrieval"] for t in times)}
        for group, suffix in (("after_minilm", "@5"), ("llama_context", "_all")):
            for dimension in ("precision", "recall"):
                values = [b["metrics"][group][dimension + suffix] for b in branches if b["metrics"][group]]
                stats[dimension + suffix] = mean(values) if values else None
        for dim in ev.RUBRIC:
            stats[dim] = mean(reviews[k][method]["scores"][dim]["score"] for k in paired) if paired else None
        result["methods"][method] = stats
    result["quality"] = mean(s[d] for s in result["methods"].values() for d in ev.RUBRIC) if paired else None
    outcomes = {m: Counter(entry["outcome"] for methods in reviews.values()
                           for key, entry in methods.items() if key == m and entry.get("outcome"))
                for m in (*ev.METHODS, "direct")}
    result["negative"] = outcomes
    result["unsupported"] = sum(v["unsupported_answer"] for v in outcomes.values())
    result["eligible"] = len(rows)
    for field in ("embedding", "rewrite", "semantic_rerank", "hybrid_rerank"):
        values = [rows[key]["trace"][field] for key in common if field in rows[key].get("trace", {})]
        result[field] = median(values) if values else None
    return result


# Require complete reviews before selecting models.
def select(scores):
    if not scores or any(s["reviewed"] != s["pairs"] or s["pending"] or s["errors"] for s in scores.values()):
        return None
    eligible = [name for name, s in scores.items() if s["median"] < 10]
    return min(eligible, key=lambda name: (-scores[name]["quality"], scores[name]["unsupported"],
                                          scores[name]["median"]), default=None)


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
              for category in ev.CATEGORIES}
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
def compare(paths, split):
    reports = {name: ev.read_json(path) for name, path in paths.items()}
    if len({r["settings"]["suite_sha256"] for r in reports.values()}) != 1:
        raise ValueError("Different evaluation fixtures.")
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
        refs = summary["reference_answers"]
        followups = summary["comparison"]["by_category"]["followup"]["paired"]
        negative = " / ".join(", ".join(f"{k} {v}" for k, v in items.items()) or "—"
                              for items in score["negative"].values())
        lines.append(f"| {name} | {fmt(score['rewrite'])} | {fmt(score['embedding'])} | "
                     f"{fmt(score['semantic_rerank'])} / {fmt(score['hybrid_rerank'])} | "
                     f"{refs['matched']}/{refs['attempted']} | {followups} | {negative} |")
    lines += ["", "S denotes Semantic and H denotes Hybrid. Direct interpretations count matching references. "
              "A shared rewrite and dense search appear in both method totals and once in the wall time. "
              "Run 1 did not log individual rewrite and rerank timings or token usage."]
    lines.extend(breakdown(split, reports, reviews, common))
    ev.write_json(llm.RUN / f"{split}_summary.json", {"common_ids": common, "scores": scores})
    return scores, "\n".join(lines)


# Publish current progress without changing chat.
def publish(encoder, development, winner=None, holdout=None):
    links = "[Development](#development)"
    if holdout:
        links += " · [Holdout](#holdout)"
    lines = ["# Run 2 comparison", "", links, "", f"Embedding model: {encoder}.", "",
             "**Mean correctness** is the percentage of available points earned. Grades of 0, 1 and 2 earn "
             "0%, 50% and 100% credit. **Fully correct** is the share of answers graded 2. "
             "Both measures and citation support use only questions with complete grades for both methods.", "",
             "Context P and R measure precision and recall of the passages sent to the model against the "
             "annotated evidence. The median and P95 for both answers measure elapsed time per question.", "",
             "The local baseline has provisional grades. If embeddings changed, the hosted comparison with Run 1 "
             "includes both changes. Rates estimate recorded chat calls only, excluding warm-up, indexing and free allowances.",
             "", development]
    if winner:
        lines += ["", f"Selected chat model: {winner}."]
    if holdout:
        lines += ["", holdout, "", "Codex graded the saved answers and checked references and relevant lines "
                  "from cited passages. Some reviews used excerpts and no independent reviewer verified the scores. "
                  "The unsupported-answer column counts that specific negative-check outcome. Off-topic answers and "
                  "replies that declined without redirecting appear under other. Comparisons of latency also "
                  "include any differences in local runtime conditions."]
    ev.write_bytes(llm.RUN / "comparison.md", ("\n".join(lines) + "\n").encode())
    readme = llm.RUN / "README.md"
    if readme.exists():
        intro = readme.read_text(encoding="utf8").split("## Progress")[0]
        status = f"Selected embedding model: {encoder}. "
        status += f"Selected answer model: {winner}." if winner else "Development review or selection pending."
        if holdout:
            summary = ev.read_json(llm.RUN / "holdout_summary.json")["scores"][winner]
            status += f" Held-out results recorded with {summary['pending']} reviews pending."
        links = "[Retrieval](embeddings/comparison.md) · [Answer comparison](comparison.md) · [Configuration](config.json)"
        ev.write_bytes(readme, (intro + "## Progress\n\n" + status + "\n\n" + links + "\n").encode())
