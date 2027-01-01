"""Service-level tests for MDT consultation persistence and access checks."""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import text

from app.schemas.enums import (
    MdtConsultationStatus,
    MdtDoctorParticipation,
    MdtDoctorRole,
    MdtPatientParticipation,
)
from app.schemas.mdt import (
    MdtConsultationCreateRequest,
    MdtConsultationInvitationRead,
    MdtConsultationRead,
)
from app.services.mdt_consultation_service import MdtConsultationService
from app.services.mdt_errors import (
    MdtConsultationNotFoundError,
    MdtParticipantInvalidError,
    MdtPatientNotFoundError,
)
from mdt_support import (
    create_payload,
    link_doctor_patient,
    seed_doctor,
    seed_patient,
)


def _request(patient_id: int, doctor_ids: list[int] | None = None):
    return MdtConsultationCreateRequest.model_validate(
        create_payload(patient_id, doctor_ids=doctor_ids)
    )


def test_create_persists_initiator_and_invited_doctors(
    task5_session,
    task5_session_factory,
) -> None:
    patient = seed_patient(task5_session)
    _, initiator_id = seed_doctor(task5_session)
    _, invited_id = seed_doctor(task5_session)
    link_doctor_patient(task5_session, initiator_id, patient.patient_id)

    result = MdtConsultationService(task5_session).create(
        initiator_id,
        _request(patient.patient_id, [invited_id]),
    )

    assert result.id >= 1
    assert result.consultation_no.startswith("MDT-")
    assert result.topic == "MDT 会诊基础测试"
    assert result.status == MdtConsultationStatus.scheduled
    assert result.stage == 1
    assert result.patient_participation == MdtPatientParticipation.invited
    assert result.fee_type.value == "paid"
    assert result.fee_amount == Decimal("88.00")
    assert result.patient.id == patient.patient_id
    assert result.doctors[0].id == initiator_id
    assert result.doctors[0].role_type == MdtDoctorRole.initiator
    assert result.doctors[0].participation_status == MdtDoctorParticipation.accepted
    assert result.doctors[1].id == invited_id
    assert result.doctors[1].role_type == MdtDoctorRole.participant
    assert (
        result.doctors[1].participation_status
        == MdtDoctorParticipation.pending_acceptance
    )

    with task5_session_factory() as session:
        row = session.execute(
            text(
                "SELECT id, status, stage, patient_participation, fee_type, "
                "fee_amount, collaboration_status, ai_step, ai_round "
                "FROM mdt_consultation WHERE id = :id"
            ),
            {"id": result.id},
        ).mappings().one()
        participants = session.execute(
            text(
                "SELECT doctor_id, role_type, participation_status, invited_at "
                "FROM mdt_consultation_doctor "
                "WHERE consultation_id = :id ORDER BY role_type, doctor_id"
            ),
            {"id": result.id},
        ).mappings().all()

    assert row["status"] == 0
    assert row["stage"] == 1
    assert row["patient_participation"] == 1
    assert row["fee_type"] == 1
    assert row["fee_amount"] == Decimal("88.00")
    assert row["collaboration_status"] == 0
    assert row["ai_step"] == 0
    assert row["ai_round"] == 0
    assert [(item["doctor_id"], item["role_type"], item["participation_status"]) for item in participants] == [
        (initiator_id, 1, 1),
        (invited_id, 2, 0),
    ]
    assert participants[0]["invited_at"] is None
    assert participants[1]["invited_at"] is not None


