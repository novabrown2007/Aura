
"""Tests for Aura's Ollama inference provider."""

import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

from aura.core.configuration import AuraConfig
from aura.models import (
    ChatMessage,
    OllamaProvider,
    ProviderConnectionError,
    ProviderResponseError,
)


class FakeResponse:

    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


class TestOllamaProvider(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

        self.config = AuraConfig(
            data_dir=Path(self.temp_dir.name) / "data",
            logs_dir=Path(self.temp_dir.name) / "logs",
        )

        self.provider = OllamaProvider(self.config)

    def tearDown(self):
        self.temp_dir.cleanup()

    @patch("aura.models.inference.ollama_provider.urlopen")
    def test_provider_availability(self, mock_urlopen):

        mock_urlopen.return_value = FakeResponse(
            {"models": []}
        )

        self.assertTrue(self.provider.is_available())

        mock_urlopen.assert_called_once()

    @patch("aura.models.inference.ollama_provider.urlopen")
    def test_provider_unavailable(self, mock_urlopen):

        mock_urlopen.side_effect = URLError("Connection refused")

        self.assertFalse(self.provider.is_available())

    @patch("aura.models.inference.ollama_provider.urlopen")
    def test_list_models(self, mock_urlopen):

        mock_urlopen.return_value = FakeResponse({
            "models": [
                {
                    "name": "qwen3.5:4b",
                    "size": 2500000000,
                    "modified_at": "2026-12-29",
                },
                {
                    "name": "qwen3:1.7b",
                    "size": 1200000000,
                    "modified_at": "2026-12-28",
                },
            ]
        })

        models = self.provider.list_models()

        self.assertEqual(len(models), 2)
        self.assertEqual(models[0].name, "qwen3.5:4b")
        self.assertEqual(models[1].name, "qwen3:1.7b")

    @patch("aura.models.inference.ollama_provider.urlopen")
    def test_list_models_with_missing_metadata(self, mock_urlopen):

        mock_urlopen.return_value = FakeResponse({
            "models": [
                {"name": "test-model"}
            ]
        })

        models = self.provider.list_models()

        self.assertEqual(len(models), 1)
        self.assertEqual(models[0].size, 0)
        self.assertEqual(models[0].modified_at, "")

    @patch("aura.models.inference.ollama_provider.urlopen")
    def test_list_models_rejects_invalid_response(self, mock_urlopen):

        mock_urlopen.return_value = FakeResponse({
            "unexpected": []
        })

        with self.assertRaises(ProviderResponseError):
            self.provider.list_models()

    @patch("aura.models.inference.ollama_provider.urlopen")
    def test_chat_generates_response(self, mock_urlopen):

        mock_urlopen.return_value = FakeResponse({
            "model": "qwen3.5:4b",
            "message": {
                "role": "assistant",
                "content": "Hello! How can I help?",
            },
            "done": True,
            "total_duration": 1000000,
            "prompt_eval_count": 10,
            "eval_count": 8,
        })

        response = self.provider.chat(
            model="qwen3.5:4b",
            messages=[
                ChatMessage(
                    role="user",
                    content="Hello Aura!",
                )
            ],
        )

        self.assertEqual(response.model, "qwen3.5:4b")
        self.assertEqual(
            response.content,
            "Hello! How can I help?",
        )
        self.assertEqual(response.prompt_tokens, 10)
        self.assertEqual(response.completion_tokens, 8)

    @patch("aura.models.inference.ollama_provider.urlopen")
    def test_chat_passes_inference_options(self, mock_urlopen):

        mock_urlopen.return_value = FakeResponse({
            "model": "qwen3.5:4b",
            "message": {
                "content": "Test response",
            },
            "done": True,
        })

        self.provider.chat(
            model="qwen3.5:4b",
            messages=[
                ChatMessage("user", "Test")
            ],
            options={
                "temperature": 0.7,
                "num_ctx": 4096,
            },
        )

        request = mock_urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))

        self.assertEqual(payload["options"]["temperature"], 0.7)
        self.assertEqual(payload["options"]["num_ctx"], 4096)
        self.assertFalse(payload["stream"])

    def test_chat_rejects_empty_model(self):

        with self.assertRaises(ValueError):
            self.provider.chat(
                model="",
                messages=[
                    ChatMessage("user", "Hello")
                ],
            )

    def test_chat_rejects_empty_messages(self):

        with self.assertRaises(ValueError):
            self.provider.chat(
                model="qwen3.5:4b",
                messages=[],
            )

    @patch("aura.models.inference.ollama_provider.urlopen")
    def test_chat_handles_connection_failure(self, mock_urlopen):

        mock_urlopen.side_effect = URLError("Connection refused")

        with self.assertRaises(ProviderConnectionError):
            self.provider.chat(
                model="qwen3.5:4b",
                messages=[
                    ChatMessage("user", "Hello")
                ],
            )

    @patch("aura.models.inference.ollama_provider.urlopen")
    def test_chat_rejects_invalid_response(self, mock_urlopen):

        mock_urlopen.return_value = FakeResponse({
            "model": "qwen3.5:4b",
            "unexpected": "response",
        })

        with self.assertRaises(ProviderResponseError):
            self.provider.chat(
                model="qwen3.5:4b",
                messages=[
                    ChatMessage("user", "Hello")
                ],
            )

    @patch("aura.models.inference.ollama_provider.urlopen")
    def test_invalid_json_raises_response_error(self, mock_urlopen):

        class InvalidResponse(FakeResponse):

            def __init__(self):
                self.payload = b"{invalid json"

        mock_urlopen.return_value = InvalidResponse()

        with self.assertRaises(ProviderResponseError):
            self.provider.list_models()


if __name__ == "__main__":
    unittest.main(verbosity=2)
