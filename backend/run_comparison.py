"""Run the development matrix, validate grades and evaluate the frozen finalist."""
import argparse
import time

from . import compare_embeddings as candidates, eval_report, evaluate as ev
from .services import embeddings, llm

RUN = llm.RUN


# Check indexes before spending generation quota.
def configuration():
    selection = ev.read_json(candidates.FOLDER / "selection.json")
    encoder = selection["winner"]
    db = embeddings.directory(encoder) / "collection" / ev.chat.COLLECTION / "storage.sqlite"
    if (selection["suite_sha256"] != ev.digest(candidates.SUITE)
            or selection["index_hashes"][encoder] != ev.digest(db)):
        raise ValueError("The selected index or fixture changed. Repeat retrieval selection.")
    return {"encoder": encoder, "embedding_model": embeddings.MODELS[encoder],
            "suite_sha256": selection["suite_sha256"], "index_sha256": selection["index_hashes"][encoder],
            "models": {name: llm.chat_settings(name) for name in llm.MODELS},
            "rates_usd_per_million": llm.RATES, "target_seconds": 10}


# Preserve completed cases across retries.
def generate(name, encoder, split):
    path = RUN / name / (split + ".json")
    options = ["--suite", str(candidates.SUITE), "--split", split, "--output", str(path),
               "--encoder", encoder, "--chat-model", name]
    for attempt in range(3):
        status = ev.cli(options + (["--resume"] if path.exists() else []))
        if status == 130:
            raise KeyboardInterrupt
        if path.exists():
            report = ev.read_json(path)
            if not status and len(report["results"]) == (50 if split == "development" else 200):
                return path
        if attempt < 2:
            time.sleep(2 ** attempt)
    raise RuntimeError(f"{name} did not complete {split}. See the saved checkpoint.")


# Compare matched questions against local Llama.
def compare(names, split):
    paths = {"llama_3.2": RUN.parent / "run_1" / "llama_3.2" / (split + ".json")}
    paths.update({name: RUN / name / (split + ".json") for name in names})
    return eval_report.compare(paths, split)


# Resume the next incomplete evaluation stage.
def run(only=None, slower=None):
    if not (candidates.FOLDER / "selection.json").exists():
        candidates.run(embeddings.MODELS)
    config = configuration()
    path = RUN / "config.json"
    if path.exists() and ev.read_json(path) != ev.json.loads(ev.json.dumps(config)):
        raise ValueError("Run settings changed. Preserve these files and use a new run.")
    ev.write_json(path, config)
    encoder = config["encoder"]
    for name in ([only] if only else llm.MODELS):
        generate(name, encoder, "development")
    if only:
        return
    scores, development = compare(llm.MODELS, "development")
    eval_report.publish(encoder, development)
    scores.pop("llama_3.2")
    if any(s["pending"] or s["errors"] for s in scores.values()):
        print("Development reviews pending. Complete the matching development.rubric.json files and resume.")
        return
    winner = eval_report.select(scores)
    if not winner and not slower:
        print("No model below 10s. Review comparison.md before confirming a slower finalist.")
        return
    winner = winner or slower
    lock = RUN / "finalist.json"
    decision = {"encoder": encoder, "model": winner, "development": ev.digest(RUN / "development_summary.json")}
    if lock.exists() and ev.read_json(lock) != decision:
        raise ValueError("The frozen development decision differs. Do not retune against held-out results.")
    ev.write_json(lock, decision)
    eval_report.publish(encoder, development, winner)
    generate(winner, encoder, "holdout")
    scores, held = compare([winner], "holdout")
    eval_report.publish(encoder, development, winner, held)
    if scores[winner]["pending"] or scores[winner]["errors"]:
        print("Held-out reviews pending. Complete holdout.rubric.json and resume.")
        return
    ev.write_json(RUN / "selection.json", {"CHAT_MODEL": winner, "EMBEDDING_MODEL": encoder})
    print(f"Selected {winner} with {encoder}. Restart the backend to refresh cached resources.")


# Expose explicit recovery and review controls.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=llm.MODELS, help="Run just one development model")
    parser.add_argument("--accept-slower", choices=llm.MODELS, help="Use only after reviewing a missed target")
    args = parser.parse_args()
    try:
        with llm.benchmark_waits(RUN / ".state"):
            run(args.only, args.accept_slower)
    except (ValueError, RuntimeError, OSError) as error:
        raise SystemExit(str(error)) from None


if __name__ == "__main__":
    main()
