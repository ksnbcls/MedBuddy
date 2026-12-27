"""Authentication request and response schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from app.schemas.base import CamelModel


class LoginRequest(CamelModel):
    """Account identifier may be a username, phone number, or email."""

    account: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("account")
    @classmethod
    def normalize_account(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("account must not be blank")
        return value


class LoginResponse(CamelModel):
    """Bearer token and the resolved local identity."""

    token: str = Field(min_length=1)
    token_type: Literal["Bearer"] = "Bearer"
    expires_in: int = Field(ge=0)
    account_id: int = Field(ge=1)
    role: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=64)
    patient_id: int | None = Field(default=None, ge=1)
