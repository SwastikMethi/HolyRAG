import tempfile
import unittest
from pathlib import Path

from backend.services.shared.db_service import open_client


class DatabaseTests(unittest.TestCase):
    def test_incompatible_schema_releases_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            open_client(tmp, create=True, size=2).close()
            with self.assertRaisesRegex(RuntimeError, "dimensions"):
                open_client(tmp)
            with self.assertRaisesRegex(RuntimeError, "Incomplete"):
                open_client(tmp, size=2, expected=1)
            open_client(tmp, size=2, expected=0).close()

    def test_rejects_alternate_encoder_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "embedding.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "Snowflake"):
                open_client(tmp)
