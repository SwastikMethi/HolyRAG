"""Pack complete verses and construct stable citation payloads."""
from uuid import NAMESPACE_URL, uuid5

from backend.config import SETTINGS
from ..generation.citation_service import format_reference
from .data_processing_service import GITA_RESTORATIONS, validated_chapters


# Reuse the cached WordPiece vocabulary.
def load_token_counter():
    from huggingface_hub import hf_hub_download, try_to_load_from_cache
    from tokenizers import BertWordPieceTokenizer

    snowflake = "Snowflake/snowflake-arctic-embed-l"
    vocab = try_to_load_from_cache(snowflake, "vocab.txt")
    if not isinstance(vocab, str):
        vocab = try_to_load_from_cache("sentence-transformers/all-MiniLM-L6-v2", "vocab.txt")
    if not isinstance(vocab, str):
        vocab = hf_hub_download(snowflake, "vocab.txt")
    tokenizer = BertWordPieceTokenizer(vocab, lowercase=True)
    return lambda text: len(tokenizer.encode(text, add_special_tokens=False).ids)


# Pack verses and repeat whole endings.
def chunk_verses(verses, count_tokens, limit, overlap, *, allow_long_verse=False):
    if limit < 1 or not 0 <= overlap < limit:
        raise ValueError("Require a positive limit and overlap below that limit.")
    start = 0
    while start < len(verses):
        end = start
        text = ""
        while end < len(verses):
            candidate = f"{text}\n{verses[end][1]}" if text else verses[end][1]
            if count_tokens(candidate) > limit:
                break
            text = candidate
            end += 1
        if end == start:
            if not allow_long_verse:
                raise ValueError(f"Verse {verses[start][0]} exceeds {limit} tokens.")
            end += 1
        yield verses[start:end]
        if end == len(verses):
            break
        next_start = end
        while next_start > start + 1:
            suffix = "\n".join(text for _, text in verses[next_start - 1:end])
            if count_tokens(suffix) > overlap:
                break
            if count_tokens(f"{suffix}\n{verses[end][1]}") > limit:
                break
            next_start -= 1
        start = next_start


# Attach text and citation metadata.
def passage_payload(corpus, book, name, chapter, verses):
    _, _, edition, source = SETTINGS[corpus]
    numbers = [number for number, _ in verses]
    texts = [text for _, text in verses]
    payload = {
        "corpus": corpus, "edition": edition, "book": book, "book_name": name,
        "chapter": chapter, "verse_start": numbers[0], "verse_end": numbers[-1],
        "verse_numbers": numbers, "verse_texts": texts, "text": "\n".join(texts),
        "reference": format_reference(name, chapter, numbers, edition),
        "source_url": source,
    }
    if corpus == "gita":
        verse_sources = {
            str(number): url
            for (restored_chapter, number), (text, url) in GITA_RESTORATIONS.items()
            if chapter == restored_chapter and (number, text) in verses
        }
        if verse_sources:
            payload["verse_sources"] = verse_sources
    return payload


# Validate all passages before indexing.
def prepare_passages(count_tokens, *, chunk_sizes=None, allow_long_verse=False):
    passages = {}
    for corpus, (limit, overlap, _, _) in SETTINGS.items():
        if chunk_sizes is not None:
            limit, overlap = chunk_sizes[corpus]
        verse_count = 0
        for book, name, chapter, rows in validated_chapters(corpus):
            verse_count += len(rows)
            for verses in chunk_verses(rows, count_tokens, limit, overlap,
                                       allow_long_verse=allow_long_verse):
                payload = passage_payload(corpus, book, name, chapter, verses)
                key = f"{payload['source_url']}#{book}.{chapter}.{payload['verse_start']}"
                point_id = str(uuid5(NAMESPACE_URL, key))
                if point_id in passages:
                    raise ValueError(f"Duplicate passage for {payload['reference']}.")
                passages[point_id] = payload
        if not verse_count:
            raise ValueError(f"No verses found for {corpus}.")
        print(f"{corpus}: {verse_count:,} verses prepared.")
    return passages