def test_patient_and_doctor_lists_are_scoped_to_participation(
    task5_session,
) -> None:
    patient_one = seed_patient(task5_session)
    patient_two = seed_patient(task5_session)
    _, doctor_one = seed_doctor(task5_session)
    _, doctor_two = seed_doctor(task5_session)
    _, doctor_three = seed_doctor(task5_session)
    link_doctor_patient(task5_session, doctor_one, patient_one.patient_id)
    link_doctor_patient(task5_session, doctor_two, patient_two.patient_id)
    service = MdtConsultationService(task5_session)

    first = service.create(
        doctor_one,
        _request(patient_one.patient_id, [doctor_two]),
    )
    second = service.create(doctor_two, _request(patient_two.patient_id))

    patient_one_list = service.list_patient(
        patient_one.patient_id,
        page=1,
        page_size=20,
    )
    assert [item.id for item in patient_one_list.items] == [first.id]
    assert patient_one_list.total == 1

    doctor_two_list = service.list_doctor(doctor_two, page=1, page_size=20)
    assert {item.id for item in doctor_two_list.items} == {first.id, second.id}
    assert doctor_two_list.total == 2
    by_id = {item.id: item for item in doctor_two_list.items}
    assert isinstance(by_id[first.id], MdtConsultationInvitationRead)
    assert isinstance(by_id[second.id], MdtConsultationRead)

    doctor_three_list = service.list_doctor(doctor_three, page=1, page_size=20)
    assert doctor_three_list.items == []
    assert doctor_three_list.total == 0

    completed = service.list_patient(
        patient_one.patient_id,
        page=1,
        page_size=20,
        status=MdtConsultationStatus.completed,
    )
    assert completed.items == []
    assert completed.total == 0

    with pytest.raises(MdtConsultationNotFoundError):
        service.get_patient_detail(patient_two.patient_id, first.id)
    with pytest.raises(MdtConsultationNotFoundError):
        service.get_doctor_detail(doctor_three, first.id)

    # An invited doctor only receives the invitation summary before accepting.
    detail = service.get_doctor_detail(doctor_two, first.id)
    assert detail.id == first.id
    assert isinstance(detail, MdtConsultationInvitationRead)


def test_pending_invitation_is_limited_and_acceptance_restores_full_view(
    task5_session,
) -> None:
    patient = seed_patient(task5_session)
    _, initiator_id = seed_doctor(task5_session)
    _, invited_id = seed_doctor(task5_session)
    link_doctor_patient(task5_session, initiator_id, patient.patient_id)
    service = MdtConsultationService(task5_session)
    created = service.create(
        initiator_id,
        _request(patient.patient_id, [invited_id]),
    )

    invitation = service.get_doctor_detail(invited_id, created.id)
    assert isinstance(invitation, MdtConsultationInvitationRead)
    assert invitation.topic == created.topic
    assert invitation.invitation_doctor.id == initiator_id
    assert invitation.scheduled_at == created.scheduled_at
    assert invitation.invite_message == "请参与本次会诊"
    assert not hasattr(invitation, "patient")
    assert not hasattr(invitation, "doctors")

    task5_session.execute(
        text(
            "UPDATE mdt_consultation_doctor "
            "SET participation_status = 1, responded_at = CURRENT_TIMESTAMP "
            "WHERE consultation_id = :consultation_id AND doctor_id = :doctor_id"
        ),
        {"consultation_id": created.id, "doctor_id": invited_id},
    )
    task5_session.commit()

    full = service.get_doctor_detail(invited_id, created.id)
    assert isinstance(full, MdtConsultationRead)
    assert full.patient.id == patient.patient_id
    assert {doctor.id for doctor in full.doctors} == {
        initiator_id,
        invited_id,
    }


def test_declined_doctor_is_hidden_from_list_and_detail(task5_session) -> None:
    patient = seed_patient(task5_session)
    _, initiator_id = seed_doctor(task5_session)
    _, invited_id = seed_doctor(task5_session)
    link_doctor_patient(task5_session, initiator_id, patient.patient_id)
    service = MdtConsultationService(task5_session)
    created = service.create(
        initiator_id,
        _request(patient.patient_id, [invited_id]),
    )

    task5_session.execute(
        text(
            "UPDATE mdt_consultation_doctor "
            "SET participation_status = 2, decline_reason = '时间冲突' "
            "WHERE consultation_id = :consultation_id AND doctor_id = :doctor_id"
        ),
        {"consultation_id": created.id, "doctor_id": invited_id},
    )
    task5_session.commit()

    assert service.list_doctor(invited_id, page=1, page_size=20).total == 0
    with pytest.raises(MdtConsultationNotFoundError):
        service.get_doctor_detail(invited_id, created.id)


