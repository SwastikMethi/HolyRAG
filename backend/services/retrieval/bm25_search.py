import math
import re
from collections import Counter

from backend.config import BM25_B, BM25_K1
from ..shared.db_service import scroll


WORDS = re.compile(r"[^\W_]+")


class BM25Index:
    # Keep the index local and lazy.
    def __init__(self, client=None, *, points=None):
        self.client = client
        self.points = points
        self.groups = None

    # Build lexical statistics from passages.
    def warmup(self):
        groups = {None: []}
        points = self.points if self.points is not None else scroll(self.client)
        for point in points:
            terms = Counter(WORDS.findall(point.payload["text"].casefold()))
            document = (point, terms, terms.total())
            groups[None].append(document)
            groups.setdefault(point.payload["corpus"], []).append(document)
        self.groups = groups

    # Rank keyword matches within scope.
    def search(self, query, corpus, limit):
        if self.groups is None:
            self.warmup()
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


# Search each requested scripture separately.
def bm25_search(index, query, scopes, limit):
    return [index.search(query, scope, limit) for scope in scopes]
