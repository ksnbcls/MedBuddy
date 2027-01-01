"""Application service for MDT consultation messages."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.doctor import Doctor
from app.models.mdt import (
    MdtConsultation,
    MdtConsultationDoctor,
    MdtConsultationMessage,
)
from app.models.patient import Patient
from app.schemas.enums import (
    MdtMessageCategory,
    MdtMessageContentOrigin,
    MdtMessageContentType,
    MdtMessageReviewStatus,
    MdtMessageSenderType,
    MdtMessageVisibility,
)
from app.schemas.mdt import (
    MdtMessageCreateRequest,
    MdtMessageListResponse,
    MdtMessageRead,
)
from app.services.mdt_errors import (
    MdtConsultationConflictError,
    MdtConsultationNotFoundError,
    MdtConsultationServiceError,
    MdtConsultationStateError,
    MdtConsultationUnavailableError,
)

_DOCTOR_FULL_STATUSES = (1, 3, 4, 5)
_SENDER_TO_INT = {
    MdtMessageSenderType.doctor: 1,
    MdtMessageSenderType.patient: 2,
    MdtMessageSenderType.ai_primary: 3,
    MdtMessageSenderType.ai_specialist: 4,
    MdtMessageSenderType.system: 5,
}
_SENDER_FROM_INT = {value: key for key, value in _SENDER_TO_INT.items()}
_CATEGORY_FROM_INT = {
    1: MdtMessageCategory.normal,
    2: MdtMessageCategory.patient_supplement,
}
_VISIBILITY_FROM_INT = {
    1: MdtMessageVisibility.public,
    2: MdtMessageVisibility.internal,
}
_REVIEW_FROM_INT = {
    0: MdtMessageReviewStatus.not_required,
    1: MdtMessageReviewStatus.pending,
    2: MdtMessageReviewStatus.approved,
    3: MdtMessageReviewStatus.rejected,
}
_CONTENT_TYPE_FROM_INT = {
    1: MdtMessageContentType.text,
    2: MdtMessageContentType.image,
    3: MdtMessageContentType.file,
    4: MdtMessageContentType.system,
}
_ORIGIN_FROM_INT = {
    1: MdtMessageContentOrigin.manual,
    2: MdtMessageContentOrigin.asr_raw,
    3: MdtMessageContentOrigin.asr_corrected,
}


class MdtMessageService:
    """Send and query MDT messages with server-side identity checks."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def send_doctor_message(
        self,
        doctor_id: int,
        consultation_id: int,
        request: MdtMessageCreateRequest,
    ) -> MdtMessageRead:
        with self._write_transaction():
            consultation = self._lock_consultation(consultation_id)
            if consultation is None:
                raise MdtConsultationNotFoundError(
                    "MDT consultation was not found"
                )
            participant = self._session.scalars(
                select(MdtConsultationDoctor)
                .where(
                    MdtConsultationDoctor.consultation_id
                    == consultation_id,
                    MdtConsultationDoctor.doctor_id == doctor_id,
                )
                .with_for_update()
                .execution_options(populate_existing=True)
            ).first()
            if (
                participant is None
                or participant.participation_status
                not in _DOCTOR_FULL_STATUSES
            ):
                raise MdtConsultationNotFoundError(
                    "MDT consultation was not found"
                )
            if consultation.status not in (0, 1):
                raise MdtConsultationConflictError(
                    "MDT consultation is already closed"
                )
            message = self._new_message(
                consultation_id=consultation_id,
                sender_type=1,
                doctor_id=doctor_id,
                patient_id=None,
                content=request.content,
            )
            self._session.add(message)

        return self._message_reads([message])[0]

    def send_patient_message(
        self,
        patient_id: int,
        consultation_id: int,
        request: MdtMessageCreateRequest,
    ) -> MdtMessageRead:
        with self._write_transaction():
            consultation = self._lock_consultation(consultation_id)
            if consultation is None or consultation.patient_id != patient_id:
                raise MdtConsultationNotFoundError(
                    "MDT consultation was not found"
                )
            if consultation.status not in (0, 1):
                raise MdtConsultationConflictError(
                    "MDT consultation is already closed"
                )
            if consultation.patient_participation not in (2, 4):
                raise MdtConsultationConflictError(
                    "patient must accept the invitation before sending messages"
                )
            if not self._fee_scheme_confirmed(consultation):
                raise MdtConsultationConflictError(
                    "the fee scheme must be confirmed before sending messages"
                )
            message = self._new_message(
                consultation_id=consultation_id,
                sender_type=2,
                doctor_id=None,
                patient_id=patient_id,
                content=request.content,
            )
            self._session.add(message)

        return self._message_reads([message])[0]

    def append_internal_ai_message(
        self,
        consultation_id: int,
        *,
        sender_type: int,
        agent_name: str,
        content: str,
        commit: bool = True,
    ) -> MdtConsultationMessage:
        """Trusted write path for AI internal analysis messages.

        This method is intentionally not exposed through a public message API.
        It always forces internal visibility and never accepts doctor/patient
        identity fields from a request schema.
        """

        if sender_type not in (3, 4):
            raise ValueError("AI internal sender_type must be 3 or 4")
        normalized_agent_name = agent_name.strip()
        if not normalized_agent_name:
            raise ValueError("AI internal agent_name must not be blank")
        normalized_content = content.strip()
        if not normalized_content:
            raise ValueError("AI internal content must not be blank")

        if commit:
            with self._write_transaction():
                return self._append_internal_ai_message(
                    consultation_id=consultation_id,
                    sender_type=sender_type,
                    agent_name=normalized_agent_name,
                    content=normalized_content,
                )
        return self._append_internal_ai_message(
            consultation_id=consultation_id,
            sender_type=sender_type,
            agent_name=normalized_agent_name,
            content=normalized_content,
        )

    def _append_internal_ai_message(
        self,
        *,
        consultation_id: int,
        sender_type: int,
        agent_name: str,
        content: str,
    ) -> MdtConsultationMessage:
        consultation = self._lock_consultation(consultation_id)
        if consultation is None:
            raise MdtConsultationNotFoundError(
                "MDT consultation was not found"
            )
        if consultation.status != 2:
            raise MdtConsultationConflictError(
                "AI internal messages are only allowed after completion"
            )
        max_sequence = (
            self._session.scalar(
                select(func.max(MdtConsultationMessage.sequence_no)).where(
                    MdtConsultationMessage.consultation_id
                    == consultation_id
                )
            )
            or 0
        )
        now = datetime.now(UTC).replace(tzinfo=None)
        message = MdtConsultationMessage(
            consultation_id=consultation_id,
            sender_type=sender_type,
            doctor_id=None,
            patient_id=None,
            agent_name=agent_name,
            message_category=1,
            visibility_type=2,
            review_status=0,
            content_type=1,
            content=content,
            sequence_no=int(max_sequence) + 1,
            content_origin=1,
            raw_content=None,
            occurred_at=now,
        )
        self._session.add(message)
        return message

    def list_doctor_messages(
        self,
        doctor_id: int,
        consultation_id: int,
        *,
        page: int,
        page_size: int,
        after_sequence_no: int | None = None,
    ) -> MdtMessageListResponse:
        visible = self._session.scalars(
            select(MdtConsultation.id).where(
                MdtConsultation.id == consultation_id,
                MdtConsultation.doctors.any(
                    and_(
                        MdtConsultationDoctor.doctor_id == doctor_id,
                        MdtConsultationDoctor.participation_status.in_(
                            _DOCTOR_FULL_STATUSES
                        ),
                    )
                ),
            )
        ).first()
        if visible is None:
            raise MdtConsultationNotFoundError(
                "MDT consultation was not found"
            )
        return self._list_messages(
            consultation_id=consultation_id,
            page=page,
            page_size=page_size,
            after_sequence_no=after_sequence_no,
            patient_visible=False,
        )

    def list_patient_messages(
        self,
        patient_id: int,
        consultation_id: int,
        *,
        page: int,
        page_size: int,
        after_sequence_no: int | None = None,
    ) -> MdtMessageListResponse:
        owned = self._session.scalars(
            select(MdtConsultation.id).where(
                MdtConsultation.id == consultation_id,
                MdtConsultation.patient_id == patient_id,
            )
        ).first()
        if owned is None:
            raise MdtConsultationNotFoundError(
                "MDT consultation was not found"
            )
        return self._list_messages(
            consultation_id=consultation_id,
            page=page,
            page_size=page_size,
            after_sequence_no=after_sequence_no,
            patient_visible=True,
        )

    def _list_messages(
        self,
        *,
        consultation_id: int,
        page: int,
        page_size: int,
        after_sequence_no: int | None,
        patient_visible: bool,
    ) -> MdtMessageListResponse:
        condition = MdtConsultationMessage.consultation_id == consultation_id
        if after_sequence_no is not None:
            condition = and_(
                condition,
                MdtConsultationMessage.sequence_no > after_sequence_no,
            )
        if patient_visible:
            condition = and_(
                condition,
                MdtConsultationMessage.visibility_type == 1,
                or_(
                    MdtConsultationMessage.sender_type.in_((1, 2, 5)),
                    and_(
                        MdtConsultationMessage.sender_type.in_((3, 4)),
                        MdtConsultationMessage.review_status == 2,
                    ),
                ),
            )
        total = int(
            self._session.scalar(
                select(func.count())
                .select_from(MdtConsultationMessage)
                .where(condition)
            )
            or 0
        )
        messages = self._session.scalars(
            select(MdtConsultationMessage)
            .where(condition)
            .order_by(MdtConsultationMessage.sequence_no.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return MdtMessageListResponse(
            items=self._message_reads(list(messages)),
            page=page,
            page_size=page_size,
            total=total,
        )

    def _new_message(
        self,
        *,
        consultation_id: int,
        sender_type: int,
        doctor_id: int | None,
        patient_id: int | None,
        content: str,
    ) -> MdtConsultationMessage:
        max_sequence = (
            self._session.scalar(
                select(func.max(MdtConsultationMessage.sequence_no)).where(
                    MdtConsultationMessage.consultation_id
                    == consultation_id
                )
            )
            or 0
        )
        now = datetime.now(UTC).replace(tzinfo=None)
        return MdtConsultationMessage(
            consultation_id=consultation_id,
            sender_type=sender_type,
            doctor_id=doctor_id,
            patient_id=patient_id,
            agent_name=None,
            message_category=1,
            visibility_type=1,
            review_status=0,
            content_type=1,
            content=content,
            sequence_no=int(max_sequence) + 1,
            content_origin=1,
            raw_content=None,
            occurred_at=now,
        )

    def _message_reads(
        self,
        messages: list[MdtConsultationMessage],
    ) -> list[MdtMessageRead]:
        doctor_ids = {
            message.doctor_id
            for message in messages
            if message.sender_type == 1 and message.doctor_id is not None
        }
        patient_ids = {
            message.patient_id
            for message in messages
            if message.sender_type == 2 and message.patient_id is not None
        }
        doctors = {
            doctor.id: doctor
            for doctor in (
                self._session.scalars(
                    select(Doctor).where(Doctor.id.in_(doctor_ids))
                ).all()
                if doctor_ids
                else []
            )
        }
        patients = {
            patient.id: patient
            for patient in (
                self._session.scalars(
                    select(Patient).where(Patient.id.in_(patient_ids))
                ).all()
                if patient_ids
                else []
            )
        }
        return [
            self._message_read(message, doctors, patients)
            for message in messages
        ]

    def _message_read(
        self,
        message: MdtConsultationMessage,
        doctors: dict[int, Doctor],
        patients: dict[int, Patient],
    ) -> MdtMessageRead:
        sender_type = _SENDER_FROM_INT.get(message.sender_type)
        category = _CATEGORY_FROM_INT.get(message.message_category)
        visibility = _VISIBILITY_FROM_INT.get(message.visibility_type)
        review = _REVIEW_FROM_INT.get(message.review_status)
        content_type = _CONTENT_TYPE_FROM_INT.get(message.content_type)
        origin = _ORIGIN_FROM_INT.get(message.content_origin)
        if (
            sender_type is None
            or category is None
            or visibility is None
            or review is None
            or content_type is None
            or origin is None
        ):
            raise MdtConsultationStateError(
                "MDT message enum data is invalid"
            )

        sender_id: int | None
        sender_name: str
        sender_title: str | None = None
        if sender_type == MdtMessageSenderType.doctor:
            doctor = doctors.get(message.doctor_id or 0)
            sender_id = message.doctor_id
            sender_name = doctor.real_name if doctor is not None else "未知医生"
            sender_title = doctor.title if doctor is not None else None
        elif sender_type == MdtMessageSenderType.patient:
            patient = patients.get(message.patient_id or 0)
            sender_id = message.patient_id
            sender_name = patient.real_name if patient is not None else "患者"
        elif sender_type in (
            MdtMessageSenderType.ai_primary,
            MdtMessageSenderType.ai_specialist,
        ):
            sender_id = None
            sender_name = message.agent_name or "AI 助手"
        else:
            sender_id = None
            sender_name = "系统"

        return MdtMessageRead(
            id=message.id,
            consultation_id=message.consultation_id,
            sender_type=sender_type,
            sender_id=sender_id,
            sender_name=sender_name,
            sender_title=sender_title,
            message_category=category,
            visibility_type=visibility,
            review_status=review,
            content_type=content_type,
            content=message.content,
            sequence_no=message.sequence_no,
            created_at=message.created_at,
            occurred_at=message.occurred_at,
            content_origin=origin,
            raw_content=message.raw_content,
        )

    def _lock_consultation(
        self,
        consultation_id: int,
    ) -> MdtConsultation | None:
        return self._session.scalars(
            select(MdtConsultation)
            .where(MdtConsultation.id == consultation_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).first()

    def _fee_scheme_confirmed(
        self,
        consultation: MdtConsultation,
    ) -> bool:
        return (
            consultation.fee_confirmed_at is not None
            and consultation.fee_confirmed_amount is not None
            and consultation.fee_confirmed_amount == consultation.fee_amount
        )

    @contextmanager
    def _write_transaction(self) -> Iterator[None]:
        try:
            yield
            self._session.commit()
        except MdtConsultationServiceError:
            self._session.rollback()
            raise
        except IntegrityError as exc:
            self._session.rollback()
            raise MdtConsultationConflictError(
                "MDT message state changed concurrently"
            ) from exc
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise MdtConsultationUnavailableError(
                "MDT message persistence is unavailable"
            ) from exc
