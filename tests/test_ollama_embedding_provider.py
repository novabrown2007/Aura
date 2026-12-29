import json
import unittest
from unittest.mock import MagicMock, patch

from aura.models.inference.ollama_embedding_provider import (
    OllamaEmbeddingError,
    OllamaEmbeddingProvider,
)


class TestOllamaEmbeddingProvider(unittest.TestCase):

    def setUp(self):
        self.provider = OllamaEmbeddingProvider()

    @patch("aura.models.inference.ollama_embedding_provider.urlopen")
    def test_generates_embedding(self, mock_urlopen):
        response = MagicMock()
        response.read.return_value = (
            b'{"embeddings": [[0.1, 0.2, 0.3]]}'
        )
        mock_urlopen.return_value.__enter__.return_value = response

        result = self.provider.embed(
            "embeddinggemma:300m",
            ["Hello"],
        )

        self.assertEqual(result, [[0.1, 0.2, 0.3]])

    @patch("aura.models.inference.ollama_embedding_provider.urlopen")
    def test_sends_correct_request(self, mock_urlopen):
        response = MagicMock()
        response.read.return_value = b'{"embeddings": [[0.1, 0.2]]}'
        mock_urlopen.return_value.__enter__.return_value = response

        self.provider.embed("embeddinggemma:300m", ["Hello"])

        request = mock_urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))

        self.assertEqual(
            request.full_url,
            "http://localhost:11434/api/embed",
        )
        self.assertEqual(payload["model"], "embeddinggemma:300m")
        self.assertEqual(payload["input"], ["Hello"])

    @patch("aura.models.inference.ollama_embedding_provider.urlopen")
    def test_accepts_multiple_texts(self, mock_urlopen):
        response = MagicMock()
        response.read.return_value = (
            b'{"embeddings": [[0.1, 0.2], [0.3, 0.4]]}'
        )
        mock_urlopen.return_value.__enter__.return_value = response

        result = self.provider.embed(
            "embeddinggemma:300m",
            ["Hello", "Goodbye"],
        )

        self.assertEqual(len(result), 2)

    def test_empty_model_rejected(self):
        with self.assertRaises(ValueError):
            self.provider.embed("", ["Hello"])

    def test_empty_text_rejected(self):
        with self.assertRaises(ValueError):
            self.provider.embed("embeddinggemma:300m", [])

    def test_blank_text_rejected(self):
        with self.assertRaises(ValueError):
            self.provider.embed("embeddinggemma:300m", [" "])

    @patch("aura.models.inference.ollama_embedding_provider.urlopen")
    def test_invalid_json_rejected(self, mock_urlopen):
        response = MagicMock()
        response.read.return_value = b"invalid"
        mock_urlopen.return_value.__enter__.return_value = response

        with self.assertRaises(OllamaEmbeddingError):
            self.provider.embed("embeddinggemma:300m", ["Hello"])

    @patch("aura.models.inference.ollama_embedding_provider.urlopen")
    def test_missing_embeddings_rejected(self, mock_urlopen):
        response = MagicMock()
        response.read.return_value = b'{"model": "embeddinggemma:300m"}'
        mock_urlopen.return_value.__enter__.return_value = response

        with self.assertRaises(OllamaEmbeddingError):
            self.provider.embed("embeddinggemma:300m", ["Hello"])

    @patch("aura.models.inference.ollama_embedding_provider.urlopen")
    def test_wrong_embedding_count_rejected(self, mock_urlopen):
        response = MagicMock()
        response.read.return_value = b'{"embeddings": [[0.1, 0.2]]}'
        mock_urlopen.return_value.__enter__.return_value = response

        with self.assertRaises(OllamaEmbeddingError):
            self.provider.embed(
                "embeddinggemma:300m",
                ["Hello", "Goodbye"],
            )

    @patch("aura.models.inference.ollama_embedding_provider.urlopen")
    def test_invalid_vector_rejected(self, mock_urlopen):
        response = MagicMock()
        response.read.return_value = b'{"embeddings": [["bad"]]}'
        mock_urlopen.return_value.__enter__.return_value = response

        with self.assertRaises(OllamaEmbeddingError):
            self.provider.embed("embeddinggemma:300m", ["Hello"])

    @patch("aura.models.inference.ollama_embedding_provider.urlopen")
    def test_inconsistent_dimensions_rejected(self, mock_urlopen):
        response = MagicMock()
        response.read.return_value = (
            b'{"embeddings": [[0.1, 0.2], [0.3]]}'
        )
        mock_urlopen.return_value.__enter__.return_value = response

        with self.assertRaises(OllamaEmbeddingError):
            self.provider.embed(
                "embeddinggemma:300m",
                ["Hello", "Goodbye"],
            )


if __name__ == "__main__":
    unittest.main()
