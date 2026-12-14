"""Check v2 coverage, split isolation, and indexed verse evidence."""

import argparse
import re
import unicodedata
from collections import Counter
from pathlib import Path

from backend import evaluate, main
from backend.services.ingestion import RAW, SETTINGS, load_chapters


SUITE_V2 = Path(__file__).with_name("scripture_v2.jsonl")
CORPORA = tuple(SETTINGS)
PAIRS = ("bible+gita", "bible+quran", "gita+quran", "bible+gita+quran")
NEGATIVE_BEHAVIORS = {"off_topic": "scope", "unsupported": "abstain", "false_premise": "correct_premise",
                      "invalid_reference": "invalid_reference", "ambiguous_reference": "clarify"}
COUNTS = {("lexical", corpus): 10 for corpus in CORPORA} | {
    ("paraphrase", corpus): 15 for corpus in CORPORA} | {("theme", corpus): 10 for corpus in CORPORA} | {
    ("exact", corpus): 10 for corpus in CORPORA} | {
    ("exact", "multi_book"): 5, ("comparison", "theme"): 40, ("comparison", "quote"): 10,
    ("comparison", "reference"): 5, ("followup", "all"): 20, ("negative", "off_topic"): 20,
    ("negative", "unsupported"): 5, ("negative", "false_premise"): 5,
    ("negative", "invalid_reference"): 3, ("negative", "ambiguous_reference"): 2,
}


def normalized_question(value):
    return tuple(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value).casefold()))


def coverage_bucket(case):
    category = case["category"]
    if category == "followup":
        subject = "all"
    elif category in {"comparison", "negative"}:
        subject = case["style"]
    else:
        subject = case["targets"][0] if len(case["targets"]) == 1 else "multi_book"
    return category, subject


def local_verses():
    required = ("gita-verses.json", "gita-translations.json", "quran.json", "bible.json")
    if not all((RAW / name).is_file() for name in required):
        raise ValueError("Populate the local ingestion cache before validating this suite.")
    return {(corpus, book.casefold(), chapter, number): text.strip()
            for corpus in CORPORA for book, _, chapter, verses in load_chapters(corpus)
            for number, text in verses}


def stored_verses(path):
    from qdrant_client import QdrantClient

    result = {}
    client = QdrantClient(path=str(path))
    try:
        offset = None
        while True:
            points, offset = client.scroll(main.COLLECTION, offset=offset, limit=256,
                                           with_payload=True, with_vectors=False)
            for point in points:
                row = point.payload
                coordinates = (row["corpus"], row["book"].casefold(), row["chapter"])
                for number, text in zip(row["verse_numbers"], row["verse_texts"], strict=True):
                    key = (*coordinates, number)
                    if result.setdefault(key, text.strip()) != text.strip():
                        raise ValueError(f"Conflicting indexed text for {key}.")
            if offset is None:
                return result
    finally:
        client.close()


def referenced_verses(question, books, coordinates):
    references, notices = main.parse_references(question, books)
    found = {key for (corpus, book, _), start, end in references for key in coordinates
             if key[:2] == (corpus, book.casefold()) and start <= key[2:] <= end}
    return found, notices


def validate(cases, qdrant_path=None):
    if Counter(map(coverage_bucket, cases)) != COUNTS:
        raise ValueError("Question counts do not match the v2 coverage plan.")
    if Counter(case["split"] for case in cases) != {"development": 50, "holdout": 200}:
        raise ValueError("The v2 suite must contain a 50/200 split.")
    pairs = Counter("+".join(sorted(case["targets"])) for case in cases if case["category"] == "comparison")
    if pairs != dict(zip(PAIRS, (12, 12, 12, 19), strict=True)):
        raise ValueError("Cross-book comparison coverage is incomplete.")
    for corpus in CORPORA:
        formats = Counter(case["style"] for case in cases
                          if case["category"] == "exact" and case["targets"] == [corpus])
        if formats != {"single": 5, "range": 3, "list": 2}:
            raise ValueError(f"{corpus}: missing exact single, range, or list cases.")
    prompts = [normalized_question(case["question"]) for case in cases]
    if len(set(prompts)) != len(prompts):
        raise ValueError("Duplicate question wording.")

    books = evaluate.read_json(main.INDEX)["books"]
    verses = local_verses()
    indexed = stored_verses(qdrant_path) if qdrant_path is not None else None
    split_verses = {split: set() for split in evaluate.SPLITS}
    for case in cases:
        case_id = case["id"]
        groups = evaluate.requirements(case)
        gold = set().union(*(alternative for group in groups for alternative in group))
        behavior = evaluate.expected_behavior(case)
        category = case["category"]
        targets = case["targets"]
        if len(targets) != len(set(targets)) or not set(targets) <= set(CORPORA):
            raise ValueError(f"{case_id}: invalid target books.")
        if gold and {ref[0] for ref in gold} != set(targets):
            raise ValueError(f"{case_id}: annotated evidence does not cover every target book.")
        if category == "negative" and NEGATIVE_BEHAVIORS.get(case["style"]) != behavior:
            raise ValueError(f"{case_id}: expected behavior does not match the negative case type.")
        if (category == "comparison" and case["style"] == "reference") != (behavior == "reference_answer"):
            raise ValueError(f"{case_id}: only comparisons with explicit references use direct generation.")
        if not gold <= verses.keys():
            raise ValueError(f"{case_id}: unknown verse coordinates {gold - verses.keys()}.")
        if indexed is not None and any(indexed.get(key) != verses[key] for key in gold):
            raise ValueError(f"{case_id}: gold evidence differs from the Qdrant index.")
        split_verses[case["split"]].update(gold)
        if behavior in {"lookup", "reference_answer", "invalid_reference", "clarify"}:
            found, notices = referenced_verses(case["question"], books, verses)
            if found != gold or (gold and notices):
                raise ValueError(f"{case_id}: reference parsing differs from the expected verses.")
        if category == "followup":
            history = case.get("history", [])
            if len(history) != 2 or [message[0] for message in history] != ["human", "ai"] or not all(
                    message[1].strip() for message in history):
                raise ValueError(f"{case_id}: expected a fixed prior question and answer.")

    common = split_verses["development"] & split_verses["holdout"]
    if common:
        raise ValueError(f"Found {len(common)} annotated verses shared across splits.")
    return sum(map(len, split_verses.values()))


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path, default=SUITE_V2)
    parser.add_argument("--qdrant-path", type=Path, help="also check the saved Qdrant payloads")
    args = parser.parse_args()
    cases = evaluate.load_cases(argparse.Namespace(suite=args.suite, case=[], category=[], limit=None))
    coordinates = validate(cases, args.qdrant_path)
    print(f"Verified {len(cases)} cases, {coordinates} distinct gold verses, and no gold overlap across splits.")


if __name__ == "__main__":
    cli()
