"""Stage 3A fixed MDT specialty team construction tests."""

from __future__ import annotations

import json
from uuid import uuid4

from sqlalchemy import text

from app.schemas.enums import MdtPatientParticipation
from app.schemas.mdt import (
    MdtConsultationCreateRequest,
    MdtDoctorDeclineRequest,
)
from app.schemas.mdt_collaboration import (
    MdtIndependentAnalysisContent,
    MdtTeamSourceType,
)
from app.services.mdt_consultation_service import MdtConsultationService
from app.services.mdt_team_service import MdtTeamService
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


def _seed_primary_department(
    session,
    doctor_id: int,
    department_name: str,
) -> None:
    code = uuid4().hex[:10].upper()
    org_id = session.execute(
        text(
            "INSERT INTO organization "
            "(organization_code, organization_name, organization_type, status) "
            "VALUES (:code, :name, 'hospital', 1)"
        ),
        {"code": f"ORG-{code}", "name": f"测试机构 {code}"},
    ).lastrowid
    dept_id = session.execute(
        text(
            "INSERT INTO department "
            "(organization_id, dept_code, dept_name, status) "
            "VALUES (:organization_id, :code, :name, 1)"
        ),
        {
            "organization_id": org_id,
            "code": f"DEPT-{code}",
            "name": department_name,
        },
    ).lastrowid
    session.execute(
        text(
            "INSERT INTO doctor_affiliation "
            "(doctor_id, organization_id, department_id, is_primary, status) "
            "VALUES (:doctor_id, :organization_id, :department_id, 1, 1)"
        ),
        {
            "doctor_id": doctor_id,
            "organization_id": org_id,
            "department_id": dept_id,
        },
    )
    session.commit()


def _setup_completed(
    session,
    *,
    initiator_specialties: list[str] | None,
    invited_specialties: list[list[str] | None],
    accepted_indices: tuple[int, ...] = (0,),
    declined_indices: tuple[int, ...] = (),
    absent_indices: tuple[int, ...] = (),
):
    patient = seed_patient(session)
    _, initiator_id = seed_doctor(
        session,
        specialties=initiator_specialties,
    )
    invited = [
        seed_doctor(session, specialties=specialties)
        for specialties in invited_specialties
    ]
    invited_ids = [doctor_id for _, doctor_id in invited]
    link_doctor_patient(session, initiator_id, patient.patient_id)
    service = MdtConsultationService(session)
    created = service.create(
        initiator_id,
        _request(patient.patient_id, invited_ids),
    )
    for index in accepted_indices:
        service.accept_doctor_invitation(invited_ids[index], created.id)
    for index in declined_indices:
        service.decline_doctor_invitation(
            invited_ids[index],
            created.id,
            MdtDoctorDeclineRequest(reason="专业团队测试拒绝"),
        )
    for index in absent_indices:
        session.execute(
            text(
                "UPDATE mdt_consultation_doctor "
                "SET participation_status = 5 "
                "WHERE consultation_id = :consultation_id "
                "AND doctor_id = :doctor_id"
            ),
            {
                "consultation_id": created.id,
                "doctor_id": invited_ids[index],
            },
        )
    session.commit()
    accepted_patient = service.accept_patient_invitation(
        patient.patient_id,
        created.id,
    )
    assert (
        accepted_patient.patient_participation
        == MdtPatientParticipation.accepted
    )
    service.start_consultation(initiator_id, created.id)
    service.complete_consultation(initiator_id, created.id)
    return patient, initiator_id, invited, created


def test_team_filters_participants_and_dedupes_specialties(task5_session) -> None:
    patient, initiator_id, invited, created = _setup_completed(
        task5_session,
        initiator_specialties=["高血压"],
        invited_specialties=[
            ["心内科"],
            ["消化内科"],
            ["皮肤科"],
            ["眼科"],
            ["心血管内科", "冠心病"],
        ],
        accepted_indices=(0, 4),
        declined_indices=(1,),
        absent_indices=(2,),
    )
    team = MdtTeamService(task5_session).get_or_create_team(created.id)

    assert [item.agent_name for item in team.agents] == [
        "mdt_cardiology_agent"
    ]
    agent = team.agents[0]
    assert agent.specialty_id == "cardiology"
    assert agent.specialty_name == "心血管内科"
    assert agent.specialty_source == "doctor_specialties"
    assert agent.source_doctor_ids == sorted(
        [initiator_id, invited[0][1], invited[4][1]]
    )
    expected_names = task5_session.execute(
        text(
            "SELECT real_name FROM doctor "
            "WHERE id IN (:initiator_id, :accepted_id, :same_specialty_id) "
            "ORDER BY id"
        ),
        {
            "initiator_id": initiator_id,
            "accepted_id": invited[0][1],
            "same_specialty_id": invited[4][1],
        },
    ).scalars().all()
    assert agent.source_doctor_names == expected_names
    assert {
        detail.doctor_id for detail in agent.source_details
    } == {initiator_id, invited[0][1], invited[4][1]}
    assert team.unresolved_specialties == []
    assert patient.patient_id > 0

    rows = task5_session.execute(
        text(
            "SELECT version, content FROM mdt_stage_summary "
            "WHERE consultation_id = :id ORDER BY version"
        ),
        {"id": created.id},
    ).mappings().all()
    assert len(rows) == 1
    content = MdtIndependentAnalysisContent.model_validate(
        json.loads(rows[0]["content"])
        if isinstance(rows[0]["content"], str)
        else rows[0]["content"]
    )
    assert content.kind == "mdt_independent_analysis"
    assert content.team.team_version == 1
    assert content.team.agents[0].agent_name == "mdt_cardiology_agent"


