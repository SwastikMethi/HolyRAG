import re

from backend.config import UNCITED_ANSWER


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


# Resolve reply citations against evidence.
def resolve_answer(answer, passages, *, exact=False, required_corpora=()):
    if answer.strip().upper() == "INSUFFICIENT_CONTEXT":
        return "The retrieved passages do not answer that question.", []
    ids = [int(match) for match in re.findall(r"\[(\d+)\]", answer)]
    valid = list(dict.fromkeys(number for number in ids if 1 <= number <= len(passages)))
    clean = re.sub(r"\[(\d+)\]", lambda match: match[0] if int(match[1]) in valid else "", answer).strip()
    if exact and not ids and len(passages) == 1 and clean:
        valid = [1]
        clean += " [1]"
    if exact and not valid and passages:
        verses = "\n\n".join(
            f"[{number}] {passage['reference']}\n{passage['text']}"
            for number, passage in enumerate(passages, 1)
        )
        clean = f"Requested verses\n\n{verses}"
        valid = list(range(1, len(passages) + 1))
    if required_corpora and not set(required_corpora).issubset(passages[number - 1]["corpus"] for number in valid):
        return "I couldn't produce a comparison with a citation from each requested scripture.", []
    if not valid:
        return UNCITED_ANSWER, []
    citations = [
        {"number": number, "reference": passages[number - 1]["reference"],
         "urls": source_urls(passages[number - 1])}
        for number in valid
    ]
    return clean, citations


# Format verified citations for terminal.
def format_answer(answer, citations, retrieved=()):
    if answer == UNCITED_ANSWER:
        citations = list(retrieved)
    if not citations:
        return answer
    sources = "\n".join(
        f"[{citation['number']}] {citation['reference']} — " + " · ".join(citation["urls"])
        for citation in citations
    )
    heading = " Retrieved passages:\n" if answer == UNCITED_ANSWER else "\n\nSources\n"
    return answer + heading + sources


# Render answers with verified citations.
def cited_answer(answer, passages, *, exact=False):
    retrieved = ({"number": number, "reference": passage["reference"], "urls": source_urls(passage)}
                 for number, passage in enumerate(passages, 1))
    return format_answer(*resolve_answer(answer, passages, exact=exact), retrieved=retrieved)


# Include restored verse source links.
def source_urls(passage):
    return list(dict.fromkeys([passage["source_url"], *passage.get("verse_sources", {}).values()]))
