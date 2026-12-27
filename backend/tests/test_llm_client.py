"""Tests for the provider-agnostic LLM client and FakeLLM."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.ai import (
    FakeLLM,
    LLMClient,
    LLMError,
    LLMMessage,
    LLMRequest,
    LLMResponse,
    LLMRole,
    LLMUsage,
)


def _request(content: str = "你好") -> LLMRequest:
    return LLMRequest(messages=[LLMMessage(role=LLMRole.user, content=content)])


def test_llm_client_is_abstract() -> None:
    with pytest.raises(TypeError):
        LLMClient()  # type: ignore[abstract]


def test_llm_request_validates_and_serializes_camel_case() -> None:
    request = LLMRequest(
        messages=[
            LLMMessage(role=LLMRole.system, content="你是医疗助手"),
            LLMMessage(role=LLMRole.user, content="胸闷"),
        ],
        temperature=0.2,
        max_tokens=256,
    )

    payload = request.model_dump(by_alias=True, mode="json")

    assert payload["maxTokens"] == 256
    assert payload["messages"][1] == {"role": "user", "content": "胸闷"}

    with pytest.raises(ValidationError):
        LLMRequest(messages=[])
    with pytest.raises(ValidationError):
        LLMRequest(
            messages=[LLMMessage(role=LLMRole.user, content="x")],
            temperature=2.1,
        )
    with pytest.raises(ValidationError):
        LLMMessage(role=LLMRole.user, content="")


def test_llm_response_usage_serializes_camel_case() -> None:
    response = LLMResponse(
        content="建议就医",
        model="fake-model",
        usage=LLMUsage(
            prompt_tokens=10,
            completion_tokens=5,
            total_tokens=15,
        ),
    )

    payload = response.model_dump(by_alias=True, mode="json")

    assert payload["usage"]["promptTokens"] == 10
    assert payload["usage"]["totalTokens"] == 15


def test_fake_llm_returns_scripted_responses_and_records_requests() -> None:
    first = LLMResponse(content="第一次")
    second = LLMResponse(content="第二次", model="fake-model")
    fake = FakeLLM([first, second])
    first_request = _request("第一问")
    second_request = _request("第二问")

    assert fake.provider_name == "fake"
    assert isinstance(fake, LLMClient)
    assert fake.generate(first_request) is first
    assert fake.generate(second_request) is second
    assert fake.requests == [first_request, second_request]


def test_fake_llm_raises_scripted_error_and_records_attempt() -> None:
    failure = LLMError("simulated provider failure")
    fake = FakeLLM([failure])
    request = _request()

    with pytest.raises(LLMError, match="simulated provider failure"):
        fake.generate(request)

    assert fake.requests == [request]


def test_fake_llm_raises_when_script_is_exhausted() -> None:
    fake = FakeLLM()

    with pytest.raises(LLMError, match="no scripted response"):
        fake.generate(_request())

    assert len(fake.requests) == 1


def test_fake_llm_rejects_unsupported_script_items() -> None:
    with pytest.raises(TypeError, match="LLMResponse or LLMError"):
        FakeLLM(
            [RuntimeError("not a provider error")]  # type: ignore[list-item]
        )
