import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from aura.models.inference import (
    ChatMessage,
    InferenceProviderError,
)
from aura.services.intent_detector import (
    IntentDetectionError,
    IntentDetector,
    IntentResult,
)


class TestIntentDetector(unittest.TestCase):

    def setUp(self):
        self.provider = MagicMock()
        self.detector = IntentDetector(
            provider=self.provider,
            model_name="qwen3:1.7b",
        )

    def set_response(self, content):
        self.provider.chat.return_value = SimpleNamespace(
            content=content
        )

    def test_classifies_general_request(self):
        self.set_response(
            '{"role": "general", "confidence": 0.95, '
            '"explanation": "An ordinary question."}'
        )

        result = self.detector.classify("What is photosynthesis?")

        self.assertEqual(result.role, "general")
        self.assertEqual(result.confidence, 0.95)

    def test_classifies_reasoning_request(self):
        self.set_response(
            '{"role": "reasoning", "confidence": 0.9, '
            '"explanation": "Requires multi-step analysis."}'
        )

        result = self.detector.classify(
            "Compare these competing system architectures."
        )

        self.assertEqual(result.role, "reasoning")

    def test_classifies_coding_request(self):
        self.set_response(
            '{"role": "coding", "confidence": 0.98, '
            '"explanation": "Requests software implementation."}'
        )

        result = self.detector.classify(
            "Write a Python function to sort a list."
        )

        self.assertEqual(result.role, "coding")

    def test_returns_intent_result(self):
        self.set_response(
            '{"role": "general", "confidence": 0.8, '
            '"explanation": "General assistance."}'
        )

        result = self.detector.classify("Hello")

        self.assertIsInstance(result, IntentResult)

    def test_accepts_markdown_json_fence(self):
        self.set_response(
            '```json\n{"role": "coding", "confidence": 0.9, '
            '"explanation": "Code request."}\n```'
        )

        result = self.detector.classify("Write code.")

        self.assertEqual(result.role, "coding")

    def test_accepts_json_surrounded_by_text(self):
        self.set_response(
            'Classification result: {"role": "general", '
            '"confidence": 0.7, "explanation": "Question."}'
        )

        result = self.detector.classify("Hello")

        self.assertEqual(result.role, "general")

    def test_empty_input_rejected(self):
        with self.assertRaises(ValueError):
            self.detector.classify(" ")

    def test_invalid_model_name_rejected(self):
        with self.assertRaises(ValueError):
            IntentDetector(self.provider, "")

    def test_missing_provider_rejected(self):
        with self.assertRaises(ValueError):
            IntentDetector(None, "qwen3:1.7b")

    def test_invalid_role_rejected(self):
        with self.assertRaises(IntentDetectionError):
            self.detector._parse_result(
                '{"role": "unknown", "confidence": 0.9}'
            )

    def test_invalid_confidence_rejected(self):
        with self.assertRaises(IntentDetectionError):
            self.detector._parse_result(
                '{"role": "general", "confidence": 1.5}'
            )

    def test_boolean_confidence_rejected(self):
        with self.assertRaises(IntentDetectionError):
            self.detector._parse_result(
                '{"role": "general", "confidence": true}'
            )

    def test_malformed_json_rejected(self):
        with self.assertRaises(IntentDetectionError):
            self.detector._parse_result("not json")

    def test_empty_response_rejected(self):
        with self.assertRaises(IntentDetectionError):
            self.detector._parse_result("")

    def test_provider_error_wrapped(self):
        self.provider.chat.side_effect = InferenceProviderError(
            "Provider unavailable"
        )

        with self.assertRaises(IntentDetectionError):
            self.detector.classify("Hello")

    def test_provider_receives_classifier_model(self):
        self.set_response(
            '{"role": "general", "confidence": 0.9, '
            '"explanation": "Simple question."}'
        )

        self.detector.classify("Hello")

        kwargs = self.provider.chat.call_args.kwargs
        self.assertEqual(kwargs["model"], "qwen3:1.7b")
        self.assertEqual(kwargs["options"]["temperature"], 0)
        self.assertIsInstance(kwargs["messages"][0], ChatMessage)


if __name__ == "__main__":
    unittest.main()
