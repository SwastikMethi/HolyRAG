import asyncio
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from evals.evaluate import OUTPUT
from evals.benchmark_service import BenchmarkRuns, RunConflict
from .config import ConfigurationError, HISTORY_MESSAGES, models
from .services.chat_service import compare_turn, open_resources
from .services.retrieval.bm25_search import BM25Index
from .services.shared import llm_service as llm


logger = logging.getLogger(__name__)


class HistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=8000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    history: list[HistoryMessage] = Field(default_factory=list, max_length=HISTORY_MESSAGES)

    # Treat blank input as missing.
    @field_validator("question")
    @classmethod
    def strip_question(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Enter a question.")
        return value


class BenchmarkRequest(BaseModel):
    resume_id: str | None = None


class Score(BaseModel):
    score: Literal[0, 1, 2] | None
    reason: str = Field(max_length=2000)


class GradeRequest(BaseModel):
    method: Literal["semantic", "hybrid"]
    answer_sha256: str
    scores: dict[str, Score]


# Open resources on the worker.
def get_resources(state):
    if state.resources is None:
        resources = open_resources()
        try:
            state.bm25 = BM25Index(resources[0])
        except Exception:
            resources[0].close()
            raise
        state.resources = resources
    return state.resources, state.bm25


# Close Qdrant on its owner.
def close_resources(state):
    if state.resources is not None:
        state.resources[0].close()
        state.resources = None
        state.bm25 = None


# Keep one worker for turn execution.
@asynccontextmanager
async def lifespan(app):
    app.state.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="scripture")
    app.state.resources = None
    app.state.benchmarks = BenchmarkRuns(app.state.worker, lambda: get_resources(app.state),
                                        OUTPUT.parent / "browser", OUTPUT)
    try:
        yield
    finally:
        try:
            with app.state.benchmarks.lock:
                if app.state.benchmarks.active_id:
                    app.state.benchmarks.stop(app.state.benchmarks.active_id)
            await asyncio.get_running_loop().run_in_executor(app.state.worker, close_resources, app.state)
        finally:
            app.state.worker.shutdown(wait=True)


app = FastAPI(lifespan=lifespan)


# Run one turn on the worker.
def run_turn(payload, state, emit):
    try:
        resources, bm25 = get_resources(state)
        history = [
            ("human" if message.role == "user" else "ai", message.content)
            for message in payload.history
        ]
        result = compare_turn(payload.question, history, *resources, bm25=bm25, emit=emit)
        emit({"type": "answer", **result})
    except (llm.ProviderError, ConfigurationError) as error:
        emit({"type": "error", "message": str(error)})
    except (ConnectionError, TimeoutError):
        emit({"type": "error", "message": "Start Ollama on this computer, then try again."})
    except RuntimeError as error:
        detail = str(error)
        if "already accessed" in detail:
            message = "Close the terminal chatbot or ingestion process, then try again."
        elif "scripture index" in detail or "Qdrant index" in detail:
            message = detail
        else:
            logger.exception("Chat turn failed")
            message = "The local chatbot couldn't finish this turn. Check the backend terminal and try again."
        emit({"type": "error", "message": message})
    except Exception:
        logger.exception("Chat turn failed")
        emit({"type": "error", "message": "The local chatbot couldn't finish this turn. Check the backend terminal and try again."})


# Stream progress and final evidence.
@app.post("/api/chat")
async def stream_chat(payload: ChatRequest):
    loop = asyncio.get_running_loop()
    events = asyncio.Queue()

    # Deliver events across the worker boundary.
    def emit(event):
        loop.call_soon_threadsafe(events.put_nowait, event)

    if app.state.benchmarks.active_id is not None:
        raise HTTPException(409, "A benchmark is running. Chat will be available when it stops.")
    future = app.state.worker.submit(run_turn, payload, app.state, emit)

    # Yield complete newline-delimited response objects.
    async def response():
        try:
            while True:
                event = await events.get()
                yield json.dumps(event, ensure_ascii=False) + "\n"
                if event["type"] in {"answer", "error"}:
                    break
        finally:
            future.cancel()

    return StreamingResponse(response(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store"})


# Translate benchmark errors for React.
def benchmark_response(operation, *args):
    try:
        return operation(*args)
    except FileNotFoundError:
        raise HTTPException(404, "Benchmark or case not found.") from None
    except RunConflict as error:
        raise HTTPException(409, str(error)) from None
    except ValueError as error:
        raise HTTPException(422, str(error)) from None


# List available local benchmark reports.
@app.get("/api/evals")
async def list_evals():
    catalog = app.state.benchmarks.list_runs()
    resources = app.state.resources
    if resources:
        settings = getattr(resources[2], "scripture_settings", None)
        if not isinstance(settings, dict):
            settings = llm.chat_settings(llm.LOCAL)
        encoder = getattr(resources[1], "name", "snowflake")
    else:
        try:
            encoder, name = models()
            settings = llm.chat_settings(name)
        except ValueError:
            settings = {"provider": "invalid", "chat_model": "Check backend/.env"}
            encoder = "invalid"
    return {**catalog, "active_model": {**settings, "encoder": str(encoder)}}


# Start or resume a benchmark.
@app.post("/api/evals", status_code=202)
async def start_eval(payload: BenchmarkRequest):
    return {"id": benchmark_response(app.state.benchmarks.start, payload.resume_id)}


# Save a request to stop.
@app.post("/api/evals/{run_id}/stop", status_code=202)
async def stop_eval(run_id: str):
    benchmark_response(app.state.benchmarks.stop, run_id)
    return {"id": run_id}


# Poll progress and comparison scores.
@app.get("/api/evals/{run_id}")
async def eval_detail(run_id: str):
    return benchmark_response(app.state.benchmarks.detail, run_id)


# Load evidence for one question.
@app.get("/api/evals/{run_id}/cases/{case_id}")
async def eval_case(run_id: str, case_id: str):
    return benchmark_response(app.state.benchmarks.case, run_id, case_id)


# Persist the manual rubric scores.
@app.put("/api/evals/{run_id}/cases/{case_id}")
async def grade_eval_case(run_id: str, case_id: str, payload: GradeRequest):
    scores = {name: score.model_dump() for name, score in payload.scores.items()}
    return benchmark_response(app.state.benchmarks.grade, run_id, case_id, payload.method,
                              payload.answer_sha256, scores)
