from tests import ScriptureFixture
from backend.services.retrieval.verse_lookup import parse_references, lookup_verses


class VerseLookupTests(ScriptureFixture):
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

    def test_exact_lookup_bypasses_semantic_ranking(self):
        client = self.scripture_index()
        notes = []
        hits = lookup_verses(client, parse_references("Gita 1:7 and 16:6", {})[0], notes.append)
        self.assertEqual([p["text"] for p in hits], ["Commanders", "Two classes"])
        self.assertEqual([p["source_url"] for p in hits],
                         ["https://example.org/1", "https://example.org/2"])
        self.assertEqual(notes, [])

    def test_ranges_preserve_bounds_and_deduplicate_overlap(self):
        client = self.scripture_index()
        books = {"John": "John"}
        hits = lookup_verses(client, parse_references("John 3:16–18 and 3:17", books)[0], self.fail)
        self.assertEqual([p["text"] for p in hits], ["Love", "Rescue", "Belief"])
        notes = []
        hits = lookup_verses(client, parse_references("John 3:18–4:3", books)[0], notes.append)
        self.assertEqual([p["text"] for p in hits], ["Belief", "News", "Travel"])
        self.assertTrue(any("4:2" in note for note in notes))
