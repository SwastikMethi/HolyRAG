import math
import re
from collections import Counter
from dataclasses import dataclass

from .ingestion import COLLECTION


RRF_K = 60
BM25_K1 = 1.2
BM25_B = 0.75
WORDS = re.compile(r"[^\W_]+")


@dataclass(frozen=True)
class RankedHit:
    point_id: str
    payload: dict
    qdrant_rank: int | None = None
    bm25_rank: int | None = None
    fused_rank: int | None = None


class BM25Index:
    # Keep the index local and lazy.
    def __init__(self, client):
        self.client = client
        self.groups = None

    # Read indexed text without vectors.
    def _load(self):
        groups = {None: []}
        offset = None
        while True:
            points, offset = self.client.scroll(COLLECTION, offset=offset, limit=256,
                                                with_payload=True, with_vectors=False)
            for point in points:
                terms = Counter(WORDS.findall(point.payload["text"].casefold()))
                document = (point, terms, terms.total())
                groups[None].append(document)
                groups.setdefault(point.payload["corpus"], []).append(document)
            if offset is None:
                break
        self.groups = groups

    # Rank keyword matches within scope.
    def search(self, query, corpus, limit):
        if self.groups is None:
            self._load()
        documents = self.groups.get(corpus, [])
        if not documents:
            return []
        terms = sorted(set(WORDS.findall(query.casefold())))
        size = len(documents)
        average = sum(length for _, _, length in documents) / size or 1
        frequency = {term: sum(term in counts for _, counts, _ in documents) for term in terms}
        weights = {term: math.log1p((size - count + 0.5) / (count + 0.5))
                   for term, count in frequency.items() if count}
        scored = []
        for point, counts, length in documents:
            norm = BM25_K1 * (1 - BM25_B + BM25_B * length / average)
            score = sum(weight * counts[term] * (BM25_K1 + 1) / (counts[term] + norm)
                        for term, weight in weights.items() if term in counts)
            if score:
                scored.append((score, point))
        scored.sort(key=lambda item: (-item[0], str(item[1].id)))
        return [point for _, point in scored[:limit]]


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
