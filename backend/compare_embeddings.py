"""Freeze queries, evaluate retrieval and select the best verified index."""
import argparse
import json
import statistics
import time

from . import evaluate as ev, main
from .services import embeddings, llm

SUITE = ev.SUITE.with_name("scripture_v2.jsonl")
FOLDER = llm.RUN / "embeddings"
QUERIES = FOLDER / "queries.json"


# Resolve each development question only once.
def freeze_queries():
    cases = [json.loads(line) for line in SUITE.read_text(encoding="utf8").splitlines()
             if line.strip()]
    cases = [c for c in cases if c["split"] == "development"]
    if QUERIES.exists():
        if set(ev.read_json(QUERIES)) != {c["id"] for c in cases}:
            raise ValueError("Frozen questions differ from this development split.")
        return
    rewrite, _ = main.chat_prompts(llm.create_chat(llm.LOCAL))
    queries = {}
    for case in cases:
        history = [tuple(item) for item in case.get("history", [])]
        queries[case["id"]] = main.resolve_query(case["question"], history, rewrite)
    ev.write_json(QUERIES, queries)


# Balance precision and recall per question.
def context_f1(context):
    p, r = context["precision_all"], context["recall_all"]
    return 2 * p * r / (p + r) if p + r else 0.0


# Select complete, paired retrieval cases.
def pairs(report):
    return {key: row for key, row in report["results"].items()
            if row.get("expected_behavior") == "answer" and "results" in row and ev.completed(row)}


# Compare the same questions across indexes.
def rank(reports):
    comparable = {name: pairs(report) for name, report in reports.items()}
    common = sorted(set.intersection(*(set(rows) for rows in comparable.values())))
    if not common or any(set(rows) != set(common) for rows in comparable.values()):
        raise ValueError("Inconsistent coverage across indexes. Check missing cases and routing.")
    scores = {}
    for name, rows in comparable.items():
        results = [rows[key]["results"][method] for key in common for method in ev.METHODS]
        scores[name] = {
            "pairs": len(common),
            "context_f1": statistics.mean(context_f1(r["metrics"]["llama_context"]) for r in results),
            "median_retrieval": statistics.median(r["seconds"]["retrieval"] for r in results),
            "median_embedding": statistics.median(rows[key]["trace"]["embedding"] for key in common),
            "by_method": ev.paired_summary(list(rows.values())),
        }
    winner = min(scores, key=lambda n: (-scores[n]["context_f1"], scores[n]["median_retrieval"]))
    return {"scores": scores, "winner": winner, "common_ids": common}


# Run or resume one retrieval benchmark.
def benchmark(name):
    if name != "snowflake":
        embeddings.build(name)
    path = FOLDER / name / "development.json"
    options = ["--suite", str(SUITE), "--split", "development", "--encoder", name, "--chat-model", llm.LOCAL,
               "--queries", str(QUERIES), "--retrieval-only", "--output", str(path)]
    for attempt in range(3):
        status = ev.cli(options + (["--resume"] if path.exists() else []))
        if status == 130:
            raise KeyboardInterrupt
        if not status:
            report = ev.read_json(path)
            if len(report["results"]) == 50 and report["summary"]["exact_lookup"]["passed"] == 7:
                return report
        time.sleep(2 ** attempt)
    raise RuntimeError(f"Incomplete {name} evaluation. Inspect {path}.")


# Generate a readable retrieval comparison.
def report_scores(result):
    lines = ["# Development retrieval comparison", "", "Selected encoder: " + result["winner"], "",
             "| Encoder | Method | Before P@5 | Before R@5 | P@5 | R@5 | Context P | Context R | Mean F1 across methods | Median retrieval |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name, scores in result["scores"].items():
        for method in ev.METHODS:
            stages = scores["by_method"]["stages"]
            before, after, context = [stages[s][method] for s in ("before_minilm", "after_minilm", "llama_context")]
            lines.append(f"| {name} | {method} | {before['precision@5']:.1%} | {before['recall@5']:.1%} | "
                         f"{after['precision@5']:.1%} | {after['recall@5']:.1%} | {context['precision_all']:.1%} | "
                         f"{context['recall_all']:.1%} | {scores['context_f1']:.1%} | {scores['median_retrieval']:.2f}s |")
    lines.extend(["", "### Index and timing checks", "",
                  "| Encoder | Chunks | Index size (MiB) | Build time | Median query embedding | Exact checks | Route mismatches |",
                  "|---|---:|---:|---:|---:|---:|---:|"])
    for name, scores in result["scores"].items():
        path = embeddings.directory(name)
        state = path / "embedding.json"
        seconds = f"{ev.read_json(state)['build_seconds']:.1f}s" if state.exists() else "pre-existing"
        size = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
        summary = ev.read_json(FOLDER / name / "development.json")["summary"]
        exact = summary["exact_lookup"]
        count = sum(ev.read_json(embeddings.INDEX)["counts"].values())
        lines.append(f"| {name} | {count} | {size / 1048576:.1f} | {seconds} | {scores['median_embedding']:.3f}s | "
                     f"{exact['passed']}/{exact['attempted']} | {summary['route_mismatches']} |")
    lines.extend(["", f"F1 averages both methods across {len(result['common_ids'])} common pairs. "
                  "Precision and recall use annotated evidence. Exact lookups, interpretations and negative checks "
                  "are separate. Follow-ups use frozen local rewrites. Per-case reports retain the full ranked context."])
    ev.write_bytes(FOLDER / "comparison.md", ("\n".join(lines) + "\n").encode())


# Keep generation disabled during selection.
def run(names):
    with llm.benchmark_waits(llm.RUN / ".state"):
        freeze_queries()
        reports = {name: benchmark(name) for name in names}
    if set(reports) == set(embeddings.MODELS):
        result = rank(reports)
        result["suite_sha256"] = ev.digest(SUITE)
        result["queries_sha256"] = ev.digest(QUERIES)
        result["index_hashes"] = {name: r["settings"]["qdrant_sha256"] for name, r in reports.items()}
        ev.write_json(FOLDER / "selection.json", result)
        report_scores(result)
        return result["winner"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=embeddings.MODELS)
    args = parser.parse_args()
    try:
        run([args.only] if args.only else embeddings.MODELS)
    except (ValueError, RuntimeError, OSError) as exc:
        raise SystemExit(str(exc)) from None
