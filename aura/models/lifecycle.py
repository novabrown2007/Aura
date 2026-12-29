
"""Model lifecycle coordination and resource reservation."""

from dataclasses import dataclass
from enum import Enum
import logging
import threading
from typing import Callable, Optional

from aura.services.resource_manager import (
    ResourceManager,
    ResourceRequirements,
)


class ModelLifecycleError(Exception):
    """Base lifecycle exception."""


class ModelLoadError(ModelLifecycleError):
    """Raised when a model cannot be loaded."""


class ModelUnloadError(ModelLifecycleError):
    """Raised when a model cannot be unloaded."""


class ModelState(str, Enum):
    UNLOADED = "unloaded"
    LOADING = "loading"
    LOADED = "loaded"
    UNLOADING = "unloading"
    FAILED = "failed"


@dataclass(frozen=True)
class ModelLifecycleStatus:
    model_id: str
    state: ModelState
    error: Optional[str] = None


class ModelLifecycleManager:
    """
    Coordinates model lifecycle operations.

    The runtime callbacks perform the actual load and unload operations.
    Resource reservations are created before loading and released after
    successful unloading.
    """

    def __init__(
        self,
        registry,
        resource_manager: ResourceManager,
        requirements: dict[str, ResourceRequirements],
        load_callback: Callable,
        unload_callback: Callable,
        logger: Optional[logging.Logger] = None,
    ):
        self.registry = registry
        self.resource_manager = resource_manager
        self.requirements = dict(requirements)
        self.load_callback = load_callback
        self.unload_callback = unload_callback
        self.logger = logger or logging.getLogger("aura.models.lifecycle")

        self._states = {}
        self._errors = {}
        self._lock = threading.RLock()

    def _get_entry(self, model_id):
        try:
            entry = self.registry.get(model_id)
        except Exception as exc:
            raise ModelLifecycleError(
                f"Unknown model '{model_id}'."
            ) from exc

        if not entry.enabled:
            raise ModelLifecycleError(
                f"Model '{model_id}' is disabled."
            )

        if not entry.is_configured:
            raise ModelLifecycleError(
                f"Model '{model_id}' is not configured."
            )

        return entry

    def get_status(self, model_id: str) -> ModelLifecycleStatus:
        with self._lock:
            return ModelLifecycleStatus(
                model_id=model_id,
                state=self._states.get(model_id, ModelState.UNLOADED),
                error=self._errors.get(model_id),
            )

    def get_all_statuses(self):
        with self._lock:
            model_ids = set(self._states)

        return {
            model_id: self.get_status(model_id)
            for model_id in sorted(model_ids)
        }

    def is_loaded(self, model_id: str) -> bool:
        return self.get_status(model_id).state == ModelState.LOADED

    def load(self, model_id: str):
        """Reserve resources and load a model."""

        with self._lock:
            entry = self._get_entry(model_id)
            state = self._states.get(model_id, ModelState.UNLOADED)

            if state == ModelState.LOADED:
                return self.get_status(model_id)

            if state in (ModelState.LOADING, ModelState.UNLOADING):
                raise ModelLoadError(
                    f"Model '{model_id}' is currently {state.value}."
                )

            if model_id not in self.requirements:
                raise ModelLoadError(
                    f"No resource requirements configured for '{model_id}'."
                )

            reservation_created = False
            self._states[model_id] = ModelState.LOADING
            self._errors.pop(model_id, None)

            try:
                if not self.resource_manager.is_reserved(model_id):
                    self.resource_manager.reserve(
                        model_id,
                        self.requirements[model_id],
                    )
                    reservation_created = True

                self.load_callback(entry)

                self._states[model_id] = ModelState.LOADED

                self.logger.info("Model loaded: %s", model_id)
                return self.get_status(model_id)

            except Exception as exc:
                if reservation_created:
                    try:
                        self.resource_manager.release(model_id)
                    except Exception:
                        self.logger.exception(
                            "Failed to release resources after load failure: %s",
                            model_id,
                        )

                self._states[model_id] = ModelState.FAILED
                self._errors[model_id] = str(exc)

                raise ModelLoadError(
                    f"Could not load model '{model_id}': {exc}"
                ) from exc

    def unload(self, model_id: str):
        """Unload a model and release its resource reservation."""

        with self._lock:
            state = self._states.get(model_id, ModelState.UNLOADED)

            if state == ModelState.UNLOADED:
                return self.get_status(model_id)

            if state != ModelState.LOADED:
                raise ModelUnloadError(
                    f"Cannot unload '{model_id}' while it is {state.value}."
                )

            entry = self._get_entry(model_id)
            self._states[model_id] = ModelState.UNLOADING

            try:
                self.unload_callback(entry)

                if self.resource_manager.is_reserved(model_id):
                    self.resource_manager.release(model_id)

                self._states[model_id] = ModelState.UNLOADED
                self._errors.pop(model_id, None)

                self.logger.info("Model unloaded: %s", model_id)
                return self.get_status(model_id)

            except Exception as exc:
                # Keep the reservation because the runtime may still
                # have the model loaded.
                self._states[model_id] = ModelState.LOADED
                self._errors[model_id] = str(exc)

                raise ModelUnloadError(
                    f"Could not unload model '{model_id}': {exc}"
                ) from exc

    def unload_all(self):
        """Attempt to unload every currently loaded model."""

        results = {}

        for model_id, status in self.get_all_statuses().items():
            if status.state == ModelState.LOADED:
                try:
                    results[model_id] = self.unload(model_id)
                except ModelUnloadError as exc:
                    results[model_id] = self.get_status(model_id)
                    self.logger.error("%s", exc)

        return results
