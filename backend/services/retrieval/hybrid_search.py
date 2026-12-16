import math
from dataclasses import dataclass
from time import perf_counter

from backend.config import CANDIDATE_LIMIT, RRF_K, SCOPED_CANDIDATE_LIMIT
from .vector_search import vector_search
from .bm25_search import bm25_search


@dataclass(frozen=True)
class RankedHit:
    point_id: str
    payload: dict
    qdrant_rank: int | None = None
    bm25_rank: int | None = None
    fused_rank: int | None = None


# Merge matching passage IDs once.
def fuse_hits(dense, lexical, limit):
    dense_ranks = {point.id: rank for rank, point in enumerate(dense, 1)}
    lexical_ranks = {point.id: rank for rank, point in enumerate(lexical, 1)}
    points = {point.id: point for point in (*lexical, *dense)}

    # Prefer dense order on ties.
    def sort_key(point_id):
        ranks = (dense_ranks.get(point_id), lexical_ranks.get(point_id))
        score = sum(1 / (RRF_K + rank) for rank in ranks if rank is not None)
        return (-score, ranks[0] or math.inf, ranks[1] or math.inf, str(point_id))

    order = sorted(points, key=sort_key)[:limit]
    return [RankedHit(str(point_id), points[point_id].payload, dense_ranks.get(point_id),
                      lexical_ranks.get(point_id), rank)
            for rank, point_id in enumerate(order, 1)]


# Reuse dense results across both branches.
def hybrid_search(client, embeddings, index, query, targets, trace, notices, *, dense=None):
    if dense is None:
        dense = vector_search(client, embeddings, query, targets, timing=trace)
    limit = SCOPED_CANDIDATE_LIMIT if len(dense) > 1 else CANDIDATE_LIMIT
    started = perf_counter()
    lexical = bm25_search(index, query, [scope for scope, _ in dense], limit)
    trace["bm25"] = perf_counter() - started
    if not any(lexical):
        notices.append("BM25 found no matching terms for this search.")
    started = perf_counter()
    groups = [(scope, fuse_hits(points, matches, limit))
              for (scope, points), matches in zip(dense, lexical, strict=True)]
    trace["rrf"] = perf_counter() - started
    return groups
