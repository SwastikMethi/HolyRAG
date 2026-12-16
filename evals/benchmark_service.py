import hashlib
import logging
import re
from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from uuid import uuid4

from backend import config
from backend.services import chat_service
from backend.config import BM25_B, BM25_K1, RRF_K
from . import evaluate, metrics


logger = logging.getLogger(__name__)
LEGACY_ID = "previous"
RUN_ID = re.compile(r"[0-9a-f]{32}")
ACTIVE = {"queued", "running", "stopping"}


class RunConflict(RuntimeError):
    pass


# Detect ranks missing after fallback.
def reranker_unavailable(branch):
    evidence = branch.get("evidence", ())
    return bool(evidence and all(row.get("minilm_rank") is None for row in evidence))


# Retry errors and failed lookups.
def case_needs_retry(row):
    return not metrics.completed(row) or row.get("metrics", {}).get("passed") is False


class BenchmarkRuns:
    # Keep job state beside checkpoints.
    def __init__(self, executor, resources, directory, legacy):
        self.executor = executor
        self.resources = resources
        self.directory = directory
        self.legacy = legacy
        self.lock = RLock()
        self.active_id = None
        fixture = evaluate.SUITE.read_bytes()
        self.suite_sha256 = hashlib.sha256(fixture).hexdigest()
        self.cases = evaluate.load_cases(Namespace(suite=evaluate.SUITE, case=[], category=[], limit=None),
                                         text=fixture.decode("utf-8"))
        self.legacy_report = None
        self.catalog = None

    # Resolve only server-issued report IDs.
    def _path(self, run_id):
        if not RUN_ID.fullmatch(run_id):
            raise FileNotFoundError(run_id)
        return self.directory / f"{run_id}.json"

    # Load reports and recover interrupted state.
    def _read(self, run_id):
        if run_id == LEGACY_ID:
            if self.legacy_report is None:
                archive = evaluate.read_json(self.legacy)
                metrics.rescore_report(archive)
                rubric = evaluate.rubric_path(self.legacy)
                archive.update(id=run_id, label="Previous benchmark", status="completed", readonly=True,
                               reviews=evaluate.read_json(rubric)["reviews"] if rubric.is_file() else {})
                self.legacy_report = archive
            return self.legacy_report
        report = evaluate.read_json(self._path(run_id))
        if report["status"] in ACTIVE and self.active_id != run_id:
            report.update(status="paused", current_case=None)
        return report

    # Save each checkpoint atomically.
    def _save(self, report):
        evaluate.write_json(self._path(report["id"]), report)
        if self.catalog is not None:
            self.catalog[report["id"]] = self._catalog_entry(report)

    # Keep only the catalog fields.
    def _catalog_entry(self, report):
        return {key: report[key] for key in ("id", "label", "status", "readonly", "created_at")}

    # List saved runs without passages.
    def list_runs(self):
        with self.lock:
            if self.catalog is None:
                self.catalog = {path.stem: self._catalog_entry(self._read(path.stem))
                                for path in self.directory.glob("*.json") if RUN_ID.fullmatch(path.stem)}
            reports = sorted(self.catalog.values(), key=lambda report: report["created_at"], reverse=True)
            if self.legacy.is_file():
                reports.append({"id": LEGACY_ID, "label": "Previous benchmark",
                                "status": "completed", "readonly": True})
            return {"active_id": self.active_id, "suite_count": len(self.cases),
                    "runs": [{key: report[key] for key in ("id", "label", "status", "readonly")}
                             for report in reports]}

    # Create or resume one benchmark.
    def start(self, resume_id=None):
        with self.lock:
            if self.active_id is not None:
                raise RunConflict("A benchmark is already running.")
            if resume_id:
                report = self._read(resume_id)
                if report["readonly"] or report["status"] not in {"paused", "failed", "completed_with_errors"}:
                    raise RunConflict("This benchmark cannot be resumed.")
            else:
                created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
                report = {"id": uuid4().hex, "label": "Benchmark " + created_at[:16].replace("T", " ") + " UTC",
                          "created_at": created_at, "readonly": False, "cases": self.cases, "results": {},
                          "settings": None, "reviews": {}, "summary": metrics.summarize(self.cases, {})}
            run_id = report["id"]
            report.update(status="queued", current_case=None, error=None)
            self._save(report)
            self.active_id = run_id
            try:
                self.executor.submit(self._run, run_id)
            except RuntimeError:
                self.active_id = None
                report.update(status="paused")
                self._save(report)
                raise
            return run_id

    # Stop between cases, including shutdown.
    def stop(self, run_id):
        with self.lock:
            if self.active_id != run_id:
                raise RunConflict("This benchmark is not running.")
            report = self._read(run_id)
            report["status"] = "stopping"
            self._save(report)

    # Record comparable model and index settings.
    def _settings(self, resources):
        client, embeddings, model, _ = resources
        path = client.init_options.get("path")
        database = config.QDRANT if path is None else Path(path)
        database = database / "collection" / config.COLLECTION / "storage.sqlite"
        settings = getattr(model, "scripture_settings", None) or {
            "provider": "ollama", "chat_model": model.model, "temperature": model.temperature,
            "max_output_tokens": model.num_predict, "context_window": model.num_ctx, "threads": model.num_thread}
        return {"suite_sha256": self.suite_sha256, "index_sha256": evaluate.digest(config.INDEX),
                "qdrant_sha256": evaluate.digest(database), **settings,
                "embedding_model": embeddings.model, "reranker_model": config.RERANK_MODEL,
                "method_order": "alternating", "warmup": True, "generate": True, "benchmark_version": 1,
                "retrieval": {"candidates_single_scope": config.CANDIDATE_LIMIT,
                              "candidates_per_comparison_scope": config.SCOPED_CANDIDATE_LIMIT,
                              "llama_passages_single_scope": config.PASSAGE_LIMIT,
                              "llama_passages_per_comparison_scope": config.SCOPED_PASSAGE_LIMIT,
                              "bm25_k1": BM25_K1, "bm25_b": BM25_B, "rrf_k": RRF_K}}

    # Run cases on the Qdrant worker.
    def _run(self, run_id):
        outcome, error = "completed", None
        try:
            with self.lock:
                report = self._read(run_id)
                if report["status"] == "stopping":
                    outcome = "paused"
                    return
                report.update(status="running", current_case="warmup")
                self._save(report)
            resources, bm25 = self.resources()
            settings = self._settings(resources)
            with self.lock:
                report = self._read(run_id)
                if report["settings"] is not None and report["settings"] != settings:
                    raise RunConflict("The fixture, index, or model changed. Start a new benchmark.")
                report["settings"] = settings
                self._save(report)
            warmup = chat_service.compare_turn(
                "What does the Bhagavad Gita say about staying calm?", [], *resources,
                bm25=bm25, include_query_time=True)
            if any(branch.get("error") for branch in warmup["results"].values()):
                raise RunConflict("Benchmark warm-up failed. Check model access and the backend, then resume.")
            if any(reranker_unavailable(branch) for branch in warmup["results"].values()):
                raise RunConflict("MiniLM is unavailable. Check the backend, then resume the benchmark.")

            thematic_index = 0
            for case in report["cases"]:
                case_id = case["id"]
                hybrid_first = thematic_index % 2 == 1
                thematic_index += case["category"] != "exact"
                with self.lock:
                    report = self._read(run_id)
                    if report["status"] == "stopping":
                        outcome = "paused"
                        break
                    prior = report["results"].get(case_id)
                    if prior and not case_needs_retry(prior):
                        continue
                    report["current_case"] = case_id
                    self._save(report)
                row = evaluate.run_case(case, resources, bm25, hybrid_first=hybrid_first, include_query_time=True)
                if any(reranker_unavailable(branch) for branch in row.get("results", {}).values()):
                    row["error"] = "MiniLM was unavailable for this case. Resume the benchmark to retry it."
                with self.lock:
                    report = self._read(run_id)
                    report["results"][case_id] = row
                    report["summary"] = metrics.summarize(report["cases"], report["results"])
                    completed_pairs = {key: value for key, value in report["results"].items()
                                       if metrics.completed(value)}
                    report["reviews"] = metrics.rubric_entries(completed_pairs, report["reviews"])
                    self._save(report)
            if outcome == "completed" and any(case_needs_retry(row) for row in report["results"].values()):
                outcome = "completed_with_errors"
        except Exception as failure:
            outcome = "failed"
            if "already accessed" in str(failure):
                error = "Close the other process using Qdrant, then resume this benchmark."
            elif isinstance(failure, (RunConflict, ConnectionError, RuntimeError, OSError)):
                error = str(failure)
            else:
                error = "The benchmark could not continue. Check the backend terminal, then resume."
            logger.exception("Benchmark %s failed", run_id)
        finally:
            with self.lock:
                try:
                    report = self._read(run_id)
                    report.update(status=outcome, current_case=None, error=error)
                    self._save(report)
                finally:
                    self.active_id = None

    # Return the summary without passage bodies.
    def detail(self, run_id):
        with self.lock:
            report = self._read(run_id)
            data = {key: report.get(key) for key in ("id", "label", "status", "readonly", "settings",
                                                    "current_case", "error", "summary")}
            data["manual"] = metrics.manual_summary(report["reviews"])
            data["rubric"] = metrics.RUBRIC
            cases = []
            for case in report["cases"]:
                case_id = case["id"]
                row = report["results"].get(case_id)
                if case_id == data["current_case"]:
                    status = "running"
                elif row is None:
                    status = "pending"
                elif not metrics.completed(row):
                    status = "failed"
                elif case["category"] == "exact":
                    status = "passed" if row["metrics"]["passed"] else "failed"
                else:
                    status = "completed"
                cases.append({"id": case_id, "question": case["question"], "category": case["category"],
                              "status": status})
            return {**data, "cases": cases}

    # Load one case and its reviews.
    def case(self, run_id, case_id):
        with self.lock:
            report = self._read(run_id)
            case = next((item for item in report["cases"] if item["id"] == case_id), None)
            if case is None:
                raise FileNotFoundError(case_id)
            return {"case": case, "result": report["results"].get(case_id),
                    "reviews": report["reviews"].get(case_id, {})}

    # Confirm grades match the displayed answer.
    def grade(self, run_id, case_id, method, checksum, scores):
        with self.lock:
            report = self._read(run_id)
            if report["readonly"]:
                raise RunConflict("The previous benchmark is read-only.")
            entry = report["reviews"].get(case_id, {}).get(method)
            if entry is None or entry["answer_sha256"] != checksum:
                raise RunConflict("The answer changed. Reload this case before grading.")
            metrics.manual_summary({case_id: {method: {"scores": scores}}})
            entry["scores"] = scores
            self._save(report)
            return self.case(run_id, case_id)
