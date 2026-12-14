import json
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen
from uuid import NAMESPACE_URL, uuid5


DATA = Path(__file__).resolve().parents[2] / "data"
RAW = DATA / "raw"
INDEX = DATA / "index.json"
QDRANT = DATA / "qdrant"
COLLECTION = "scripture_v1"
EMBED_MODEL = "snowflake-arctic-embed:latest"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

GITA_SOURCE = (
    "https://raw.githubusercontent.com/ravisiyer/gita-data/"
    "710247be849cd03009e42a75b16d7cc7635a2bfb/data/v1/"
)
# Cross-check against Purohit's published translation.
GITA_RESTORATIONS = {
    (1, 7): (
        "Further, take note of all those captains who have ranged themselves on our side, O best of Spiritual Guides! The leaders of my army. I will name them for you.",
        "https://heritage.iitk.ac.in/SBG/1.7?script=ta",
    ),
    (16, 6): (
        "All beings are of two classes: Godly and godless. The Godly I have described; I will now describe the other.",
        "https://gitaguidance.com/gita/chapter-16/verse-6",
    ),
}
QURAN_SOURCE = (
    "https://raw.githubusercontent.com/risan/quran-json/"
    "6523a9ad3b73bb7e8cb3a9cdf0ea774b8bab3123/data/extra/english_pickthall.json"
)
BIBLE_SOURCE = (
    "https://raw.githubusercontent.com/midvash/bible-data/"
    "9586bd8228a747962df1ee8692730422fb7eb2ec/versions/en/web/web.json"
)
SETTINGS = {
    "gita": (384, 88, "Purohit", GITA_SOURCE + "translation.json"),
    "quran": (448, 80, "Pickthall", QURAN_SOURCE),
    "bible": (320, 56, "WEB", BIBLE_SOURCE),
}


# Publish complete files in one step.
def write_bytes(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        pending = Path(temporary.name)
        try:
            temporary.write(content)
            temporary.close()
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)


# Download and cache source JSON.
def download_json(name, url):
    path = RAW / f"{name}.json"
    if path.exists():
        return json.loads(path.read_bytes())
    request = Request(url, headers={"User-Agent": "scripture-rag/1.0"})
    with urlopen(request, timeout=30) as response:
        content = response.read()
    data = json.loads(content)
    write_bytes(path, content)
    return data


# Join Gita translations by verse.
def gita_chapters(verses, translations):
    english = {
        row["verse_id"]: row["description"].strip()
        for row in translations if row["author_id"] == 21 and row["language_id"] == 1
    }
    chapters = defaultdict(list)
    for row in verses:
        chapter, verse = row["chapter_number"], row["verse_number"]
        text = english.get(row["id"], "")
        if not text or text.casefold() == "no changes needed.":
            restored = GITA_RESTORATIONS.get((chapter, verse))
            text = restored[0] if restored else ""
        if not text:
            print(f"Skipping Gita {chapter}:{verse}: English translation unavailable.")
            continue
        chapters[chapter].append((verse, text))
    for chapter, rows in chapters.items():
        yield "Gita", "Gita", chapter, rows


# Read chapters with source coordinates.
def load_chapters(corpus):
    if corpus == "gita":
        verses = download_json("gita-verses", GITA_SOURCE + "verse.json")
        translations = download_json("gita-translations", GITA_SOURCE + "translation.json")
        yield from gita_chapters(verses, translations)
    elif corpus == "quran":
        data = download_json("quran", QURAN_SOURCE)
        for chapter, rows in data.items():
            yield "Quran", "Quran", int(chapter), [(row["verse"], row["text"]) for row in rows]
    else:
        data = download_json("bible", BIBLE_SOURCE)
        for book in data["books"]:
            for chapter in book["chapters"]:
                yield book["book"], book["englishName"], chapter["chapter"], [
                    (row["number"], row["text"]) for row in chapter["verses"]
                ]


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
def chunk_verses(verses, count_tokens, limit, overlap):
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
            raise ValueError(f"Verse {verses[start][0]} exceeds {limit} tokens.")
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


