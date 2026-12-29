
"""
Aura Configuration Manager

Loads application settings from JSON and environment variables.
"""

import json
import os

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class AuraConfig:
    """Central application configuration."""

    app_name: str = "Aura"
    environment: str = "development"
    log_level: str = "INFO"

    data_dir: Path = Path("data")
    logs_dir: Path = Path("data/logs")

    ollama_base_url: str = "http://localhost:11434"

    @classmethod
    def load(cls, project_root: Path | None = None) -> "AuraConfig":
        """Load configuration from JSON and environment variables."""

        if project_root is None:
            project_root = Path(__file__).resolve().parents[2]

        project_root = Path(project_root).resolve()
        config_file = project_root / "config" / "settings.json"

        settings: dict[str, Any] = {}

        if config_file.exists():
            try:
                with config_file.open("r", encoding="utf-8") as file:
                    settings = json.load(file)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid configuration file: {config_file}"
                ) from exc

        def get_setting(
            setting_name: str,
            environment_name: str,
            default: Any,
        ) -> Any:
            """Resolve an environment override, JSON value, or default."""

            environment_value = os.getenv(environment_name)

            if environment_value is not None:
                return environment_value

            return settings.get(setting_name, default)

        data_dir = Path(
            get_setting("data_dir", "AURA_DATA_DIR", "data")
        )

        logs_dir = Path(
            get_setting("logs_dir", "AURA_LOGS_DIR", "data/logs")
        )

        if not data_dir.is_absolute():
            data_dir = project_root / data_dir

        if not logs_dir.is_absolute():
            logs_dir = project_root / logs_dir

        return cls(
            app_name=get_setting(
                "app_name", "AURA_APP_NAME", "Aura"
            ),
            environment=get_setting(
                "environment", "AURA_ENVIRONMENT", "development"
            ),
            log_level=get_setting(
                "log_level", "AURA_LOG_LEVEL", "INFO"
            ).upper(),
            data_dir=data_dir.resolve(),
            logs_dir=logs_dir.resolve(),
            ollama_base_url=get_setting(
                "ollama_base_url",
                "AURA_OLLAMA_BASE_URL",
                "http://localhost:11434",
            ).rstrip("/"),
        )

    def create_directories(self) -> None:
        """Create directories required by the application."""

        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
