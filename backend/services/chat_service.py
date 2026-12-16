"""Resolve one question and coordinate the requested retrieval branches."""
import json
import logging
from time import perf_counter

from backend import config
from .generation.answer_service import finish_answer
from .generation.prompt_templates import chat_prompts
from .retrieval.bm25_search import BM25Index
from .retrieval.hybrid_search import RankedHit, hybrid_search
from .retrieval.query_rephrase import resolve_query
from .retrieval.reranker_service import rank_passages, score_passages
from .retrieval.vector_search import vector_search
from .retrieval.verse_lookup import lookup_verses, parse_references
from .shared import llm_service as llm
from .shared.db_service import BUILD, open_client
from .shared.embedding_service import Encoder

logger = logging.getLogger(__name__)


# Open resources on their owning worker.
def open_resources(*, qdrant_path=None, encoder=None, chat_model=None, limit=512, context=8192,
                   threads=None, use_chat=True):
    if not config.INDEX.is_file():
        raise RuntimeError("Missing scripture index. " + BUILD)
    _, name = config.models(encoder, chat_model)
    index = json.loads(config.INDEX.read_bytes())
    client = open_client(qdrant_path or config.QDRANT, expected=sum(index["counts"].values()))
    try:
        model = llm.create_chat(name, limit, context, threads) if use_chat else None
        return client, Encoder(), model, index["books"]
    except Exception:
        client.close()
        raise


# Return one semantic or exact answer.
def answer_turn(question, history, client, embeddings, model, books, *, score=score_passages,
                emit=lambda event: None):
    turn = compare_turn(question, history, client, embeddings, model, books,
                        score=score, emit=emit, semantic_only=True)
    return turn["results"]["semantic"] if "results" in turn else turn


# Compare branches with shared query work.
def compare_turn(question, history, client, embeddings, model, books, *, bm25=None,
                 score=score_passages, emit=lambda event: None, generate=True,
                 hybrid_first=False, include_query_time=False, frozen_query=None, semantic_only=False):
    rewrite, answer = (None, None)
    if model is not None and (generate or frozen_query is None):
        rewrite, answer = chat_prompts(model)
    emit({"type": "status", "phase": "lookup"})
    history = history[-config.HISTORY_MESSAGES:]
    query_started = perf_counter()
    query, search_query, targets, exact = frozen_query or resolve_query(question, history, rewrite)
    started = perf_counter()
    trace = {"resolved": query, "search": search_query, "targets": targets, "rewrite": started - query_started}
    if exact:
        references, notices = parse_references(search_query, books)
        passages = lookup_verses(client, references, notices.append)
        result = finish_answer(question, query, answer, passages, [], notices, targets, exact=True,
                               emit=emit, retrieval_seconds=perf_counter() - started, generate=generate)
        return {**result, "trace": trace}

    if not semantic_only:
        emit({"type": "comparison"})
    dense = vector_search(client, embeddings, search_query, targets, timing=trace)
    dense_seconds = perf_counter() - (query_started if include_query_time else started)
    trace["dense"] = perf_counter() - started
    results = {}
    methods = ("semantic",) if semantic_only else (
        ("hybrid", "semantic") if hybrid_first else ("semantic", "hybrid"))
    for method in methods:
        started = perf_counter()
        notices, candidates = [], []
        try:
            if method == "hybrid":
                emit({"type": "status", "method": method, "phase": "lookup"})
                bm25 = bm25 if bm25 is not None else BM25Index(client)
                groups = hybrid_search(client, embeddings, bm25, search_query, targets,
                                       trace, notices, dense=dense)
            else:
                groups = [(scope, [RankedHit(str(point.id), point.payload, rank)
                                   for rank, point in enumerate(points, 1)]) for scope, points in dense]
            emit({"type": "status", "method": method, "phase": "reranking"})
            payloads = [(scope, [hit.payload for hit in hits]) for scope, hits in groups]
            hit_by_payload = {id(hit.payload): hit for _, hits in groups for hit in hits}
            rerank_started = perf_counter()
            passages = rank_passages(payloads, search_query, score, notices.append, candidates_out=candidates,
                                     fallback="fused ranks" if method == "hybrid" else "Qdrant ranks")
            trace[method + "_rerank"] = perf_counter() - rerank_started
            result = finish_answer(question, query, answer, passages, candidates, notices, targets,
                                   exact=False, emit=emit, method=None if semantic_only else method,
                                   generate=generate, hit_by_payload=hit_by_payload,
                                   retrieval_seconds=dense_seconds + perf_counter() - started)
            results[method] = result
        except llm.ProviderError:
            raise
        except Exception:
            if semantic_only:
                raise
            logger.exception("%s retrieval failed", method)
            results[method] = {"error": f"{method.title()} search couldn’t finish. Check the backend terminal.",
                               "evidence": [], "citations": [], "notices": notices}
        emit({"type": "result", "method": method, **results[method]})
    return {"mode": "comparison", "results": results, "trace": trace}
