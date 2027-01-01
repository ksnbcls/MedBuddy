"""Application service for MDT consultation creation and queries."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models.doctor import Doctor
from app.models.mdt import MdtConsultation, MdtConsultationDoctor
from app.schemas.enums import (
    MdtCollaborationStatus,
    MdtConsultationStatus,
    MdtDoctorParticipation,
    MdtDoctorRole,
    MdtFeeType,
    MdtPatientParticipation,
)
from app.schemas.mdt import (
    MdtConsultationCreateRequest,
    MdtConsultationInvitationRead,
    MdtConsultationListResponse,
    MdtConsultationRead,
    MdtDoctorConsultationListResponse,
    MdtDoctorConsultationRead,
    MdtDoctorDeclineRequest,
    MdtDoctorParticipationRead,
    MdtDoctorSummary,
    MdtInvitationDoctor,
    MdtPatientDeclineRequest,
    MdtPatientParticipationRead,
    MdtPatientSummary,
)
from app.services.mdt_errors import (
    MdtConsultationConflictError,
    MdtConsultationForbiddenError,
    MdtConsultationNotFoundError,
    MdtConsultationServiceError,
    MdtConsultationStateError,
    MdtConsultationUnavailableError,
    MdtParticipantInvalidError,
    MdtPatientNotFoundError,
)

_STATUS_TO_INT = {
    MdtConsultationStatus.scheduled: 0,
    MdtConsultationStatus.in_progress: 1,
    MdtConsultationStatus.completed: 2,
    MdtConsultationStatus.cancelled: 3,
}
_STATUS_FROM_INT = {value: key for key, value in _STATUS_TO_INT.items()}

_PATIENT_PARTICIPATION_FROM_INT = {
    0: MdtPatientParticipation.pending_invitation,
    1: MdtPatientParticipation.invited,
    2: MdtPatientParticipation.accepted,
    3: MdtPatientParticipation.declined,
    4: MdtPatientParticipation.joined,
    5: MdtPatientParticipation.attended,
    6: MdtPatientParticipation.absent,
}
_DOCTOR_ROLE_FROM_INT = {
    1: MdtDoctorRole.initiator,
    2: MdtDoctorRole.participant,
}
_DOCTOR_PARTICIPATION_FROM_INT = {
    0: MdtDoctorParticipation.pending_acceptance,
    1: MdtDoctorParticipation.accepted,
    2: MdtDoctorParticipation.declined,
    3: MdtDoctorParticipation.joined,
    4: MdtDoctorParticipation.attended,
    5: MdtDoctorParticipation.absent,
}
_COLLABORATION_FROM_INT = {
    0: MdtCollaborationStatus.idle,
    1: MdtCollaborationStatus.pending,
    2: MdtCollaborationStatus.analyzing,
    3: MdtCollaborationStatus.awaiting_review,
    4: MdtCollaborationStatus.revising,
    5: MdtCollaborationStatus.confirmed,
}
_FEE_TO_INT = {
    MdtFeeType.free: 0,
    MdtFeeType.paid: 1,
}
_FEE_FROM_INT = {value: key for key, value in _FEE_TO_INT.items()}


class MdtConsultationService:
    """Create, query and advance MDT consultations with participant checks."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        doctor_id: int,
        request: MdtConsultationCreateRequest,
    ) -> MdtConsultationRead:
        if not self._has_accepted_relation(doctor_id, request.patient_id):
            raise MdtPatientNotFoundError("patient was not found")

        if doctor_id in request.doctor_ids:
            raise MdtParticipantInvalidError(
                "the initiator must not be listed as an invited doctor"
            )

        if request.doctor_ids:
            active_doctor_ids = set(
                self._session.scalars(
                    select(Doctor.id).where(
                        Doctor.id.in_(request.doctor_ids),
                        Doctor.status == 1,
                    )
                ).all()
            )
            if active_doctor_ids != set(request.doctor_ids):
                raise MdtParticipantInvalidError(
                    "one or more invited doctors are unavailable"
                )

        invited_at = datetime.now(UTC).replace(tzinfo=None)
        consultation = MdtConsultation(
            consultation_no=_new_mdt_consultation_no(),
            patient_id=request.patient_id,
            topic=request.topic,
            reason=request.reason,
            chief_complaint=request.chief_complaint,
            invite_message=request.invite_message,
            scheduled_at=request.scheduled_at,
            status=0,
            stage=1,
            patient_participation=1,
            fee_type=_FEE_TO_INT[request.fee_type],
            fee_amount=request.fee_amount,
            fee_revision=0,
            collaboration_status=0,
            ai_step=0,
            ai_round=0,
        )
        self._session.add(consultation)
        try:
            self._session.flush()
            self._session.add(
                MdtConsultationDoctor(
                    consultation_id=consultation.id,
                    doctor_id=doctor_id,
                    role_type=1,
                    participation_status=1,
                )
            )
            for invited_doctor_id in request.doctor_ids:
                self._session.add(
                    MdtConsultationDoctor(
                        consultation_id=consultation.id,
                        doctor_id=invited_doctor_id,
                        role_type=2,
                        participation_status=0,
                        invited_at=invited_at,
                    )
                )
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise MdtConsultationConflictError(
                "MDT consultation could not be created"
            ) from exc
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise MdtConsultationUnavailableError(
                "MDT consultation persistence is unavailable"
            ) from exc

        consultation_id = int(consultation.id)
        detail = self.get_doctor_detail(doctor_id, consultation_id)
        if not isinstance(detail, MdtConsultationRead):
            raise MdtConsultationStateError(
                "initiator must have full consultation access"
            )
        return detail

    def list_patient(
        self,
        patient_id: int,
        *,
        page: int,
        page_size: int,
        status: MdtConsultationStatus | None = None,
    ) -> MdtConsultationListResponse:
        consultations, total = self._list_consultations(
            page=page,
            page_size=page_size,
            status=status,
            patient_id=patient_id,
        )
        return MdtConsultationListResponse(
            items=[_consultation_read(item) for item in consultations],
            page=page,
            page_size=page_size,
            total=total,
        )

    def list_doctor(
        self,
        doctor_id: int,
        *,
        page: int,
        page_size: int,
        status: MdtConsultationStatus | None = None,
    ) -> MdtDoctorConsultationListResponse:
        consultations, total = self._list_consultations(
            page=page,
            page_size=page_size,
            status=status,
            doctor_id=doctor_id,
        )
        return MdtDoctorConsultationListResponse(
            items=[
                _doctor_consultation_read(item, doctor_id)
                for item in consultations
            ],
            page=page,
            page_size=page_size,
            total=total,
        )

    def get_patient_detail(
        self,
        patient_id: int,
        consultation_id: int,
    ) -> MdtConsultationRead:
        statement = (
            _consultation_select()
            .where(
                MdtConsultation.id == consultation_id,
                MdtConsultation.patient_id == patient_id,
            )
        )
        consultation = self._session.scalars(statement).first()
        if consultation is None:
            raise MdtConsultationNotFoundError(
                "MDT consultation was not found"
            )
        return _consultation_read(consultation)

    def get_doctor_detail(
        self,
        doctor_id: int,
        consultation_id: int,
    ) -> MdtDoctorConsultationRead:
        statement = (
            _consultation_select()
            .where(
                MdtConsultation.id == consultation_id,
                _visible_to_doctor(doctor_id),
            )
        )
        consultation = self._session.scalars(statement).first()
        if consultation is None:
            raise MdtConsultationNotFoundError(
                "MDT consultation was not found"
            )
        return _doctor_consultation_read(consultation, doctor_id)

    def accept_doctor_invitation(
        self,
        doctor_id: int,
        consultation_id: int,
    ) -> MdtConsultationRead:
        with self._write_transaction():
            consultation = self._lock_consultation(consultation_id)
            participant = self._lock_doctor_participant(
                consultation_id,
                doctor_id,
            )
            if consultation is None or participant is None:
                raise MdtConsultationNotFoundError(
                    "MDT consultation was not found"
                )
            if participant.role_type != 2:
                raise MdtConsultationConflictError(
                    "only an invited doctor can respond to the invitation"
                )
            if consultation.status not in (0, 1):
                raise MdtConsultationConflictError(
                    "MDT consultation is already closed"
                )
            if participant.participation_status != 0:
                raise MdtConsultationConflictError(
                    "MDT invitation was already answered"
                )
            participant.participation_status = 1
            participant.responded_at = datetime.now(UTC).replace(tzinfo=None)
            participant.decline_reason = None

        return self._doctor_full_detail(doctor_id, consultation_id)

    def decline_doctor_invitation(
        self,
        doctor_id: int,
        consultation_id: int,
        request: MdtDoctorDeclineRequest,
    ) -> MdtDoctorParticipationRead:
        responded_at = datetime.now(UTC).replace(tzinfo=None)
        with self._write_transaction():
            consultation = self._lock_consultation(consultation_id)
            participant = self._lock_doctor_participant(
                consultation_id,
                doctor_id,
            )
            if consultation is None or participant is None:
                raise MdtConsultationNotFoundError(
                    "MDT consultation was not found"
                )
            if participant.role_type != 2:
                raise MdtConsultationConflictError(
                    "only an invited doctor can respond to the invitation"
                )
            if consultation.status not in (0, 1):
                raise MdtConsultationConflictError(
                    "MDT consultation is already closed"
                )
            if participant.participation_status != 0:
                raise MdtConsultationConflictError(
                    "MDT invitation was already answered"
                )
            participant.participation_status = 2
            participant.responded_at = responded_at
            participant.decline_reason = request.reason

        return MdtDoctorParticipationRead(
            consultation_id=consultation_id,
            participation_status=MdtDoctorParticipation.declined,
            responded_at=responded_at,
            decline_reason=request.reason,
        )

    def accept_patient_invitation(
        self,
        patient_id: int,
        consultation_id: int,
    ) -> MdtConsultationRead:
        with self._write_transaction():
            consultation = self._lock_patient_consultation(
                patient_id,
                consultation_id,
            )
            if consultation.status != 0:
                raise MdtConsultationConflictError(
                    "MDT consultation has already started or closed"
                )
            if consultation.patient_participation not in (0, 1):
                raise MdtConsultationConflictError(
                    "patient invitation was already answered"
                )
            consultation.patient_participation = 2
            consultation.patient_decline_reason = None
            consultation.fee_confirmed_amount = consultation.fee_amount
            consultation.fee_confirmed_at = datetime.now(UTC).replace(
                tzinfo=None
            )

        return self.get_patient_detail(patient_id, consultation_id)

    def decline_patient_invitation(
        self,
        patient_id: int,
        consultation_id: int,
        request: MdtPatientDeclineRequest,
    ) -> MdtPatientParticipationRead:
        with self._write_transaction():
            consultation = self._lock_patient_consultation(
                patient_id,
                consultation_id,
            )
            if consultation.status != 0:
                raise MdtConsultationConflictError(
                    "MDT consultation has already started or closed"
                )
            if consultation.patient_participation not in (0, 1):
                raise MdtConsultationConflictError(
                    "patient invitation was already answered"
                )
            consultation.patient_participation = 3
            consultation.patient_decline_reason = request.reason

        return MdtPatientParticipationRead(
            consultation_id=consultation_id,
            patient_participation=MdtPatientParticipation.declined,
            patient_decline_reason=request.reason,
        )

    def join_consultation(
        self,
        patient_id: int,
        consultation_id: int,
    ) -> MdtConsultationRead:
        with self._write_transaction():
            consultation = self._lock_patient_consultation(
                patient_id,
                consultation_id,
            )
            if consultation.status not in (0, 1):
                raise MdtConsultationConflictError(
                    "MDT consultation is already closed"
                )
            if consultation.patient_participation != 2:
                raise MdtConsultationConflictError(
                    "patient must accept the invitation before joining"
                )
            if not _fee_scheme_confirmed(consultation):
                raise MdtConsultationConflictError(
                    "the fee scheme must be confirmed before joining"
                )
            consultation.patient_participation = 4

        return self.get_patient_detail(patient_id, consultation_id)

    def leave_consultation(
        self,
        patient_id: int,
        consultation_id: int,
    ) -> MdtConsultationRead:
        with self._write_transaction():
            consultation = self._lock_patient_consultation(
                patient_id,
                consultation_id,
            )
            if consultation.status not in (0, 1):
                raise MdtConsultationConflictError(
                    "MDT consultation is already closed"
                )
            if consultation.patient_participation != 4:
                raise MdtConsultationConflictError(
                    "patient is not currently in the consultation room"
                )
            consultation.patient_participation = 2

        return self.get_patient_detail(patient_id, consultation_id)

    def start_consultation(
        self,
        doctor_id: int,
        consultation_id: int,
    ) -> MdtConsultationRead:
        with self._write_transaction():
            consultation = self._lock_consultation(consultation_id)
            if consultation is None:
                raise MdtConsultationNotFoundError(
                    "MDT consultation was not found"
                )
            self._require_initiator(consultation_id, doctor_id)
            if consultation.status != 0:
                raise MdtConsultationConflictError(
                    "MDT consultation has already started or closed"
                )
            if consultation.patient_participation not in (2, 4):
                raise MdtConsultationConflictError(
                    "patient has not accepted the invitation"
                )
            if not _fee_scheme_confirmed(consultation):
                raise MdtConsultationConflictError(
                    "the fee scheme has not been confirmed"
                )
            accepted_invited = int(
                self._session.scalar(
                    select(func.count())
                    .select_from(MdtConsultationDoctor)
                    .where(
                        MdtConsultationDoctor.consultation_id
                        == consultation_id,
                        MdtConsultationDoctor.role_type == 2,
                        MdtConsultationDoctor.participation_status.in_(
                            (1, 3, 4)
                        ),
                    )
                )
                or 0
            )
            if accepted_invited < 1:
                raise MdtConsultationConflictError(
                    "at least one invited doctor must accept first"
                )
            consultation.status = 1
            consultation.started_at = datetime.now(UTC).replace(tzinfo=None)

        return self._doctor_full_detail(doctor_id, consultation_id)

    def complete_consultation(
        self,
        doctor_id: int,
        consultation_id: int,
    ) -> MdtConsultationRead:
        with self._write_transaction():
            consultation = self._lock_consultation(consultation_id)
            if consultation is None:
                raise MdtConsultationNotFoundError(
                    "MDT consultation was not found"
                )
            self._require_initiator(consultation_id, doctor_id)
            if consultation.status != 1:
                raise MdtConsultationConflictError(
                    "only an in-progress consultation can be completed"
                )
            if (
                consultation.started_at is None
                or consultation.patient_participation not in (2, 4)
                or not _fee_scheme_confirmed(consultation)
            ):
                raise MdtConsultationConflictError(
                    "MDT consultation is not ready to complete"
                )
            if consultation.collaboration_status != 0:
                raise MdtConsultationConflictError(
                    "MDT AI collaboration was already started"
                )
            consultation.status = 2
            consultation.ended_at = datetime.now(UTC).replace(tzinfo=None)
            consultation.stage = 2
            consultation.collaboration_status = 1
            consultation.ai_step = 0
            consultation.ai_round = 0

        return self._doctor_full_detail(doctor_id, consultation_id)

    def cancel_consultation(
        self,
        doctor_id: int,
        consultation_id: int,
    ) -> MdtConsultationRead:
        with self._write_transaction():
            consultation = self._lock_consultation(consultation_id)
            if consultation is None:
                raise MdtConsultationNotFoundError(
                    "MDT consultation was not found"
                )
            self._require_initiator(consultation_id, doctor_id)
            if consultation.status not in (0, 1):
                raise MdtConsultationConflictError(
                    "MDT consultation is already closed"
                )
            if consultation.status == 1 and consultation.started_at is None:
                raise MdtConsultationStateError(
                    "in-progress MDT consultation has no start time"
                )
            consultation.status = 3
            if consultation.started_at is None:
                consultation.ended_at = None
            else:
                consultation.ended_at = datetime.now(UTC).replace(
                    tzinfo=None
                )

        return self._doctor_full_detail(doctor_id, consultation_id)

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
                "MDT consultation state changed concurrently"
            ) from exc
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise MdtConsultationUnavailableError(
                "MDT consultation persistence is unavailable"
            ) from exc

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

    def _lock_patient_consultation(
        self,
        patient_id: int,
        consultation_id: int,
    ) -> MdtConsultation:
        consultation = self._lock_consultation(consultation_id)
        if consultation is None or consultation.patient_id != patient_id:
            raise MdtConsultationNotFoundError(
                "MDT consultation was not found"
            )
        return consultation

    def _lock_doctor_participant(
        self,
        consultation_id: int,
        doctor_id: int,
    ) -> MdtConsultationDoctor | None:
        return self._session.scalars(
            select(MdtConsultationDoctor)
            .where(
                MdtConsultationDoctor.consultation_id == consultation_id,
                MdtConsultationDoctor.doctor_id == doctor_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        ).first()

    def _require_initiator(
        self,
        consultation_id: int,
        doctor_id: int,
    ) -> MdtConsultationDoctor:
        participant = self._lock_doctor_participant(
            consultation_id,
            doctor_id,
        )
        if participant is None:
            raise MdtConsultationNotFoundError(
                "MDT consultation was not found"
            )
        if participant.role_type != 1:
            if participant.participation_status in (0, 2):
                raise MdtConsultationNotFoundError(
                    "MDT consultation was not found"
                )
            raise MdtConsultationForbiddenError(
                "only the initiating doctor can control the consultation"
            )
        return participant

    def _doctor_full_detail(
        self,
        doctor_id: int,
        consultation_id: int,
    ) -> MdtConsultationRead:
        detail = self.get_doctor_detail(doctor_id, consultation_id)
        if not isinstance(detail, MdtConsultationRead):
            raise MdtConsultationStateError(
                "initiator must have full consultation access"
            )
        return detail

    def _has_accepted_relation(
        self,
        doctor_id: int,
        patient_id: int,
    ) -> bool:
        return (
            self._session.execute(
                text(
                    "SELECT 1 FROM doctor_patient_relation "
                    "WHERE doctor_id = :doctor_id "
                    "AND patient_id = :patient_id "
                    "AND status = 'accepted' LIMIT 1"
                ),
                {
                    "doctor_id": doctor_id,
                    "patient_id": patient_id,
                },
            ).first()
            is not None
        )

    def _list_consultations(
        self,
        *,
        page: int,
        page_size: int,
        status: MdtConsultationStatus | None,
        patient_id: int | None = None,
        doctor_id: int | None = None,
    ) -> tuple[list[MdtConsultation], int]:
        if patient_id is not None:
            condition = MdtConsultation.patient_id == patient_id
            if status is not None:
                condition = and_(
                    condition,
                    MdtConsultation.status == _STATUS_TO_INT[status],
                )
        elif doctor_id is not None:
            pending_scope = _pending_invitation_scope(doctor_id)
            full_scope = _full_access_scope(doctor_id)
            if status is None:
                condition = or_(pending_scope, full_scope)
            else:
                condition = or_(
                    pending_scope,
                    and_(
                        full_scope,
                        MdtConsultation.status == _STATUS_TO_INT[status],
                    ),
                )
        else:
            raise MdtConsultationStateError("MDT list scope is missing")

        total = int(
            self._session.scalar(
                select(func.count())
                .select_from(MdtConsultation)
                .where(condition)
            )
            or 0
        )
        statement = (
            _consultation_select()
            .where(condition)
            .order_by(
                MdtConsultation.scheduled_at.desc(),
                MdtConsultation.id.desc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        consultations = self._session.scalars(statement).all()
        return list(consultations), total


def _visible_to_doctor(doctor_id: int):
    return MdtConsultation.doctors.any(
        and_(
            MdtConsultationDoctor.doctor_id == doctor_id,
            MdtConsultationDoctor.participation_status != 2,
        )
    )


def _pending_invitation_scope(doctor_id: int):
    return MdtConsultation.doctors.any(
        and_(
            MdtConsultationDoctor.doctor_id == doctor_id,
            MdtConsultationDoctor.participation_status == 0,
        )
    )


def _full_access_scope(doctor_id: int):
    return MdtConsultation.doctors.any(
        and_(
            MdtConsultationDoctor.doctor_id == doctor_id,
            MdtConsultationDoctor.participation_status.in_((1, 3, 4, 5)),
        )
    )


def _doctor_consultation_read(
    consultation: MdtConsultation,
    doctor_id: int,
) -> MdtDoctorConsultationRead:
    participant = next(
        (
            item
            for item in consultation.doctors
            if item.doctor_id == doctor_id
        ),
        None,
    )
    if participant is None:
        raise MdtConsultationNotFoundError(
            "MDT consultation was not found"
        )
    status = _DOCTOR_PARTICIPATION_FROM_INT.get(
        participant.participation_status
    )
    if status is None:
        raise MdtConsultationStateError(
            "MDT doctor participation data is invalid"
        )
    if status == MdtDoctorParticipation.declined:
        raise MdtConsultationNotFoundError(
            "MDT consultation was not found"
        )
    if status == MdtDoctorParticipation.pending_acceptance:
        return _invitation_read(consultation)
    return _consultation_read(consultation)


def _invitation_read(
    consultation: MdtConsultation,
) -> MdtConsultationInvitationRead:
    inviter = next(
        (
            item
            for item in consultation.doctors
            if item.role_type == 1
        ),
        None,
    )
    if inviter is None or inviter.doctor is None:
        raise MdtConsultationStateError(
            "MDT consultation has no inviting doctor"
        )
    doctor = inviter.doctor
    return MdtConsultationInvitationRead(
        id=consultation.id,
        consultation_no=consultation.consultation_no,
        topic=consultation.topic,
        invitation_doctor=MdtInvitationDoctor(
            id=doctor.id,
            real_name=doctor.real_name,
            title=doctor.title,
        ),
        scheduled_at=consultation.scheduled_at,
        invite_message=consultation.invite_message,
    )


def _consultation_select():
    return select(MdtConsultation).options(
        selectinload(MdtConsultation.patient),
        selectinload(MdtConsultation.doctors).selectinload(
            MdtConsultationDoctor.doctor
        ),
    )


def _consultation_read(
    consultation: MdtConsultation,
) -> MdtConsultationRead:
    status = _STATUS_FROM_INT.get(consultation.status)
    participation = _PATIENT_PARTICIPATION_FROM_INT.get(
        consultation.patient_participation
    )
    fee_type = _FEE_FROM_INT.get(consultation.fee_type)
    collaboration = _COLLABORATION_FROM_INT.get(
        consultation.collaboration_status
    )
    if (
        status is None
        or participation is None
        or fee_type is None
        or collaboration is None
    ):
        raise MdtConsultationStateError(
            "MDT consultation enum data is invalid"
        )
    patient = consultation.patient
    if patient is None:
        raise MdtConsultationStateError("MDT consultation patient is missing")
    if not consultation.doctors:
        raise MdtConsultationStateError("MDT consultation has no doctor")

    doctors: list[MdtDoctorSummary] = []
    for participant in sorted(
        consultation.doctors,
        key=lambda item: (item.role_type, item.id),
    ):
        doctor = participant.doctor
        role = _DOCTOR_ROLE_FROM_INT.get(participant.role_type)
        participation_status = _DOCTOR_PARTICIPATION_FROM_INT.get(
            participant.participation_status
        )
        if doctor is None or role is None or participation_status is None:
            raise MdtConsultationStateError(
                "MDT doctor participation data is invalid"
            )
        doctors.append(
            MdtDoctorSummary(
                id=doctor.id,
                real_name=doctor.real_name,
                title=doctor.title,
                role_type=role,
                participation_status=participation_status,
            )
        )

    return MdtConsultationRead(
        access_scope="full",
        id=consultation.id,
        consultation_no=consultation.consultation_no,
        topic=consultation.topic,
        reason=consultation.reason,
        chief_complaint=consultation.chief_complaint,
        invite_message=consultation.invite_message,
        patient=MdtPatientSummary(
            id=patient.id,
            patient_no=patient.patient_no,
            real_name=patient.real_name,
            gender=patient.gender,
        ),
        scheduled_at=consultation.scheduled_at,
        status=status,
        stage=consultation.stage,
        patient_participation=participation,
        patient_decline_reason=consultation.patient_decline_reason,
        fee_type=fee_type,
        fee_amount=consultation.fee_amount,
        fee_confirmed_amount=consultation.fee_confirmed_amount,
        fee_confirmed_at=consultation.fee_confirmed_at,
        fee_revision=consultation.fee_revision,
        collaboration_status=collaboration,
        ai_step=consultation.ai_step,
        ai_round=consultation.ai_round,
        started_at=consultation.started_at,
        ended_at=consultation.ended_at,
        archived_at=consultation.archived_at,
        created_at=consultation.created_at,
        updated_at=consultation.updated_at,
        doctors=doctors,
    )


def _fee_scheme_confirmed(consultation: MdtConsultation) -> bool:
    return (
        consultation.fee_confirmed_at is not None
        and consultation.fee_confirmed_amount is not None
        and consultation.fee_confirmed_amount == consultation.fee_amount
    )


def _new_mdt_consultation_no() -> str:
    date_part = datetime.now(UTC).strftime("%Y%m%d")
    random_part = uuid4().hex[:12].upper()
    return f"MDT-{date_part}-{random_part}"
