"""Shared semantic enums for consultation and report schemas.

The database stores these values as small integers. These string enums are the
internal/API-facing semantic values; conversion from database integers belongs
to the service layer and is not implemented in this task.
"""

from __future__ import annotations

from enum import StrEnum


class ConsultationStatus(StrEnum):
    """ai_consultation.status: 0=ongoing, 1=completed, 2=cancelled."""

    ongoing = "ongoing"
    completed = "completed"
    cancelled = "cancelled"


class MessageSenderType(StrEnum):
    """ai_consultation_message.sender_type: 1=patient, 2=main, 3=specialist, 4=system."""

    patient = "patient"
    main_agent = "main_agent"
    specialist_agent = "specialist_agent"
    system = "system"


class MessageContentType(StrEnum):
    """ai_consultation_message.content_type: 1=text, 2=image, 3=file."""

    text = "text"
    image = "image"
    file = "file"


class ReportType(StrEnum):
    """medical_report.report_type: 1=AI consultation, 2=MDT consultation."""

    ai_consultation = "ai_consultation"
    mdt_consultation = "mdt_consultation"


class ReportReviewStatus(StrEnum):
    """medical_report.review_status: 0=pending, 1=approved, 2=returned, 3=reviewing.

    Publication is represented separately by medical_report.published_at; it is
    not a review_status value.
    """

    pending_review = "pending_review"
    approved = "approved"
    returned = "returned"
    reviewing = "reviewing"


class RiskLevel(StrEnum):
    """Risk signal level used by the condition state and report."""

    low = "low"
    moderate = "moderate"
    high = "high"
    emergency = "emergency"


class ConfidenceLevel(StrEnum):
    """Confidence attached to an AI inference, never to a confirmed patient fact."""

    low = "low"
    medium = "medium"
    high = "high"
