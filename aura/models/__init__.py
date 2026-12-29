
"""Aura model infrastructure."""

from aura.models.registry import (
    InvalidModelConfigurationError,
    ModelAvailability,
    ModelEntry,
    ModelNotFoundError,
    ModelRegistry,
    ModelRegistryError,
)

from aura.models.manager import (
    ManagedModelStatus,
    ModelManager,
    ModelManagerError,
    ModelNotReadyError,
    ProviderNotRegisteredError,
    ProviderStatus,
)

from aura.models.inference import (
    ChatMessage,
    ChatResponse,
    InferenceProvider,
    InferenceProviderError,
    ModelInfo,
    OllamaProvider,
    ProviderConnectionError,
    ProviderResponseError,
)

__all__ = [
    # Registry
    "InvalidModelConfigurationError",
    "ModelAvailability",
    "ModelEntry",
    "ModelNotFoundError",
    "ModelRegistry",
    "ModelRegistryError",

    # Manager
    "ManagedModelStatus",
    "ModelManager",
    "ModelManagerError",
    "ModelNotReadyError",
    "ProviderNotRegisteredError",
    "ProviderStatus",

    # Inference
    "ChatMessage",
    "ChatResponse",
    "InferenceProvider",
    "InferenceProviderError",
    "ModelInfo",
    "OllamaProvider",
    "ProviderConnectionError",
    "ProviderResponseError",
]
