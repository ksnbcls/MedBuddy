"""Restore persisted consultation runtime data into the Task 3/4 context model."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.context import RunContext
from app.schemas.ai_consultation import ConsultationMessage, MessageAttachment
from app.schemas.consultation_state import ConsultationState
from app.schemas.enums import MessageContentType, MessageSenderType
from app.services.ai_attachment_service import AIAttachmentService
from app.services.consultation_errors import (
    ConsultationNotFoundError,
    ConsultationStateError,
)
from app.services.patient_clinical_context_service import (
    PatientClinicalContextService,
)

_STATE_REQUIRED_KEYS = frozenset(
    {
        "patientReported",
        "aiInferences",
        "informationGaps",
        "redFlags",
        "riskLevel",
        "shouldSuggestEnd",
    }
)
_SENDER_TYPES = {
    1: MessageSenderType.patient,
    2: MessageSenderType.main_agent,
    3: MessageSenderType.specialist_agent,
    4: MessageSenderType.system,
}
_CONTENT_TYPES = {
    1: MessageContentType.text,
    2: MessageContentType.image,
    3: MessageContentType.file,
}


@dataclass(frozen=True)
class RestoredConsultationContext:
    """A RunContext plus consultation-level runtime fields not in RunContext."""

    context: RunContext
    skill_id: str | None
    last_sequence_no: int


def serialize_consultation_state(state: ConsultationState) -> str:
    """Serialize the complete state with camelCase aliases for MySQL JSON."""

    return json.dumps(
        state.model_dump(mode="json", by_alias=True),
        ensure_ascii=False,
    )


def parse_consultation_state(raw_state: Any) -> ConsultationState:
    """Validate a stored state snapshot without inventing missing facts."""

    if raw_state is None:
        raise ConsultationStateError("consultation state is missing")
    if isinstance(raw_state, (bytes, bytearray)):
        try:
            raw_state = raw_state.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ConsultationStateError("consultation state is unreadable") from exc
    if isinstance(raw_state, str):
        try:
            raw_state = json.loads(raw_state)
        except json.JSONDecodeError as exc:
            raise ConsultationStateError("consultation state is not valid JSON") from exc
    if not isinstance(raw_state, dict):
        raise ConsultationStateError("consultation state must be an object")
    if not _STATE_REQUIRED_KEYS.issubset(raw_state):
        raise ConsultationStateError("consultation state is incomplete")
    try:
        return ConsultationState.model_validate(raw_state)
    except Exception as exc:
        raise ConsultationStateError("consultation state is invalid") from exc


def try_parse_risk_level(raw_state: Any):
    """Return a summary risk level for read models, or None for damaged state."""

    try:
        return parse_consultation_state(raw_state).risk_level
    except ConsultationStateError:
        return None


def load_restored_context(
    session: Session,
    consultation_id: int,
    *,
    patient_id: int | None = None,
    run_id: UUID | None = None,
) -> RestoredConsultationContext:
    """Load the complete persisted context for a turn or a future report.

    A missing or corrupt state is rejected rather than replaced with an empty
    state. This prevents patient facts from silently disappearing on resume.
    """

    conditions = ["id = :consultation_id"]
    parameters: dict[str, Any] = {"consultation_id": consultation_id}
    if patient_id is not None:
        conditions.append("patient_id = :patient_id")
        parameters["patient_id"] = patient_id
    header = session.execute(
        text(
            "SELECT patient_id, state_json, skill_id, risk_advice "
            "FROM ai_consultation WHERE " + " AND ".join(conditions)
        ),
        parameters,
    ).mappings().first()
    if header is None:
        raise ConsultationNotFoundError("consultation was not found")

    state = parse_consultation_state(header["state_json"])
    message_rows = session.execute(
        text(
            "SELECT id, consultation_id, sender_type, agent_name, "
            "content_type, content, sequence_no, created_at "
            "FROM ai_consultation_message "
            "WHERE consultation_id = :consultation_id "
            "ORDER BY sequence_no ASC"
        ),
        {"consultation_id": consultation_id},
    ).mappings().all()
    attachments_by_message = AIAttachmentService.load_message_attachments(
        session,
        [row["id"] for row in message_rows],
    )
    messages = [
        message_from_row(
            row,
            attachments=attachments_by_message.get(row["id"], []),
        )
        for row in message_rows
    ]
    last_sequence_no = messages[-1].sequence_no if messages else 0
    patient_context = PatientClinicalContextService(session).load(
        header["patient_id"]
    )
    context = RunContext(
        run_id=run_id or uuid4(),
        consultation_id=consultation_id,
        patient_id=header["patient_id"],
        state=state,
        messages=messages,
        risk_advice=header["risk_advice"],
        patient_context=patient_context,
    )
    return RestoredConsultationContext(
        context=context,
        skill_id=header["skill_id"],
        last_sequence_no=last_sequence_no,
    )


def restore_report_context(
    session: Session,
    consultation_id: int,
    *,
    patient_id: int | None = None,
) -> RunContext:
    """Return a report-ready RunContext or reject a damaged state."""

    return load_restored_context(
        session,
        consultation_id,
        patient_id=patient_id,
    ).context


def message_from_row(
    row: Mapping[str, Any],
    *,
    attachments: list[MessageAttachment] | None = None,
) -> ConsultationMessage:
    sender_type = _SENDER_TYPES.get(row["sender_type"])
    content_type = _CONTENT_TYPES.get(row["content_type"])
    if sender_type is None or content_type is None:
        raise ConsultationStateError("message history contains invalid enum values")
    return ConsultationMessage(
        id=row["id"],
        consultation_id=row["consultation_id"],
        sequence_no=row["sequence_no"],
        sender_type=sender_type,
        agent_name=row["agent_name"],
        content_type=content_type,
        content=row["content"],
        attachments=list(attachments or []),
        created_at=_ensure_datetime(row["created_at"]),
    )


def _ensure_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError as exc:
            raise ConsultationStateError("message timestamp is invalid") from exc
    raise ConsultationStateError("message timestamp is invalid")
