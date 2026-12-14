import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from backend.services.ingestion import COLLECTION, chunk_verses, gita_chapters, passage_payload
from backend.main import answer_turn, chat, cited_answer, parse_references, rank_passages, retrieve_passages


class ScriptureTests(unittest.TestCase):
    # Keep overlap at whole verses.
    def test_overlap_leaves_room_for_new_verse(self):
        verses = [(1, "one two"), (2, "three four"), (3, "five six"),
                  (4, "seven eight nine ten")]
        chunks = list(chunk_verses(verses, lambda s: len(s.split()), 5, 2))
        self.assertEqual([[n for n, _ in chunk] for chunk in chunks],
                         [[1, 2], [2, 3], [4]])

    # Reject oversized verses without truncation.
    def test_oversized_verse_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Verse 1"):
            list(chunk_verses([(1, "one two three")], lambda s: len(s.split()), 2, 1))

    # Skip editorial text during ingestion.
    def test_placeholder_is_not_an_indexed_verse(self):
        verses = [{"id": 1, "chapter_number": 1, "verse_number": 5},
                  {"id": 2, "chapter_number": 1, "verse_number": 8}]
        translations = [{"verse_id": 1, "author_id": 21, "language_id": 1,
                         "description": "No changes needed."},
                        {"verse_id": 2, "author_id": 21, "language_id": 1,
                         "description": "An English translation."}]
        self.assertEqual(list(gita_chapters(verses, translations)),
                         [("Gita", "Gita", 1, [(8, "An English translation.")])])

    # Restore the two verified translations.
    def test_purohit_restorations_have_verse_sources(self):
        for chapter, verse in ((1, 7), (16, 6)):
            original = [{"id": 1, "chapter_number": chapter, "verse_number": verse}]
            placeholder = [{"verse_id": 1, "author_id": 21, "language_id": 1,
                            "description": "No changes needed."}]
            [(_, _, _, verses)] = gita_chapters(original, placeholder)
            self.assertEqual(verses[0][0], verse)
            self.assertGreater(len(verses[0][1].split()), 15)
            payload = passage_payload("gita", "Gita", "Gita", chapter, verses)
            self.assertIn(str(verse), payload["verse_sources"])
            self.assertIn(f"{chapter}", payload["verse_sources"][str(verse)])

    # Keep source verse numbers intact.
    def test_payload_preserves_numbering_gaps(self):
        payload = passage_payload("bible", "Acts", "Acts", 8,
                                  [(36, "First verse"), (38, "Second verse")])
        self.assertEqual(payload["verse_numbers"], [36, 38])
        self.assertEqual(payload["reference"], "Acts 8:36, 38 (WEB)")
        self.assertIn("midvash/bible-data", payload["source_url"])

    # Resolve exact references across corpora.
    def test_reference_matches_are_edition_specific(self):
        books = {"John": "John", "Matthew": "Matt", "1 Corinthians": "1Cor"}
        refs, notes = parse_references("Compare John 3:16–4:2 and Gita 1:7 and 16:6", books)
        self.assertEqual(refs, [
            (("bible", "John", "John"), (3, 16), (4, 2)),
            (("gita", "Gita", "Gita"), (1, 7), (1, 7)),
            (("gita", "Gita", "Gita"), (16, 6), (16, 6)),
        ])
        self.assertEqual(notes, [])
        self.assertEqual(parse_references("Qur’an: 2:255", books)[0],
                         [(("quran", "Quran", "Quran"), (2, 255), (2, 255))])
        self.assertEqual(parse_references("1 Corinthians 13:4", books)[0],
                         [(("bible", "1Cor", "1 Corinthians"), (13, 4), (13, 4))])
        for prompt in ("John 3:18–16", "Explain 3:16"):
            self.assertEqual(parse_references(prompt, books)[0], [])
            self.assertTrue(parse_references(prompt, books)[1])
        refs, notes = parse_references("John 3:16 and Matthew’s 5:44", books)
        self.assertEqual([ref[0][1] for ref in refs], ["John", "Matt"])
        self.assertEqual(notes, [])
        refs, notes = parse_references("John 3:16 and Unknown 5:44", books)
        self.assertEqual(len(refs), 1)
        self.assertTrue(any("5:44" in note for note in notes))
        refs, notes = parse_references("John 3:16, 17, 18 and Gita 1:7", books)
        self.assertEqual([ref[1] for ref in refs], [(3, 16), (3, 17), (3, 18), (1, 7)])
        self.assertEqual(notes, [])

    # Index controlled verses for retrieval.
    def scripture_index(self):
        from qdrant_client import QdrantClient, models

        client = QdrantClient(":memory:")
        self.addCleanup(client.close)
        client.create_collection(COLLECTION, vectors_config=models.VectorParams(
            size=2, distance=models.Distance.COSINE))
        fixtures = [
            ("gita", "Gita", 1, [(7, "Commanders"), (8, "Warriors")]),
            ("gita", "Gita", 16, [(6, "Two classes"), (7, "Two dispositions")]),
            ("bible", "John", 3, [(16, "Love"), (17, "Rescue")]),
            ("bible", "John", 3, [(17, "Rescue"), (18, "Belief")]),
            ("bible", "John", 4, [(1, "News"), (3, "Travel")]),
            ("quran", "Quran", 2, [(1, "First ayah")]),
            ("quran", "Quran", 2, [(2, "Second ayah")]),
        ]
        points = []
        for point_id, (corpus, book, chapter, verses) in enumerate(fixtures, 1):
            payload = passage_payload(corpus, book, book, chapter, verses)
            if point_id <= 2:
                payload["verse_sources"] = {str(verses[0][0]): f"https://example.org/{point_id}"}
            points.append(models.PointStruct(
                id=point_id, vector=[1.0, point_id / 10], payload=payload))
        client.upsert(COLLECTION, points)
        return client

    # Look up every requested verse.
    def test_exact_lookup_bypasses_semantic_ranking(self):
        client = self.scripture_index()
        notes = []
        hits = retrieve_passages(client, None, "Gita 1:7 and 16:6", {}, report=notes.append)
        self.assertEqual([p["text"] for p in hits], ["Commanders", "Two classes"])
        self.assertEqual([p["source_url"] for p in hits],
                         ["https://example.org/1", "https://example.org/2"])
        self.assertEqual(notes, [])

    # Keep range order and report gaps.
    def test_ranges_preserve_bounds_and_deduplicate_overlap(self):
        client = self.scripture_index()
        books = {"John": "John"}
        hits = retrieve_passages(client, None, "John 3:16–18 and 3:17", books)
        self.assertEqual([p["text"] for p in hits], ["Love", "Rescue", "Belief"])
        notes = []
        hits = retrieve_passages(client, None, "John 3:18–4:3", books, report=notes.append)
        self.assertEqual([p["text"] for p in hits], ["Belief", "News", "Travel"])
        self.assertTrue(any("4:2" in note for note in notes))

    # Keep displayed selection aligned with Llama.
    def test_semantic_ranks_match_actual_prompt(self):
        from langchain_core.messages import AIMessage
        from langchain_core.runnables import RunnableLambda
        from unittest.mock import Mock

        client = self.scripture_index()
        model = Mock(return_value=AIMessage(content="A cited answer. [1]"))
        embeddings = Mock()
        embeddings.embed_query.return_value = [1.0, 0.0]
        scoring = Mock(side_effect=lambda pairs: [1, 1, 2, 3])
        with patch("builtins.input", side_effect=["Compare the Gita and Quran", "/exit"]), \
                redirect_stdout(io.StringIO()) as output:
            chat(client, embeddings, RunnableLambda(lambda prompt: model(prompt)), {}, score=scoring)
        prompt = model.call_args.args[0].to_messages()[-1].content
        self.assertLess(prompt.index("[1] Gita 1:7"), prompt.index("[2] Gita 16:6"))
        self.assertLess(prompt.index("[3] Quran 2:2"), prompt.index("[4] Quran 2:1"))
        self.assertIn("Gita 1:7–8 (Purohit) | Qdrant #1 | MiniLM #1 | Llama #1", output.getvalue())
        self.assertIn("Quran 2:2 (Pickthall) | Qdrant #2 | MiniLM #1 | Llama #3", output.getvalue())
        self.assertEqual(scoring.call_count, 1)

    # Show ranks for unselected chunks.
    def test_unforwarded_chunks_have_no_llama_position(self):
        rows = [{"text": str(i), "reference": f"Test {i}"} for i in range(1, 6)]
        lines = []
        selected = rank_passages([(None, rows)], "Query", lambda pairs: [0, 1, 2, 3, 4],
                                 lines.append)
        self.assertEqual(selected, rows[1:][::-1])
        self.assertIn("Test 1 | Qdrant #1 | MiniLM #5", lines)
        self.assertIn("Test 5 | Qdrant #5 | MiniLM #1 | Llama #1", lines)

    # Keep evidence separate from citations.
    def test_turn_returns_selected_evidence_and_citations(self):
        from langchain_core.messages import AIMessage
        from langchain_core.runnables import RunnableLambda
        from unittest.mock import Mock

        client = self.scripture_index()
        embeddings = Mock()
        embeddings.embed_query.return_value = [1.0, 0.0]
        events = []
        model = Mock(return_value=AIMessage(content="A cited answer. [2]"))
        result = answer_turn("What does scripture teach?", [], client, embeddings,
                             RunnableLambda(model), {}, score=lambda pairs: list(range(len(pairs))),
                             emit=events.append)
        self.assertEqual(len(result["evidence"]), 7)
        selected = [row for row in result["evidence"] if row["llama_position"] is not None]
        self.assertEqual([r["llama_position"] for r in selected], [1, 2, 3, 4])
        self.assertEqual(selected[0]["qdrant_rank"], 7)
        self.assertEqual([c["reference"] for c in result["citations"]], [selected[1]["reference"]])
        reference = selected[1]["reference"].rsplit(" (", 1)[0]
        self.assertIn(f"[2] {reference}", model.call_args.args[0].to_messages()[-1].content)
        self.assertEqual([e["phase"] for e in events if e["type"] == "status"],
                         ["lookup", "reranking", "answering"])

    # Keep standalone thematic queries semantic.
    def test_thematic_question_does_not_add_verse_references(self):
        from langchain_core.messages import AIMessage
        from langchain_core.runnables import RunnableLambda
        from unittest.mock import Mock

        embeddings = Mock()
        embeddings.embed_query.return_value = [1.0, 0.0]
        model = Mock(side_effect=[AIMessage(content="Compare Gita 1:7 and Quran 2:2"),
                                  AIMessage(content="A cited comparison. [1] [3]")])
        question = "Compare what the Gita and Quran say about self-control."
        result = answer_turn(question, [("human", "What does Gita 1:7 mean?")],
                             self.scripture_index(), embeddings, RunnableLambda(model), {},
                             score=lambda pairs: [0] * len(pairs))
        self.assertEqual(result["mode"], "semantic")
        self.assertTrue(embeddings.embed_query.call_args.args[0].endswith(question))
        self.assertEqual([c["number"] for c in result["citations"]], [1, 3])

    # Compare all three indexed scriptures.
    def test_collective_comparison_after_gita_turn(self):
        from langchain_core.messages import AIMessage
        from langchain_core.runnables import RunnableLambda
        from unittest.mock import Mock

        embeddings = Mock()
        embeddings.embed_query.return_value = [1.0, 0.0]
        model = Mock(return_value=AIMessage(content="A comparison. [1] [3] [5]"))
        question = "What does these literature have in common"
        history = [("human", "Explain Gita 1:7"), ("ai", "Gita 1:7 (Purohit)")]
        result = answer_turn(question, history, self.scripture_index(), embeddings,
                             RunnableLambda(model), {}, score=lambda pairs: [0] * len(pairs))
        selected = [row for row in result["evidence"] if row["llama_position"] is not None]
        self.assertEqual([r["corpus"] for r in selected],
                         ["gita", "gita", "quran", "quran", "bible", "bible"])
        self.assertEqual([c["number"] for c in result["citations"]], [1, 3, 5])
        model.assert_called_once()
        prompt = model.call_args.args[0].to_messages()[-1].content
        self.assertIn("Bhagavad Gita, the Quran, and the Bible", prompt)
        self.assertNotIn("(Purohit)", prompt)
        self.assertTrue(result["citations"][0]["reference"].endswith("(Purohit)"))

    # Require citations from both scriptures.
    def test_comparison_requires_citation_coverage(self):
        from langchain_core.messages import AIMessage
        from langchain_core.runnables import RunnableLambda
        from unittest.mock import Mock

        embeddings = Mock()
        embeddings.embed_query.return_value = [1.0, 0.0]
        model = Mock(return_value=AIMessage(content="Gita-only claim. [1]"))
        result = answer_turn("Compare the Gita and Quran", [], self.scripture_index(), embeddings,
                             RunnableLambda(model), {}, score=lambda pairs: [0] * len(pairs))
        self.assertIn("each requested scripture", result["answer"])
        self.assertEqual(result["citations"], [])
        self.assertEqual({row["corpus"] for row in result["evidence"]}, {"gita", "quran"})

    # Cite an isolated retrieved verse.
    def test_single_verse_citation_survives_omitted_marker(self):
        passages = [{"reference": "John 3:16 (WEB)", "source_url": "https://example.org"}]
        self.assertEqual(cited_answer("The verse describes divine love.", passages, exact=True),
                         "The verse describes divine love. [1]\n\nSources\n"
                         "[1] John 3:16 (WEB) — https://example.org")
        self.assertEqual(cited_answer("INSUFFICIENT_CONTEXT", passages),
                         "The retrieved passages do not answer that question.")
        self.assertNotIn("Unsupported claim.", cited_answer("Unsupported claim. [99]", passages))

    # Show requested text when citations fail.
    def test_uncited_exact_list_displays_the_verse_text(self):
        passages = [
            {"reference": "Gita 1:7 (Purohit)", "text": "Commanders",
             "source_url": "https://example.org/1"},
            {"reference": "Gita 16:6 (Purohit)", "text": "Two classes",
             "source_url": "https://example.org/2"},
        ]
        result = cited_answer("Uncited explanation.", passages, exact=True)
        self.assertIn("[1] Gita 1:7 (Purohit)\nCommanders", result)
        self.assertIn("[2] Gita 16:6 (Purohit)\nTwo classes", result)
        self.assertIn("https://example.org/2", result)
        self.assertNotIn("Uncited explanation.", result)


if __name__ == "__main__":
    unittest.main()
