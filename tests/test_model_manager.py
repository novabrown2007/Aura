
"""Tests for Aura's Model Manager."""

import unittest
from unittest.mock import Mock

from aura.models import (
    InferenceProviderError,
    ModelEntry,
    ModelManager,
    ModelManagerError,
    ModelNotReadyError,
    ProviderNotRegisteredError,
    ModelInfo,
)


def make_entry(
    model_id="general",
    role="general",
    model="qwen3.5:4b",
    provider="ollama",
    enabled=True,
):
    return ModelEntry(
        id=model_id,
        name=model_id.title(),
        role=role,
        model=model,
        provider=provider,
        enabled=enabled,
        model_type="chat",
        tier="standard",
        options={},
        description="Test model",
    )


class FakeProvider:
    """Simple provider implementation for manager tests."""

    def __init__(
        self,
        models=None,
        available=True,
        error=None,
    ):
        self.models = models or []
        self.available = available
        self.error = error
        self.availability_calls = 0
        self.list_calls = 0

    def is_available(self):
        self.availability_calls += 1

        if self.error:
            raise self.error

        return self.available

    def list_models(self):
        self.list_calls += 1

        if self.error:
            raise self.error

        return self.models

    def chat(self, model, messages, options=None):
        raise NotImplementedError


class TestModelManager(unittest.TestCase):

    def setUp(self):
        self.entries = [
            make_entry(),
            make_entry(
                model_id="coding",
                role="coding",
                model="qwen2.5-coder:3b",
            ),
            make_entry(
                model_id="reasoning",
                role="reasoning",
                model=None,
                enabled=False,
            ),
        ]

        self.registry = Mock()
        self.registry.get_all.return_value = self.entries

        self.provider = FakeProvider(
            models=[
                ModelInfo(name="qwen3.5:4b"),
                ModelInfo(name="qwen2.5-coder:3b"),
            ]
        )

        self.manager = ModelManager(
            registry=self.registry,
            providers={"ollama": self.provider},
        )

    def test_refresh_returns_all_model_statuses(self):
        statuses = self.manager.refresh()

        self.assertEqual(len(statuses), 3)

    def test_installed_model_is_ready(self):
        self.manager.refresh()

        status = self.manager.get_status("general")

        self.assertTrue(status.installed)
        self.assertTrue(status.provider_available)
        self.assertTrue(status.ready)
        self.assertEqual(status.status, "ready")

    def test_model_not_installed_is_not_ready(self):
        self.manager.refresh()

        status = self.manager.get_status("reasoning")

        self.assertFalse(status.installed)
        self.assertFalse(status.ready)

    def test_disabled_model_is_reported_as_disabled(self):
        self.manager.refresh()

        status = self.manager.get_status("reasoning")

        self.assertEqual(status.status, "disabled")
        self.assertFalse(status.ready)

    def test_unconfigured_model_is_reported(self):
        entry = make_entry(
            model_id="unconfigured",
            model=None,
            enabled=True,
        )
        self.registry.get_all.return_value = [entry]

        self.manager.refresh()

        status = self.manager.get_status("unconfigured")

        self.assertEqual(status.status, "unconfigured")
        self.assertFalse(status.ready)

    def test_unavailable_provider_is_reported(self):
        provider = FakeProvider(available=False)

        manager = ModelManager(
            self.registry,
            {"ollama": provider},
        )

        manager.refresh()

        status = manager.get_status("general")

        self.assertFalse(status.provider_available)
        self.assertEqual(status.status, "provider_unavailable")
        self.assertFalse(status.ready)

    def test_missing_provider_is_reported(self):
        manager = ModelManager(self.registry, {})

        manager.refresh()

        status = manager.get_status("general")

        self.assertEqual(status.status, "provider_unavailable")
        self.assertFalse(status.ready)

    def test_provider_error_is_handled(self):
        provider = FakeProvider(
            error=InferenceProviderError("Connection failed")
        )

        manager = ModelManager(
            self.registry,
            {"ollama": provider},
        )

        manager.refresh()

        status = manager.get_status("general")

        self.assertFalse(status.provider_available)
        self.assertEqual(status.status, "provider_unavailable")

        provider_status = manager.get_provider_status("ollama")
        self.assertIn("Connection failed", provider_status.error)

    def test_ready_models_only_returns_ready_entries(self):
        models = self.manager.get_ready_models()

        self.assertEqual(
            {model.id for model in models},
            {"general", "coding"},
        )

    def test_ready_models_can_be_filtered_by_role(self):
        models = self.manager.get_ready_models_by_role("coding")

        self.assertEqual(len(models), 1)
        self.assertEqual(models[0].id, "coding")

    def test_get_model_for_role_returns_ready_model(self):
        model = self.manager.get_model_for_role("general")

        self.assertEqual(model.id, "general")

    def test_get_model_for_unavailable_role_raises_error(self):
        with self.assertRaises(ModelNotReadyError):
            self.manager.get_model_for_role("reasoning")

    def test_require_model_returns_ready_model(self):
        model = self.manager.require_model("general")

        self.assertEqual(model.id, "general")

    def test_require_unavailable_model_raises_error(self):
        with self.assertRaises(ModelNotReadyError):
            self.manager.require_model("reasoning")

    def test_unknown_model_raises_error(self):
        with self.assertRaises(ModelManagerError):
            self.manager.get_status("does-not-exist")

    def test_unknown_provider_status_raises_error(self):
        with self.assertRaises(ProviderNotRegisteredError):
            self.manager.get_provider_status("unknown")

    def test_is_model_ready(self):
        self.assertTrue(self.manager.is_model_ready("general"))
        self.assertFalse(self.manager.is_model_ready("reasoning"))

    def test_provider_is_checked_once_per_refresh(self):
        self.manager.refresh()

        self.assertEqual(self.provider.availability_calls, 1)
        self.assertEqual(self.provider.list_calls, 1)

    def test_refresh_updates_cached_statuses(self):
        self.manager.refresh()
        self.assertTrue(self.manager.is_model_ready("general"))

        self.provider.models = []
        self.manager.refresh()

        self.assertFalse(self.manager.is_model_ready("general"))

    def test_registered_providers_are_sorted(self):
        self.assertEqual(
            self.manager.get_registered_providers(),
            ["ollama"],
        )

    def test_invalid_role_is_rejected(self):
        with self.assertRaises(ValueError):
            self.manager.get_ready_models_by_role("")


if __name__ == "__main__":
    unittest.main()
