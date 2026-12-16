import logging
from time import perf_counter

from ..shared import llm_service as llm
from .citation_service import resolve_answer, source_urls

logger = logging.getLogger(__name__)


# Create metadata for ranked evidence.
def evidence_row(passage, qdrant, minilm, scope, position, hit):
    return {"reference": passage["reference"], "corpus": passage["corpus"], "text": passage["text"],
            "book": passage["book"], "chapter": passage["chapter"], "verse_numbers": passage["verse_numbers"],
            "urls": source_urls(passage), "qdrant_rank": hit.qdrant_rank if hit else qdrant,
            "bm25_rank": hit.bm25_rank if hit else None, "fused_rank": hit.fused_rank if hit else None,
            "point_id": hit.point_id if hit else None, "minilm_rank": minilm,
            "rank_scope": scope, "llama_position": position}


# Build context and answer output.
def finish_answer(question, query, answer, passages, candidates, notices, targets, *,
                  exact, emit, retrieval_seconds, hit_by_payload=None, method=None, generate=True):
    if exact:
        candidates = [(passage, None, None, None) for passage in passages]
    context = "\n\n".join(
        f"[{number}] {passage['reference'].rsplit(' (', 1)[0]}\n{passage['text']}"
        for number, passage in enumerate(passages, 1)
    )
    oversized = exact and len((context + question + query).encode("utf-8")) > 21000
    positions = {} if oversized else {id(passage): num for num, passage in enumerate(passages, 1)}
    hits = hit_by_payload or {}
    evidence = [
        evidence_row(passage, qdrant, minilm, scope, positions.get(id(passage)), hits.get(id(passage)))
        for passage, qdrant, minilm, scope in candidates
    ]
    mode = "exact" if exact else "semantic"
    tag = {"method": method} if method else {}
    emit({"type": "evidence", **tag, "mode": mode, "evidence": evidence, "notices": notices})
    result = {"answer": "", "citations": [], "evidence": evidence, "notices": notices, "mode": mode,
              "seconds": {"retrieval": retrieval_seconds, "generation": 0.0}}
    if not generate:
        return result
    if oversized:
        result["answer"] = "That verse selection is too long for one answer. Ask for a shorter range."
    elif passages:
        emit({"type": "status", **tag, "phase": "answering"})
        started = perf_counter()
        try:
            reply = answer.invoke({"question": question, "query": query, "passages": context})
            required = targets if not exact and len(targets) > 1 else ()
            result["answer"], result["citations"] = resolve_answer(
                reply, passages, exact=exact, required_corpora=required)
        except llm.ProviderError:
            raise
        except Exception:
            if method is None:
                raise
            logger.exception("%s answer generation failed", method)
            result["error"] = "The answer model failed. Check the backend."
        finally:
            result["seconds"]["generation"] = perf_counter() - started
    else:
        result["answer"] = "I couldn't find matching passages in the index."
    return result
