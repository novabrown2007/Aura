
"""Conversation creation, message management, and persistence."""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import threading
import uuid
from typing import Optional


class ConversationError(Exception):
    """Base conversation exception."""


class ConversationNotFoundError(ConversationError):
    """Conversation does not exist."""


class ConversationStorageError(ConversationError):
    """Conversation storage operation failed."""


@dataclass(frozen=True)
class ConversationMessage:
    id: str
    role: str
    content: str
    created_at: str

    @classmethod
    def create(cls, role: str, content: str):
        return cls(
            id=str(uuid.uuid4()),
            role=role,
            content=content,
            created_at=datetime.now(timezone.utc).isoformat(),
        )


@dataclass
class Conversation:
    id: str
    title: str
    created_at: str
    updated_at: str
    messages: list[ConversationMessage]


class ConversationManager:
    """Manages persistent conversations stored in a JSON file."""

    VALID_ROLES = {"system", "user", "assistant", "tool"}

    def __init__(self, storage_path):
        self.storage_path = Path(storage_path)
        self._lock = threading.RLock()
        self._conversations = {}

        self.storage_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self._load()

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).isoformat()

    def _load(self):
        with self._lock:
            if not self.storage_path.exists():
                return

            try:
                data = json.loads(
                    self.storage_path.read_text(encoding="utf-8")
                )

                for item in data.get("conversations", []):
                    messages = [
                        ConversationMessage(**message)
                        for message in item.get("messages", [])
                    ]

                    conversation = Conversation(
                        id=item["id"],
                        title=item["title"],
                        created_at=item["created_at"],
                        updated_at=item["updated_at"],
                        messages=messages,
                    )

                    self._conversations[conversation.id] = conversation

            except (OSError, ValueError, TypeError, KeyError) as exc:
                raise ConversationStorageError(
                    f"Could not load conversation storage: {exc}"
                ) from exc

    def _save(self):
        """Atomically save all conversations."""

        data = {
            "version": 1,
            "conversations": [
                {
                    "id": conversation.id,
                    "title": conversation.title,
                    "created_at": conversation.created_at,
                    "updated_at": conversation.updated_at,
                    "messages": [
                        {
                            "id": message.id,
                            "role": message.role,
                            "content": message.content,
                            "created_at": message.created_at,
                        }
                        for message in conversation.messages
                    ],
                }
                for conversation in self._conversations.values()
            ],
        }

        temporary_path = self.storage_path.with_suffix(
            self.storage_path.suffix + ".tmp"
        )

        try:
            temporary_path.write_text(
                json.dumps(data, indent=4, ensure_ascii=False),
                encoding="utf-8",
            )
            os.replace(temporary_path, self.storage_path)

        except OSError as exc:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass

            raise ConversationStorageError(
                f"Could not save conversations: {exc}"
            ) from exc

    def create(self, title: str = "New conversation"):
        if not isinstance(title, str) or not title.strip():
            raise ValueError("Conversation title cannot be empty.")

        with self._lock:
            now = self._now()

            conversation = Conversation(
                id=str(uuid.uuid4()),
                title=title.strip(),
                created_at=now,
                updated_at=now,
                messages=[],
            )

            self._conversations[conversation.id] = conversation
            self._save()

            return conversation

    def get(self, conversation_id: str):
        with self._lock:
            conversation = self._conversations.get(conversation_id)

            if conversation is None:
                raise ConversationNotFoundError(
                    f"Conversation '{conversation_id}' was not found."
                )

            return conversation

    def list_conversations(self):
        with self._lock:
            return sorted(
                self._conversations.values(),
                key=lambda item: item.updated_at,
                reverse=True,
            )

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
    ):
        if role not in self.VALID_ROLES:
            raise ValueError(f"Unsupported message role: {role}")

        if not isinstance(content, str):
            raise TypeError("Message content must be a string.")

        with self._lock:
            conversation = self.get(conversation_id)

            message = ConversationMessage.create(
                role=role,
                content=content,
            )

            conversation.messages.append(message)
            conversation.updated_at = self._now()

            if (
                conversation.title == "New conversation"
                and role == "user"
            ):
                conversation.title = content.strip()[:60] or "New conversation"

            self._save()
            return message

    def get_messages(self, conversation_id: str):
        with self._lock:
            return list(self.get(conversation_id).messages)

    def clear(self, conversation_id: str):
        with self._lock:
            conversation = self.get(conversation_id)
            conversation.messages.clear()
            conversation.updated_at = self._now()
            self._save()

    def delete(self, conversation_id: str):
        with self._lock:
            if conversation_id not in self._conversations:
                raise ConversationNotFoundError(
                    f"Conversation '{conversation_id}' was not found."
                )

            del self._conversations[conversation_id]
            self._save()

    def count(self):
        with self._lock:
            return len(self._conversations)
