
"""Role-based model routing and inference dispatch."""

from dataclasses import dataclass
import logging
from typing import Optional

from aura.models.inference import (
    ChatMessage,
    InferenceProviderError,
)


class ModelRoutingError(Exception):
    """Base model routing exception."""


class NoAvailableModelError(ModelRoutingError):
    """No suitable model is available."""


class ModelInferenceError(ModelRoutingError):
    """All suitable models failed during inference."""


@dataclass(frozen=True)
class RoutedModel:
    model_id: str
    model_name: str
    role: str
    provider_name: str
    provider: object


@dataclass(frozen=True)
class RoutingResult:
    model: RoutedModel
    response: object
    fallback_used: bool = False


class ModelRouter:
    """
    Selects models by role and dispatches inference requests.

    Providers are supplied as a mapping:
        {"ollama": OllamaProvider(...)}
    """

    def __init__(
        self,
        registry,
        providers: dict,
        lifecycle_manager=None,
        logger: Optional[logging.Logger] = None,
    ):
        self.registry = registry
        self.providers = dict(providers)
        self.lifecycle_manager = lifecycle_manager
        self.logger = logger or logging.getLogger("aura.models.router")

    def _candidates(self, role: str):
        entries = self.registry.get_by_role(role)

        candidates = [
            entry for entry in entries
            if entry.enabled and entry.is_configured
            and entry.model_type == "chat"
        ]

        candidates.sort(
            key=lambda entry: (
                entry.tier == "reasoning",
                entry.tier == "turbo",
                entry.id,
            )
        )

        return candidates

    def _resolve(self, entry):
        provider = self.providers.get(entry.provider)

        if provider is None:
            return None

        try:
            if not provider.is_available():
                return None
        except InferenceProviderError:
            return None

        return RoutedModel(
            model_id=entry.id,
            model_name=entry.model,
            role=entry.role,
            provider_name=entry.provider,
            provider=provider,
        )

    def get_candidates(self, role: str):
        """Return configured models for a role."""

        if not isinstance(role, str) or not role.strip():
            raise ValueError("role must be a non-empty string.")

        return self._candidates(role)

    def select_model(
        self,
        role: str,
        preferred_model_id: Optional[str] = None,
    ) -> RoutedModel:
        """Select the first usable model for a role."""

        candidates = self._candidates(role)

        if preferred_model_id:
            candidates.sort(
                key=lambda entry: entry.id != preferred_model_id
            )

        for entry in candidates:
            routed = self._resolve(entry)

            if routed is not None:
                return routed

        raise NoAvailableModelError(
            f"No available model is configured for role '{role}'."
        )

    def generate(
        self,
        role: str,
        messages: list[ChatMessage],
        options: Optional[dict] = None,
        preferred_model_id: Optional[str] = None,
    ) -> RoutingResult:
        """Generate a response, trying eligible models in order."""

        if not messages:
            raise ValueError("messages cannot be empty.")

        candidates = self._candidates(role)

        if preferred_model_id:
            candidates.sort(
                key=lambda entry: entry.id != preferred_model_id
            )

        failures = []
        first_candidate_id = candidates[0].id if candidates else None

        for entry in candidates:
            routed = self._resolve(entry)

            if routed is None:
                failures.append(
                    f"{entry.id}: provider unavailable"
                )
                continue

            try:
                response = routed.provider.chat(
                    model=routed.model_name,
                    messages=messages,
                    options=options,
                )

                return RoutingResult(
                    model=routed,
                    response=response,
                    fallback_used=(
                        first_candidate_id is not None
                        and entry.id != first_candidate_id
                    ),
                )

            except InferenceProviderError as exc:
                failures.append(f"{entry.id}: {exc}")
                self.logger.warning(
                    "Inference failed for %s: %s",
                    entry.id,
                    exc,
                )

        if not candidates:
            raise NoAvailableModelError(
                f"No configured models for role '{role}'."
            )

        raise ModelInferenceError(
            "All candidate models failed. " + "; ".join(failures)
        )
