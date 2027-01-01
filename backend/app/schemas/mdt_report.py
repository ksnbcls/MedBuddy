"""Schemas for MDT stage 3C report generation metadata."""

from __future__ import annotations

from datetime import datetime

from pydantic import Field

from app.schemas.base import CamelModel
from app.schemas.enums import ReportReviewStatus, ReportType


class MdtReportGenerationRead(CamelModel):
    """Doctor-facing MDT report metadata returned by generation."""

    id: int = Field(ge=1)
    report_no: str = Field(min_length=1, max_length=40)
    report_type: ReportType
    mdt_consultation_id: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)
    review_status: ReportReviewStatus
    reviewer_doctor_id: int | None = Field(default=None, ge=1)
    created_at: datetime
    updated_at: datetime
