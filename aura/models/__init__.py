
"""Aura model infrastructure."""

# Model registry
from aura.models.registry import (
    InvalidModelConfigurationError,
    ModelAvailability,
    ModelEntry,
    ModelNotFoundError,
    ModelRegistry,
    ModelRegistryError,
)

# Inference infrastructure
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
