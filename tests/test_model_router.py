
"""Tests for role-based model routing."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from aura.models.router import (
    ModelInferenceError,
    ModelRouter,
    NoAvailableModelError,
)
from aura.models.inference import (
    ChatMessage,
    ChatResponse,
    ProviderConnectionError,
)


class FakeRegistry:
    def __init__(self, entries):
        self.entries = entries

    def get_by_role(self, role):
        return [
            entry for entry in self.entries
            if entry.role == role
        ]


def make_entry(
    model_id,
    role="general",
    model=None,
    enabled=True,
    configured=True,
    provider="ollama",
):
    return SimpleNamespace(
        id=model_id,
        role=role,
        model=model or model_id,
        enabled=enabled,
        is_configured=configured,
        model_type="chat",
        provider=provider,
        tier="standard",
    )


class TestModelRouter(unittest.TestCase):

    def setUp(self):
        self.entries = [
            make_entry("general-a"),
            make_entry("general-b"),
            make_entry("disabled", enabled=False),
            make_entry("embedding", configured=True),
        ]

        self.entries[-1].model_type = "embedding"

        self.provider = Mock()
        self.provider.is_available.return_value = True
        self.provider.chat.return_value = ChatResponse(
            model="general-a",
            content="Hello!",
        )

        self.router = ModelRouter(
            registry=FakeRegistry(self.entries),
            providers={"ollama": self.provider},
        )

    def test_get_candidates_filters_disabled_models(self):
        candidates = self.router.get_candidates("general")

        self.assertEqual(
            [entry.id for entry in candidates],
            ["general-a", "general-b"],
        )

    def test_select_model(self):
        result = self.router.select_model("general")

        self.assertEqual(result.model_id, "general-a")

    def test_preferred_model_is_selected(self):
        result = self.router.select_model(
            "general",
            preferred_model_id="general-b",
        )

        self.assertEqual(result.model_id, "general-b")

    def test_missing_provider_skips_model(self):
        router = ModelRouter(
            registry=FakeRegistry([
                make_entry("first", provider="missing"),
                make_entry("second"),
            ]),
            providers={"ollama": self.provider},
        )

        result = router.select_model("general")

        self.assertEqual(result.model_id, "second")

    def test_unavailable_provider_skips_model(self):
        self.provider.is_available.return_value = False

        with self.assertRaises(NoAvailableModelError):
            self.router.select_model("general")

    def test_generate_calls_provider(self):
        messages = [ChatMessage(role="user", content="Hello")]

        result = self.router.generate("general", messages)

        self.assertEqual(result.response.content, "Hello!")
        self.provider.chat.assert_called_once()

    def test_generate_passes_options(self):
        messages = [ChatMessage(role="user", content="Hello")]
        options = {"temperature": 0.4}

        self.router.generate(
            "general",
            messages,
            options=options,
        )

        self.provider.chat.assert_called_once()
        self.assertEqual(
            self.provider.chat.call_args.kwargs["options"],
            options,
        )

    def test_fallback_after_inference_failure(self):
        self.provider.chat.side_effect = [
            ProviderConnectionError("Connection failed"),
            ChatResponse(model="general-b", content="Fallback"),
        ]

        result = self.router.generate(
            "general",
            [ChatMessage(role="user", content="Hello")],
        )

        self.assertEqual(result.response.content, "Fallback")
        self.assertTrue(result.fallback_used)

    def test_all_inference_attempts_fail(self):
        self.provider.chat.side_effect = ProviderConnectionError(
            "Connection failed"
        )

        with self.assertRaises(ModelInferenceError):
            self.router.generate(
                "general",
                [ChatMessage(role="user", content="Hello")],
            )

    def test_empty_messages_rejected(self):
        with self.assertRaises(ValueError):
            self.router.generate("general", [])

    def test_empty_role_rejected(self):
        with self.assertRaises(ValueError):
            self.router.get_candidates(" ")

    def test_no_models_for_role(self):
        with self.assertRaises(NoAvailableModelError):
            self.router.select_model("unknown")


if __name__ == "__main__":
    unittest.main()
