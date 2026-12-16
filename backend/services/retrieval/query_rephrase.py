import re

from backend.config import HISTORY_MESSAGES
from .verse_lookup import CORPUS_NAMES, VERSE_REFERENCE, named_corpora


COLLECTION_TERMS = r"(?:all three|(?:these|the|our)\s+(?:three\s+)?(?:scriptures|books|texts|literatures?))"
COMPARISON_TERMS = re.compile(
    r"\b(?:compar\w*|contrast\w*|similar\w*|differ\w*|disagree\w*|contradict\w*|in common|shared themes)\b", re.I
)
COLLECTION_REFERENCE = re.compile(rf"\b{COLLECTION_TERMS}\b", re.I)
EACH_SCRIPTURE = re.compile(r"\b(?:each (?:one|book|scripture|text)|all three)\b", re.I)
COLLECTION_OVERVIEW = re.compile(
    rf"(?:what\s+(?:do|does)\s+{COLLECTION_TERMS}\s+have in common|"
    rf"what are the similarities (?:between|among)\s+{COLLECTION_TERMS}|compare\s+{COLLECTION_TERMS})[?!. ]*",
    re.I,
)
OVERVIEW_SEARCH = "Generosity toward others, kindness, forgiveness, and self-control in restraining anger."


# Resolve scope and shared wording.
def resolve_query(question, history, rewrite):
    query = question
    targets = named_corpora(question)
    has_verse = VERSE_REFERENCE.search(question)
    collective = not has_verse and COMPARISON_TERMS.search(question) and COLLECTION_REFERENCE.search(question)
    prior_targets = []
    if history and not targets and not has_verse and EACH_SCRIPTURE.search(question):
        for role, content in reversed(history):
            if role in {"human", "user"} and (prior_targets := named_corpora(content)):
                break
    if collective and len(targets) < 2:
        targets = list(CORPUS_NAMES)
        query += " The works being compared are the Bhagavad Gita, the Quran, and the Bible."
    elif len(prior_targets) > 1:
        targets = prior_targets
        names = {"gita": "Bhagavad Gita", "quran": "Quran", "bible": "Bible"}
        query += " Find passages in these scriptures: " + ", ".join(names[corpus] for corpus in targets) + "."
    elif history and not collective and not has_verse:
        rewritten = rewrite.invoke({"history": history[-HISTORY_MESSAGES:], "question": question}).strip()
        asks_for_passages = re.search(r"\b(?:verse|passage|chapter|surah)s?\b", question, re.IGNORECASE)
        if rewritten and (not targets or asks_for_passages or not VERSE_REFERENCE.search(rewritten)):
            query = rewritten
    exact = VERSE_REFERENCE.search(query) is not None
    targets = targets or named_corpora(query)
    search_query = OVERVIEW_SEARCH if collective and COLLECTION_OVERVIEW.fullmatch(question.strip()) else query
    return query, search_query, targets, exact
