"""Pydantic schemas for AI consultation requests and messages."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from app.schemas.base import CamelModel
from app.schemas.enums import (
    ConsultationStatus,
    MessageContentType,
    MessageSenderType,
    RiskLevel,
)
from app.schemas.report import MedicalReportDetail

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
    content_type: MessageContentType = MessageContentType.text

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("content must not be blank")
        return value


class MessageAttachment(CamelModel):
    """Public metadata for one image/file linked to a consultation message."""

    id: int = Field(ge=1)
    kind: Literal["image", "file"]
    file_name: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(min_length=1, max_length=100)
    size_bytes: int = Field(gt=0)


class AIConsultationAttachmentUploadResponse(CamelModel):
    """Staged upload returned before a message references the attachment."""

    upload_id: UUID
    kind: Literal["image", "file"]
    file_name: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(min_length=1, max_length=100)
    size_bytes: int = Field(gt=0)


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
    attachments: list[MessageAttachment] = Field(default_factory=list)
    created_at: datetime


class AIConsultationRead(CamelModel):
    """Patient-visible AI consultation summary."""

    id: int = Field(ge=1)
    consultation_no: str = Field(min_length=1, max_length=32)
    title: str = Field(min_length=1, max_length=200)
    chief_complaint: str | None = Field(default=None, max_length=2000)
    status: ConsultationStatus
    risk_level: RiskLevel | None = None
    last_sequence_no: int = Field(ge=0)
    should_suggest_end: bool = False
    information_gaps: list[str] = Field(default_factory=list)
    started_at: datetime
    ended_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class AIConsultationListResponse(CamelModel):
    """Paginated patient-visible consultation list."""

    items: list[AIConsultationRead]
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total: int = Field(ge=0)


class SendAIConsultationMessageRequest(CamelModel):
    """One patient turn with optimistic-concurrency and idempotency tokens."""

    content: str = Field(min_length=1, max_length=2000)
    base_sequence_no: int = Field(ge=0)
    client_message_id: UUID
    attachment_upload_ids: list[UUID] = Field(default_factory=list, max_length=5)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("content must not be blank")
        return value

    @field_validator("attachment_upload_ids")
    @classmethod
    def validate_attachment_upload_ids(
        cls,
        value: list[UUID],
    ) -> list[UUID]:
        if len(value) != len(set(value)):
            raise ValueError("attachment upload ids must be unique")
        return value


class SendAIConsultationMessageResponse(CamelModel):
    """The persisted message pair, consultation, and any automatic report outcome."""

    patient_message: ConsultationMessage
    reply_message: ConsultationMessage
    consultation: AIConsultationRead
    report: MedicalReportDetail | None = None
    report_generation_failed: bool = False


class CompleteAIConsultationRequest(CamelModel):
    """Patient request to end a consultation, optionally before all topics are filled."""

    allow_incomplete: bool = False


class CompleteAIConsultationResponse(AIConsultationRead):
    """The completed consultation plus its automatic report outcome."""

    report: MedicalReportDetail | None = None
    report_generation_failed: bool = False


class AIConsultationMessagePage(CamelModel):
    """Cursor page of patient-visible message history."""

    items: list[ConsultationMessage]
    has_more: bool
    next_after_sequence_no: int | None = Field(default=None, ge=1)
