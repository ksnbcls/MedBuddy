"""Pydantic schemas for the AI consultation module."""

from app.schemas.ai_consultation import (
    DEFAULT_CONSULTATION_TITLE,
    AIConsultationAttachmentUploadResponse,
    CompleteAIConsultationRequest,
    ConsultationCreateRequest,
    ConsultationMessage,
    MessageAttachment,
    PatientMessageCreateRequest,
)
from app.schemas.attachment_upload_session import (
    AttachmentUploadSessionCreateRequest,
    AttachmentUploadSessionCreated,
    AttachmentUploadSessionInfo,
    AttachmentUploadSessionItem,
    PublicAttachmentUploadSessionInfo,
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
from app.schemas.patient_clinical_context import (
    PatientCaseContext,
    PatientCaseFollowUpContext,
    PatientCaseMedicationContext,
    PatientClinicalContext,
    PatientDemographicsContext,
    PatientHealthProfileContext,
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
    "AIConsultationAttachmentUploadResponse",
    "AttachmentUploadSessionCreateRequest",
    "AttachmentUploadSessionCreated",
    "AttachmentUploadSessionInfo",
    "AttachmentUploadSessionItem",
    "CamelModel",
    "CompleteAIConsultationRequest",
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
    "MessageAttachment",
    "MessageContentType",
    "MessageSenderType",
    "PatientCaseContext",
    "PatientCaseFollowUpContext",
    "PatientCaseMedicationContext",
    "PatientClinicalContext",
    "PatientDemographicsContext",
    "PatientHealthProfileContext",
    "PatientMessageCreateRequest",
    "PatientReportedInfo",
    "PublicAttachmentUploadSessionInfo",
    "RedFlag",
    "ReportContent",
    "ReportReviewStatus",
    "ReportSection",
    "ReportType",
    "RiskLevel",
    "SymptomInfo",
]
