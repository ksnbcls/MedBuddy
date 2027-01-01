"""Shared helpers for MDT stage 3A service and API tests."""

from __future__ import annotations

from sqlalchemy import text

from app.ai.llm import LLMResponse
from app.schemas.enums import MdtPatientParticipation
from app.schemas.mdt import (
    MdtConsultationCreateRequest,
    MdtDoctorDeclineRequest,
)
from app.schemas.mdt_collaboration import MdtSpecialistAnalysisOutput
from app.services.mdt_consultation_service import MdtConsultationService
from mdt_support import (
    create_payload,
    link_doctor_patient,
    seed_doctor,
    seed_patient,
)


def create_consultation_request(
    patient_id: int,
    doctor_ids: list[int],
    **overrides,
) -> MdtConsultationCreateRequest:
    return MdtConsultationCreateRequest.model_validate(
        create_payload(patient_id, doctor_ids=doctor_ids, **overrides)
    )


def setup_completed_consultation(
    session,
    *,
    initiator_specialties: list[str] | None,
    invited_specialties: list[list[str] | None],
    accepted_indices: tuple[int, ...] = (0,),
    declined_indices: tuple[int, ...] = (),
    absent_indices: tuple[int, ...] = (),
    fee_type: str = "paid",
    fee_amount: str = "88.00",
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
        create_consultation_request(
            patient.patient_id,
            invited_ids,
            feeType=fee_type,
            feeAmount=fee_amount,
        ),
    )
    for index in accepted_indices:
        service.accept_doctor_invitation(invited_ids[index], created.id)
    for index in declined_indices:
        service.decline_doctor_invitation(
            invited_ids[index],
            created.id,
            MdtDoctorDeclineRequest(reason="3A 测试拒绝"),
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


def specialist_output(
    agent_name: str,
    specialty: str,
    *,
    opinion: str = "初始专业意见",
) -> MdtSpecialistAnalysisOutput:
    return MdtSpecialistAnalysisOutput(
        agent_name=agent_name,
        specialty=specialty,
        initial_opinion=opinion,
        evidence=["会诊主题与患者主诉"],
        uncertainty=["缺少部分检查结果"],
        risk_points=["需要关注专科风险"],
        suggested_discussion_targets=[],
        questions_for_discussion=["请相关专科补充意见"],
    )


def specialist_output_response(
    agent_name: str,
    specialty: str,
    *,
    opinion: str = "初始专业意见",
) -> LLMResponse:
    return LLMResponse(
        content=specialist_output(
            agent_name,
            specialty,
            opinion=opinion,
        ).model_dump_json(by_alias=True)
    )
