"""Pydantic schema for structured AI consultation report content."""

from __future__ import annotations

from datetime import datetime

from pydantic import Field, model_validator

from app.schemas.base import CamelModel
from app.schemas.enums import (
    ReportReviewStatus,
    ReportType,
    RiskLevel,
)

DEFAULT_REPORT_DISCLAIMER = (
    "本报告由 AI 辅助生成，仅供健康咨询参考，不能替代医生诊断；"
    "报告内容需经医生审核后生效。"
)


class ReportSection(CamelModel):
    key: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=200)
    items: list[str] = Field(min_length=1)


class ReportContent(CamelModel):
    """Report content compatible with the existing frontend report fields."""

    summary: str = Field(min_length=1)
    sections: list[ReportSection] = Field(min_length=1)
    advice: list[str] = Field(default_factory=list)
    conclusion: str = Field(min_length=1)
    follow_up: list[str] = Field(default_factory=list)
    information_gaps: list[str] = Field(default_factory=list)
    risk_level: RiskLevel = RiskLevel.low
    recommended_department: str | None = Field(default=None, max_length=100)
    disclaimer: str = Field(default=DEFAULT_REPORT_DISCLAIMER, min_length=1)

    @model_validator(mode="after")
    def validate_unique_section_keys(self) -> "ReportContent":
        keys = [section.key for section in self.sections]
        if len(keys) != len(set(keys)):
            raise ValueError("section keys must be unique")
        return self


class MedicalReportListItem(CamelModel):
    """Patient-visible AI/MDT medical-report metadata without report body."""

    id: int = Field(ge=1)
    report_no: str = Field(min_length=1, max_length=40)
    report_type: ReportType
    ai_consultation_id: int | None = Field(default=None, ge=1)
    mdt_consultation_id: int | None = Field(default=None, ge=1)
    title: str = Field(min_length=1, max_length=200)
    review_status: ReportReviewStatus
    content_available: bool
    created_at: datetime
    updated_at: datetime


class MedicalReportDetail(MedicalReportListItem):
    """One AI report; content is only populated for an accessible report."""

    published_at: datetime | None = None
    reviewer_comment: str | None = None
    content: ReportContent | None = None


class MedicalReportListResponse(CamelModel):
    """Paginated patient-owned AI report list."""

    items: list[MedicalReportListItem]
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total: int = Field(ge=0)
