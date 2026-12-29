
"""Tests for model lifecycle management."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from aura.models.lifecycle import (
    ModelLifecycleError,
    ModelLifecycleManager,
    ModelLoadError,
    ModelState,
    ModelUnloadError,
)
from aura.services.resource_manager import (
    ResourceManager,
    ResourceRequirements,
    ResourceSnapshot,
)


class FakeRegistry:
    def __init__(self):
        self.entries = {
            "general": SimpleNamespace(
                id="general",
                model="qwen3.5:4b",
                enabled=True,
                is_configured=True,
            ),
            "disabled": SimpleNamespace(
                id="disabled",
                model="disabled-model",
                enabled=False,
                is_configured=True,
            ),
            "unconfigured": SimpleNamespace(
                id="unconfigured",
                model=None,
                enabled=True,
                is_configured=False,
            ),
        }

    def get(self, model_id):
        if model_id not in self.entries:
            raise KeyError(model_id)
        return self.entries[model_id]


class TestModelLifecycleManager(unittest.TestCase):

    def setUp(self):
        snapshot = ResourceSnapshot(
            total_ram_bytes=32 * 1024**3,
            available_ram_bytes=16 * 1024**3,
            total_vram_bytes=4 * 1024**3,
            available_vram_bytes=4 * 1024**3,
        )

        self.resources = ResourceManager(
            detector=lambda: snapshot,
            ram_safety_margin=0,
            vram_safety_margin=0,
        )

        self.loader = Mock()
        self.unloader = Mock()

        self.manager = ModelLifecycleManager(
            registry=FakeRegistry(),
            resource_manager=self.resources,
            requirements={
                "general": ResourceRequirements(
                    ram_bytes=2 * 1024**3,
                    vram_bytes=1 * 1024**3,
                )
            },
            load_callback=self.loader,
            unload_callback=self.unloader,
        )

    def test_initial_state_is_unloaded(self):
        self.assertEqual(
            self.manager.get_status("general").state,
            ModelState.UNLOADED,
        )

    def test_load_model(self):
        status = self.manager.load("general")

        self.assertEqual(status.state, ModelState.LOADED)
        self.assertTrue(self.resources.is_reserved("general"))
        self.loader.assert_called_once()

    def test_loading_already_loaded_model_is_safe(self):
        self.manager.load("general")
        self.manager.load("general")

        self.loader.assert_called_once()

    def test_unload_model(self):
        self.manager.load("general")
        status = self.manager.unload("general")

        self.assertEqual(status.state, ModelState.UNLOADED)
        self.assertFalse(self.resources.is_reserved("general"))
        self.unloader.assert_called_once()

    def test_unloading_already_unloaded_model_is_safe(self):
        status = self.manager.unload("general")
        self.assertEqual(status.state, ModelState.UNLOADED)
        self.unloader.assert_not_called()

    def test_failed_load_releases_reservation(self):
        self.loader.side_effect = RuntimeError("Runtime failure")

        with self.assertRaises(ModelLoadError):
            self.manager.load("general")

        self.assertFalse(self.resources.is_reserved("general"))
        self.assertEqual(
            self.manager.get_status("general").state,
            ModelState.FAILED,
        )

    def test_failed_unload_keeps_reservation(self):
        self.manager.load("general")
        self.unloader.side_effect = RuntimeError("Unload failure")

        with self.assertRaises(ModelUnloadError):
            self.manager.unload("general")

        self.assertTrue(self.resources.is_reserved("general"))
        self.assertEqual(
            self.manager.get_status("general").state,
            ModelState.LOADED,
        )

    def test_disabled_model_cannot_load(self):
        with self.assertRaises(ModelLifecycleError):
            self.manager.load("disabled")

    def test_unconfigured_model_cannot_load(self):
        with self.assertRaises(ModelLifecycleError):
            self.manager.load("unconfigured")

    def test_unknown_model_cannot_load(self):
        with self.assertRaises(ModelLifecycleError):
            self.manager.load("unknown")

    def test_missing_requirements_rejected(self):
        self.manager.requirements.clear()

        with self.assertRaises(ModelLoadError):
            self.manager.load("general")

    def test_resource_reservation_prevents_load(self):
        self.resources.reserve(
            "other",
            ResourceRequirements(
                ram_bytes=15 * 1024**3,
            ),
        )

        with self.assertRaises(ModelLoadError):
            self.manager.load("general")

        self.loader.assert_not_called()

    def test_unload_all(self):
        self.manager.load("general")
        results = self.manager.unload_all()

        self.assertEqual(
            results["general"].state,
            ModelState.UNLOADED,
        )

    def test_status_contains_failure_reason(self):
        self.loader.side_effect = RuntimeError("Test failure")

        with self.assertRaises(ModelLoadError):
            self.manager.load("general")

        self.assertIn(
            "Test failure",
            self.manager.get_status("general").error,
        )


if __name__ == "__main__":
    unittest.main()
