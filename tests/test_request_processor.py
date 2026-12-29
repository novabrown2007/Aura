
"""Tests for the request processing pipeline."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from aura.conversations.manager import ConversationManager
from aura.core.prompt_builder import PromptBuilder
from aura.core.request_processor import (
    RequestProcessingError,
    RequestProcessor,
)
from aura.models.router import RoutingResult, RoutedModel
from aura.models.inference import ChatResponse


class TestRequestProcessor(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

        self.conversations = ConversationManager(
            Path(self.temp_dir.name) / "conversations.json"
        )

        self.conversation = self.conversations.create("Test")

        self.router = Mock()

        routed_model = RoutedModel(
            model_id="general",
            model_name="qwen3.5:4b",
            role="general",
            provider_name="ollama",
            provider=Mock(),
        )

        self.router.generate.return_value = RoutingResult(
            model=routed_model,
            response=ChatResponse(
                model="qwen3.5:4b",
                content="Hello from Aura!",
            ),
        )

        self.processor = RequestProcessor(
            conversation_manager=self.conversations,
            prompt_builder=PromptBuilder(),
            model_router=self.router,
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_process_request(self):
        result = self.processor.process(
            self.conversation.id,
            "Hello Aura",
        )

        self.assertEqual(
            result.response.content,
            "Hello from Aura!",
        )

    def test_process_saves_both_messages(self):
        self.processor.process(
            self.conversation.id,
            "Hello Aura",
        )

        messages = self.conversations.get_messages(
            self.conversation.id
        )

        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0].role, "user")
        self.assertEqual(messages[1].role, "assistant")

    def test_process_passes_role(self):
        self.processor.process(
            self.conversation.id,
            "Write code",
            role="coding",
        )

        self.assertEqual(
            self.router.generate.call_args.kwargs["role"],
            "coding",
        )

    def test_process_passes_preferred_model(self):
        self.processor.process(
            self.conversation.id,
            "Hello",
            preferred_model_id="general",
        )

        self.assertEqual(
            self.router.generate.call_args.kwargs[
                "preferred_model_id"
            ],
            "general",
        )

    def test_empty_input_rejected(self):
        with self.assertRaises(ValueError):
            self.processor.process(
                self.conversation.id,
                " ",
            )

    def test_router_failure_becomes_processing_error(self):
        self.router.generate.side_effect = RuntimeError(
            "Inference failed"
        )

        with self.assertRaises(RequestProcessingError):
            self.processor.process(
                self.conversation.id,
                "Hello",
            )

    def test_invalid_response_content_rejected(self):
        self.router.generate.return_value = RoutingResult(
            model=self.router.generate.return_value.model,
            response=SimpleNamespace(content=None),
        )

        with self.assertRaises(RequestProcessingError):
            self.processor.process(
                self.conversation.id,
                "Hello",
            )


if __name__ == "__main__":
    unittest.main()
