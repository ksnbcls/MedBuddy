"""HTTP tests for stage 3A automatic MDT independent analysis triggering."""

from __future__ import annotations

from sqlalchemy import text

from app.ai.fake_llm import FakeLLM
from app.ai.llm import LLMError
from app.api.dependencies import get_mdt_background_runner
from app.main import app
from app.models.mdt import MdtConsultation
from app.schemas.mdt_collaboration import MdtIndependentAnalysisStatus
from app.services.mdt_collaboration_background import (
    run_mdt_collaboration_background,
)
from app.services.mdt_consultation_service import MdtConsultationService
from app.services.mdt_message_service import MdtMessageService
from app.services.mdt_team_service import MdtTeamService
from mdt_phase3_support import (
    create_consultation_request,
    specialist_output_response,
)
from mdt_support import (
    auth_headers,
    link_doctor_patient,
    seed_doctor,
    seed_patient,
)


def _setup_started(task5_session):
    patient = seed_patient(task5_session)
    initiator_account, initiator_id = seed_doctor(
        task5_session,
        specialties=["心血管内科"],
    )
    invited_account, invited_id = seed_doctor(
        task5_session,
        specialties=["呼吸内科"],
    )
    link_doctor_patient(task5_session, initiator_id, patient.patient_id)
    service = MdtConsultationService(task5_session)
    created = service.create(
        initiator_id,
        create_consultation_request(patient.patient_id, [invited_id]),
    )
    service.accept_doctor_invitation(invited_id, created.id)
    service.accept_patient_invitation(patient.patient_id, created.id)
    service.start_consultation(initiator_id, created.id)
    return (
        patient,
        initiator_account,
        invited_account,
        invited_id,
        created,
    )


def _override_runner(fake: FakeLLM, task5_session_factory) -> None:
    def runner(consultation_id: int, bind) -> None:
        run_mdt_collaboration_background(
            consultation_id,
            bind,
            llm_client=fake,
            session_factory=task5_session_factory,
        )

    app.dependency_overrides[get_mdt_background_runner] = lambda: runner


def test_complete_api_triggers_once_and_background_runs(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    (
        patient,
        initiator_account,
        _,
        _,
        created,
    ) = _setup_started(task5_session)
    fake = FakeLLM(
        [
            specialist_output_response(
                "mdt_cardiology_agent",
                "cardiology",
            ),
            specialist_output_response(
                "mdt_respiratory_agent",
                "respiratory",
            ),
        ]
    )
    _override_runner(fake, task5_session_factory)
    headers = auth_headers(task5_token_service, initiator_account)

    completed = task5_client.post(
        f"/api/doctor/mdt-consultations/{created.id}/complete",
        headers=headers,
    )
    assert completed.status_code == 200
    assert completed.json()["collaborationStatus"] == "pending"
    assert completed.json()["status"] == "completed"
    assert len(fake.requests) == 2

    with task5_session_factory() as session:
        consultation = session.get(MdtConsultation, created.id)
        assert consultation is not None
        assert consultation.status == 2
        assert consultation.collaboration_status == 2
        assert consultation.ai_step == 2
        loaded = MdtTeamService(session).load_stage_content(created.id)
        assert loaded is not None
        content = loaded[1]
        assert content.analysis.status == MdtIndependentAnalysisStatus.completed
        assert content.analysis.waiting_for == "3B"

    with task5_session_factory() as session:
        doctor_id = session.execute(
            text(
                "SELECT doctor_id FROM mdt_consultation_doctor "
                "WHERE consultation_id = :id AND role_type = 1"
            ),
            {"id": created.id},
        ).scalar_one()
        history = MdtMessageService(session).list_doctor_messages(
            doctor_id,
            created.id,
            page=1,
            page_size=20,
        )
        assert history.total == 2
        patient_history = MdtMessageService(session).list_patient_messages(
            patient.patient_id,
            created.id,
            page=1,
            page_size=20,
        )
        assert patient_history.total == 0

    duplicate = task5_client.post(
        f"/api/doctor/mdt-consultations/{created.id}/complete",
        headers=headers,
    )
    assert duplicate.status_code == 409
    assert len(fake.requests) == 2


def test_background_llm_failure_does_not_fail_completion(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    (
        _,
        initiator_account,
        _,
        _,
        created,
    ) = _setup_started(task5_session)
    fake = FakeLLM(
        [
            specialist_output_response(
                "mdt_cardiology_agent",
                "cardiology",
            ),
            LLMError("simulated background LLM failure"),
        ]
    )
    _override_runner(fake, task5_session_factory)
    headers = auth_headers(task5_token_service, initiator_account)

    completed = task5_client.post(
        f"/api/doctor/mdt-consultations/{created.id}/complete",
        headers=headers,
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert completed.json()["collaborationStatus"] == "pending"
    assert len(fake.requests) == 2

    with task5_session_factory() as session:
        consultation = session.get(MdtConsultation, created.id)
        assert consultation is not None
        assert consultation.status == 2
        assert consultation.collaboration_status == 2
        assert consultation.ai_step == 2
        loaded = MdtTeamService(session).load_stage_content(created.id)
        assert loaded is not None
        assert loaded[1].analysis.status == MdtIndependentAnalysisStatus.failed
        assert loaded[1].analysis.failed_agents == ["mdt_respiratory_agent"]
        final_count = session.execute(
            text(
                "SELECT COUNT(*) FROM mdt_final_opinion "
                "WHERE consultation_id = :id"
            ),
            {"id": created.id},
        ).scalar_one()
        assert final_count == 0
