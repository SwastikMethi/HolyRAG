import unittest
from backend.services.generation.citation_service import cited_answer


class CitationsTests(unittest.TestCase):
    def test_single_verse_citation_survives_omitted_marker(self):
        passages = [{"reference": "John 3:16 (WEB)", "source_url": "https://example.org"}]
        self.assertEqual(cited_answer("The verse describes divine love.", passages, exact=True),
                         "The verse describes divine love. [1]\n\nSources\n"
                         "[1] John 3:16 (WEB) — https://example.org")
        self.assertEqual(cited_answer("INSUFFICIENT_CONTEXT", passages),
                         "The retrieved passages do not answer that question.")
        self.assertNotIn("Unsupported claim.", cited_answer("Unsupported claim. [99]", passages))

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
