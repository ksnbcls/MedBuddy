"""Service tests for MDT phase 2 participation, workflow and messages."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.schemas.enums import (
    MdtConsultationStatus,
    MdtDoctorParticipation,
    MdtMessageSenderType,
    MdtPatientParticipation,
)
from app.schemas.mdt import (
    MdtConsultationCreateRequest,
    MdtDoctorDeclineRequest,
    MdtDoctorParticipationRead,
    MdtMessageCreateRequest,
    MdtPatientDeclineRequest,
)
from app.services.mdt_consultation_service import MdtConsultationService
from app.services.mdt_errors import (
    MdtConsultationConflictError,
    MdtConsultationForbiddenError,
    MdtConsultationNotFoundError,
)
from app.services.mdt_message_service import MdtMessageService
from mdt_support import (
    create_payload,
    link_doctor_patient,
    seed_doctor,
    seed_patient,
)


def _request(patient_id: int, doctor_ids: list[int]):
    return MdtConsultationCreateRequest.model_validate(
        create_payload(patient_id, doctor_ids=doctor_ids)
    )


def _setup(session, *, invited_count: int = 1):
    patient = seed_patient(session)
    _, initiator_id = seed_doctor(session)
    invited_ids = [seed_doctor(session)[1] for _ in range(invited_count)]
    link_doctor_patient(session, initiator_id, patient.patient_id)
    created = MdtConsultationService(session).create(
        initiator_id,
        _request(patient.patient_id, invited_ids),
    )
    return patient, initiator_id, invited_ids, created


def test_doctor_invitation_response_and_permissions(task5_session) -> None:
    patient, initiator_id, invited_ids, created = _setup(
        task5_session,
        invited_count=2,
    )
    _, uninvited_id = seed_doctor(task5_session)
    service = MdtConsultationService(task5_session)

    with pytest.raises(MdtConsultationConflictError):
        service.accept_doctor_invitation(initiator_id, created.id)
    with pytest.raises(MdtConsultationNotFoundError):
        service.accept_doctor_invitation(uninvited_id, created.id)
    with pytest.raises(MdtConsultationNotFoundError):
        service.decline_doctor_invitation(
            uninvited_id,
            created.id,
            MdtDoctorDeclineRequest(reason="非受邀医生"),
        )

    full = service.accept_doctor_invitation(invited_ids[0], created.id)
    assert full.status == MdtConsultationStatus.scheduled
    invited = next(
        item for item in full.doctors if item.id == invited_ids[0]
    )
    assert invited.participation_status == MdtDoctorParticipation.accepted

    with pytest.raises(MdtConsultationConflictError):
        service.accept_doctor_invitation(invited_ids[0], created.id)
    with pytest.raises(MdtConsultationConflictError):
        service.decline_doctor_invitation(
            invited_ids[0],
            created.id,
            MdtDoctorDeclineRequest(reason="已接受后不能拒绝"),
        )

    declined = service.decline_doctor_invitation(
        invited_ids[1],
        created.id,
        MdtDoctorDeclineRequest(reason="时间冲突"),
    )
    assert isinstance(declined, MdtDoctorParticipationRead)
    assert declined.participation_status == MdtDoctorParticipation.declined
    assert declined.decline_reason == "时间冲突"
    assert declined.responded_at is not None
    with pytest.raises(MdtConsultationNotFoundError):
        service.get_doctor_detail(invited_ids[1], created.id)
    with pytest.raises(MdtConsultationConflictError):
        service.decline_doctor_invitation(
            invited_ids[1],
            created.id,
            MdtDoctorDeclineRequest(reason="重复拒绝"),
        )


def test_patient_invitation_accept_decline_join_leave(task5_session) -> None:
    patient, initiator_id, invited_ids, created = _setup(task5_session)
    service = MdtConsultationService(task5_session)
    other_patient = seed_patient(task5_session)

    accepted = service.accept_patient_invitation(patient.patient_id, created.id)
    assert accepted.patient_participation == MdtPatientParticipation.accepted
    assert accepted.fee_confirmed_amount == Decimal("88.00")
    assert accepted.fee_confirmed_at is not None
    assert task5_session.execute(
        text("SELECT COUNT(*) FROM payment_order")
    ).scalar_one() == 0

    with pytest.raises(MdtConsultationConflictError):
        service.accept_patient_invitation(patient.patient_id, created.id)
    with pytest.raises(MdtConsultationConflictError):
        service.leave_consultation(patient.patient_id, created.id)
    with pytest.raises(MdtConsultationConflictError):
        service.decline_patient_invitation(
            patient.patient_id,
            created.id,
            MdtPatientDeclineRequest(reason="接受后不能拒绝"),
        )
    with pytest.raises(MdtConsultationNotFoundError):
        service.join_consultation(other_patient.patient_id, created.id)
    with pytest.raises(MdtConsultationNotFoundError):
        service.accept_patient_invitation(other_patient.patient_id, created.id)
    with pytest.raises(MdtConsultationNotFoundError):
        service.decline_patient_invitation(
            other_patient.patient_id,
            created.id,
            MdtPatientDeclineRequest(reason="非本人"),
        )
    with pytest.raises(MdtConsultationNotFoundError):
        service.leave_consultation(other_patient.patient_id, created.id)

    joined = service.join_consultation(patient.patient_id, created.id)
    assert joined.patient_participation == MdtPatientParticipation.joined
    assert joined.status == MdtConsultationStatus.scheduled
    with pytest.raises(MdtConsultationConflictError):
        service.join_consultation(patient.patient_id, created.id)
    left = service.leave_consultation(patient.patient_id, created.id)
    assert left.patient_participation == MdtPatientParticipation.accepted
    assert left.status == MdtConsultationStatus.scheduled
    with pytest.raises(MdtConsultationConflictError):
        service.leave_consultation(patient.patient_id, created.id)

    second_patient, _, _, second = _setup(task5_session)
    declined = service.decline_patient_invitation(
        second_patient.patient_id,
        second.id,
        MdtPatientDeclineRequest(reason="暂不接受"),
    )
    assert declined.patient_participation == MdtPatientParticipation.declined
    assert declined.patient_decline_reason == "暂不接受"
    assert service.get_patient_detail(
        second_patient.patient_id,
        second.id,
    ).status == MdtConsultationStatus.scheduled
    with pytest.raises(MdtConsultationConflictError):
        service.decline_patient_invitation(
            second_patient.patient_id,
            second.id,
            MdtPatientDeclineRequest(reason="重复拒绝"),
        )
    with pytest.raises(MdtConsultationConflictError):
        service.accept_patient_invitation(second_patient.patient_id, second.id)
    with pytest.raises(MdtConsultationConflictError):
        service.join_consultation(second_patient.patient_id, second.id)

    legacy_patient, _, _, legacy = _setup(task5_session)
    task5_session.execute(
        text(
            "UPDATE mdt_consultation "
            "SET patient_participation = 0 "
            "WHERE id = :id"
        ),
        {"id": legacy.id},
    )
    task5_session.commit()
    legacy_accepted = service.accept_patient_invitation(
        legacy_patient.patient_id,
        legacy.id,
    )
    assert legacy_accepted.patient_participation == MdtPatientParticipation.accepted


def test_lifecycle_preconditions_and_initiator_only(task5_session) -> None:
    patient, initiator_id, invited_ids, created = _setup(
        task5_session,
        invited_count=2,
    )
    _, uninvited_id = seed_doctor(task5_session)
    service = MdtConsultationService(task5_session)

    with pytest.raises(MdtConsultationConflictError):
        service.start_consultation(initiator_id, created.id)

    service.accept_patient_invitation(patient.patient_id, created.id)
    with pytest.raises(MdtConsultationConflictError):
        service.start_consultation(initiator_id, created.id)

    service.accept_doctor_invitation(invited_ids[0], created.id)
    with pytest.raises(MdtConsultationForbiddenError):
        service.start_consultation(invited_ids[0], created.id)
    with pytest.raises(MdtConsultationNotFoundError):
        service.start_consultation(uninvited_id, created.id)

    started = service.start_consultation(initiator_id, created.id)
    assert started.status == MdtConsultationStatus.in_progress
    assert started.started_at is not None
    with pytest.raises(MdtConsultationConflictError):
        service.start_consultation(initiator_id, created.id)
    with pytest.raises(MdtConsultationForbiddenError):
        service.complete_consultation(invited_ids[0], created.id)

    completed = service.complete_consultation(initiator_id, created.id)
    assert completed.status == MdtConsultationStatus.completed
    assert completed.ended_at is not None
    with pytest.raises(MdtConsultationConflictError):
        service.complete_consultation(initiator_id, created.id)
    with pytest.raises(MdtConsultationConflictError):
        service.cancel_consultation(initiator_id, created.id)

    fee_patient, fee_initiator, fee_invited, fee_created = _setup(
        task5_session
    )
    fee_service = MdtConsultationService(task5_session)
    fee_service.accept_doctor_invitation(fee_invited[0], fee_created.id)
    task5_session.execute(
        text(
            "UPDATE mdt_consultation "
            "SET patient_participation = 2, "
            "fee_confirmed_amount = NULL, fee_confirmed_at = NULL "
            "WHERE id = :id"
        ),
        {"id": fee_created.id},
    )
    task5_session.commit()
    with pytest.raises(MdtConsultationConflictError):
        fee_service.start_consultation(fee_initiator, fee_created.id)


def test_cancel_records_end_time_and_blocks_final_operations(
    task5_session,
) -> None:
    patient, initiator_id, invited_ids, created = _setup(task5_session)
    service = MdtConsultationService(task5_session)

    scheduled_cancelled = service.cancel_consultation(
        initiator_id,
        created.id,
    )
    assert scheduled_cancelled.status == MdtConsultationStatus.cancelled
    assert scheduled_cancelled.started_at is None
    assert scheduled_cancelled.ended_at is None
    with pytest.raises(MdtConsultationConflictError):
        service.cancel_consultation(initiator_id, created.id)
    with pytest.raises(MdtConsultationConflictError):
        service.accept_doctor_invitation(invited_ids[0], created.id)
    with pytest.raises(MdtConsultationConflictError):
        service.accept_patient_invitation(patient.patient_id, created.id)

    patient2, initiator2, invited2, second = _setup(task5_session)
    service.accept_patient_invitation(patient2.patient_id, second.id)
    service.accept_doctor_invitation(invited2[0], second.id)
    service.start_consultation(initiator2, second.id)
    cancelled = service.cancel_consultation(initiator2, second.id)
    assert cancelled.status == MdtConsultationStatus.cancelled
    assert cancelled.ended_at is not None
    with pytest.raises(MdtConsultationConflictError):
        service.join_consultation(patient2.patient_id, second.id)
    with pytest.raises(MdtConsultationConflictError):
        service.complete_consultation(initiator2, second.id)
    with pytest.raises(MdtConsultationConflictError):
        service.start_consultation(initiator2, second.id)


def test_message_service_visibility_permissions_and_pagination(
    task5_session,
) -> None:
    patient, initiator_id, invited_ids, created = _setup(
        task5_session,
        invited_count=3,
    )
    service = MdtConsultationService(task5_session)
    messages = MdtMessageService(task5_session)
    other_patient = seed_patient(task5_session)
    service.accept_patient_invitation(patient.patient_id, created.id)
    service.accept_doctor_invitation(invited_ids[0], created.id)
    service.decline_doctor_invitation(
        invited_ids[1],
        created.id,
        MdtDoctorDeclineRequest(reason="不参与"),
    )

    doctor_message = messages.send_doctor_message(
        initiator_id,
        created.id,
        MdtMessageCreateRequest(content="医生公开消息"),
    )
    patient_message = messages.send_patient_message(
        patient.patient_id,
        created.id,
        MdtMessageCreateRequest(content="患者公开消息"),
    )
    assert doctor_message.sender_type == MdtMessageSenderType.doctor
    assert doctor_message.sender_id == initiator_id
    assert patient_message.sender_type == MdtMessageSenderType.patient
    assert patient_message.sender_id == patient.patient_id

    task5_session.execute(
        text(
            "INSERT INTO mdt_consultation_message "
            "(consultation_id, sender_type, doctor_id, agent_name, "
            "message_category, visibility_type, review_status, content_type, "
            "content, sequence_no, content_origin, occurred_at) VALUES "
            "(:consultation_id, 3, NULL, '主智能体', 1, 1, 2, 1, "
            "'AI公开已审核', 3, 1, CURRENT_TIMESTAMP), "
            "(:consultation_id, 3, NULL, '主智能体', 1, 2, 0, 1, "
            "'AI内部讨论', 4, 1, CURRENT_TIMESTAMP), "
            "(:consultation_id, 4, NULL, '专业智能体', 1, 1, 1, 1, "
            "'AI待审核', 5, 1, CURRENT_TIMESTAMP), "
            "(:consultation_id, 1, :doctor_id, NULL, 1, 2, 0, 1, "
            "'医生内部讨论', 6, 1, CURRENT_TIMESTAMP)"
        ),
        {"consultation_id": created.id, "doctor_id": initiator_id},
    )
    task5_session.commit()
    _, outsider_id = seed_doctor(task5_session)

    with pytest.raises(MdtConsultationNotFoundError):
        messages.list_doctor_messages(
            outsider_id,
            created.id,
            page=1,
            page_size=20,
        )
    with pytest.raises(MdtConsultationNotFoundError):
        messages.send_doctor_message(
            outsider_id,
            created.id,
            MdtMessageCreateRequest(content="非参与医生不能发送"),
        )
    with pytest.raises(MdtConsultationNotFoundError):
        messages.list_doctor_messages(
            invited_ids[2],
            created.id,
            page=1,
            page_size=20,
        )
    with pytest.raises(MdtConsultationNotFoundError):
        messages.send_doctor_message(
            invited_ids[2],
            created.id,
            MdtMessageCreateRequest(content="待接受医生不能发送"),
        )
    with pytest.raises(MdtConsultationNotFoundError):
        messages.list_doctor_messages(
            invited_ids[1],
            created.id,
            page=1,
            page_size=20,
        )
    with pytest.raises(MdtConsultationNotFoundError):
        messages.list_patient_messages(
            other_patient.patient_id,
            created.id,
            page=1,
            page_size=20,
        )

    patient_history = messages.list_patient_messages(
        patient.patient_id,
        created.id,
        page=1,
        page_size=20,
    )
    assert patient_history.total == 3
    assert [item.sequence_no for item in patient_history.items] == [1, 2, 3]
    assert patient_history.items[2].sender_type == MdtMessageSenderType.ai_primary
    assert patient_history.items[2].content == "AI公开已审核"

    doctor_history = messages.list_doctor_messages(
        initiator_id,
        created.id,
        page=1,
        page_size=2,
    )
    assert doctor_history.total == 6
    assert [item.sequence_no for item in doctor_history.items] == [1, 2]
    doctor_page_2 = messages.list_doctor_messages(
        initiator_id,
        created.id,
        page=2,
        page_size=2,
    )
    assert [item.sequence_no for item in doctor_page_2.items] == [3, 4]
    doctor_after = messages.list_doctor_messages(
        initiator_id,
        created.id,
        page=1,
        page_size=20,
        after_sequence_no=3,
    )
    assert doctor_after.total == 3
    assert [item.sequence_no for item in doctor_after.items] == [4, 5, 6]
    patient_after = messages.list_patient_messages(
        patient.patient_id,
        created.id,
        page=1,
        page_size=20,
        after_sequence_no=3,
    )
    assert patient_after.total == 0
    assert patient_after.items == []

    pending_patient, _, pending_invited, pending_created = _setup(
        task5_session
    )
    with pytest.raises(MdtConsultationConflictError):
        messages.send_patient_message(
            pending_patient.patient_id,
            pending_created.id,
            MdtMessageCreateRequest(content="接受前不能发送"),
        )
    service.decline_patient_invitation(
        pending_patient.patient_id,
        pending_created.id,
        MdtPatientDeclineRequest(reason="不接受"),
    )
    with pytest.raises(MdtConsultationConflictError):
        messages.send_patient_message(
            pending_patient.patient_id,
            pending_created.id,
            MdtMessageCreateRequest(content="拒绝后不能发送"),
        )


def test_message_sequence_is_concurrency_safe(
    task5_session,
    task5_session_factory,
) -> None:
    patient, initiator_id, invited_ids, created = _setup(task5_session)
    service = MdtConsultationService(task5_session)
    service.accept_patient_invitation(patient.patient_id, created.id)
    service.accept_doctor_invitation(invited_ids[0], created.id)

    def send(index: int):
        with task5_session_factory() as session:
            return MdtMessageService(session).send_doctor_message(
                initiator_id,
                created.id,
                MdtMessageCreateRequest(content=f"并发消息 {index}"),
            )

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(send, range(2)))

    assert {result.sequence_no for result in results} == {1, 2}
    with task5_session_factory() as session:
        stored = session.execute(
            text(
                "SELECT sequence_no FROM mdt_consultation_message "
                "WHERE consultation_id = :id ORDER BY sequence_no"
            ),
            {"id": created.id},
        ).scalars().all()
    assert stored == [1, 2]
