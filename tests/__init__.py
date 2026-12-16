import unittest

from backend.config import COLLECTION
from backend.services.ingestion.chunking_service import passage_payload


class ScriptureFixture(unittest.TestCase):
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
