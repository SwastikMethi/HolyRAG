from tests import ScriptureFixture
from backend.services.retrieval.bm25_search import BM25Index


class Bm25SearchTests(ScriptureFixture):
    def test_bm25_respects_corpus_and_term_matches(self):
        bm25 = BM25Index(self.scripture_index())
        hits = bm25.search("rescue", "bible", 6)
        self.assertTrue(hits)
        self.assertTrue(all(hit.payload["corpus"] == "bible" for hit in hits))
        self.assertTrue(all("Rescue" in hit.payload["text"] for hit in hits))
        self.assertEqual(bm25.search("rescue", "gita", 6), [])
