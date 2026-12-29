
"""Prompt construction and conversation context management."""

from dataclasses import dataclass

from aura.models.inference import ChatMessage


DEFAULT_SYSTEM_PROMPT = (
    "You are Aura, a helpful AI assistant running locally on the user's "
    "computer. Be accurate, clear, and useful. If you do not know something, "
    "say so rather than inventing information."
)


@dataclass(frozen=True)
class PromptSettings:
    system_prompt: str = DEFAULT_SYSTEM_PROMPT
    max_context_characters: int = 24000
    include_system_message: bool = True

    def __post_init__(self):
        if self.max_context_characters <= 0:
            raise ValueError(
                "max_context_characters must be greater than zero."
            )


class PromptBuilder:
    """Builds model-ready messages from conversation history."""

    def __init__(self, settings=None):
        self.settings = settings or PromptSettings()

    def build(
        self,
        conversation_messages,
        system_prompt=None,
    ):
        """Build messages while preserving the newest context."""

        selected = []
        used_characters = 0
        maximum = self.settings.max_context_characters

        for message in reversed(conversation_messages):
            content_length = len(message.content)

            if selected and used_characters + content_length > maximum:
                break

            if not selected and content_length > maximum:
                content = message.content[-maximum:]
            else:
                content = message.content

            selected.append(
                ChatMessage(
                    role=message.role,
                    content=content,
                )
            )

            used_characters += len(content)

        selected.reverse()

        if self.settings.include_system_message:
            prompt = system_prompt or self.settings.system_prompt

            return [
                ChatMessage(role="system", content=prompt),
                *selected,
            ]

        return selected

    def estimate_tokens(self, messages):
        """
        Rough token estimate.

        This is a planning estimate, not the model tokenizer's exact count.
        """

        characters = sum(len(message.content) for message in messages)
        return max(1, characters // 4)