# Format references without hiding gaps.
def format_reference(name, chapter, numbers, edition):
    spans = []
    for number in numbers:
        if spans and number == spans[-1][1] + 1:
            spans[-1][1] = number
        else:
            spans.append([number, number])
    references = ", ".join(str(first) if first == last else f"{first}–{last}"
                           for first, last in spans)
    return f"{name} {chapter}:{references} ({edition})"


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
def prepare_passages(count_tokens):
    passages = {}
    for corpus, (limit, overlap, _, _) in SETTINGS.items():
        verse_count = 0
        for book, name, chapter, rows in load_chapters(corpus):
            rows = sorted((number, text.strip()) for number, text in rows)
            if any(not text for _, text in rows) or len({n for n, _ in rows}) != len(rows):
                raise ValueError(f"Blank or duplicate verses in {name} {chapter}.")
            verse_count += len(rows)
            for verses in chunk_verses(rows, count_tokens, limit, overlap):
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


# Embed and upsert changed passages.
def index_passages(passages, *, embeddings=None, path=QDRANT, size=1024):
    from langchain_ollama import OllamaEmbeddings
    from qdrant_client import QdrantClient, models

    embeddings = embeddings or OllamaEmbeddings(model=EMBED_MODEL)
    client = QdrantClient(path=str(path))
    try:
        if not client.collection_exists(COLLECTION):
            client.create_collection(COLLECTION, vectors_config=models.VectorParams(
                size=size, distance=models.Distance.COSINE,
            ))
        ids = list(passages)
        for start in range(0, len(ids), 32):
            batch = ids[start:start + 32]
            stored = {str(point.id): point.payload for point in
                      client.retrieve(COLLECTION, ids=batch, with_payload=True)}
            pending = [point_id for point_id in batch
                       if stored.get(point_id) != passages[point_id]]
            if not pending:
                continue
            vectors = embeddings.embed_documents([passages[point_id]["text"] for point_id in pending])
            if len(vectors) != len(pending) or any(len(vector) != size for vector in vectors):
                raise ValueError("Unexpected embedding dimensions.")
            points = [models.PointStruct(id=point_id, vector=vector, payload=passages[point_id])
                      for point_id, vector in zip(pending, vectors, strict=True)]
            client.upsert(COLLECTION, points=points, wait=True)
            print(f"Indexed through {start + len(batch):,}/{len(ids):,} passages.", flush=True)
        # Retire chunks shifted by restorations.
        if path == QDRANT and client.count(COLLECTION, exact=True).count > len(passages):
            chapters = sorted({chapter for chapter, _ in GITA_RESTORATIONS})
            scope = models.Filter(must=[
                models.FieldCondition(key="corpus", match=models.MatchValue(value="gita")),
                models.FieldCondition(key="chapter", match=models.MatchAny(any=chapters)),
                models.FieldCondition(key="source_url", match=models.MatchValue(value=SETTINGS["gita"][3])),
            ])
            previous, _ = client.scroll(COLLECTION, scroll_filter=scope, limit=100, with_payload=False)
            stale = [point.id for point in previous if str(point.id) not in passages]
            if stale:
                client.delete(COLLECTION, points_selector=models.PointIdsList(points=stale), wait=True)
                print(f"Retired {len(stale)} superseded Gita passages.")
        if client.count(COLLECTION, exact=True).count != len(passages):
            raise RuntimeError("Qdrant passage count differs from the source data.")
    finally:
        client.close()


# Build the local scripture index.
def main():
    passages = prepare_passages(load_token_counter())
    index_passages(passages)
    counts = Counter(payload["corpus"] for payload in passages.values())
    books = {payload["book_name"]: payload["book"] for payload in passages.values()
             if payload["corpus"] == "bible"}
    write_bytes(INDEX, json.dumps({"counts": counts, "books": books}).encode("utf-8"))
    print(f"Ready: {sum(counts.values()):,} passages in local Qdrant at {QDRANT}.")


if __name__ == "__main__":
    try:
        main()
    except ImportError as error:
        raise SystemExit(f"Install requirements first: python -m pip install -r backend/requirements.txt\n{error}")
    except Exception as error:
        raise SystemExit(f"Ingestion failed: {error}") from error
