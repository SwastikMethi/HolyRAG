from functools import lru_cache

from backend.config import DATA, PASSAGE_LIMIT, SCOPED_PASSAGE_LIMIT, RERANK_MODEL


# Load MiniLM from disk once.
@lru_cache(maxsize=2)
def load_reranker(device="cpu"):
    from huggingface_hub import snapshot_download
    from huggingface_hub.errors import LocalEntryNotFoundError
    from sentence_transformers import CrossEncoder

    local = DATA / "models" / RERANK_MODEL.split("/")[-1]
    try:
        folder = str(local) if (local / "model.safetensors").is_file() else snapshot_download(
            RERANK_MODEL, local_files_only=True)
    except LocalEntryNotFoundError as error:
        raise OSError("MiniLM model weights are absent from the local cache.") from error
    return CrossEncoder(folder, device=device, max_length=512, local_files_only=True)


# Score query and passage pairs.
def score_passages(pairs):
    return load_reranker().predict(pairs, show_progress_bar=False)


# Format ranks for terminal readers.
def rank_line(reference, qdrant, minilm, position):
    parts = [reference, f"Qdrant #{qdrant}"]
    if minilm is not None:
        parts.append(f"MiniLM #{minilm}")
    if position is not None:
        parts.append(f"Llama #{position}")
    return " | ".join(parts)


# Select evidence and show rankings.
def rank_passages(groups, query, score, report, *, candidates_out=None, fallback="Qdrant ranks"):
    pairs = [(query, item["text"])
             for scope, candidates in groups for item in candidates]
    if not pairs:
        return []
    try:
        scores = [float(value) for value in score(pairs)]
        if len(scores) != len(pairs):
            raise ValueError("The score count does not match the candidates.")
    except (ImportError, OSError, RuntimeError, ValueError):
        scores = None
        report(f"MiniLM unavailable. Using {fallback}.")
    selected, offset = [], 0
    for corpus, candidates in groups:
        limit = SCOPED_PASSAGE_LIMIT if len(groups) > 1 else PASSAGE_LIMIT
        ranked = list(enumerate(candidates, 1))
        if scores is not None:
            ranked.sort(key=lambda item: -scores[offset + item[0] - 1])
        offset += len(candidates)
        if candidates_out is None:
            report(f"{corpus.title()} passage ranks" if corpus else "Passage ranks")
        for rank, (original, passage) in enumerate(ranked, 1):
            minilm = rank if scores is not None else None
            position = None
            if rank <= limit:
                selected.append(passage)
                position = len(selected)
            if candidates_out is None:
                report(rank_line(passage["reference"], original, minilm, position))
            else:
                candidates_out.append((passage, original, minilm, corpus))
    return selected
