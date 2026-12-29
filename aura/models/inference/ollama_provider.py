
"""
Aura Ollama Inference Provider

Connects Aura to a locally running Ollama instance.
"""

import json
import logging

from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from aura.core.configuration import AuraConfig
from aura.models.inference.provider import (
    ChatMessage,
    ChatResponse,
    InferenceProvider,
    ModelInfo,
    ProviderConnectionError,
    ProviderResponseError,
)


class OllamaProvider(InferenceProvider):
    """Inference provider implementation for Ollama."""

    def __init__(
        self,
        config: AuraConfig,
        timeout: int = 120,
    ):
        self.base_url = config.ollama_base_url.rstrip("/")
        self.timeout = timeout
        self.logger = logging.getLogger("aura.inference.ollama")

    def _request(
        self,
        endpoint: str,
        method: str = "GET",
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute an HTTP request against Ollama."""

        url = f"{self.base_url}{endpoint}"

        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        body = None

        if payload is not None:
            body = json.dumps(payload).encode("utf-8")

        request = Request(
            url=url,
            data=body,
            headers=headers,
            method=method,
        )

        try:
            with urlopen(request, timeout=self.timeout) as response:
                response_body = response.read().decode("utf-8")

        except HTTPError as exc:
            error_body = exc.read().decode(
                "utf-8",
                errors="replace",
            )

            raise ProviderResponseError(
                f"Ollama returned HTTP {exc.code}: {error_body}"
            ) from exc

        except (URLError, TimeoutError, OSError) as exc:
            raise ProviderConnectionError(
                f"Unable to connect to Ollama at {url}: {exc}"
            ) from exc

        try:
            result = json.loads(response_body)

        except json.JSONDecodeError as exc:
            raise ProviderResponseError(
                "Ollama returned invalid JSON."
            ) from exc

        if not isinstance(result, dict):
            raise ProviderResponseError(
                "Ollama returned an unexpected response format."
            )

        return result

    def is_available(self) -> bool:
        """Check whether Ollama is responding."""

        try:
            self._request("/api/tags")
            return True

        except (
            ProviderConnectionError,
            ProviderResponseError,
        ):
            return False

    def list_models(self) -> list[ModelInfo]:
        """Retrieve locally installed Ollama models."""

        result = self._request("/api/tags")

        models = result.get("models")

        if not isinstance(models, list):
            raise ProviderResponseError(
                "Ollama model response is missing its models list."
            )

        available_models = []

        for model in models:
            if not isinstance(model, dict):
                continue

            name = model.get("name")

            if not isinstance(name, str) or not name:
                continue

            size = model.get("size", 0)

            if not isinstance(size, int):
                size = 0

            available_models.append(
                ModelInfo(
                    name=name,
                    size=size,
                    modified_at=model.get("modified_at", ""),
                )
            )

        self.logger.info(
            "Discovered %d locally installed models.",
            len(available_models),
        )

        return available_models

    def chat(
        self,
        model: str,
        messages: list[ChatMessage],
        options: dict[str, Any] | None = None,
    ) -> ChatResponse:
        """Generate a response using an Ollama model."""

        if not model:
            raise ValueError("A model name must be provided.")

        if not messages:
            raise ValueError(
                "At least one conversation message is required."
            )

        payload = {
            "model": model,
            "messages": [
                {
                    "role": message.role,
                    "content": message.content,
                }
                for message in messages
            ],
            "stream": False,
        }

        if options is not None:
            payload["options"] = options

        result = self._request(
            endpoint="/api/chat",
            method="POST",
            payload=payload,
        )

        message = result.get("message")

        if not isinstance(message, dict):
            raise ProviderResponseError(
                "Ollama response is missing its message."
            )

        content = message.get("content")

        if not isinstance(content, str):
            raise ProviderResponseError(
                "Ollama response contains invalid message content."
            )

        response_model = result.get("model", model)

        if not isinstance(response_model, str):
            response_model = model

        return ChatResponse(
            model=response_model,
            content=content,
            done=result.get("done", True),
            total_duration=result.get("total_duration"),
            prompt_tokens=result.get("prompt_eval_count"),
            completion_tokens=result.get("eval_count"),
        )
