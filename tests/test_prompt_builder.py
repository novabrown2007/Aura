
"""Tests for prompt construction."""

import unittest
from types import SimpleNamespace

from aura.core.prompt_builder import (
    DEFAULT_SYSTEM_PROMPT,
    PromptBuilder,
    PromptSettings,
)


class TestPromptBuilder(unittest.TestCase):

    def test_default_system_prompt(self):
        builder = PromptBuilder()
        messages = builder.build([])

        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].role, "system")
        self.assertEqual(messages[0].content, DEFAULT_SYSTEM_PROMPT)

    def test_builds_conversation_messages(self):
        builder = PromptBuilder()

        history = [
            SimpleNamespace(role="user", content="Hello"),
            SimpleNamespace(role="assistant", content="Hi!"),
        ]

        messages = builder.build(history)

        self.assertEqual(len(messages), 3)
        self.assertEqual(messages[1].role, "user")
        self.assertEqual(messages[2].role, "assistant")

    def test_custom_system_prompt(self):
        builder = PromptBuilder()

        messages = builder.build(
            [],
            system_prompt="You are a coding assistant.",
        )

        self.assertEqual(
            messages[0].content,
            "You are a coding assistant.",
        )

    def test_system_message_can_be_disabled(self):
        builder = PromptBuilder(
            PromptSettings(include_system_message=False)
        )

        messages = builder.build([
            SimpleNamespace(role="user", content="Hello")
        ])

        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].role, "user")

    def test_context_limit_preserves_newest_messages(self):
        builder = PromptBuilder(
            PromptSettings(max_context_characters=10)
        )

        history = [
            SimpleNamespace(role="user", content="Old message"),
            SimpleNamespace(role="assistant", content="Old answer"),
            SimpleNamespace(role="user", content="Newest"),
        ]

        messages = builder.build(history)

        self.assertEqual(messages[-1].content, "Newest")
        self.assertLessEqual(
            sum(len(item.content) for item in messages[1:]),
            10,
        )

    def test_long_single_message_is_truncated(self):
        builder = PromptBuilder(
            PromptSettings(max_context_characters=5)
        )

        history = [
            SimpleNamespace(role="user", content="123456789")
        ]

        messages = builder.build(history)

        self.assertEqual(messages[-1].content, "56789")

    def test_invalid_context_limit(self):
        with self.assertRaises(ValueError):
            PromptSettings(max_context_characters=0)

    def test_estimates_tokens(self):
        builder = PromptBuilder()

        messages = builder.build([
            SimpleNamespace(role="user", content="12345678")
        ])

        self.assertGreaterEqual(
            builder.estimate_tokens(messages),
            1,
        )


if __name__ == "__main__":
    unittest.main()
