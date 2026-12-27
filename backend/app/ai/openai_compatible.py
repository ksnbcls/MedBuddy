"""OpenAI-compatible chat-completions client implemented with the standard library."""

from __future__ import annotations

import json
import socket
from collections.abc import Callable
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.ai.llm import (
    LLMClient,
    LLMError,
    LLMRequest,
    LLMResponse,
    LLMUsage,
)


class OpenAICompatibleLLMClient(LLMClient):
    """Send chat-completion requests to DeepSeek or another compatible endpoint."""

    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str,
        model: str,
        timeout_seconds: float = 60.0,
        opener: Callable[..., Any] | None = None,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._opener = opener or urlopen

    @property
    def provider_name(self) -> str:
        return "openai-compatible"

    def generate(self, request: LLMRequest) -> LLMResponse:
        if not self._api_key:
            raise LLMError("LLM API key is not configured")
        if not self._base_url:
            raise LLMError("LLM base URL is not configured")
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [
                {"role": message.role.value, "content": message.content}
                for message in request.messages
            ],
        }
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens
        http_request = Request(
            self._endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with self._opener(
                http_request,
                timeout=self._timeout_seconds,
            ) as response:
                raw_body = response.read()
        except HTTPError as exc:
            raise LLMError(f"LLM request failed with HTTP {exc.code}") from None
        except (TimeoutError, socket.timeout):
            raise LLMError("LLM request timed out") from None
        except URLError as exc:
            if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                raise LLMError("LLM request timed out") from None
            raise LLMError("LLM network request failed") from None
        except OSError:
            raise LLMError("LLM network request failed") from None
        return self._parse_response(raw_body)

    @property
    def _endpoint(self) -> str:
        if self._base_url.endswith("/chat/completions"):
            return self._base_url
        return f"{self._base_url}/chat/completions"

    def _parse_response(self, raw_body: bytes) -> LLMResponse:
        if not raw_body:
            raise LLMError("LLM response was empty")
        try:
            data = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise LLMError("LLM response was not valid JSON") from None
        if not isinstance(data, dict):
            raise LLMError("LLM response must be a JSON object")
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise LLMError("LLM response did not include choices")
        first_choice = choices[0]
        if not isinstance(first_choice, dict):
            raise LLMError("LLM response choice is invalid")
        message = first_choice.get("message")
        if not isinstance(message, dict):
            raise LLMError("LLM response message is invalid")
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise LLMError("LLM response content is empty")
        usage = self._parse_usage(data.get("usage"))
        model = data.get("model")
        if model is not None and not isinstance(model, str):
            raise LLMError("LLM response model is invalid")
        return LLMResponse(
            content=content,
            model=model or self._model,
            usage=usage,
        )

    @staticmethod
    def _parse_usage(raw_usage: Any) -> LLMUsage | None:
        if raw_usage is None:
            return None
        if not isinstance(raw_usage, dict):
            raise LLMError("LLM response usage is invalid")
        values: list[int] = []
        for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
            value = raw_usage.get(key)
            if (
                isinstance(value, bool)
                or not isinstance(value, int)
                or value < 0
            ):
                raise LLMError("LLM response usage is invalid")
            values.append(value)
        return LLMUsage(
            prompt_tokens=values[0],
            completion_tokens=values[1],
            total_tokens=values[2],
        )
