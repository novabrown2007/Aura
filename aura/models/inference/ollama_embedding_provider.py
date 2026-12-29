"""Ollama embedding model provider."""

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class OllamaEmbeddingError(Exception):
    """Base exception for Ollama embedding errors."""


class OllamaEmbeddingProvider:
    """Generates embeddings through Ollama's /api/embed endpoint."""

    def __init__(self, base_url="http://localhost:11434", timeout=120):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def embed(self, model, texts):
        if not isinstance(model, str) or not model.strip():
            raise ValueError("A model name is required.")

        if isinstance(texts, str):
            texts = [texts]

        if not isinstance(texts, (list, tuple)) or not texts:
            raise ValueError("At least one text is required.")

        if any(not isinstance(text, str) or not text.strip() for text in texts):
            raise ValueError("All texts must be non-empty strings.")

        payload = {
            "model": model.strip(),
            "input": list(texts),
        }

        request = Request(
            f"{self.base_url}/api/embed",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw_data = response.read().decode("utf-8")
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise OllamaEmbeddingError(
                f"Ollama returned HTTP {exc.code}: {detail}"
            ) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise OllamaEmbeddingError(
                f"Could not connect to Ollama: {exc}"
            ) from exc

        try:
            result = json.loads(raw_data)
        except json.JSONDecodeError as exc:
            raise OllamaEmbeddingError(
                "Ollama returned invalid JSON."
            ) from exc

        if not isinstance(result, dict):
            raise OllamaEmbeddingError("Unexpected embedding response.")

        if result.get("error"):
            raise OllamaEmbeddingError(result["error"])

        embeddings = result.get("embeddings")

        if not isinstance(embeddings, list) or len(embeddings) != len(texts):
            raise OllamaEmbeddingError(
                "Ollama returned an unexpected number of embeddings."
            )

        validated = []

        for embedding in embeddings:
            if (
                not isinstance(embedding, list)
                or not embedding
                or any(
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    for value in embedding
                )
            ):
                raise OllamaEmbeddingError(
                    "Ollama returned an invalid embedding vector."
                )

            validated.append([float(value) for value in embedding])

        dimensions = {len(vector) for vector in validated}

        if len(dimensions) != 1:
            raise OllamaEmbeddingError(
                "Embedding vectors have inconsistent dimensions."
            )

        return validated
