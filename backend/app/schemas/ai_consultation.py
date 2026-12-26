"""Pydantic schemas for AI consultation requests and messages."""

from __future__ import annotations

from datetime import datetime

from pydantic import Field, field_validator

from app.schemas.base import CamelModel
from app.schemas.enums import MessageContentType, MessageSenderType

DEFAULT_CONSULTATION_TITLE = "AI 智能问诊"


class ConsultationCreateRequest(CamelModel):
    """Request data for starting one AI consultation."""

    title: str = Field(
        default=DEFAULT_CONSULTATION_TITLE,
        min_length=1,
        max_length=200,
    )
    chief_complaint: str | None = Field(default=None, max_length=2000)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("title must not be blank")
        return value

    @field_validator("chief_complaint")
    @classmethod
    def normalize_chief_complaint(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class PatientMessageCreateRequest(CamelModel):
    """Request data for one patient message in the active consultation."""

    content: str = Field(min_length=1, max_length=2000)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("content must not be blank")
        return value


class ConsultationMessage(CamelModel):
    """Persisted consultation message, including internal system/agent markers.

    API handlers for the patient must filter to patient-visible sender types
    (patient and main_agent) before returning this schema.
    """

    id: int = Field(ge=1)
    consultation_id: int = Field(ge=1)
    sequence_no: int = Field(ge=1)
    sender_type: MessageSenderType
    agent_name: str | None = Field(default=None, max_length=100)
    content_type: MessageContentType
    content: str | None = None
    created_at: datetime
