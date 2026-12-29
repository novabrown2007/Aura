import json
import unittest
from unittest.mock import MagicMock, patch

from aura.models.inference.ollama_lifecycle import (
    OllamaLifecycleConnectionError,
    OllamaLifecycleResponseError,
    OllamaRuntimeAdapter,
)


class TestOllamaRuntimeAdapter(unittest.TestCase):

    def setUp(self):
        self.adapter = OllamaRuntimeAdapter()

    @patch("aura.models.inference.ollama_lifecycle.urlopen")
    def test_load_sends_correct_request(self, mock_urlopen):
        response = MagicMock()
        response.read.return_value = b'{"response": "", "done": true}'
        mock_urlopen.return_value.__enter__.return_value = response

        result = self.adapter.load("qwen3.5:4b")

        self.assertTrue(result["done"])
        request = mock_urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))

        self.assertEqual(request.full_url, "http://localhost:11434/api/generate")
        self.assertEqual(payload["model"], "qwen3.5:4b")
        self.assertEqual(payload["keep_alive"], "5m")
        self.assertFalse(payload["stream"])

    @patch("aura.models.inference.ollama_lifecycle.urlopen")
    def test_load_accepts_custom_keep_alive(self, mock_urlopen):
        response = MagicMock()
        response.read.return_value = b'{"done": true}'
        mock_urlopen.return_value.__enter__.return_value = response

        self.adapter.load("qwen3.5:4b", keep_alive="10m")

        payload = json.loads(mock_urlopen.call_args.args[0].data)
        self.assertEqual(payload["keep_alive"], "10m")

    @patch("aura.models.inference.ollama_lifecycle.urlopen")
    def test_unload_sends_zero_keep_alive(self, mock_urlopen):
        response = MagicMock()
        response.read.return_value = b'{"done": true}'
        mock_urlopen.return_value.__enter__.return_value = response

        self.adapter.unload("qwen3.5:4b")

        payload = json.loads(mock_urlopen.call_args.args[0].data)
        self.assertEqual(payload["keep_alive"], 0)

    def test_empty_model_name_rejected(self):
        with self.assertRaises(ValueError):
            self.adapter.load("")

    def test_invalid_model_name_type_rejected(self):
        with self.assertRaises(ValueError):
            self.adapter.unload(None)

    @patch("aura.models.inference.ollama_lifecycle.urlopen")
    def test_connection_error_wrapped(self, mock_urlopen):
        from urllib.error import URLError

        mock_urlopen.side_effect = URLError("offline")

        with self.assertRaises(OllamaLifecycleConnectionError):
            self.adapter.load("qwen3.5:4b")

    @patch("aura.models.inference.ollama_lifecycle.urlopen")
    def test_invalid_json_rejected(self, mock_urlopen):
        response = MagicMock()
        response.read.return_value = b"not json"
        mock_urlopen.return_value.__enter__.return_value = response

        with self.assertRaises(OllamaLifecycleResponseError):
            self.adapter.load("qwen3.5:4b")

    @patch("aura.models.inference.ollama_lifecycle.urlopen")
    def test_non_object_response_rejected(self, mock_urlopen):
        response = MagicMock()
        response.read.return_value = b"[]"
        mock_urlopen.return_value.__enter__.return_value = response

        with self.assertRaises(OllamaLifecycleResponseError):
            self.adapter.load("qwen3.5:4b")

    @patch("aura.models.inference.ollama_lifecycle.urlopen")
    def test_api_error_rejected(self, mock_urlopen):
        response = MagicMock()
        response.read.return_value = b'{"error": "model not found"}'
        mock_urlopen.return_value.__enter__.return_value = response

        with self.assertRaises(OllamaLifecycleResponseError):
            self.adapter.load("missing:model")


if __name__ == "__main__":
    unittest.main()
