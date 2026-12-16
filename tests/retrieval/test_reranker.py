import unittest
from backend.services.retrieval.reranker_service import rank_passages


class RerankerTests(unittest.TestCase):
    def test_unforwarded_chunks_have_no_llama_position(self):
        rows = [{"text": str(i), "reference": f"Test {i}"} for i in range(1, 6)]
        lines = []
        selected = rank_passages([(None, rows)], "Query", lambda pairs: [0, 1, 2, 3, 4],
                                 lines.append)
        self.assertEqual(selected, rows[1:][::-1])
        self.assertIn("Test 1 | Qdrant #1 | MiniLM #5", lines)
        self.assertIn("Test 5 | Qdrant #5 | MiniLM #1 | Llama #1", lines)
