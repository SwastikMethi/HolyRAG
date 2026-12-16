from time import perf_counter

from backend.config import CANDIDATE_LIMIT, COLLECTION, SCOPED_CANDIDATE_LIMIT


# Embed once across scripture scopes.
def vector_search(client, embeddings, query, targets, *, timing=None):
    from qdrant_client import models

    started = perf_counter()
    vector = embeddings.embed_query(query)
    if timing is not None:
        timing["embedding"] = perf_counter() - started
    groups = []
    for corpus in targets or [None]:
        scope = models.Filter(must=[models.FieldCondition(
            key="corpus", match=models.MatchValue(value=corpus),
        )]) if corpus else None
        limit = SCOPED_CANDIDATE_LIMIT if len(targets) > 1 else CANDIDATE_LIMIT
        result = client.query_points(COLLECTION, query=vector, query_filter=scope,
                                     limit=limit, with_payload=True)
        groups.append((corpus, result.points))
    return groups
