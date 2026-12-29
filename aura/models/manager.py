
"""Runtime model management and availability tracking."""

from dataclasses import dataclass
from typing import Mapping

from aura.models.inference import (
    InferenceProvider,
    InferenceProviderError,
)
from aura.models.registry import ModelEntry, ModelRegistry


class ModelManagerError(Exception):
    """Base exception for model manager failures."""


class ProviderNotRegisteredError(ModelManagerError):
    """Raised when a model references an unknown provider."""


class ModelNotReadyError(ModelManagerError):
    """Raised when a model cannot currently be used."""


@dataclass(frozen=True)
class ProviderStatus:
    """Current availability information for an inference provider."""

    provider: str
    available: bool
    installed_models: tuple[str, ...] = ()
    error: str | None = None


@dataclass(frozen=True)
class ManagedModelStatus:
    """Runtime status for a registered model."""

    entry: ModelEntry
    provider_available: bool
    installed: bool
    ready: bool
    status: str


class ModelManager:
    """Coordinates registered models with their inference providers.

    The manager does not load or unload models. It reports availability
    and determines whether a registered model is ready for use.
    """

    def __init__(
        self,
        registry: ModelRegistry,
        providers: Mapping[str, InferenceProvider],
    ) -> None:
        self._registry = registry
        self._providers = dict(providers)
        self._provider_statuses: dict[str, ProviderStatus] = {}
        self._model_statuses: dict[str, ManagedModelStatus] = {}
        self._refreshed = False

    def refresh(self) -> dict[str, ManagedModelStatus]:
        """Refresh provider and model availability information."""

        self._provider_statuses.clear()
        self._model_statuses.clear()

        provider_names = {
            entry.provider for entry in self._registry.get_all()
        }

        for provider_name in provider_names:
            provider = self._providers.get(provider_name)

            if provider is None:
                self._provider_statuses[provider_name] = ProviderStatus(
                    provider=provider_name,
                    available=False,
                    error="Provider is not registered with the Model Manager.",
                )
                continue

            try:
                available = provider.is_available()

                if not available:
                    self._provider_statuses[provider_name] = ProviderStatus(
                        provider=provider_name,
                        available=False,
                        error="Provider is unavailable.",
                    )
                    continue

                installed_models = tuple(
                    model.name for model in provider.list_models()
                )

                self._provider_statuses[provider_name] = ProviderStatus(
                    provider=provider_name,
                    available=True,
                    installed_models=installed_models,
                )

            except InferenceProviderError as exc:
                self._provider_statuses[provider_name] = ProviderStatus(
                    provider=provider_name,
                    available=False,
                    error=str(exc),
                )

        for entry in self._registry.get_all():
            provider_status = self._provider_statuses[entry.provider]

            installed = (
                entry.model is not None
                and entry.model in provider_status.installed_models
            )

            if not entry.enabled:
                status = "disabled"
            elif not entry.is_configured:
                status = "unconfigured"
            elif not provider_status.available:
                status = "provider_unavailable"
            elif not installed:
                status = "not_installed"
            else:
                status = "ready"

            self._model_statuses[entry.id] = ManagedModelStatus(
                entry=entry,
                provider_available=provider_status.available,
                installed=installed,
                ready=status == "ready",
                status=status,
            )

        self._refreshed = True
        return dict(self._model_statuses)

    def _ensure_refreshed(self) -> None:
        if not self._refreshed:
            self.refresh()

    def get_status(self, model_id: str) -> ManagedModelStatus:
        """Return the current status of a registered model."""

        self._ensure_refreshed()

        try:
            return self._model_statuses[model_id]
        except KeyError as exc:
            raise ModelManagerError(
                f"Model '{model_id}' is not registered."
            ) from exc

    def get_all_statuses(self) -> list[ManagedModelStatus]:
        """Return statuses for all registered models."""

        self._ensure_refreshed()
        return list(self._model_statuses.values())

    def get_provider_status(self, provider_name: str) -> ProviderStatus:
        """Return the current status of a provider."""

        self._ensure_refreshed()

        try:
            return self._provider_statuses[provider_name]
        except KeyError as exc:
            raise ProviderNotRegisteredError(
                f"Provider '{provider_name}' is not used by the registry."
            ) from exc

    def get_ready_models(self) -> list[ModelEntry]:
        """Return all registered models that are ready for use."""

        self._ensure_refreshed()

        return [
            status.entry
            for status in self._model_statuses.values()
            if status.ready
        ]

    def get_ready_models_by_role(self, role: str) -> list[ModelEntry]:
        """Return ready models assigned to a particular role."""

        if not isinstance(role, str) or not role.strip():
            raise ValueError("Role must be a non-empty string.")

        return [
            entry
            for entry in self.get_ready_models()
            if entry.role == role
        ]

    def get_model_for_role(self, role: str) -> ModelEntry:
        """Return the first ready model registered for a role."""

        models = self.get_ready_models_by_role(role)

        if not models:
            raise ModelNotReadyError(
                f"No ready model is available for role '{role}'."
            )

        return models[0]

    def require_model(self, model_id: str) -> ModelEntry:
        """Return a model only when it is ready for inference."""

        status = self.get_status(model_id)

        if not status.ready:
            raise ModelNotReadyError(
                f"Model '{model_id}' is not ready: {status.status}."
            )

        return status.entry

    def is_model_ready(self, model_id: str) -> bool:
        """Check whether a registered model is ready for inference."""

        return self.get_status(model_id).ready

    def get_registered_providers(self) -> list[str]:
        """Return provider names referenced by the model registry."""

        return sorted({
            entry.provider for entry in self._registry.get_all()
        })
