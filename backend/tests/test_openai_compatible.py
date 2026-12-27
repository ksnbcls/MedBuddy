"""OpenAI-compatible LLM client unit tests (no network access)."""

from __future__ import annotations

import io
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request

import pytest

from app.ai.llm import LLMError, LLMMessage, LLMRequest, LLMRole
from app.ai.openai_compatible import OpenAICompatibleLLMClient

_API_KEY = "sk-task5-test-secret-key"


class _FakeResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        return False

    def read(self) -> bytes:
        return self._body


def _request() -> LLMRequest:
    return LLMRequest(
        messages=[
            LLMMessage(role=LLMRole.system, content="你是医疗助手"),
            LLMMessage(role=LLMRole.user, content="胸闷"),
        ],
        temperature=0.2,
        max_tokens=256,
    )


def _client(opener, *, api_key: str | None = _API_KEY):
    return OpenAICompatibleLLMClient(
        api_key=api_key,
        base_url="https://api.example.test/v1",
        model="deepseek-chat",
        timeout_seconds=12,
        opener=opener,
    )


def test_successful_response_and_usage_mapping() -> None:
    captured: dict[str, object] = {}

    def opener(request: Request, timeout: float):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        captured["authorization"] = request.get_header("Authorization")
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        return _FakeResponse(
            json.dumps(
                {
                    "model": "deepseek-chat",
                    "choices": [
                        {"message": {"role": "assistant", "content": "请继续补充"}}
                    ],
                    "usage": {
                        "prompt_tokens": 10,
                        "completion_tokens": 4,
                        "total_tokens": 14,
                    },
                }
            ).encode("utf-8")
        )

    response = _client(opener).generate(_request())

    assert response.content == "请继续补充"
    assert response.model == "deepseek-chat"
    assert response.usage is not None
    assert response.usage.prompt_tokens == 10
    assert response.usage.completion_tokens == 4
    assert response.usage.total_tokens == 14
    assert captured["url"] == "https://api.example.test/v1/chat/completions"
    assert captured["timeout"] == 12
    assert captured["authorization"] == f"Bearer {_API_KEY}"
    payload = captured["payload"]
    assert payload["model"] == "deepseek-chat"
    assert payload["temperature"] == 0.2
    assert payload["max_tokens"] == 256
    assert payload["messages"][0] == {
        "role": "system",
        "content": "你是医疗助手",
    }


def test_response_without_usage_is_supported() -> None:
    def opener(request, timeout):
        return _FakeResponse(
            json.dumps(
                {
                    "choices": [{"message": {"content": "回复"}}],
                }
            ).encode("utf-8")
        )

    response = _client(opener).generate(_request())
    assert response.content == "回复"
    assert response.model == "deepseek-chat"
    assert response.usage is None


def test_missing_api_key_never_calls_network() -> None:
    called = False

    def opener(request, timeout):
        nonlocal called
        called = True
        raise AssertionError("network must not be called without an API key")

    with pytest.raises(LLMError, match="API key"):
        _client(opener, api_key=None).generate(_request())
    assert not called


@pytest.mark.parametrize(
    ("failure", "expected"),
    [
        (TimeoutError("timed out"), "timed out"),
        (URLError("network down"), "network"),
    ],
)
def test_timeout_and_network_errors_become_llm_errors(
    failure: Exception,
    expected: str,
) -> None:
    def opener(request, timeout):
        raise failure

    with pytest.raises(LLMError, match=expected):
        _client(opener).generate(_request())


def test_http_error_is_sanitized(caplog) -> None:
    def opener(request, timeout):
        raise HTTPError(
            request.full_url,
            500,
            "provider failure",
            hdrs=None,
            fp=io.BytesIO(b"provider body containing sensitive information"),
        )

    with caplog.at_level("DEBUG"):
        with pytest.raises(LLMError, match="HTTP 500") as exc_info:
            _client(opener).generate(_request())

    assert _API_KEY not in str(exc_info.value)
    assert "sensitive information" not in str(exc_info.value)
    assert _API_KEY not in caplog.text


@pytest.mark.parametrize(
    "body",
    [
        b"not-json",
        b"{}",
        b'{"choices": []}',
        b'{"choices": [{"message": {"content": ""}}]}',
        b'{"choices": [{"message": {"content": 123}}]}',
        b'{"choices": [{"message": {"content": "ok"}}], "usage": "bad"}',
        b'{"choices": [{"message": {"content": "ok"}}], "usage": {"prompt_tokens": -1, "completion_tokens": 1, "total_tokens": 1}}',
    ],
)
def test_invalid_response_bodies_become_llm_errors(body: bytes) -> None:
    def opener(request, timeout):
        return _FakeResponse(body)

    with pytest.raises(LLMError):
        _client(opener).generate(_request())


def test_api_key_does_not_appear_in_errors() -> None:
    def opener(request, timeout):
        raise URLError("network unavailable")

    with pytest.raises(LLMError) as exc_info:
        _client(opener).generate(_request())

    assert _API_KEY not in str(exc_info.value)
