"""Provider-agnostic contracts for language-model clients."""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import StrEnum

from pydantic import Field

from app.schemas.base import CamelModel


class LLMRole(StrEnum):
    """Roles accepted by the provider-neutral chat interface."""

    system = "system"
    user = "user"
    assistant = "assistant"


class LLMMessage(CamelModel):
    """One chat message passed to a language-model provider."""

    role: LLMRole
    content: str = Field(min_length=1)


class LLMRequest(CamelModel):
    """A provider-neutral generation request."""

    messages: list[LLMMessage] = Field(min_length=1)
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_tokens: int | None = Field(default=None, ge=1)


class LLMUsage(CamelModel):
    """Token accounting returned by a provider when available."""

    prompt_tokens: int = Field(ge=0)
    completion_tokens: int = Field(ge=0)
    total_tokens: int = Field(ge=0)


class LLMResponse(CamelModel):
    """Normalized response returned by every LLM client implementation."""

    content: str
    model: str | None = Field(default=None, max_length=100)
    usage: LLMUsage | None = None


class LLMError(RuntimeError):
    """Raised when a model provider cannot produce a usable response."""


class LLMClient(ABC):
    """Synchronous interface that isolates Agent code from provider details."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Stable identifier for the underlying provider."""

        raise NotImplementedError

    @abstractmethod
    def generate(self, request: LLMRequest) -> LLMResponse:
        """Generate a normalized response for the given request."""

        raise NotImplementedError
