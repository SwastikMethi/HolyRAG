"""Execute paired evaluations and save case checkpoints."""
import argparse
import hashlib
import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from uuid import uuid4

from backend import config
from backend.config import BM25_B, BM25_K1, RRF_K, write_bytes
from backend.services import chat_service as chat
from backend.services.generation import prompt_templates
from backend.services.shared import llm_service as llm
from backend.services.retrieval.bm25_search import BM25Index
from .metrics import (BEHAVIOR_CHECKS, CATEGORIES, CUTOFFS, NO_GOLD, REVIEW_OUTCOMES, RUBRIC,
                      SPLITS, completed, evaluate_case, expected_behavior, manual_summary,
                      requirements, rescore_report, rubric_entries, summarize)


SUITE = Path(__file__).with_name("fixtures") / "scripture_v1.jsonl"
OUTPUT = config.DATA / "evals" / "scripture_v1.json"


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


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    write_bytes(path, (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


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


def run(args, cases, *, on_checkpoint=None):
    encoder, model_name = config.models(args.encoder, args.chat_model)
    qdrant = (args.qdrant_path or config.QDRANT).resolve()
    frozen = read_json(args.queries) if args.queries else {}
    if args.queries:
        if not isinstance(frozen, dict):
            raise ValueError("Frozen queries must map case IDs to resolved queries.")
        for case in cases:
            entry = frozen.get(case["id"])
            if (not isinstance(entry, list) or len(entry) != 4 or not isinstance(entry[3], bool)
                    or not all(isinstance(v, str) and v for v in entry[:2])
                    or not isinstance(entry[2], list)
                    or any(not isinstance(scope, str) or scope not in config.SETTINGS for scope in entry[2])):
                raise ValueError(f"Missing or invalid frozen query for {case['id']}")
    use_chat = not args.retrieval_only or (not frozen and any(c.get("history") for c in cases))
    database = qdrant / "collection" / config.COLLECTION / "storage.sqlite"
    settings = {
        "suite": str(args.suite.resolve()), "suite_sha256": digest(args.suite),
        "case_ids": [case["id"] for case in cases],
        "qdrant_path": str(qdrant), "qdrant_sha256": digest(database),
        "index_sha256": digest(config.INDEX), "collection": config.COLLECTION,
        "embedding_model": config.EMBED_MODEL, "reranker_model": config.RERANK_MODEL,
        "query_sha256": digest(args.queries) if args.queries else None,
        "prompt_sha256": digest(Path(prompt_templates.__file__)),
        **llm.chat_settings(model_name, args.max_output_tokens), "generate": not args.retrieval_only,
        "max_output_tokens": args.max_output_tokens,
        "context_window": args.context_window if model_name == llm.LOCAL else None,
        "threads": args.threads, "recall_cutoffs": list(CUTOFFS),
        "retrieval": {"candidates_single_scope": config.CANDIDATE_LIMIT,
                      "candidates_per_comparison_scope": config.SCOPED_CANDIDATE_LIMIT,
                      "llama_passages_single_scope": config.PASSAGE_LIMIT,
                      "llama_passages_per_comparison_scope": config.SCOPED_PASSAGE_LIMIT,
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
    pending = [case for case in cases if case["id"] not in rows
               or not completed(rows[case["id"]])
               or rows[case["id"]].get("metrics", {}).get("passed") is False]
    rescore_report(report)
    write_json(output, report)
    if on_checkpoint:
        on_checkpoint()

    if pending:
        client, embeddings, model, books = chat.open_resources(
            qdrant_path=qdrant, encoder=encoder, chat_model=model_name,
            limit=args.max_output_tokens, context=args.context_window, threads=args.threads, use_chat=use_chat)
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
                if on_checkpoint:
                    on_checkpoint()
                if row.get("provider_failure"):
                    raise llm.ProviderError(row["error"])
                print(f"  {'saved' if completed(row) else 'error recorded'} in {row['wall_seconds']:.2f}s",
                      flush=True)
        finally:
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


def cli(argv=None, *, on_checkpoint=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path, default=SUITE, help="JSONL question fixture")
    parser.add_argument("--output", type=Path, default=OUTPUT, help="checkpoint and final result JSON")
    parser.add_argument("--encoder", choices=["snowflake"])
    parser.add_argument("--chat-model", choices=[config.LOCAL, *llm.MODELS])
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
        cases = load_cases(args)
        if args.retrieval_only:
            return run(args, cases, on_checkpoint=on_checkpoint)
        with llm.benchmark_waits(args.output.parent / ".state" / args.output.stem):
            return run(args, cases, on_checkpoint=on_checkpoint)
    except (OSError, ImportError, RuntimeError, ValueError, KeyError, TypeError) as error:
        print(f"Evaluation failed: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted. Use the same options with --resume to continue.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(cli())
