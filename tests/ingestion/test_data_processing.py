import unittest
from backend.services.ingestion.data_processing_service import gita_chapters
from backend.services.ingestion.chunking_service import passage_payload


class DataProcessingTests(unittest.TestCase):
    def test_placeholder_is_not_an_indexed_verse(self):
        verses = [{"id": 1, "chapter_number": 1, "verse_number": 5},
                  {"id": 2, "chapter_number": 1, "verse_number": 8}]
        translations = [{"verse_id": 1, "author_id": 21, "language_id": 1,
                         "description": "No changes needed."},
                        {"verse_id": 2, "author_id": 21, "language_id": 1,
                         "description": "An English translation."}]
        self.assertEqual(list(gita_chapters(verses, translations)),
                         [("Gita", "Gita", 1, [(8, "An English translation.")])])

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
