"""Task 5 password and bearer-token unit tests."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta

import pytest

from app.core.security import (
    TokenConfigurationError,
    TokenExpiredError,
    TokenError,
    TokenService,
    hash_password,
    verify_password,
)
from task5_support import TEST_TOKEN_SECRET


def test_password_hash_roundtrip_and_wrong_password() -> None:
    encoded = hash_password("Task5-password-!")
    assert encoded.startswith("pbkdf2_sha256$")
    assert "Task5-password-!" not in encoded
    assert verify_password("Task5-password-!", encoded)
    assert not verify_password("wrong-password", encoded)
    assert not verify_password("Task5-password-!", "not-a-supported-hash")


def test_bearer_token_roundtrip() -> None:
    service = TokenService(TEST_TOKEN_SECRET, ttl_seconds=3600)
    token, lifetime = service.create_access_token(123)

    assert lifetime == 3600
    assert token.count(".") == 2
    claims = service.verify_access_token(token)
    assert claims.account_id == 123
    assert claims.expires_at > claims.issued_at


def test_expired_bearer_token_is_rejected() -> None:
    service = TokenService(TEST_TOKEN_SECRET, ttl_seconds=3600)
    token, _ = service.create_access_token(7, ttl_seconds=-1)

    with pytest.raises(TokenExpiredError):
        service.verify_access_token(token)


def test_bearer_token_with_wrong_signature_is_rejected() -> None:
    signer = TokenService(TEST_TOKEN_SECRET, ttl_seconds=3600)
    verifier = TokenService("another-secret-that-is-at-least-32-bytes", ttl_seconds=3600)
    token, _ = signer.create_access_token(7)

    with pytest.raises(TokenError):
        verifier.verify_access_token(token)


def test_malformed_bearer_token_is_rejected() -> None:
    service = TokenService(TEST_TOKEN_SECRET, ttl_seconds=3600)
    for token in ("", "one", "a.b", "a.b.c", "x" * 5000):
        with pytest.raises(TokenError):
            service.verify_access_token(token)


def test_token_service_requires_configured_secret() -> None:
    service = TokenService(None, ttl_seconds=3600)
    with pytest.raises(TokenConfigurationError):
        service.create_access_token(1)
    token, _ = TokenService(TEST_TOKEN_SECRET).create_access_token(1)
    with pytest.raises(TokenConfigurationError):
        service.verify_access_token(token)


def _sign_token(header: dict, payload: dict, secret: str) -> str:
    header_segment = _b64url(json.dumps(header, separators=(",", ":")).encode())
    payload_segment = _b64url(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{header_segment}.{payload_segment}".encode("ascii")
    signature = hmac.new(
        secret.encode("utf-8"),
        signing_input,
        hashlib.sha256,
    ).digest()
    return f"{header_segment}.{payload_segment}.{_b64url(signature)}"


def _b64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def test_signed_tokens_with_invalid_algorithm_or_claims_are_rejected() -> None:
    service = TokenService(TEST_TOKEN_SECRET, ttl_seconds=3600)
    now = int(datetime.now(UTC).timestamp())
    valid_payload = {
        "sub": "1",
        "iat": now,
        "exp": now + 600,
        "iss": "medbuddy",
    }
    cases = [
        (
            {"alg": "none", "typ": "JWT"},
            valid_payload,
        ),
        (
            {"alg": "HS256", "typ": "JWT"},
            {**valid_payload, "sub": 1},
        ),
        (
            {"alg": "HS256", "typ": "JWT"},
            {**valid_payload, "sub": "not-a-number"},
        ),
        (
            {"alg": "HS256", "typ": "JWT"},
            {**valid_payload, "iss": "another-issuer"},
        ),
        (
            {"alg": "HS256", "typ": "JWT"},
            {key: value for key, value in valid_payload.items() if key != "exp"},
        ),
    ]

    for header, payload in cases:
        token = _sign_token(header, payload, TEST_TOKEN_SECRET)
        with pytest.raises(TokenError):
            service.verify_access_token(token)


def test_clock_injection_is_deterministic() -> None:
    now = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)
    service = TokenService(
        TEST_TOKEN_SECRET,
        ttl_seconds=120,
        clock=lambda: now,
    )
    token, _ = service.create_access_token(9)
    claims = service.verify_access_token(token)

    assert claims.account_id == 9
    assert claims.issued_at == int(now.timestamp())
    assert claims.expires_at == int(now.timestamp()) + 120
    with pytest.raises(TokenExpiredError):
        service.verify_access_token(
            token,
            now=now + timedelta(seconds=121),
        )
