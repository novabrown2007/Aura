
"""
Aura Logging Service

Provides centralized console and file logging.
"""

import logging

from logging.handlers import RotatingFileHandler
from pathlib import Path

from aura.core.configuration import AuraConfig


class LoggingService:
    """Manages application logging."""

    def __init__(self, config: AuraConfig):
        self.config = config
        self.logger = logging.getLogger("aura")

    def initialize(self) -> logging.Logger:
        """Initialize console and rotating file logging."""

        self.config.create_directories()

        log_level = getattr(
            logging,
            self.config.log_level,
            logging.INFO,
        )

        self.logger.setLevel(log_level)
        self.logger.propagate = False

        # Avoid duplicate handlers if initialization is repeated.
        for handler in self.logger.handlers[:]:
            handler.close()
            self.logger.removeHandler(handler)

        formatter = logging.Formatter(
            fmt=(
                "%(asctime)s | %(levelname)-8s | "
                "%(name)s | %(message)s"
            ),
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        # Console output.
        console_handler = logging.StreamHandler()
        console_handler.setLevel(log_level)
        console_handler.setFormatter(formatter)

        self.logger.addHandler(console_handler)

        # Persistent rotating log file.
        log_file = Path(self.config.logs_dir) / "aura.log"

        file_handler = RotatingFileHandler(
            filename=log_file,
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )

        file_handler.setLevel(log_level)
        file_handler.setFormatter(formatter)

        self.logger.addHandler(file_handler)

        self.logger.info("Logging service initialized.")

        return self.logger

    def get_logger(self) -> logging.Logger:
        """Return the configured application logger."""

        return self.logger
