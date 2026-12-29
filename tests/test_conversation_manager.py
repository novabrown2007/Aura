
"""Tests for conversation management."""

import json
import tempfile
import unittest
from pathlib import Path

from aura.conversations.manager import (
    ConversationManager,
    ConversationNotFoundError,
    ConversationStorageError,
)


class TestConversationManager(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.storage_path = Path(self.temp_dir.name) / "conversations.json"
        self.manager = ConversationManager(self.storage_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_create_conversation(self):
        conversation = self.manager.create("Test conversation")

        self.assertEqual(conversation.title, "Test conversation")
        self.assertTrue(conversation.id)
        self.assertTrue(self.storage_path.exists())

    def test_create_rejects_empty_title(self):
        with self.assertRaises(ValueError):
            self.manager.create(" ")

    def test_get_conversation(self):
        conversation = self.manager.create("Test")

        result = self.manager.get(conversation.id)

        self.assertEqual(result.id, conversation.id)

    def test_unknown_conversation_raises_error(self):
        with self.assertRaises(ConversationNotFoundError):
            self.manager.get("unknown")

    def test_add_message(self):
        conversation = self.manager.create()

        message = self.manager.add_message(
            conversation.id,
            "user",
            "Hello Aura",
        )

        self.assertEqual(message.role, "user")
        self.assertEqual(message.content, "Hello Aura")

    def test_add_message_updates_default_title(self):
        conversation = self.manager.create()

        self.manager.add_message(
            conversation.id,
            "user",
            "Explain Python",
        )

        self.assertEqual(
            self.manager.get(conversation.id).title,
            "Explain Python",
        )

    def test_message_roles_are_validated(self):
        conversation = self.manager.create()

        with self.assertRaises(ValueError):
            self.manager.add_message(
                conversation.id,
                "invalid",
                "Hello",
            )

    def test_message_content_must_be_string(self):
        conversation = self.manager.create()

        with self.assertRaises(TypeError):
            self.manager.add_message(
                conversation.id,
                "user",
                123,
            )

    def test_get_messages(self):
        conversation = self.manager.create()

        self.manager.add_message(
            conversation.id,
            "user",
            "Hello",
        )
        self.manager.add_message(
            conversation.id,
            "assistant",
            "Hi!",
        )

        messages = self.manager.get_messages(conversation.id)

        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[1].role, "assistant")

    def test_clear_conversation(self):
        conversation = self.manager.create()

        self.manager.add_message(
            conversation.id,
            "user",
            "Hello",
        )

        self.manager.clear(conversation.id)

        self.assertEqual(
            self.manager.get_messages(conversation.id),
            [],
        )

    def test_delete_conversation(self):
        conversation = self.manager.create()

        self.manager.delete(conversation.id)

        with self.assertRaises(ConversationNotFoundError):
            self.manager.get(conversation.id)

    def test_delete_unknown_conversation(self):
        with self.assertRaises(ConversationNotFoundError):
            self.manager.delete("unknown")

    def test_list_conversations(self):
        first = self.manager.create("First")
        second = self.manager.create("Second")

        conversations = self.manager.list_conversations()

        self.assertEqual(len(conversations), 2)
        self.assertIn(first.id, [item.id for item in conversations])
        self.assertIn(second.id, [item.id for item in conversations])

    def test_count(self):
        self.assertEqual(self.manager.count(), 0)

        self.manager.create()
        self.manager.create()

        self.assertEqual(self.manager.count(), 2)

    def test_conversations_survive_restart(self):
        conversation = self.manager.create("Persistent")

        self.manager.add_message(
            conversation.id,
            "user",
            "Remember this.",
        )

        restarted = ConversationManager(self.storage_path)
        restored = restarted.get(conversation.id)

        self.assertEqual(restored.title, "Persistent")
        self.assertEqual(len(restored.messages), 1)
        self.assertEqual(
            restored.messages[0].content,
            "Remember this.",
        )

    def test_corrupt_storage_raises_error(self):
        self.storage_path.write_text(
            "{ invalid json",
            encoding="utf-8",
        )

        with self.assertRaises(ConversationStorageError):
            ConversationManager(self.storage_path)

    def test_saved_file_contains_version(self):
        self.manager.create("Test")

        data = json.loads(
            self.storage_path.read_text(encoding="utf-8")
        )

        self.assertEqual(data["version"], 1)


if __name__ == "__main__":
    unittest.main()
