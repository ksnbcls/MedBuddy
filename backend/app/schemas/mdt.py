"""Schemas for the MDT consultation foundation endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal, TypeAlias

from pydantic import Field, field_validator, model_validator

from app.schemas.base import CamelModel
from app.schemas.enums import (
    MdtCollaborationStatus,
    MdtConsultationStatus,
    MdtDoctorParticipation,
    MdtDoctorRole,
    MdtFeeType,
    MdtMessageCategory,
    MdtMessageContentOrigin,
    MdtMessageContentType,
    MdtMessageReviewStatus,
    MdtMessageSenderType,
    MdtMessageVisibility,
    MdtPatientParticipation,
)


class MdtConsultationCreateRequest(CamelModel):
    """Create an MDT consultation and its initial doctor participation rows."""

    patient_id: int = Field(ge=1)
    topic: str = Field(min_length=1, max_length=200)
    reason: str | None = Field(default=None, max_length=2000)
    scheduled_at: datetime
    fee_type: MdtFeeType = MdtFeeType.paid
    fee_amount: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    chief_complaint: str | None = Field(default=None, max_length=2000)
    invite_message: str | None = Field(default=None, max_length=500)
    doctor_ids: list[int] = Field(default_factory=list, max_length=20)

    @field_validator("topic")
    @classmethod
    def normalize_topic(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("topic must not be blank")
        return value

    @field_validator("reason", "chief_complaint", "invite_message")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("scheduled_at")
    @classmethod
    def normalize_scheduled_at(cls, value: datetime) -> datetime:
        if value.tzinfo is not None:
            value = value.astimezone(UTC).replace(tzinfo=None)
        return value

    @field_validator("doctor_ids")
    @classmethod
    def validate_doctor_ids(cls, value: list[int]) -> list[int]:
        if any(doctor_id < 1 for doctor_id in value):
            raise ValueError("doctor ids must be positive")
        if len(value) != len(set(value)):
            raise ValueError("doctor ids must be unique")
        return value

    @model_validator(mode="after")
    def validate_fee(self) -> "MdtConsultationCreateRequest":
        if self.fee_type == MdtFeeType.free and self.fee_amount != 0:
            raise ValueError("free MDT consultation must have a zero fee")
        if self.fee_type == MdtFeeType.paid and self.fee_amount <= 0:
            raise ValueError("paid MDT consultation must have a positive fee")
        return self


class MdtPatientSummary(CamelModel):
    """Patient facts visible in an MDT consultation response."""

    id: int = Field(ge=1)
    patient_no: str = Field(min_length=1, max_length=32)
    real_name: str = Field(min_length=1, max_length=64)
    gender: str = Field(min_length=1, max_length=16)


class MdtDoctorSummary(CamelModel):
    """One doctor's participation in an MDT consultation."""

    id: int = Field(ge=1)
    real_name: str = Field(min_length=1, max_length=64)
    title: str | None = Field(default=None, max_length=50)
    role_type: MdtDoctorRole
    participation_status: MdtDoctorParticipation


class MdtInvitationDoctor(CamelModel):
    """The doctor who issued the invitation, without participation details."""

    id: int = Field(ge=1)
    real_name: str = Field(min_length=1, max_length=64)
    title: str | None = Field(default=None, max_length=50)


class MdtConsultationInvitationRead(CamelModel):
    """Limited view for a doctor whose invitation is still pending."""

    access_scope: Literal["invitation"] = "invitation"
    id: int = Field(ge=1)
    consultation_no: str = Field(min_length=1, max_length=32)
    topic: str = Field(min_length=1, max_length=200)
    invitation_doctor: MdtInvitationDoctor
    scheduled_at: datetime
    invite_message: str | None = Field(default=None, max_length=500)


class MdtConsultationRead(CamelModel):
    """MDT consultation summary shared by patient and doctor list/detail APIs."""

    access_scope: Literal["full"] = "full"
    id: int = Field(ge=1)
    consultation_no: str = Field(min_length=1, max_length=32)
    topic: str = Field(min_length=1, max_length=200)
    reason: str | None = Field(default=None, max_length=10000)
    chief_complaint: str | None = Field(default=None, max_length=10000)
    invite_message: str | None = Field(default=None, max_length=500)
    patient: MdtPatientSummary
    scheduled_at: datetime
    status: MdtConsultationStatus
    stage: int = Field(ge=1, le=5)
    patient_participation: MdtPatientParticipation
    patient_decline_reason: str | None = Field(default=None, max_length=500)
    fee_type: MdtFeeType
    fee_amount: Decimal
    fee_confirmed_amount: Decimal | None = None
    fee_confirmed_at: datetime | None = None
    fee_revision: int = Field(ge=0)
    collaboration_status: MdtCollaborationStatus
    ai_step: int = Field(ge=0, le=6)
    ai_round: int = Field(ge=0)
    started_at: datetime | None = None
    ended_at: datetime | None = None
    archived_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    doctors: list[MdtDoctorSummary] = Field(default_factory=list)


class MdtConsultationListResponse(CamelModel):
    """Paginated full MDT consultation list."""

    items: list[MdtConsultationRead]
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total: int = Field(ge=0)


MdtDoctorConsultationRead: TypeAlias = Annotated[
    MdtConsultationRead | MdtConsultationInvitationRead,
    Field(discriminator="access_scope"),
]


class MdtDoctorConsultationListResponse(CamelModel):
    """Paginated doctor list containing full or pending-invitation views."""

    items: list[MdtDoctorConsultationRead]
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total: int = Field(ge=0)


class MdtDoctorDeclineRequest(CamelModel):
    """Invited doctor rejection payload."""

    reason: str = Field(min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("reason must not be blank")
        return value


class MdtPatientDeclineRequest(CamelModel):
    """Patient invitation rejection payload."""

    reason: str | None = Field(default=None, max_length=500)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class MdtDoctorParticipationRead(CamelModel):
    """Result of a doctor invitation response."""

    consultation_id: int = Field(ge=1)
    participation_status: MdtDoctorParticipation
    responded_at: datetime
    decline_reason: str | None = Field(default=None, max_length=500)


class MdtPatientParticipationRead(CamelModel):
    """Result of a patient invitation response."""

    consultation_id: int = Field(ge=1)
    patient_participation: MdtPatientParticipation
    patient_decline_reason: str | None = Field(default=None, max_length=500)


class MdtMessageCreateRequest(CamelModel):
    """Plain text MDT message. Sender identity is never accepted from clients."""

    content: str = Field(min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def normalize_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("content must not be blank")
        return value


class MdtMessageRead(CamelModel):
    """One persisted MDT message with resolved sender information."""

    id: int = Field(ge=1)
    consultation_id: int = Field(ge=1)
    sender_type: MdtMessageSenderType
    sender_id: int | None = Field(default=None, ge=1)
    sender_name: str = Field(min_length=1, max_length=100)
    sender_title: str | None = Field(default=None, max_length=50)
    message_category: MdtMessageCategory
    visibility_type: MdtMessageVisibility
    review_status: MdtMessageReviewStatus
    content_type: MdtMessageContentType
    content: str | None = None
    sequence_no: int = Field(ge=1)
    created_at: datetime
    occurred_at: datetime
    content_origin: MdtMessageContentOrigin
    raw_content: str | None = None


class MdtMessageListResponse(CamelModel):
    """Paginated MDT message history."""

    items: list[MdtMessageRead]
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total: int = Field(ge=0)
