
"""Tests for Aura's logging service."""

import logging
import tempfile
import unittest

from pathlib import Path

from aura.core.configuration import AuraConfig
from aura.services.logging_service import LoggingService


class TestLoggingService(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.project_root = Path(self.temp_dir.name)

        self.config = AuraConfig(
            data_dir=self.project_root / "data",
            logs_dir=self.project_root / "data" / "logs",
        )

        self.logging_service = LoggingService(self.config)

    def tearDown(self):
        logger = logging.getLogger("aura")

        for handler in logger.handlers[:]:
            handler.close()
            logger.removeHandler(handler)

        self.temp_dir.cleanup()

    def test_initialize_returns_logger(self):
        logger = self.logging_service.initialize()

        self.assertIsInstance(logger, logging.Logger)

    def test_initialize_creates_log_directory(self):
        self.logging_service.initialize()

        self.assertTrue(self.config.logs_dir.exists())

    def test_initialize_creates_log_file(self):
        logger = self.logging_service.initialize()

        logger.info("Test log entry")

        for handler in logger.handlers:
            handler.flush()

        log_file = self.config.logs_dir / "aura.log"

        self.assertTrue(log_file.exists())

        contents = log_file.read_text(encoding="utf-8")

        self.assertIn("Test log entry", contents)

    def test_logger_has_console_and_file_handlers(self):
        logger = self.logging_service.initialize()

        self.assertEqual(len(logger.handlers), 2)

    def test_reinitialization_does_not_duplicate_handlers(self):
        self.logging_service.initialize()
        self.logging_service.initialize()

        logger = logging.getLogger("aura")

        self.assertEqual(len(logger.handlers), 2)

    def test_get_logger_returns_configured_logger(self):
        logger = self.logging_service.initialize()

        self.assertIs(
            self.logging_service.get_logger(),
            logger,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