def test_team_alias_and_primary_department_fallback(task5_session) -> None:
    patient = seed_patient(task5_session)
    _, initiator_id = seed_doctor(task5_session, specialties=["冠心病"])
    _, invited_id = seed_doctor(task5_session, specialties=["心血管内科"])
    _, department_doctor_id = seed_doctor(
        task5_session,
        specialties=None,
    )
    _seed_primary_department(
        task5_session,
        department_doctor_id,
        "呼吸内科",
    )
    link_doctor_patient(task5_session, initiator_id, patient.patient_id)
    service = MdtConsultationService(task5_session)
    created = service.create(
        initiator_id,
        _request(
            patient.patient_id,
            [invited_id, department_doctor_id],
        ),
    )
    service.accept_doctor_invitation(invited_id, created.id)
    service.accept_doctor_invitation(department_doctor_id, created.id)
    service.accept_patient_invitation(patient.patient_id, created.id)
    service.start_consultation(initiator_id, created.id)
    service.complete_consultation(initiator_id, created.id)

    team = MdtTeamService(task5_session).get_or_create_team(created.id)
    by_specialty = {item.specialty_id: item for item in team.agents}
    assert set(by_specialty) == {"cardiology", "respiratory"}
    assert by_specialty["cardiology"].specialty_name == "心血管内科"
    assert by_specialty["cardiology"].specialty_source == "doctor_specialties"
    assert by_specialty["respiratory"].specialty_source == "primary_department"
    assert by_specialty["respiratory"].source_doctor_ids == [
        department_doctor_id
    ]
    assert by_specialty["respiratory"].source_details[0].source_type == (
        MdtTeamSourceType.primary_department
    )
    assert by_specialty["respiratory"].source_details[0].source_value == (
        "呼吸内科"
    )
    assert team.unresolved_specialties == []


def test_team_records_unresolved_and_reuses_saved_snapshot(
    task5_session,
) -> None:
    patient, initiator_id, invited, created = _setup_completed(
        task5_session,
        initiator_specialties=["未知专科"],
        invited_specialties=[["皮肤科"]],
    )
    service = MdtTeamService(task5_session)
    first = service.get_or_create_team(created.id)

    assert [item.specialty_id for item in first.agents] == ["dermatology"]
    assert any(
        item.doctor_id == initiator_id
        and item.reason == "unrecognized_specialty"
        and item.source_value == "未知专科"
        for item in first.unresolved_specialties
    )
    assert first.team_version == 1

    task5_session.execute(
        text("UPDATE doctor SET specialties = :specialties WHERE id = :id"),
        {
            "specialties": '["眼科"]',
            "id": initiator_id,
        },
    )
    task5_session.commit()
    second = service.get_or_create_team(created.id)

    assert second == first
    version_count = task5_session.execute(
        text(
            "SELECT COUNT(*) FROM mdt_stage_summary "
            "WHERE consultation_id = :id"
        ),
        {"id": created.id},
    ).scalar_one()
    assert version_count == 1
    assert patient.patient_id > 0
    assert invited[0][1] > 0


def test_team_with_no_resolved_specialties_is_explicit(task5_session) -> None:
    patient, initiator_id, invited, created = _setup_completed(
        task5_session,
        initiator_specialties=["未知专业甲"],
        invited_specialties=[["未知专业乙"]],
    )
    team = MdtTeamService(task5_session).get_or_create_team(created.id)

    assert team.agents == []
    assert {
        item.doctor_id for item in team.unresolved_specialties
    } == {initiator_id, invited[0][1]}
    assert all(
        item.reason == "unrecognized_specialty"
        for item in team.unresolved_specialties
    )
    assert patient.patient_id > 0