def test_create_rejects_missing_patient_unavailable_doctor_and_initiator_invite(
    task5_session,
    task5_session_factory,
) -> None:
    patient = seed_patient(task5_session)
    _, active_doctor = seed_doctor(task5_session)
    _, inactive_doctor = seed_doctor(task5_session, status=0)
    link_doctor_patient(task5_session, active_doctor, patient.patient_id)
    service = MdtConsultationService(task5_session)

    with pytest.raises(MdtPatientNotFoundError):
        service.create(active_doctor, _request(999999))

    with pytest.raises(MdtParticipantInvalidError):
        service.create(active_doctor, _request(patient.patient_id, [active_doctor]))

    with pytest.raises(MdtParticipantInvalidError):
        service.create(
            active_doctor,
            _request(patient.patient_id, [inactive_doctor]),
        )

    with task5_session_factory() as session:
        assert session.execute(
            text("SELECT COUNT(*) FROM mdt_consultation")
        ).scalar_one() == 0


@pytest.mark.parametrize("relation_status", [None, "pending", "rejected", "cancelled"])
def test_create_requires_an_accepted_doctor_patient_relation(
    task5_session,
    relation_status: str | None,
) -> None:
    patient = seed_patient(task5_session)
    _, doctor_id = seed_doctor(task5_session)
    if relation_status is not None:
        link_doctor_patient(
            task5_session,
            doctor_id,
            patient.patient_id,
            status=relation_status,
        )

    with pytest.raises(MdtPatientNotFoundError):
        MdtConsultationService(task5_session).create(
            doctor_id,
            _request(patient.patient_id),
        )

    assert task5_session.execute(
        text("SELECT COUNT(*) FROM mdt_consultation")
    ).scalar_one() == 0


def test_pending_doctor_status_filter_never_changes_invitation_visibility(
    task5_session,
) -> None:
    patient = seed_patient(task5_session)
    _, initiator_id = seed_doctor(task5_session)
    _, invited_id = seed_doctor(task5_session)
    link_doctor_patient(task5_session, initiator_id, patient.patient_id)
    service = MdtConsultationService(task5_session)

    first = service.create(
        initiator_id,
        _request(patient.patient_id, [invited_id]),
    )
    second = service.create(
        initiator_id,
        _request(patient.patient_id, [invited_id]),
    )
    task5_session.execute(
        text("UPDATE mdt_consultation SET status = 2 WHERE id = :id"),
        {"id": second.id},
    )
    task5_session.commit()

    for status in (
        None,
        MdtConsultationStatus.scheduled,
        MdtConsultationStatus.in_progress,
        MdtConsultationStatus.completed,
        MdtConsultationStatus.cancelled,
    ):
        result = service.list_doctor(
            invited_id,
            page=1,
            page_size=20,
            status=status,
        )
        assert result.total == 2
        assert {item.id for item in result.items} == {first.id, second.id}
        assert all(
            isinstance(item, MdtConsultationInvitationRead)
            for item in result.items
        )


def test_accepted_doctor_and_patient_status_filters_still_apply(
    task5_session,
) -> None:
    patient = seed_patient(task5_session)
    _, doctor_id = seed_doctor(task5_session)
    link_doctor_patient(task5_session, doctor_id, patient.patient_id)
    service = MdtConsultationService(task5_session)

    scheduled = service.create(doctor_id, _request(patient.patient_id))
    completed = service.create(doctor_id, _request(patient.patient_id))
    task5_session.execute(
        text("UPDATE mdt_consultation SET status = 2 WHERE id = :id"),
        {"id": completed.id},
    )
    task5_session.commit()

    doctor_scheduled = service.list_doctor(
        doctor_id,
        page=1,
        page_size=20,
        status=MdtConsultationStatus.scheduled,
    )
    assert [item.id for item in doctor_scheduled.items] == [scheduled.id]

    doctor_completed = service.list_doctor(
        doctor_id,
        page=1,
        page_size=20,
        status=MdtConsultationStatus.completed,
    )
    assert [item.id for item in doctor_completed.items] == [completed.id]

    patient_scheduled = service.list_patient(
        patient.patient_id,
        page=1,
        page_size=20,
        status=MdtConsultationStatus.scheduled,
    )
    assert [item.id for item in patient_scheduled.items] == [scheduled.id]

    patient_completed = service.list_patient(
        patient.patient_id,
        page=1,
        page_size=20,
        status=MdtConsultationStatus.completed,
    )
    assert [item.id for item in patient_completed.items] == [completed.id]
