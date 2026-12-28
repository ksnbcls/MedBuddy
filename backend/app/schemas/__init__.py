"""Pydantic schemas for the AI consultation module."""

from app.schemas.ai_consultation import (
    DEFAULT_CONSULTATION_TITLE,
    ConsultationCreateRequest,
    ConsultationMessage,
    PatientMessageCreateRequest,
)
from app.schemas.base import CamelModel
from app.schemas.consultation_state import (
    AIInference,
    ConsultationState,
    MedicationInfo,
    PatientReportedInfo,
    RedFlag,
    SymptomInfo,
)
from app.schemas.enums import (
    ConfidenceLevel,
    ConsultationStatus,
    MessageContentType,
    MessageSenderType,
    ReportReviewStatus,
    ReportType,
    RiskLevel,
)
from app.schemas.report import (
    DEFAULT_REPORT_DISCLAIMER,
    MedicalReportDetail,
    MedicalReportListItem,
    MedicalReportListResponse,
    ReportContent,
    ReportSection,
)

__all__ = [
    "AIInference",
    "CamelModel",
    "ConfidenceLevel",
    "ConsultationCreateRequest",
    "ConsultationMessage",
    "ConsultationState",
    "ConsultationStatus",
    "DEFAULT_CONSULTATION_TITLE",
    "DEFAULT_REPORT_DISCLAIMER",
    "MedicalReportDetail",
    "MedicalReportListItem",
    "MedicalReportListResponse",
    "MedicationInfo",
    "MessageContentType",
    "MessageSenderType",
    "PatientMessageCreateRequest",
    "PatientReportedInfo",
    "RedFlag",
    "ReportContent",
    "ReportReviewStatus",
    "ReportSection",
    "ReportType",
    "RiskLevel",
    "SymptomInfo",
]
