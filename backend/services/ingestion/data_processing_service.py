"""Read pinned editions with their canonical coordinates."""
import json
from collections import defaultdict
from urllib.request import Request, urlopen

from backend.config import BIBLE_SOURCE, GITA_SOURCE, QURAN_SOURCE, RAW, write_bytes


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


# Validate and order original verses.
def validated_chapters(corpus):
    for book, name, chapter, rows in load_chapters(corpus):
        rows = sorted((number, text.strip()) for number, text in rows)
        if not rows or any(not text for _, text in rows) or len({n for n, _ in rows}) != len(rows):
            raise ValueError(f"Blank or duplicate verses in {name} {chapter}.")
        yield book, name, chapter, rows
