"""Ollama model runtime lifecycle operations."""

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class OllamaLifecycleError(Exception):
    """Base exception for Ollama lifecycle operations."""


class OllamaLifecycleConnectionError(OllamaLifecycleError):
    """Raised when Ollama cannot be reached."""


class OllamaLifecycleResponseError(OllamaLifecycleError):
    """Raised when Ollama returns an invalid response."""


class OllamaRuntimeAdapter:
    """Loads and unloads models through Ollama's local API."""

    def __init__(self, base_url="http://localhost:11434", timeout=120):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _post(self, endpoint, payload):
        url = f"{self.base_url}{endpoint}"
        request = Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw_data = response.read().decode("utf-8")
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise OllamaLifecycleResponseError(
                f"Ollama returned HTTP {exc.code}: {detail}"
            ) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise OllamaLifecycleConnectionError(
                f"Could not connect to Ollama: {exc}"
            ) from exc

        try:
            result = json.loads(raw_data)
        except json.JSONDecodeError as exc:
            raise OllamaLifecycleResponseError(
                "Ollama returned invalid JSON."
            ) from exc

        if not isinstance(result, dict):
            raise OllamaLifecycleResponseError(
                "Ollama returned an unexpected response."
            )

        return result

    @staticmethod
    def _validate_model_name(model_name):
        if not isinstance(model_name, str) or not model_name.strip():
            raise ValueError("Model name must be a non-empty string.")
        return model_name.strip()

    def load(self, model_name, keep_alive="5m"):
        """Load a model and keep it resident for the requested duration."""
        model_name = self._validate_model_name(model_name)

        result = self._post(
            "/api/generate",
            {
                "model": model_name,
                "prompt": "",
                "stream": False,
                "keep_alive": keep_alive,
            },
        )

        if result.get("error"):
            raise OllamaLifecycleResponseError(result["error"])

        return result

    def unload(self, model_name):
        """Unload a model from Ollama's memory."""
        model_name = self._validate_model_name(model_name)

        result = self._post(
            "/api/generate",
            {
                "model": model_name,
                "prompt": "",
                "stream": False,
                "keep_alive": 0,
            },
        )

        if result.get("error"):
            raise OllamaLifecycleResponseError(result["error"])

        return result