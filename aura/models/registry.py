
"""
Aura Model Registry

Maintains the catalogue of AI models configured for Aura.

The registry stores model assignments and configuration.
It does not load models or communicate with inference providers.
"""

import json

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class ModelRegistryError(Exception):
    """Base exception for model registry failures."""


class ModelNotFoundError(ModelRegistryError):
    """Raised when a requested model does not exist."""


class InvalidModelConfigurationError(ModelRegistryError):
    """Raised when model configuration is invalid."""


@dataclass(frozen=True)
class ModelEntry:
    """Configuration for an individual AI model."""

    id: str
    name: str
    role: str
    model: str | None
    provider: str
    enabled: bool = True
    model_type: str = "chat"
    tier: str = "standard"
    options: dict[str, Any] = field(default_factory=dict)
    description: str = ""

    @property
    def is_configured(self) -> bool:
        """Whether this entry has an assigned runtime model identifier."""

        return bool(self.model)

    @property
    def is_embedding_model(self) -> bool:
        """Whether this entry is an embedding model."""

        return self.model_type == "embedding"


@dataclass(frozen=True)
class ModelAvailability:
    """Compares a configured model against installed model identifiers."""

    entry: ModelEntry
    installed: bool


class ModelRegistry:
    """Central catalogue of Aura's configured AI models."""

    SUPPORTED_MODEL_TYPES = {
        "chat",
        "embedding",
    }

    SUPPORTED_TIERS = {
        "standard",
        "turbo",
        "reasoning",
        "specialized",
    }

    REQUIRED_FIELDS = {
        "id",
        "name",
        "role",
        "provider",
    }

    OPTIONAL_FIELDS = {
        "model",
        "enabled",
        "model_type",
        "tier",
        "options",
        "description",
    }

    def __init__(self, entries: list[ModelEntry] | None = None):
        self._entries: dict[str, ModelEntry] = {}

        for entry in entries or []:
            self.register(entry)

    @classmethod
    def load(cls, path: Path | str | None = None) -> "ModelRegistry":
        """Load model definitions from a JSON configuration file."""

        if path is None:
            project_root = Path(__file__).resolve().parents[2]
            path = project_root / "config" / "model_registry.json"

        path = Path(path)

        if not path.exists():
            raise FileNotFoundError(
                f"Model registry file not found: {path}"
            )

        try:
            with path.open("r", encoding="utf-8") as file:
                data = json.load(file)

        except json.JSONDecodeError as exc:
            raise InvalidModelConfigurationError(
                f"Invalid model registry JSON: {path}"
            ) from exc

        if not isinstance(data, dict):
            raise InvalidModelConfigurationError(
                "Model registry root must be a JSON object."
            )

        models = data.get("models")

        if not isinstance(models, list):
            raise InvalidModelConfigurationError(
                "Model registry must contain a models list."
            )

        entries = []

        for index, item in enumerate(models):
            if not isinstance(item, dict):
                raise InvalidModelConfigurationError(
                    f"Model entry at index {index} must be an object."
                )

            entries.append(cls._parse_entry(item, index))

        return cls(entries)

    @classmethod
    def _parse_entry(
        cls,
        data: dict[str, Any],
        index: int,
    ) -> ModelEntry:
        """Validate and convert a JSON model definition."""

        missing = cls.REQUIRED_FIELDS - data.keys()

        if missing:
            raise InvalidModelConfigurationError(
                f"Model entry {index} is missing fields: "
                f"{', '.join(sorted(missing))}"
            )

        unknown = data.keys() - (
            cls.REQUIRED_FIELDS | cls.OPTIONAL_FIELDS
        )

        if unknown:
            raise InvalidModelConfigurationError(
                f"Model entry {index} contains unknown fields: "
                f"{', '.join(sorted(unknown))}"
            )

        for field_name in ("id", "name", "role", "provider"):
            value = data[field_name]

            if not isinstance(value, str) or not value.strip():
                raise InvalidModelConfigurationError(
                    f"Model entry {index} has an invalid {field_name}."
                )

        model = data.get("model")

        if model is not None and (
            not isinstance(model, str) or not model.strip()
        ):
            raise InvalidModelConfigurationError(
                f"Model entry {index} has an invalid model identifier."
            )

        enabled = data.get("enabled", True)

        if not isinstance(enabled, bool):
            raise InvalidModelConfigurationError(
                f"Model entry {index} has an invalid enabled value."
            )

        model_type = data.get("model_type", "chat")

        if model_type not in cls.SUPPORTED_MODEL_TYPES:
            raise InvalidModelConfigurationError(
                f"Unsupported model type: {model_type}"
            )

        tier = data.get("tier", "standard")

        if tier not in cls.SUPPORTED_TIERS:
            raise InvalidModelConfigurationError(
                f"Unsupported model tier: {tier}"
            )

        options = data.get("options", {})

        if not isinstance(options, dict):
            raise InvalidModelConfigurationError(
                f"Model entry {index} options must be an object."
            )

        description = data.get("description", "")

        if not isinstance(description, str):
            raise InvalidModelConfigurationError(
                f"Model entry {index} has an invalid description."
            )

        return ModelEntry(
            id=data["id"],
            name=data["name"],
            role=data["role"],
            model=model,
            provider=data["provider"],
            enabled=enabled,
            model_type=model_type,
            tier=tier,
            options=options,
            description=description,
        )

    def register(self, entry: ModelEntry) -> None:
        """Register a model configuration."""

        if not isinstance(entry, ModelEntry):
            raise TypeError("Expected a ModelEntry instance.")

        if not entry.id.strip():
            raise InvalidModelConfigurationError(
                "Model entry ID cannot be empty."
            )

        if entry.id in self._entries:
            raise InvalidModelConfigurationError(
                f"Duplicate model entry ID: {entry.id}"
            )

        self._entries[entry.id] = entry

    def get(self, model_id: str) -> ModelEntry:
        """Retrieve a model using its registry ID."""

        try:
            return self._entries[model_id]

        except KeyError as exc:
            raise ModelNotFoundError(
                f"Model entry not found: {model_id}"
            ) from exc

    def get_all(self) -> list[ModelEntry]:
        """Return every registered model."""

        return list(self._entries.values())

    def get_enabled(self) -> list[ModelEntry]:
        """Return all enabled model entries."""

        return [
            entry
            for entry in self._entries.values()
            if entry.enabled
        ]

    def get_by_role(self, role: str) -> list[ModelEntry]:
        """Return models assigned to a particular responsibility."""

        return [
            entry
            for entry in self._entries.values()
            if entry.role == role
        ]

    def get_by_provider(self, provider: str) -> list[ModelEntry]:
        """Return models assigned to a particular inference provider."""

        return [
            entry
            for entry in self._entries.values()
            if entry.provider == provider
        ]

    def get_by_type(self, model_type: str) -> list[ModelEntry]:
        """Return models of a particular type."""

        return [
            entry
            for entry in self._entries.values()
            if entry.model_type == model_type
        ]

    def get_configured(self) -> list[ModelEntry]:
        """Return entries with assigned runtime model identifiers."""

        return [
            entry
            for entry in self._entries.values()
            if entry.is_configured
        ]

    def get_availability(
        self,
        installed_models: list[str],
    ) -> list[ModelAvailability]:
        """Compare configured models against installed model identifiers."""

        installed = set(installed_models)

        return [
            ModelAvailability(
                entry=entry,
                installed=(
                    entry.model in installed
                    if entry.model is not None
                    else False
                ),
            )
            for entry in self._entries.values()
        ]

    def count(self) -> int:
        """Return the number of registered entries."""

        return len(self._entries)
