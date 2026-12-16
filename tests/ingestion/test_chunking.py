import unittest
from backend.services.ingestion.chunking_service import chunk_verses, passage_payload


class ChunkingTests(unittest.TestCase):
    def test_overlap_leaves_room_for_new_verse(self):
        verses = [(1, "one two"), (2, "three four"), (3, "five six"),
                  (4, "seven eight nine ten")]
        chunks = list(chunk_verses(verses, lambda s: len(s.split()), 5, 2))
        self.assertEqual([[n for n, _ in chunk] for chunk in chunks],
                         [[1, 2], [2, 3], [4]])

    def test_oversized_verse_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Verse 1"):
            list(chunk_verses([(1, "one two three")], lambda s: len(s.split()), 2, 1))

    def test_payload_preserves_numbering_gaps(self):
        payload = passage_payload("bible", "Acts", "Acts", 8,
                                  [(36, "First verse"), (38, "Second verse")])
        self.assertEqual(payload["verse_numbers"], [36, 38])
        self.assertEqual(payload["reference"], "Acts 8:36, 38 (WEB)")
        self.assertIn("midvash/bible-data", payload["source_url"])

    def test_invalid_overlap_rejected(self):
        for overlap in (-1, 10):
            with self.assertRaises(ValueError):
                list(chunk_verses([(1, "text")], len, 10, overlap))
