"""Password hashing and signed bearer-token helpers."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

PASSWORD_ALGORITHM = "pbkdf2_sha256"
PASSWORD_ITERATIONS = 210_000
_PASSWORD_MIN_ITERATIONS = 10_000
_PASSWORD_MAX_ITERATIONS = 1_000_000
_TOKEN_HEADER = {"alg": "HS256", "typ": "JWT"}


class TokenError(Exception):
    """A bearer token is missing, malformed, expired, or invalidly signed."""


class TokenExpiredError(TokenError):
    """A bearer token has passed its expiry time."""


class TokenConfigurationError(Exception):
    """The signing secret needed for bearer tokens is not configured."""


@dataclass(frozen=True)
class TokenClaims:
    """Verified bearer-token claims used by authentication dependencies."""

    account_id: int
    issued_at: int
    expires_at: int


class TokenService:
    """Sign and verify compact HS256 bearer tokens using only the standard library."""

    MIN_SECRET_BYTES = 32

    def __init__(
        self,
        secret: str | None,
        *,
        ttl_seconds: int = 3600,
        issuer: str = "medbuddy",
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._secret = secret
        self._ttl_seconds = ttl_seconds
        self._issuer = issuer
        self._clock = clock or (lambda: datetime.now(UTC))

    def _require_secret(self) -> bytes:
        if not self._secret or len(self._secret.encode("utf-8")) < self.MIN_SECRET_BYTES:
            raise TokenConfigurationError(
                "AUTH_TOKEN_SECRET must be configured with at least 32 bytes"
            )
        return self._secret.encode("utf-8")

    def create_access_token(
        self,
        account_id: int,
        *,
        now: datetime | None = None,
        ttl_seconds: int | None = None,
    ) -> tuple[str, int]:
        """Return a signed token and its lifetime in seconds."""

        if account_id < 1:
            raise ValueError("account_id must be positive")
        issued_at = now or self._clock()
        lifetime = self._ttl_seconds if ttl_seconds is None else ttl_seconds
        expires_at = int(issued_at.timestamp()) + lifetime
        payload = {
            "sub": str(account_id),
            "iat": int(issued_at.timestamp()),
            "exp": expires_at,
            "iss": self._issuer,
        }
        header_segment = _b64url_encode(
            json.dumps(
                _TOKEN_HEADER,
                separators=(",", ":"),
                sort_keys=True,
            ).encode("utf-8")
        )
        payload_segment = _b64url_encode(
            json.dumps(
                payload,
                separators=(",", ":"),
                sort_keys=True,
            ).encode("utf-8")
        )
        signing_input = f"{header_segment}.{payload_segment}".encode("ascii")
        signature = hmac.new(
            self._require_secret(),
            signing_input,
            hashlib.sha256,
        ).digest()
        return f"{header_segment}.{payload_segment}.{_b64url_encode(signature)}", lifetime

    def verify_access_token(
        self,
        token: str,
        *,
        now: datetime | None = None,
    ) -> TokenClaims:
        """Verify signature and claims, raising TokenError on any invalid token."""

        if not token or len(token) > 4096:
            raise TokenError("bearer token is malformed")
        parts = token.split(".")
        if len(parts) != 3 or not all(parts):
            raise TokenError("bearer token is malformed")
        header_segment, payload_segment, signature_segment = parts
        try:
            header = json.loads(_b64url_decode(header_segment))
            signature = _b64url_decode(signature_segment)
            payload = json.loads(_b64url_decode(payload_segment))
        except (
            ValueError,
            TypeError,
            json.JSONDecodeError,
            binascii.Error,
        ) as exc:
            raise TokenError("bearer token is malformed") from exc
        if not isinstance(header, dict) or header.get("alg") != "HS256":
            raise TokenError("bearer token uses an unsupported algorithm")
        if not isinstance(payload, dict):
            raise TokenError("bearer token is malformed")
        expected = hmac.new(
            self._require_secret(),
            f"{header_segment}.{payload_segment}".encode("ascii"),
            hashlib.sha256,
        ).digest()
        if not hmac.compare_digest(expected, signature):
            raise TokenError("bearer token signature is invalid")
        if payload.get("iss") != self._issuer:
            raise TokenError("bearer token issuer is invalid")
        subject = payload.get("sub")
        issued_at = payload.get("iat")
        expires_at = payload.get("exp")
        if (
            not isinstance(subject, str)
            or not subject.isdecimal()
            or isinstance(issued_at, bool)
            or isinstance(expires_at, bool)
            or not isinstance(issued_at, int)
            or not isinstance(expires_at, int)
        ):
            raise TokenError("bearer token claims are invalid")
        account_id = int(subject)
        if account_id < 1:
            raise TokenError("bearer token subject is invalid")
        current = now or self._clock()
        if expires_at <= int(current.timestamp()):
            raise TokenExpiredError("bearer token has expired")
        return TokenClaims(
            account_id=account_id,
            issued_at=issued_at,
            expires_at=expires_at,
        )


def hash_password(password: str) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256 and a fresh random salt."""

    if not password:
        raise ValueError("password must not be empty")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PASSWORD_ITERATIONS,
    )
    return (
        f"{PASSWORD_ALGORITHM}${PASSWORD_ITERATIONS}"
        f"${_b64url_encode(salt)}${_b64url_encode(digest)}"
    )


def verify_password(password: str, encoded_hash: str) -> bool:
    """Verify a password against the supported PBKDF2 storage format."""

    if not password or not encoded_hash:
        return False
    parts = encoded_hash.split("$")
    if len(parts) != 4 or parts[0] != PASSWORD_ALGORITHM:
        return False
    try:
        iterations = int(parts[1])
        if (
            iterations < _PASSWORD_MIN_ITERATIONS
            or iterations > _PASSWORD_MAX_ITERATIONS
        ):
            return False
        salt = _b64url_decode(parts[2])
        expected = _b64url_decode(parts[3])
    except (ValueError, TypeError, binascii.Error):
        return False
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(digest, expected)


def _b64url_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _b64url_decode(value: str) -> bytes:
    if not value.isascii():
        raise ValueError("invalid base64url value")
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)
