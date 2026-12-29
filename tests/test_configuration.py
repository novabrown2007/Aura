
"""Tests for Aura's configuration manager."""

import json
import os
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from aura.core.configuration import AuraConfig


class TestAuraConfig(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.project_root = Path(self.temp_dir.name)

        (self.project_root / "config").mkdir()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_default_configuration(self):
        config = AuraConfig.load(self.project_root)

        self.assertEqual(config.app_name, "Aura")
        self.assertEqual(config.environment, "development")
        self.assertEqual(config.log_level, "INFO")
        self.assertEqual(
            config.ollama_base_url,
            "http://localhost:11434",
        )

    def test_load_json_configuration(self):
        settings = {
            "app_name": "AuraTest",
            "environment": "testing",
            "log_level": "DEBUG",
            "ollama_base_url": "http://localhost:11434/"
        }

        config_file = (
            self.project_root / "config" / "settings.json"
        )

        config_file.write_text(
            json.dumps(settings),
            encoding="utf-8",
        )

        config = AuraConfig.load(self.project_root)

        self.assertEqual(config.app_name, "AuraTest")
        self.assertEqual(config.environment, "testing")
        self.assertEqual(config.log_level, "DEBUG")
        self.assertEqual(
            config.ollama_base_url,
            "http://localhost:11434",
        )

    def test_environment_variable_override(self):
        with patch.dict(
            os.environ,
            {"AURA_APP_NAME": "AuraOverride"},
        ):
            config = AuraConfig.load(self.project_root)

        self.assertEqual(config.app_name, "AuraOverride")

    def test_relative_directories_resolve_to_project_root(self):
        config = AuraConfig.load(self.project_root)

        self.assertEqual(
            config.data_dir,
            self.project_root / "data",
        )

        self.assertEqual(
            config.logs_dir,
            self.project_root / "data" / "logs",
        )

    def test_create_directories(self):
        config = AuraConfig.load(self.project_root)

        config.create_directories()

        self.assertTrue(config.data_dir.is_dir())
        self.assertTrue(config.logs_dir.is_dir())

    def test_invalid_json_raises_error(self):
        config_file = (
            self.project_root / "config" / "settings.json"
        )

        config_file.write_text(
            "{ invalid json",
            encoding="utf-8",
        )

        with self.assertRaises(ValueError):
            AuraConfig.load(self.project_root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
