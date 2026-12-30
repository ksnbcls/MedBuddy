"""Persistence-backed AI consultation creation, turns, and patient queries."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Mapping, Protocol
from uuid import uuid4

from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai.context import RunContext
from app.ai.consultation.schemas import ConsultationTurnResult
from app.ai.llm import LLMError
from app.ai.medical_safety import UnsafeMedicalClaimError
from app.schemas.ai_consultation import (
    AIConsultationListResponse,
    AIConsultationMessagePage,
    AIConsultationRead,
    CompleteAIConsultationResponse,
    ConsultationCreateRequest,
    ConsultationMessage,
    PatientMessageCreateRequest,
    SendAIConsultationMessageRequest,
    SendAIConsultationMessageResponse,
)
from app.schemas.report import MedicalReportDetail
from app.schemas.consultation_state import (
    ConsultationState,
    PatientReportedInfo,
)
from app.schemas.enums import (
    ConsultationStatus,
    MessageContentType,
    MessageSenderType,
    RiskLevel,
)
from app.services.ai_attachment_service import (
    AIAttachmentService,
    AttachmentError,
)
from app.services.ai_consultation_context import (
    load_restored_context,
    message_from_row,
    parse_consultation_state,
    restore_report_context,
    serialize_consultation_state,
)
from app.services.consultation_errors import (
    ConsultationConflictError,
    ConsultationIncompleteError,
    ConsultationModelInvalidError,
    ConsultationModelUnavailableError,
    ConsultationNotFoundError,
    ConsultationSkillUnavailableError,
    ConsultationStateError,
    ConsultationUnavailableError,
)
from app.services.medical_report_errors import MedicalReportConflictError
from app.services.medical_report_service import (
    MedicalReportService,
    validate_report_context,
)

_STATUS_TO_INT = {
    ConsultationStatus.ongoing: 0,
    ConsultationStatus.completed: 1,
    ConsultationStatus.cancelled: 2,
}
_STATUS_FROM_INT = {value: key for key, value in _STATUS_TO_INT.items()}
_SENDER_TO_INT = {
    MessageSenderType.patient: 1,
    MessageSenderType.main_agent: 2,
    MessageSenderType.specialist_agent: 3,
    MessageSenderType.system: 4,
}
_SENDER_FROM_INT = {value: key for key, value in _SENDER_TO_INT.items()}
_CONTENT_TO_INT = {
    MessageContentType.text: 1,
    MessageContentType.image: 2,
    MessageContentType.file: 3,
}
_CONTENT_FROM_INT = {value: key for key, value in _CONTENT_TO_INT.items()}
_LOGGER = logging.getLogger(__name__)

_CONSULTATION_SELECT = """
SELECT
  c.id,
  c.consultation_no,
  c.patient_id,
  c.title,
  c.chief_complaint,
  c.state_json,
  c.skill_id,
  c.risk_advice,
  c.status,
  c.started_at,
  c.ended_at,
  c.created_at,
  c.updated_at,
  COALESCE(m.last_sequence_no, 0) AS last_sequence_no
FROM ai_consultation AS c
LEFT JOIN (
  SELECT consultation_id, MAX(sequence_no) AS last_sequence_no
  FROM ai_consultation_message
  GROUP BY consultation_id
) AS m ON m.consultation_id = c.id
"""
_MESSAGE_SELECT = """
SELECT id, consultation_id, sender_type, agent_name, content_type,
       content, sequence_no, created_at
FROM ai_consultation_message
"""
_SEND_HEADER_SELECT = """
SELECT
  c.id,
  c.patient_id,
  c.status,
  c.state_json,
  c.skill_id,
  c.risk_advice,
  COALESCE(m.last_sequence_no, 0) AS last_sequence_no
