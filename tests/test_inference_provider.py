
"""Tests for Aura's inference provider interface."""

import unittest

from aura.models import (
    ChatMessage,
    ChatResponse,
    InferenceProvider,
    ModelInfo,
)


class TestInferenceDataStructures(unittest.TestCase):

    def test_chat_message_creation(self):
        message = ChatMessage(
            role="user",
            content="Hello Aura",
        )

        self.assertEqual(message.role, "user")
        self.assertEqual(message.content, "Hello Aura")

    def test_model_info_creation(self):
        model = ModelInfo(
            name="qwen3.5:4b",
            size=2500000000,
            modified_at="2026-12-29",
        )

        self.assertEqual(model.name, "qwen3.5:4b")
        self.assertEqual(model.size, 2500000000)

    def test_chat_response_creation(self):
        response = ChatResponse(
            model="qwen3.5:4b",
            content="Hello!",
            done=True,
            prompt_tokens=10,
            completion_tokens=5,
        )

        self.assertEqual(response.model, "qwen3.5:4b")
        self.assertEqual(response.content, "Hello!")
        self.assertEqual(response.prompt_tokens, 10)
        self.assertEqual(response.completion_tokens, 5)

    def test_chat_response_optional_fields(self):
        response = ChatResponse(
            model="test-model",
            content="Test",
        )

        self.assertIsNone(response.total_duration)
        self.assertIsNone(response.prompt_tokens)
        self.assertIsNone(response.completion_tokens)


class TestInferenceProviderInterface(unittest.TestCase):

    def test_interface_cannot_be_instantiated_directly(self):

        with self.assertRaises(TypeError):
            InferenceProvider()

    def test_interface_requires_implementations(self):

        class IncompleteProvider(InferenceProvider):
            pass

        with self.assertRaises(TypeError):
            IncompleteProvider()


if __name__ == "__main__":
    unittest.main(verbosity=2)
