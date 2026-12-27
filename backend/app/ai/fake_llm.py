"""Deterministic in-memory LLM client used by tests and local development."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable

from app.ai.llm import LLMClient, LLMError, LLMRequest, LLMResponse


class FakeLLM(LLMClient):
    """A scripted, synchronous model client that never performs network I/O."""

    def __init__(
        self, responses: Iterable[LLMResponse | LLMError] = ()
    ) -> None:
        scripted_responses: deque[LLMResponse | LLMError] = deque()
        for response in responses:
            if not isinstance(response, (LLMResponse, LLMError)):
                raise TypeError(
                    "FakeLLM responses must be LLMResponse or LLMError instances"
                )
            scripted_responses.append(response)

        self._responses = scripted_responses
        self.requests: list[LLMRequest] = []

    @property
    def provider_name(self) -> str:
        """Identify this deterministic test provider."""

        return "fake"

    def generate(self, request: LLMRequest) -> LLMResponse:
        """Return or raise the next scripted response for the request."""

        self.requests.append(request)
        if not self._responses:
            raise LLMError("FakeLLM has no scripted response remaining")

        scripted_response = self._responses.popleft()
        if isinstance(scripted_response, LLMError):
            raise scripted_response
        return scripted_response
