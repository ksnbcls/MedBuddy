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


class MdtConsultationStatus(StrEnum):
    """mdt_consultation.status: 0=scheduled, 1=in_progress, 2=completed, 3=cancelled."""

    scheduled = "scheduled"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"


class MdtPatientParticipation(StrEnum):
    """mdt_consultation.patient_participation: 0–6."""

    pending_invitation = "pending_invitation"
    invited = "invited"
    accepted = "accepted"
    declined = "declined"
    joined = "joined"
    attended = "attended"
    absent = "absent"


class MdtDoctorRole(StrEnum):
    """mdt_consultation_doctor.role_type: 1=initiator, 2=participant."""

    initiator = "initiator"
    participant = "participant"


class MdtDoctorParticipation(StrEnum):
    """mdt_consultation_doctor.participation_status: 0–5."""

    pending_acceptance = "pending_acceptance"
    accepted = "accepted"
    declined = "declined"
    joined = "joined"
    attended = "attended"
    absent = "absent"


class MdtCollaborationStatus(StrEnum):
    """mdt_consultation.collaboration_status: 0–5."""

    idle = "idle"
    pending = "pending"
    analyzing = "analyzing"
    awaiting_review = "awaiting_review"
    revising = "revising"
    confirmed = "confirmed"


class MdtFeeType(StrEnum):
    """mdt_consultation.fee_type: 0=free, 1=paid."""

    free = "free"
    paid = "paid"


class MdtMessageSenderType(StrEnum):
    """mdt_consultation_message.sender_type: 1=doctor, 2=patient, 3=main AI, 4=specialist AI, 5=system."""

    doctor = "doctor"
    patient = "patient"
    ai_primary = "ai_primary"
    ai_specialist = "ai_specialist"
    system = "system"


class MdtMessageCategory(StrEnum):
    """mdt_consultation_message.message_category: 1=normal, 2=patient supplement."""

    normal = "normal"
    patient_supplement = "patient_supplement"


class MdtMessageVisibility(StrEnum):
    """mdt_consultation_message.visibility_type: 1=public, 2=internal."""

    public = "public"
    internal = "internal"


class MdtMessageReviewStatus(StrEnum):
    """mdt_consultation_message.review_status: 0=not required, 1=pending, 2=approved, 3=rejected."""

    not_required = "not_required"
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class MdtMessageContentType(StrEnum):
    """mdt_consultation_message.content_type: 1=text, 2=image, 3=file, 4=system."""

    text = "text"
    image = "image"
    file = "file"
    system = "system"


class MdtMessageContentOrigin(StrEnum):
    """mdt_consultation_message.content_origin: 1=manual, 2=ASR raw, 3=manual correction."""

    manual = "manual"
    asr_raw = "asr_raw"
    asr_corrected = "asr_corrected"
