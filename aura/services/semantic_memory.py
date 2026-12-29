
"""Persistent local semantic memory."""

import json
import math
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


class SemanticMemoryError(Exception):
    """Base exception for semantic memory errors."""


class MemoryNotFoundError(SemanticMemoryError):
    """Raised when a memory cannot be found."""


class SemanticMemory:
    """Stores memories and retrieves them using embedding similarity."""

    def __init__(self, database_path, embedding_provider, model_name):
        if embedding_provider is None:
            raise ValueError("An embedding provider is required.")

        if not isinstance(model_name, str) or not model_name.strip():
            raise ValueError("An embedding model name is required.")

        self.database_path = Path(database_path)
        self.embedding_provider = embedding_provider
        self.model_name = model_name.strip()

        if str(self.database_path) != ":memory:":
            self.database_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

        self._initialize_database()

    @contextmanager
    def _connect(self):
        """Provide a database connection that always closes."""
        connection = sqlite3.connect(str(self.database_path))

        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize_database(self):
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    embedding TEXT NOT NULL,
                    metadata TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )

    def _create_embedding(self, content):
        try:
            embeddings = self.embedding_provider.embed(
                self.model_name,
                [content],
            )
        except Exception as exc:
            raise SemanticMemoryError(
                f"Could not generate memory embedding: {exc}"
            ) from exc

        if (
            not isinstance(embeddings, list)
            or len(embeddings) != 1
            or not isinstance(embeddings[0], list)
            or not embeddings[0]
        ):
            raise SemanticMemoryError(
                "Embedding provider returned an invalid result."
            )

        vector = embeddings[0]

        if any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            for value in vector
        ):
            raise SemanticMemoryError(
                "Embedding vector contains invalid values."
            )

        return [float(value) for value in vector]

    @staticmethod
    def _validate_content(content):
        if not isinstance(content, str) or not content.strip():
            raise ValueError("Memory content must not be empty.")

        return content.strip()

    @staticmethod
    def _validate_metadata(metadata):
        if metadata is None:
            return {}

        if not isinstance(metadata, dict):
            raise ValueError("Memory metadata must be a dictionary.")

        try:
            json.dumps(metadata)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                "Memory metadata must be JSON serializable."
            ) from exc

        return metadata

    def add(self, content, metadata=None):
        """Create and persist a memory. Returns its UUID."""
        content = self._validate_content(content)
        metadata = self._validate_metadata(metadata)
        embedding = self._create_embedding(content)

        memory_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO memories
                    (id, content, embedding, metadata, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    memory_id,
                    content,
                    json.dumps(embedding),
                    json.dumps(metadata),
                    created_at,
                ),
            )

        return memory_id

    @staticmethod
    def _cosine_similarity(first, second):
        if len(first) != len(second):
            raise SemanticMemoryError(
                "Embedding dimensions do not match. "
                "The embedding model may have changed."
            )

        dot_product = sum(a * b for a, b in zip(first, second))
        first_norm = math.sqrt(sum(value * value for value in first))
        second_norm = math.sqrt(sum(value * value for value in second))

        if first_norm == 0 or second_norm == 0:
            return 0.0

        return dot_product / (first_norm * second_norm)

    def search(self, query, limit=5):
        """Return the most semantically similar memories."""
        query = self._validate_content(query)

        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("Limit must be a positive integer.")

        query_embedding = self._create_embedding(query)

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, content, embedding, metadata, created_at
                FROM memories
                """
            ).fetchall()

        results = []

        for memory_id, content, stored_embedding, metadata, created_at in rows:
            try:
                vector = json.loads(stored_embedding)
                metadata_value = json.loads(metadata)
            except (json.JSONDecodeError, TypeError) as exc:
                raise SemanticMemoryError(
                    f"Stored memory {memory_id} contains invalid data."
                ) from exc

            similarity = self._cosine_similarity(
                query_embedding,
                vector,
            )

            results.append(
                {
                    "id": memory_id,
                    "content": content,
                    "metadata": metadata_value,
                    "created_at": created_at,
                    "similarity": similarity,
                }
            )

        results.sort(
            key=lambda item: item["similarity"],
            reverse=True,
        )

        return results[:limit]

    def get(self, memory_id):
        """Retrieve a memory by its UUID."""
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, content, embedding, metadata, created_at
                FROM memories
                WHERE id = ?
                """,
                (memory_id,),
            ).fetchone()

        if row is None:
            raise MemoryNotFoundError(
                f"Memory not found: {memory_id}"
            )

        return {
            "id": row[0],
            "content": row[1],
            "metadata": json.loads(row[3]),
            "created_at": row[4],
        }

    def delete(self, memory_id):
        """Delete a memory by its UUID."""
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM memories WHERE id = ?",
                (memory_id,),
            )

            deleted = cursor.rowcount

        if deleted == 0:
            raise MemoryNotFoundError(
                f"Memory not found: {memory_id}"
            )

    def clear(self):
        """Delete every stored memory."""
        with self._connect() as connection:
            connection.execute("DELETE FROM memories")

    def count(self):
        """Return the number of stored memories."""
        with self._connect() as connection:
            result = connection.execute(
                "SELECT COUNT(*) FROM memories"
            ).fetchone()

        return result[0]