FROM ai_consultation AS c
LEFT JOIN (
  SELECT consultation_id, MAX(sequence_no) AS last_sequence_no
  FROM ai_consultation_message
  GROUP BY consultation_id
) AS m ON m.consultation_id = c.id
"""


class ConsultationFlow(Protocol):
    """The subset of Task 3 flow behavior used by this application service."""

    def handle_patient_message(
        self,
        context: RunContext,
        patient_message: PatientMessageCreateRequest,
        *,
        skill_id: str | None = None,
    ) -> ConsultationTurnResult: ...


@dataclass(frozen=True)
class _PersistedTurn:
    patient: Mapping[str, Any]
    reply: Mapping[str, Any]


class AIConsultationService:
    """Application service for patient-owned AI consultation persistence."""

    def __init__(
        self,
        session: Session,
        flow_service: ConsultationFlow,
        medical_report_service: MedicalReportService | None = None,
        attachment_service: AIAttachmentService | None = None,
    ) -> None:
        self._session = session
        self._flow = flow_service
        self._medical_report_service = medical_report_service
        self._attachment_service = attachment_service or AIAttachmentService(session)

    def create(
        self,
        patient_id: int,
        request: ConsultationCreateRequest,
    ) -> AIConsultationRead:
        state = ConsultationState(
            patient_reported=PatientReportedInfo(
                chief_complaint=request.chief_complaint,
            )
        )
        consultation_no = _new_consultation_no()
        try:
            result = self._session.execute(
                text(
                    "INSERT INTO ai_consultation "
                    "(consultation_no, patient_id, title, chief_complaint, "
                    "state_json, status) "
                    "VALUES (:consultation_no, :patient_id, :title, "
                    ":chief_complaint, :state_json, 0)"
                ),
                {
                    "consultation_no": consultation_no,
                    "patient_id": patient_id,
                    "title": request.title,
                    "chief_complaint": request.chief_complaint,
                    "state_json": serialize_consultation_state(state),
                },
            )
            new_id = result.lastrowid
            self._session.commit()
        except SQLAlchemyError:
            self._session.rollback()
            raise
        if not new_id:
            raise ConsultationUnavailableError("consultation insert returned no id")
        return self.get_detail(patient_id, int(new_id))

    def list(
        self,
        patient_id: int,
        *,
        page: int,
        page_size: int,
        status: ConsultationStatus | None = None,
    ) -> AIConsultationListResponse:
        conditions = ["c.patient_id = :patient_id"]
        parameters: dict[str, Any] = {"patient_id": patient_id}
        if status is not None:
            conditions.append("c.status = :status")
            parameters["status"] = _STATUS_TO_INT[status]
        where_clause = " AND ".join(conditions)
        total = self._session.execute(
            text(
                "SELECT COUNT(*) FROM ai_consultation AS c "
                f"WHERE {where_clause}"
            ),
            parameters,
        ).scalar_one()
        rows = self._session.execute(
            text(
                _CONSULTATION_SELECT
                + f" WHERE {where_clause} "
                "ORDER BY c.started_at DESC, c.id DESC "
                "LIMIT :limit OFFSET :offset"
            ),
            {
                **parameters,
                "limit": page_size,
                "offset": (page - 1) * page_size,
            },
        ).mappings().all()
        return AIConsultationListResponse(
            items=[_consultation_read(row) for row in rows],
            page=page,
            page_size=page_size,
            total=total,
        )

    def get_detail(
        self,
        patient_id: int,
        consultation_id: int,
    ) -> AIConsultationRead:
        row = self._session.execute(
            text(
                _CONSULTATION_SELECT
                + " WHERE c.id = :consultation_id AND c.patient_id = :patient_id"
            ),
            {
                "consultation_id": consultation_id,
                "patient_id": patient_id,
            },
        ).mappings().first()
        if row is None:
            raise ConsultationNotFoundError("consultation was not found")
        return _consultation_read(row)

    def complete(
        self,
        patient_id: int,
        consultation_id: int,
        *,
        allow_incomplete: bool = False,
    ) -> CompleteAIConsultationResponse:
        """Complete an ongoing consultation and attempt automatic report generation.

        ``allow_incomplete`` is an explicit patient choice for ending a
        consultation before every required topic has been collected. The report
        keeps the remaining information gaps instead of pretending they were
        answered.
        """

        try:
            locked = self._session.execute(
                text(
                    "SELECT id, status FROM ai_consultation "
                    "WHERE id = :consultation_id "
                    "AND patient_id = :patient_id FOR UPDATE"
                ),
                {
                    "consultation_id": consultation_id,
                    "patient_id": patient_id,
                },
            ).mappings().first()
            if locked is None:
                raise ConsultationNotFoundError("consultation was not found")

            status = _STATUS_FROM_INT.get(locked["status"])
            if status is None:
                raise ConsultationStateError("consultation status is invalid")
            if status == ConsultationStatus.cancelled:
                raise ConsultationConflictError("consultation is cancelled")

            if status == ConsultationStatus.ongoing:
                context = restore_report_context(
                    self._session,
                    consultation_id,
                    patient_id=patient_id,
                )
                try:
                    validate_report_context(
                        context,
                        allow_incomplete=allow_incomplete,
                    )
                except MedicalReportConflictError as exc:
                    raise ConsultationIncompleteError(
                        "consultation still requires more information"
                    ) from exc
                result = self._session.execute(
                    text(
                        "UPDATE ai_consultation SET "
                        "status = 1, ended_at = CURRENT_TIMESTAMP "
                        "WHERE id = :consultation_id "
                        "AND patient_id = :patient_id AND status = 0"
                    ),
                    {
                        "consultation_id": consultation_id,
                        "patient_id": patient_id,
                    },
                )
                if result.rowcount != 1:
                    raise ConsultationConflictError(
                        "consultation changed concurrently"
                    )
                self._session.commit()
            else:
                # Already completed: release the lock before report generation.
                self._session.rollback()
        except MedicalReportConflictError as exc:
            self._session.rollback()
            raise ConsultationIncompleteError(
                "consultation still requires more information"
            ) from exc
        except (
            ConsultationNotFoundError,
            ConsultationConflictError,
            ConsultationStateError,
        ):
            self._session.rollback()
            raise
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise ConsultationUnavailableError(
                "consultation persistence is unavailable"
            ) from exc

        return self._completion_response(
            patient_id,
            consultation_id,
            allow_incomplete=allow_incomplete,
        )

    def cancel(
        self,
        patient_id: int,
        consultation_id: int,
    ) -> AIConsultationRead:
        """Cancel an ongoing consultation without generating a report."""

        try:
            locked = self._session.execute(
                text(
                    "SELECT id, status FROM ai_consultation "
                    "WHERE id = :consultation_id "
                    "AND patient_id = :patient_id FOR UPDATE"
                ),
                {
                    "consultation_id": consultation_id,
                    "patient_id": patient_id,
                },
            ).mappings().first()
            if locked is None:
                raise ConsultationNotFoundError("consultation was not found")

            status = _STATUS_FROM_INT.get(locked["status"])
            if status is None:
                raise ConsultationStateError("consultation status is invalid")
            if status == ConsultationStatus.completed:
                raise ConsultationConflictError(
                    "consultation is already completed"
                )
            if status == ConsultationStatus.ongoing:
                result = self._session.execute(
                    text(
                        "UPDATE ai_consultation SET "
                        "status = 2, ended_at = CURRENT_TIMESTAMP "
                        "WHERE id = :consultation_id "
                        "AND patient_id = :patient_id AND status = 0"
                    ),
                    {
                        "consultation_id": consultation_id,
                        "patient_id": patient_id,
                    },
                )
                if result.rowcount != 1:
                    raise ConsultationConflictError(
                        "consultation changed concurrently"
                    )
                self._session.commit()
            else:
                self._session.rollback()
        except (
            ConsultationNotFoundError,
            ConsultationConflictError,
            ConsultationStateError,
        ):
            self._session.rollback()
            raise
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise ConsultationUnavailableError(
                "consultation persistence is unavailable"
            ) from exc

        return self.get_detail(patient_id, consultation_id)

    def list_messages(
        self,
        patient_id: int,
        consultation_id: int,
        *,
        after_sequence_no: int,
        limit: int,
    ) -> AIConsultationMessagePage:
        self._require_owned_consultation(patient_id, consultation_id)
        rows = self._session.execute(
            text(
                _MESSAGE_SELECT
                + " WHERE consultation_id = :consultation_id "
                "AND sender_type IN (1, 2) "
                "AND sequence_no > :after_sequence_no "
                "ORDER BY sequence_no ASC LIMIT :limit"
            ),
            {
                "consultation_id": consultation_id,
                "after_sequence_no": after_sequence_no,
                "limit": limit + 1,
            },
        ).mappings().all()
        has_more = len(rows) > limit
        visible_rows = rows[:limit]
        attachments_by_message = AIAttachmentService.load_message_attachments(
            self._session,
            [row["id"] for row in visible_rows],
        )
        items = [
            message_from_row(
                row,
                attachments=attachments_by_message.get(row["id"], []),
            )
            for row in visible_rows
        ]
        next_after = items[-1].sequence_no if has_more else None
        return AIConsultationMessagePage(
            items=items,
            has_more=has_more,
            next_after_sequence_no=next_after,
        )

    def send(
        self,
        patient_id: int,
        consultation_id: int,
        request: SendAIConsultationMessageRequest,
    ) -> SendAIConsultationMessageResponse:
        header = self._send_header(patient_id, consultation_id)
        if header is None:
            raise ConsultationNotFoundError("consultation was not found")

        client_message_id = str(request.client_message_id)
        existing = self._find_turn(consultation_id, client_message_id)
        if existing is not None:
            return self._replay(
                patient_id,
                consultation_id,
                request,
                existing,
            )

        if header["status"] != _STATUS_TO_INT[ConsultationStatus.ongoing]:
            raise ConsultationConflictError("consultation is not ongoing")
        if request.base_sequence_no != header["last_sequence_no"]:
            raise ConsultationConflictError("consultation base sequence is stale")

        restored = load_restored_context(
            self._session,
            consultation_id,
            patient_id=patient_id,
        )
        if restored.last_sequence_no != request.base_sequence_no:
            raise ConsultationConflictError("consultation base sequence is stale")
        prepared_attachments = self._attachment_service.prepare(
            patient_id,
            request.attachment_upload_ids,
        )
        patient_content_type = AIAttachmentService.message_content_type(
            prepared_attachments
        )
        original_message_count = len(restored.context.messages)

        # No database transaction or row lock may be held while the three
        # model-backed agents run.
        self._session.rollback()
        patient_message = PatientMessageCreateRequest(
            content=request.content,
            content_type=patient_content_type,
        )
        try:
            result = self._flow.handle_patient_message(
                restored.context,
                patient_message,
                skill_id=restored.skill_id,
            )
        except LLMError as exc:
            raise ConsultationModelUnavailableError(
                "AI service is unavailable"
            ) from exc
        except (PydanticValidationError, UnsafeMedicalClaimError) as exc:
            raise ConsultationModelInvalidError(
                "AI service returned an invalid response"
            ) from exc
        except KeyError as exc:
            raise ConsultationSkillUnavailableError(
                "consultation skill is unavailable"
            ) from exc

        if (
            restored.skill_id is not None
            and result.skill_id != restored.skill_id
        ):
            raise ConsultationStateError("skill changed during the turn")
        new_messages = restored.context.messages[original_message_count:]
        if len(new_messages) != 2:
            raise ConsultationStateError(
                "one consultation turn must produce exactly two public messages"
            )
        patient_new, reply_new = new_messages
        self._validate_new_messages(
            request,
            result,
            patient_new,
            reply_new,
            patient_content_type,
        )
        state = restored.context.state
        if state.should_suggest_end != result.should_suggest_end:
            raise ConsultationStateError(
                "turn completion flag does not match the state snapshot"
            )
        final_status = (
            _STATUS_TO_INT[ConsultationStatus.completed]
            if result.should_suggest_end
            else _STATUS_TO_INT[ConsultationStatus.ongoing]
        )
        skill_id = restored.skill_id or result.skill_id
        state_json = serialize_consultation_state(state)
        risk_advice = restored.context.risk_advice
        chief_complaint = state.patient_reported.chief_complaint
        finalized_paths: tuple[Any, ...] = ()

        try:
            locked = self._session.execute(
                text(
                    "SELECT c.id, c.status, c.skill_id, c.state_json, "
                    "c.risk_advice "
                    "FROM ai_consultation AS c "
                    "WHERE c.id = :consultation_id "
                    "AND c.patient_id = :patient_id FOR UPDATE"
                ),
                {
                    "consultation_id": consultation_id,
                    "patient_id": patient_id,
                },
            ).mappings().first()
            if locked is None:
                self._session.rollback()
                raise ConsultationNotFoundError("consultation was not found")

            existing = self._find_turn(consultation_id, client_message_id)
            if existing is not None:
                if existing.patient["content"] != request.content:
                    self._session.rollback()
                    raise ConsultationConflictError(
                        "clientMessageId was reused with different content"
                    )
                self._session.rollback()
                return self._build_send_response(
                    patient_id,
                    consultation_id,
                    existing,
                )
            if locked["status"] != _STATUS_TO_INT[ConsultationStatus.ongoing]:
                self._session.rollback()
                raise ConsultationConflictError("consultation is not ongoing")
            if locked["skill_id"] != restored.skill_id:
                self._session.rollback()
                raise ConsultationConflictError(
                    "consultation skill changed during the turn"
                )
            current_sequence = self._max_sequence(consultation_id)
            if current_sequence != request.base_sequence_no:
                self._session.rollback()
                raise ConsultationConflictError(
                    "consultation base sequence is stale"
                )
            if (
                patient_new.sequence_no != current_sequence + 1
                or reply_new.sequence_no != current_sequence + 2
            ):
                self._session.rollback()
                raise ConsultationConflictError(
                    "turn message sequence is not contiguous"
                )

            patient_insert = self._session.execute(
                text(
                    "INSERT INTO ai_consultation_message "
                    "(consultation_id, sender_type, agent_name, content_type, "
                    "content, sequence_no, client_message_id) "
                    "VALUES (:consultation_id, :sender_type, :agent_name, "
                    ":content_type, :content, :sequence_no, :client_message_id)"
                ),
                {
                    "consultation_id": consultation_id,
                    "sender_type": _SENDER_TO_INT[
                        patient_new.sender_type
                    ],
                    "agent_name": patient_new.agent_name,
                    "content_type": _CONTENT_TO_INT[
                        patient_new.content_type
                    ],
                    "content": patient_new.content,
                    "sequence_no": patient_new.sequence_no,
                    "client_message_id": client_message_id,
                },
            )
            if prepared_attachments:
                finalized = self._attachment_service.finalize(
                    int(patient_insert.lastrowid),
                    prepared_attachments,
                )
                finalized_paths = finalized.final_paths
            self._session.execute(
                text(
                    "INSERT INTO ai_consultation_message "
                    "(consultation_id, sender_type, agent_name, content_type, "
                    "content, sequence_no, client_message_id) "
                    "VALUES (:consultation_id, :sender_type, :agent_name, "
                    ":content_type, :content, :sequence_no, NULL)"
                ),
                {
                    "consultation_id": consultation_id,
                    "sender_type": _SENDER_TO_INT[reply_new.sender_type],
                    "agent_name": reply_new.agent_name,
                    "content_type": _CONTENT_TO_INT[
                        reply_new.content_type
                    ],
                    "content": reply_new.content,
                    "sequence_no": reply_new.sequence_no,
                },
            )
            if final_status == _STATUS_TO_INT[ConsultationStatus.completed]:
                self._session.execute(
                    text(
                        "UPDATE ai_consultation SET "
                        "state_json = :state_json, "
                        "risk_advice = :risk_advice, "
                        "skill_id = COALESCE(skill_id, :skill_id), "
                        "chief_complaint = COALESCE(chief_complaint, :chief_complaint), "
                        "status = 1, ended_at = CURRENT_TIMESTAMP "
                        "WHERE id = :consultation_id "
                        "AND patient_id = :patient_id"
                    ),
                    {
                        "state_json": state_json,
                        "risk_advice": risk_advice,
                        "skill_id": skill_id,
                        "chief_complaint": chief_complaint,
                        "consultation_id": consultation_id,
                        "patient_id": patient_id,
                    },
                )
            else:
                self._session.execute(
                    text(
                        "UPDATE ai_consultation SET "
                        "state_json = :state_json, "
                        "risk_advice = :risk_advice, "
                        "skill_id = COALESCE(skill_id, :skill_id), "
                        "chief_complaint = COALESCE(chief_complaint, :chief_complaint), "
                        "status = 0 "
                        "WHERE id = :consultation_id "
                        "AND patient_id = :patient_id"
                    ),
                    {
                        "state_json": state_json,
                        "risk_advice": risk_advice,
                        "skill_id": skill_id,
                        "chief_complaint": chief_complaint,
                        "consultation_id": consultation_id,
                        "patient_id": patient_id,
                    },
                )
            self._session.commit()
            self._attachment_service.cleanup_pending(prepared_attachments)
        except IntegrityError:
            self._session.rollback()
            self._attachment_service.cleanup_finalized(finalized_paths)
            existing = self._find_turn(consultation_id, client_message_id)
            if existing is not None:
                if existing.patient["content"] == request.content:
                    return self._build_send_response(
                        patient_id,
                        consultation_id,
                        existing,
                    )
                raise ConsultationConflictError(
                    "clientMessageId was reused with different content"
                ) from None
            raise ConsultationConflictError(
                "consultation changed concurrently"
            ) from None
        except SQLAlchemyError as exc:
            self._session.rollback()
            self._attachment_service.cleanup_finalized(finalized_paths)
            raise ConsultationUnavailableError(
                "consultation persistence is unavailable"
            ) from exc
        except AttachmentError:
            self._session.rollback()
            self._attachment_service.cleanup_finalized(finalized_paths)
            raise
        except (ConsultationNotFoundError, ConsultationConflictError):
            self._session.rollback()
            self._attachment_service.cleanup_finalized(finalized_paths)
            raise

        patient_row = self._message_by_sequence(
            consultation_id,
            patient_new.sequence_no,
        )
        reply_row = self._message_by_sequence(
            consultation_id,
            reply_new.sequence_no,
        )
        if patient_row is None or reply_row is None:
            raise ConsultationUnavailableError(
                "persisted turn could not be read back"
            )
        return self._build_send_response(
            patient_id,
            consultation_id,
            _PersistedTurn(patient=patient_row, reply=reply_row),
        )

    def _require_owned_consultation(
        self,
        patient_id: int,
        consultation_id: int,
    ) -> None:
        found = self._session.execute(
            text(
                "SELECT 1 FROM ai_consultation "
                "WHERE id = :consultation_id AND patient_id = :patient_id"
            ),
            {
                "consultation_id": consultation_id,
                "patient_id": patient_id,
            },
        ).scalar_one_or_none()
        if found is None:
            raise ConsultationNotFoundError("consultation was not found")

    def _send_header(
        self,
        patient_id: int,
        consultation_id: int,
    ) -> Mapping[str, Any] | None:
        return self._session.execute(
            text(
                _SEND_HEADER_SELECT
                + " WHERE c.id = :consultation_id "
                "AND c.patient_id = :patient_id"
            ),
            {
                "consultation_id": consultation_id,
                "patient_id": patient_id,
            },
        ).mappings().first()

    def _max_sequence(self, consultation_id: int) -> int:
        return int(
            self._session.execute(
                text(
                    "SELECT COALESCE(MAX(sequence_no), 0) "
                    "FROM ai_consultation_message "
                    "WHERE consultation_id = :consultation_id"
                ),
                {"consultation_id": consultation_id},
            ).scalar_one()
        )

    def _find_turn(
        self,
        consultation_id: int,
        client_message_id: str,
    ) -> _PersistedTurn | None:
        patient_row = self._session.execute(
            text(
                _MESSAGE_SELECT
                + " WHERE consultation_id = :consultation_id "
                "AND client_message_id = :client_message_id "
                "AND sender_type = 1"
            ),
            {
                "consultation_id": consultation_id,
                "client_message_id": client_message_id,
            },
        ).mappings().first()
        if patient_row is None:
            return None
        reply_row = self._session.execute(
            text(
                _MESSAGE_SELECT
                + " WHERE consultation_id = :consultation_id "
                "AND sequence_no = :reply_sequence_no "
                "AND sender_type = 2"
            ),
            {
                "consultation_id": consultation_id,
                "reply_sequence_no": patient_row["sequence_no"] + 1,
            },
        ).mappings().first()
        if reply_row is None:
            raise ConsultationStateError("persisted turn is incomplete")
        return _PersistedTurn(patient=patient_row, reply=reply_row)

    def _message_by_sequence(
        self,
        consultation_id: int,
        sequence_no: int,
    ) -> Mapping[str, Any] | None:
        return self._session.execute(
            text(
                _MESSAGE_SELECT
                + " WHERE consultation_id = :consultation_id "
                "AND sequence_no = :sequence_no"
            ),
            {
                "consultation_id": consultation_id,
                "sequence_no": sequence_no,
            },
        ).mappings().first()

    def _replay(
        self,
        patient_id: int,
        consultation_id: int,
        request: SendAIConsultationMessageRequest,
        existing: _PersistedTurn,
    ) -> SendAIConsultationMessageResponse:
        if existing.patient["content"] != request.content:
            raise ConsultationConflictError(
                "clientMessageId was reused with different content"
            )
        return self._build_send_response(
            patient_id,
            consultation_id,
            existing,
        )

    def _build_send_response(
        self,
        patient_id: int,
        consultation_id: int,
        turn: _PersistedTurn,
    ) -> SendAIConsultationMessageResponse:
        attachments_by_message = AIAttachmentService.load_message_attachments(
            self._session,
            [turn.patient["id"], turn.reply["id"]],
        )
        patient_message = message_from_row(
            turn.patient,
            attachments=attachments_by_message.get(turn.patient["id"], []),
        )
        reply_message = message_from_row(
            turn.reply,
            attachments=attachments_by_message.get(turn.reply["id"], []),
        )
        consultation = self.get_detail(patient_id, consultation_id)
        report, report_generation_failed = self._report_after_completion(
            patient_id,
            consultation_id,
            consultation.status,
        )
        return SendAIConsultationMessageResponse(
            patient_message=patient_message,
            reply_message=reply_message,
            consultation=consultation,
            report=report,
            report_generation_failed=report_generation_failed,
        )

    def _completion_response(
        self,
        patient_id: int,
        consultation_id: int,
        *,
        allow_incomplete: bool = False,
    ) -> CompleteAIConsultationResponse:
        consultation = self.get_detail(patient_id, consultation_id)
        report, report_generation_failed = self._report_after_completion(
            patient_id,
            consultation_id,
            consultation.status,
            allow_incomplete=allow_incomplete,
        )
        return CompleteAIConsultationResponse(
            **consultation.model_dump(),
            report=report,
            report_generation_failed=report_generation_failed,
        )

    def _report_after_completion(
        self,
        patient_id: int,
        consultation_id: int,
        status: ConsultationStatus,
        *,
        allow_incomplete: bool = False,
    ) -> tuple[MedicalReportDetail | None, bool]:
        if (
            status != ConsultationStatus.completed
            or self._medical_report_service is None
        ):
            return None, False

        try:
            report = self._medical_report_service.generate_report(
                patient_id,
                consultation_id,
                allow_incomplete=allow_incomplete,
            )
            return report, False
        except Exception:
            self._session.rollback()
            _LOGGER.exception(
                "Automatic report generation failed for consultation %s",
                consultation_id,
            )
            return None, True

    @staticmethod
    def _validate_new_messages(
        request: SendAIConsultationMessageRequest,
        result: ConsultationTurnResult,
        patient_message: ConsultationMessage,
        reply_message: ConsultationMessage,
        expected_patient_content_type: MessageContentType,
    ) -> None:
        if patient_message.sender_type != MessageSenderType.patient:
            raise ConsultationStateError("turn did not begin with a patient message")
        if reply_message.sender_type != MessageSenderType.main_agent:
            raise ConsultationStateError("turn did not end with a public AI message")
        if patient_message.content != request.content:
            raise ConsultationStateError("persisted patient content does not match")
        if reply_message.content != result.reply:
            raise ConsultationStateError("public reply does not match the flow result")
        if (
            patient_message.sequence_no != reply_message.sequence_no - 1
            or patient_message.content_type != expected_patient_content_type
            or reply_message.content_type != MessageContentType.text
        ):
            raise ConsultationStateError("turn message metadata is invalid")


def _new_consultation_no() -> str:
    date_part = datetime.now(UTC).strftime("%Y%m%d")
    random_part = uuid4().hex[:12].upper()
    return f"AIC-{date_part}-{random_part}"


def _consultation_read(row: Mapping[str, Any]) -> AIConsultationRead:
    status = _STATUS_FROM_INT.get(row["status"])
    if status is None:
        raise ConsultationStateError("consultation status is invalid")
    last_sequence_no = int(row["last_sequence_no"])
    state = None
    try:
        state = parse_consultation_state(row["state_json"])
    except ConsultationStateError:
        state = None
    risk_level: RiskLevel | None = None
    if last_sequence_no > 0 and state is not None:
        risk_level = state.risk_level
    return AIConsultationRead(
        id=row["id"],
        consultation_no=row["consultation_no"],
        title=row["title"],
        chief_complaint=row["chief_complaint"],
        status=status,
        risk_level=risk_level,
        last_sequence_no=last_sequence_no,
        should_suggest_end=state.should_suggest_end if state is not None else False,
        information_gaps=list(state.information_gaps) if state is not None else [],
        started_at=row["started_at"],
        ended_at=row["ended_at"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )
