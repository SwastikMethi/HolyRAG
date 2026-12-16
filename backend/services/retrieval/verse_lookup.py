import re

from backend.config import COLLECTION
from ..generation.citation_service import format_reference


CORPUS_NAMES = {
    "gita": r"\b(?:bhagavad\s+)?gita\b",
    "quran": r"\b(?:qur['’]?an|koran)\b",
    "bible": r"\b(?:bible|biblical|old testament|new testament|web)\b",
}


VERSE_REFERENCE = re.compile(r"\b(\d+):(\d+)\b(?:\s*[-–—]\s*(?:(\d+):)?(\d+)\b(?!\s*:))?")
VERSE_LIST_ITEM = re.compile(r"\s*,\s*(\d+)\b(?!\s*:)(?:\s*[-–—]\s*(\d+)\b(?!\s*:))?")


# Find explicitly named scripture collections.
def named_corpora(question):
    return [corpus for corpus, pattern in CORPUS_NAMES.items()
            if re.search(pattern, question, re.IGNORECASE)]


# Resolve scripture names before references.
def named_scope(prefix, books):
    prefix = prefix.rstrip(" \t:,")
    prefix = re.sub(r"\b(?:chapter|surah|verse)\s*$", "", prefix, flags=re.IGNORECASE).rstrip()
    prefix = re.sub(r"['’]s$", "", prefix, flags=re.IGNORECASE)
    for corpus, name in (("gita", "Gita"), ("quran", "Quran")):
        if re.search(CORPUS_NAMES[corpus] + "$", prefix, re.IGNORECASE):
            return corpus, name, name
    aliases = sorted(((alias, book, name) for name, book in books.items()
                      for alias in (name, book)), key=lambda item: -len(item[0]))
    for alias, book, name in aliases:
        if re.search(r"(?<!\w)" + re.escape(alias) + "$", prefix, re.IGNORECASE):
            return "bible", book, name
    if books.get("Psalms") == "Ps" and re.search(r"\bpsalm$", prefix, re.IGNORECASE):
        return "bible", "Ps", "Psalms"
    return None


# Parse ordered verse lists and ranges.
def parse_references(question, books):
    references, notices = [], []
    scope, previous_end = None, 0
    for match in VERSE_REFERENCE.finditer(question):
        prefix = question[previous_end:match.start()]
        explicit = named_scope(prefix, books)
        if explicit:
            scope = explicit
        elif not re.fullmatch(r"(?:[\s,;&]+|\b(?:and|or|also|plus|then|verses?)\b)*",
                              prefix, re.IGNORECASE):
            scope = None
        previous_end = match.end()
        label = match[0]
        if not scope:
            notices.append(f"Specify a scripture or Bible book for {label}.")
            continue
        if re.match(r"\s*[-–—]", question[match.end():]):
            notices.append(f"Use a complete verse reference or range after {label}.")
            continue
        chapter, verse = int(match[1]), int(match[2])
        start = (chapter, verse)
        end = (int(match[3] or chapter), int(match[4] or verse))
        if min(*start, *end) < 1 or end < start:
            notices.append(f"Invalid verse range {label} in {scope[2]}.")
            continue
        references.append((scope, start, end))
        while item := VERSE_LIST_ITEM.match(question, previous_end):
            first = int(item[1])
            last = int(item[2] or item[1])
            if first < 1 or last < first:
                notices.append(f"Invalid verse range {item[0].strip(' ,')} in {scope[2]}.")
            else:
                references.append((scope, (end[0], first), (end[0], last)))
            previous_end = item.end()
    return references, notices


# Collect exact verses and their sources.
def lookup_verses(client, references, report):
    from qdrant_client import models

    selected = {}
    for (corpus, book, name), start, end in references:
        scope = models.Filter(must=[
            models.FieldCondition(key="corpus", match=models.MatchValue(value=corpus)),
            models.FieldCondition(key="book", match=models.MatchValue(value=book)),
            models.FieldCondition(key="chapter", range=models.Range(gte=start[0], lte=end[0])),
        ])
        matches, bounds, offset = {}, {}, None
        while True:
            points, offset = client.scroll(COLLECTION, scroll_filter=scope, offset=offset,
                                           limit=128, with_payload=True)
            for point in points:
                passage = point.payload
                chapter = passage["chapter"]
                numbers = passage["verse_numbers"]
                bounds[chapter] = max(bounds.get(chapter, 0), numbers[-1])
                for number, text in zip(numbers, passage["verse_texts"], strict=True):
                    coordinate = (chapter, number)
                    if start <= coordinate <= end and coordinate not in matches:
                        matches[coordinate] = {
                            **passage, "text": text, "verse_numbers": [number],
                            "verse_start": number, "verse_end": number, "verse_texts": [text],
                            "reference": format_reference(name, chapter, [number], passage["edition"]),
                            "source_url": passage.get("verse_sources", {}).get(
                                str(number), passage["source_url"]),
                            "verse_sources": {},
                        }
            if offset is None:
                break
        missing = {coordinate for coordinate in (start, end) if coordinate not in matches}
        for chapter, last in bounds.items():
            first = start[1] if chapter == start[0] else 1
            last = min(last, end[1]) if chapter == end[0] else last
            missing.update((chapter, number) for number in range(first, last + 1)
                           if (chapter, number) not in matches)
        if missing:
            formatted = ", ".join(f"{chapter}:{number}" for chapter, number in sorted(missing))
            report(f"Unavailable in {name}: {formatted}.")
        for coordinate, passage in sorted(matches.items()):
            selected.setdefault((corpus, book, coordinate), passage)
    return list(selected.values())
