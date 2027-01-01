"""Schemas for doctor-facing AI report review endpoints."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import Field, field_validator

from app.schemas.ai_consultation import ConsultationMessage
from app.schemas.base import CamelModel
from app.schemas.enums import (
    ConsultationStatus,
    MdtCollaborationStatus,
    MdtConsultationStatus,
    MdtFeeType,
    ReportReviewStatus,
    ReportType,
    RiskLevel,
)
from app.schemas.report import ReportContent


class DoctorReportReviewTask(CamelModel):
    """Compact view of the latest AI report review task."""

    id: int = Field(ge=1)
    doctor_id: int = Field(ge=1)
    status: str = Field(min_length=1, max_length=20)
    outcome: str | None = Field(default=None, max_length=20)
    reason: str | None = Field(default=None, max_length=500)
    created_at: datetime
    accepted_at: datetime | None = None
    completed_at: datetime | None = None
    closed_at: datetime | None = None


class DoctorReportListItem(CamelModel):
    """Pending-review queue item without the report body."""

    id: int = Field(ge=1)
    report_no: str = Field(min_length=1, max_length=40)
    report_type: ReportType
    ai_consultation_id: int | None = Field(default=None, ge=1)
    mdt_consultation_id: int | None = Field(default=None, ge=1)
    title: str = Field(min_length=1, max_length=200)
    patient_id: int = Field(ge=1)
    patient_name: str = Field(min_length=1, max_length=64)
    review_status: ReportReviewStatus
    reviewer_doctor_id: int | None = Field(default=None, ge=1)
    preferred_reviewer_doctor_id: int | None = Field(default=None, ge=1)
    review_task: DoctorReportReviewTask | None = None
    created_at: datetime
    updated_at: datetime


class DoctorReportListResponse(CamelModel):
    """Paginated pending-review queue."""

    items: list[DoctorReportListItem]
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total: int = Field(ge=0)


class DoctorPatientInfo(CamelModel):
    """Patient facts required for report review, without contact details."""

    id: int = Field(ge=1)
    patient_no: str = Field(min_length=1, max_length=32)
    real_name: str = Field(min_length=1, max_length=64)
    gender: str = Field(min_length=1, max_length=16)
    birth_date: date | None = None


class DoctorConsultationInfo(CamelModel):
    """AI consultation summary required for report review."""

    id: int = Field(ge=1)
    consultation_no: str = Field(min_length=1, max_length=32)
    title: str = Field(min_length=1, max_length=200)
    chief_complaint: str | None = None
    status: ConsultationStatus
    risk_level: RiskLevel | None = None
    started_at: datetime
    ended_at: datetime | None = None


class DoctorMdtConsultationInfo(CamelModel):
    """MDT consultation context required by an MDT report reviewer."""

    id: int = Field(ge=1)
    consultation_no: str = Field(min_length=1, max_length=32)
    topic: str = Field(min_length=1, max_length=200)
    reason: str | None = None
    chief_complaint: str | None = None
    status: MdtConsultationStatus
    stage: int = Field(ge=1, le=5)
    collaboration_status: MdtCollaborationStatus
    ai_step: int = Field(ge=0, le=6)
    ai_round: int = Field(ge=0)
    fee_type: MdtFeeType
    fee_amount: Decimal = Field(ge=0)
    fee_confirmed_amount: Decimal | None = Field(default=None, ge=0)
    started_at: datetime | None = None
    ended_at: datetime | None = None


class DoctorReportDetail(DoctorReportListItem):
    """Full doctor-facing AI or MDT report detail for review."""

    reviewer_comment: str | None = None
    published_at: datetime | None = None
    content: ReportContent
    patient: DoctorPatientInfo
    consultation: DoctorConsultationInfo | None = None
    mdt_consultation: DoctorMdtConsultationInfo | None = None
    messages: list[ConsultationMessage] = Field(default_factory=list)


class ApproveMedicalReportRequest(CamelModel):
    """Optional approval comment; approval itself is the action."""

    comment: str | None = Field(default=None, max_length=2000)

    @field_validator("comment")
    @classmethod
    def normalize_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class ReturnMedicalReportRequest(CamelModel):
    """A return always requires a non-empty reason."""

    reason: str = Field(min_length=1, max_length=2000)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("return reason must not be blank")
        return value
