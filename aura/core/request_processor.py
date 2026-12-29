
"""Coordinates user requests, conversation storage, and model inference."""

import logging
from typing import Optional

from aura.conversations.manager import ConversationManager
from aura.core.prompt_builder import PromptBuilder
from aura.models.router import ModelRouter


class RequestProcessingError(Exception):
    """Raised when a user request cannot be processed."""


class RequestProcessor:
    """
    High-level conversation request pipeline.

    Responsibilities:
    1. Validate user input.
    2. Store the user message.
    3. Build the model prompt.
    4. Route inference.
    5. Store the assistant response.
    """

    def __init__(
        self,
        conversation_manager: ConversationManager,
        prompt_builder: PromptBuilder,
        model_router: ModelRouter,
        default_role: str = "general",
        logger: Optional[logging.Logger] = None,
    ):
        self.conversations = conversation_manager
        self.prompt_builder = prompt_builder
        self.router = model_router
        self.default_role = default_role
        self.logger = logger or logging.getLogger(
            "aura.core.request_processor"
        )

    def process(
        self,
        conversation_id: str,
        user_input: str,
        role: Optional[str] = None,
        preferred_model_id: Optional[str] = None,
        system_prompt: Optional[str] = None,
        options: Optional[dict] = None,
    ):
        """Process one user message and return the assistant response."""

        if not isinstance(user_input, str) or not user_input.strip():
            raise ValueError("User input cannot be empty.")

        try:
            self.conversations.add_message(
                conversation_id,
                "user",
                user_input.strip(),
            )

            history = self.conversations.get_messages(conversation_id)

            prompt = self.prompt_builder.build(
                history,
                system_prompt=system_prompt,
            )

            result = self.router.generate(
                role=role or self.default_role,
                messages=prompt,
                options=options,
                preferred_model_id=preferred_model_id,
            )

            response_text = result.response.content

            if not isinstance(response_text, str):
                raise RequestProcessingError(
                    "Inference provider returned invalid response content."
                )

            self.conversations.add_message(
                conversation_id,
                "assistant",
                response_text,
            )

            self.logger.info(
                "Processed request using model '%s'.",
                result.model.model_id,
            )

            return result

        except RequestProcessingError:
            raise

        except Exception as exc:
            self.logger.exception("Request processing failed.")

            raise RequestProcessingError(
                f"Could not process request: {exc}"
            ) from exc
