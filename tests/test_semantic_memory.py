import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from aura.services.semantic_memory import (
    MemoryNotFoundError,
    SemanticMemory,
    SemanticMemoryError,
)


class FakeEmbeddingProvider:

    def embed(self, model, texts):
        vectors = {
            "cats": [1.0, 0.0, 0.0],
            "dogs": [0.9, 0.1, 0.0],
            "programming": [0.0, 0.0, 1.0],
            "query cats": [1.0, 0.0, 0.0],
            "query code": [0.0, 0.0, 1.0],
            "new memory": [0.0, 1.0, 0.0],
        }

        return [
            vectors.get(text, [0.5, 0.5, 0.0])
            for text in texts
        ]


class TestSemanticMemory(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "memory.db"
        self.provider = FakeEmbeddingProvider()

        self.memory = SemanticMemory(
            database_path=self.database_path,
            embedding_provider=self.provider,
            model_name="embeddinggemma:300m",
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_database_created(self):
        self.assertTrue(self.database_path.exists())

    def test_add_memory(self):
        memory_id = self.memory.add("cats")

        self.assertIsInstance(memory_id, str)
        self.assertEqual(self.memory.count(), 1)

    def test_add_memory_with_metadata(self):
        memory_id = self.memory.add(
            "cats",
            metadata={"category": "preference"},
        )

        result = self.memory.get(memory_id)

        self.assertEqual(
            result["metadata"]["category"],
            "preference",
        )

    def test_add_returns_uuid(self):
        memory_id = self.memory.add("cats")

        self.assertEqual(len(memory_id), 36)

    def test_empty_content_rejected(self):
        with self.assertRaises(ValueError):
            self.memory.add(" ")

    def test_invalid_metadata_rejected(self):
        with self.assertRaises(ValueError):
            self.memory.add("cats", metadata=["invalid"])

    def test_non_serializable_metadata_rejected(self):
        with self.assertRaises(ValueError):
            self.memory.add("cats", metadata={"bad": object()})

    def test_get_memory(self):
        memory_id = self.memory.add("cats")

        result = self.memory.get(memory_id)

        self.assertEqual(result["content"], "cats")

    def test_get_missing_memory_rejected(self):
        with self.assertRaises(MemoryNotFoundError):
            self.memory.get("missing")

    def test_delete_memory(self):
        memory_id = self.memory.add("cats")

        self.memory.delete(memory_id)

        self.assertEqual(self.memory.count(), 0)

    def test_delete_missing_memory_rejected(self):
        with self.assertRaises(MemoryNotFoundError):
            self.memory.delete("missing")

    def test_clear_memories(self):
        self.memory.add("cats")
        self.memory.add("dogs")

        self.memory.clear()

        self.assertEqual(self.memory.count(), 0)

    def test_count_memories(self):
        self.memory.add("cats")
        self.memory.add("dogs")

        self.assertEqual(self.memory.count(), 2)

    def test_search_orders_by_similarity(self):
        self.memory.add("programming")
        self.memory.add("dogs")
        self.memory.add("cats")

        results = self.memory.search("query cats")

        self.assertEqual(results[0]["content"], "cats")
        self.assertGreaterEqual(
            results[0]["similarity"],
            results[1]["similarity"],
        )

    def test_search_respects_limit(self):
        self.memory.add("cats")
        self.memory.add("dogs")
        self.memory.add("programming")

        results = self.memory.search("query cats", limit=2)

        self.assertEqual(len(results), 2)

    def test_search_empty_memory(self):
        results = self.memory.search("query cats")

        self.assertEqual(results, [])

    def test_invalid_search_limit_rejected(self):
        with self.assertRaises(ValueError):
            self.memory.search("query cats", limit=0)

    def test_invalid_search_query_rejected(self):
        with self.assertRaises(ValueError):
            self.memory.search(" ")

    def test_embedding_failure_wrapped(self):
        provider = MagicMock()
        provider.embed.side_effect = RuntimeError("Embedding unavailable")

        memory = SemanticMemory(
            self.database_path,
            provider,
            "embeddinggemma:300m",
        )

        with self.assertRaises(SemanticMemoryError):
            memory.add("new memory")

    def test_invalid_embedding_rejected(self):
        provider = MagicMock()
        provider.embed.return_value = [["invalid"]]

        memory = SemanticMemory(
            self.database_path,
            provider,
            "embeddinggemma:300m",
        )

        with self.assertRaises(SemanticMemoryError):
            memory.add("new memory")

    def test_memory_persists_after_reopening(self):
        memory_id = self.memory.add("cats")

        reopened = SemanticMemory(
            self.database_path,
            self.provider,
            "embeddinggemma:300m",
        )

        self.assertEqual(reopened.get(memory_id)["content"], "cats")


if __name__ == "__main__":
    unittest.main()
