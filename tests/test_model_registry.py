
"""Tests for Aura's Model Registry."""

import json
import tempfile
import unittest

from pathlib import Path

from aura.models.registry import (
    InvalidModelConfigurationError,
    ModelEntry,
    ModelNotFoundError,
    ModelRegistry,
)


class TestModelRegistry(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.registry_path = Path(self.temp_dir.name) / "models.json"

        self.sample_data = {
            "version": 1,
            "models": [
                {
                    "id": "general",
                    "name": "General Intelligence",
                    "role": "general",
                    "model": "qwen3.5:4b",
                    "provider": "ollama",
                    "enabled": True,
                    "model_type": "chat",
                    "tier": "standard",
                    "options": {},
                    "description": "General assistant model."
                },
                {
                    "id": "reasoning",
                    "name": "Deep Reasoning",
                    "role": "reasoning",
                    "model": None,
                    "provider": "ollama",
                    "enabled": False,
                    "model_type": "chat",
                    "tier": "reasoning",
                    "options": {},
                    "description": "Advanced reasoning."
                },
                {
                    "id": "embeddings",
                    "name": "Memory Embeddings",
                    "role": "embeddings",
                    "model": "embeddinggemma:300m",
                    "provider": "ollama",
                    "enabled": True,
                    "model_type": "embedding",
                    "tier": "specialized",
                    "options": {},
                    "description": "Semantic memory."
                }
            ]
        }

        self.write_registry(self.sample_data)

        self.registry = ModelRegistry.load(self.registry_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def write_registry(self, data):
        self.registry_path.write_text(
            json.dumps(data),
            encoding="utf-8",
        )

    def test_load_registry(self):
        self.assertEqual(self.registry.count(), 3)

    def test_get_model_by_id(self):
        model = self.registry.get("general")

        self.assertEqual(model.name, "General Intelligence")
        self.assertEqual(model.model, "qwen3.5:4b")

    def test_get_nonexistent_model_raises_error(self):
        with self.assertRaises(ModelNotFoundError):
            self.registry.get("nonexistent")

    def test_get_all_models(self):
        models = self.registry.get_all()

        self.assertEqual(len(models), 3)

    def test_get_enabled_models(self):
        models = self.registry.get_enabled()

        self.assertEqual(len(models), 2)

        self.assertTrue(
            all(model.enabled for model in models)
        )

    def test_get_models_by_role(self):
        models = self.registry.get_by_role("general")

        self.assertEqual(len(models), 1)
        self.assertEqual(models[0].id, "general")

    def test_get_models_by_provider(self):
        models = self.registry.get_by_provider("ollama")

        self.assertEqual(len(models), 3)

    def test_get_models_by_type(self):
        models = self.registry.get_by_type("embedding")

        self.assertEqual(len(models), 1)
        self.assertEqual(models[0].id, "embeddings")

    def test_get_configured_models(self):
        models = self.registry.get_configured()

        self.assertEqual(len(models), 2)

        self.assertTrue(
            all(model.is_configured for model in models)
        )

    def test_unconfigured_model(self):
        model = self.registry.get("reasoning")

        self.assertFalse(model.is_configured)
        self.assertIsNone(model.model)

    def test_model_availability(self):
        availability = self.registry.get_availability([
            "qwen3.5:4b",
        ])

        results = {
            item.entry.id: item.installed
            for item in availability
        }

        self.assertTrue(results["general"])
        self.assertFalse(results["reasoning"])
        self.assertFalse(results["embeddings"])

    def test_register_model(self):
        entry = ModelEntry(
            id="coding",
            name="Coding Model",
            role="coding",
            model="qwen2.5-coder:3b",
            provider="ollama",
        )

        self.registry.register(entry)

        self.assertEqual(self.registry.count(), 4)
        self.assertEqual(
            self.registry.get("coding"),
            entry,
        )

    def test_duplicate_registration_is_rejected(self):
        entry = ModelEntry(
            id="general",
            name="Duplicate",
            role="general",
            model="duplicate-model",
            provider="ollama",
        )

        with self.assertRaises(InvalidModelConfigurationError):
            self.registry.register(entry)

    def test_invalid_json_is_rejected(self):
        self.registry_path.write_text(
            "{invalid json",
            encoding="utf-8",
        )

        with self.assertRaises(InvalidModelConfigurationError):
            ModelRegistry.load(self.registry_path)

    def test_missing_registry_file_raises_error(self):
        missing_path = (
            Path(self.temp_dir.name) / "missing.json"
        )

        with self.assertRaises(FileNotFoundError):
            ModelRegistry.load(missing_path)

    def test_missing_required_field_is_rejected(self):
        self.write_registry({
            "models": [
                {
                    "id": "invalid",
                    "name": "Invalid Model"
                }
            ]
        })

        with self.assertRaises(InvalidModelConfigurationError):
            ModelRegistry.load(self.registry_path)

    def test_unknown_field_is_rejected(self):
        self.write_registry({
            "models": [
                {
                    "id": "invalid",
                    "name": "Invalid Model",
                    "role": "general",
                    "provider": "ollama",
                    "unexpected_field": True
                }
            ]
        })

        with self.assertRaises(InvalidModelConfigurationError):
            ModelRegistry.load(self.registry_path)

    def test_invalid_model_type_is_rejected(self):
        self.write_registry({
            "models": [
                {
                    "id": "invalid",
                    "name": "Invalid Model",
                    "role": "general",
                    "provider": "ollama",
                    "model_type": "unsupported"
                }
            ]
        })

        with self.assertRaises(InvalidModelConfigurationError):
            ModelRegistry.load(self.registry_path)

    def test_invalid_options_are_rejected(self):
        self.write_registry({
            "models": [
                {
                    "id": "invalid",
                    "name": "Invalid Model",
                    "role": "general",
                    "provider": "ollama",
                    "options": []
                }
            ]
        })

        with self.assertRaises(InvalidModelConfigurationError):
            ModelRegistry.load(self.registry_path)

    def test_embedding_model_property(self):
        model = self.registry.get("embeddings")

        self.assertTrue(model.is_embedding_model)

    def test_chat_model_property(self):
        model = self.registry.get("general")

        self.assertFalse(model.is_embedding_model)


if __name__ == "__main__":
    unittest.main(verbosity=2)
