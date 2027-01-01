"""Stage 3A MDT independent analysis orchestration tests."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import text

from app.ai.fake_llm import FakeLLM
from app.ai.llm import LLMError, LLMResponse
from app.models.mdt import MdtConsultation, MdtFinalOpinion
from app.schemas.enums import (
    MdtMessageReviewStatus,
    MdtMessageSenderType,
    MdtMessageVisibility,
)
from app.schemas.mdt_collaboration import (
    MdtAgentAnalysisStatus,
    MdtIndependentAnalysisStatus,
)
from app.services.mdt_collaboration_background import (
    run_mdt_collaboration_background,
)
from app.services.mdt_collaboration_service import MdtCollaborationService
from app.services.mdt_message_service import MdtMessageService
from app.services.mdt_team_service import MdtTeamService
from app.services.patient_clinical_context_service import (
    PatientClinicalContextService,
)
from mdt_phase3_support import (
    setup_completed_consultation,
    specialist_output_response,
)


def _setup_two_specialties(session):
    return setup_completed_consultation(
        session,
        initiator_specialties=["心血管内科"],
        invited_specialties=[["呼吸内科"]],
    )


def test_independent_analysis_success_persists_results_and_internal_messages(
    task5_session,
) -> None:
    patient, initiator_id, invited, created = _setup_two_specialties(
        task5_session
    )
    fake = FakeLLM(
        [
            specialist_output_response(
                "mdt_cardiology_agent",
                "cardiology",
                opinion="CARDIO-UNIQUE-OPINION",
            ),
            specialist_output_response(
                "mdt_respiratory_agent",
                "respiratory",
                opinion="RESPIRATORY-UNIQUE-OPINION",
            ),
        ]
    )
    service = MdtCollaborationService(task5_session, fake)
    content = service.run_independent_analysis(created.id)

    assert content is not None
    assert content.analysis.status == MdtIndependentAnalysisStatus.completed
    assert content.analysis.waiting_for == "3B"
    assert content.analysis.failed_agents == []
    assert content.analysis.retryable is False

    assert len(content.analysis.agents) == 2
    assert all(
        item.status == MdtAgentAnalysisStatus.completed
        for item in content.analysis.agents
    )
    assert len(fake.requests) == 2
    assert "CARDIO-UNIQUE-OPINION" not in (
        fake.requests[1].messages[1].content
    )

    consultation = task5_session.get(MdtConsultation, created.id)
    assert consultation is not None
    assert consultation.status == 2
    assert consultation.stage == 2
    assert consultation.collaboration_status == 2
    assert consultation.collaboration_status != 3
    assert consultation.ai_step == 2
    assert consultation.ai_round == 0

    messages = MdtMessageService(task5_session)
    doctor_history = messages.list_doctor_messages(
        initiator_id,
        created.id,
        page=1,
        page_size=20,
    )
    assert doctor_history.total == 2
    assert all(
        item.visibility_type == MdtMessageVisibility.internal
        for item in doctor_history.items
    )
    assert all(
        item.review_status == MdtMessageReviewStatus.not_required
        for item in doctor_history.items
    )
    assert all(
        item.sender_type == MdtMessageSenderType.ai_specialist
        for item in doctor_history.items
    )
    patient_history = messages.list_patient_messages(
        patient.patient_id,
        created.id,
        page=1,
        page_size=20,
    )
    assert patient_history.total == 0
    assert patient_history.items == []

    final_count = task5_session.execute(
        text("SELECT COUNT(*) FROM mdt_final_opinion WHERE consultation_id = :id"),
        {"id": created.id},
    ).scalar_one()
    assert final_count == 0
    assert invited[0][1] > 0

    repeated = service.run_independent_analysis(created.id)
    assert repeated is None
    assert len(fake.requests) == 2


def test_independent_analysis_failure_keeps_success_and_does_not_enter_review(
    task5_session,
) -> None:
    patient, initiator_id, _, created = _setup_two_specialties(task5_session)
    fake = FakeLLM(
        [
            specialist_output_response(
                "mdt_cardiology_agent",
                "cardiology",
                opinion="CARDIO-SUCCESS",
            ),
            LLMError("simulated specialist timeout"),
        ]
    )
    service = MdtCollaborationService(task5_session, fake)
    content = service.run_independent_analysis(created.id)

    assert content is not None
    assert content.analysis.status == MdtIndependentAnalysisStatus.failed
    assert content.analysis.waiting_for is None
    assert content.analysis.retryable is True
    assert content.analysis.error_code == "agent_failures"
    assert content.analysis.failed_agents == ["mdt_respiratory_agent"]
    statuses = {
        item.agent_name: item.status for item in content.analysis.agents
    }
    assert statuses == {
        "mdt_cardiology_agent": MdtAgentAnalysisStatus.completed,
        "mdt_respiratory_agent": MdtAgentAnalysisStatus.failed,
    }
    assert any(
        item.error and "simulated specialist timeout" in item.error
        for item in content.analysis.agents
    )

    messages = MdtMessageService(task5_session)
    doctor_history = messages.list_doctor_messages(
        initiator_id,
        created.id,
        page=1,
        page_size=20,
    )
    assert doctor_history.total == 1
    patient_history = messages.list_patient_messages(
        patient.patient_id,
        created.id,
        page=1,
        page_size=20,
    )
    assert patient_history.total == 0

    consultation = task5_session.get(MdtConsultation, created.id)
    assert consultation is not None
    assert consultation.status == 2
    assert consultation.collaboration_status == 2
    assert consultation.collaboration_status != 3
    assert consultation.ai_step == 2

    final_count = task5_session.execute(
        text("SELECT COUNT(*) FROM mdt_final_opinion WHERE consultation_id = :id"),
        {"id": created.id},
    ).scalar_one()
    assert final_count == 0

    assert service.run_independent_analysis(created.id) is None
    assert len(fake.requests) == 2


def test_independent_analysis_schema_failure_is_not_accepted(
    task5_session,
) -> None:
    patient, initiator_id, _, created = _setup_two_specialties(task5_session)
    fake = FakeLLM(
        [
            specialist_output_response(
                "mdt_cardiology_agent",
                "cardiology",
            ),
            LLMResponse(
                content='{"agentName":"mdt_cardiology_agent"}'
            ),
        ]
    )
    content = MdtCollaborationService(
        task5_session,
        fake,
    ).run_independent_analysis(created.id)

    assert content is not None
    assert content.analysis.status == MdtIndependentAnalysisStatus.failed
    assert content.analysis.failed_agents == ["mdt_respiratory_agent"]
    failed = next(
        item
        for item in content.analysis.agents
        if item.agent_name == "mdt_respiratory_agent"
    )
    assert failed.status == MdtAgentAnalysisStatus.failed
    assert failed.output is None
    assert failed.error is not None
    assert "ValidationError" in failed.error or "validation" in failed.error
    assert patient.patient_id > 0
    assert initiator_id > 0


def test_independent_analysis_rejects_llm_created_identity(
    task5_session,
) -> None:
    patient, _, _, created = _setup_two_specialties(task5_session)
    fake = FakeLLM(
        [
            specialist_output_response(
                "mdt_cardiology_agent",
                "cardiology",
            ),
            specialist_output_response(
                "mdt_skin_agent",
                "dermatology",
            ),
        ]
    )
    content = MdtCollaborationService(
        task5_session,
        fake,
    ).run_independent_analysis(created.id)

    assert content is not None
    assert content.analysis.status == MdtIndependentAnalysisStatus.failed
    assert content.analysis.failed_agents == ["mdt_respiratory_agent"]
    failed = next(
        item
        for item in content.analysis.agents
        if item.agent_name == "mdt_respiratory_agent"
    )
    assert failed.status == MdtAgentAnalysisStatus.failed
    assert "identity" in (failed.error or "").lower() or (
        "specialist output" in (failed.error or "")
    )
    assert patient.patient_id > 0


def test_independent_analysis_no_team_is_explicit_failure(
    task5_session,
) -> None:
    patient, initiator_id, invited, created = setup_completed_consultation(
        task5_session,
        initiator_specialties=["未知专业"],
        invited_specialties=[["另一未知专业"]],
    )
    fake = FakeLLM()
    content = MdtCollaborationService(
        task5_session,
        fake,
    ).run_independent_analysis(created.id)

    assert content is not None
    assert content.analysis.status == MdtIndependentAnalysisStatus.failed
    assert content.analysis.error_code == "no_specialist_team"
    assert content.analysis.retryable is False
    assert content.analysis.waiting_for is None
    assert content.analysis.agents == []
    assert content.team.agents == []
    assert len(content.team.unresolved_specialties) == 2
    assert len(fake.requests) == 0
    consultation = task5_session.get(MdtConsultation, created.id)
    assert consultation is not None
    assert consultation.status == 2
    assert consultation.collaboration_status == 2
    assert consultation.collaboration_status != 3
    assert consultation.ai_step == 1
    assert patient.patient_id > 0
    assert initiator_id > 0
    assert invited[0][1] > 0


def test_independent_analysis_does_not_overwrite_confirmed_final_opinion(
    task5_session,
) -> None:
    patient, initiator_id, _, created = _setup_two_specialties(task5_session)
    now = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
    original_content = {"caseSummary": "original-ai", "risks": ["r1"]}
    original_review = {"caseSummary": "doctor-reviewed", "risks": ["r2"]}
    final = MdtFinalOpinion(
        consultation_id=created.id,
        version=1,
        status=2,
        content=original_content,
        review_content=original_review,
        reviewed_by=initiator_id,
        reviewed_at=now,
        confirmed_by=initiator_id,
        confirmed_at=now,
    )
    task5_session.add(final)
    task5_session.commit()
    final_id = final.id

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
    content = MdtCollaborationService(
        task5_session,
        fake,
    ).run_independent_analysis(created.id)
    assert content is not None
    assert content.analysis.status == MdtIndependentAnalysisStatus.completed
    task5_session.expire_all()
    stored = task5_session.get(MdtFinalOpinion, final_id)
    assert stored is not None
    assert stored.status == 2
    assert stored.content == original_content
    assert stored.review_content == original_review
    assert stored.confirmed_by == initiator_id
    assert stored.confirmed_at == now
    assert patient.patient_id > 0


def test_specialist_contexts_are_independent_and_do_not_include_other_outputs(
    task5_session,
) -> None:
    patient, _, _, created = _setup_two_specialties(task5_session)
    team = MdtTeamService(task5_session).get_or_create_team(created.id)
    consultation = task5_session.get(MdtConsultation, created.id)
    assert consultation is not None
    patient_context = PatientClinicalContextService(
        task5_session
    ).load(patient.patient_id)
    service = MdtCollaborationService(task5_session, FakeLLM())
    run_id = uuid4()
    first_context = service._build_run_context(
        consultation=consultation,
        patient_context=patient_context,
        run_id=run_id,
    )
    second_context = service._build_run_context(
        consultation=consultation,
        patient_context=patient_context,
        run_id=run_id,
    )
    first_payload = service._build_specialist_payload(
        consultation=consultation,
        member=team.agents[0],
        team=team,
        patient_context=patient_context,
        public_messages=[],
        round=0,
    )
    second_payload = service._build_specialist_payload(
        consultation=consultation,
        member=team.agents[1],
        team=team,
        patient_context=patient_context,
        public_messages=[],
        round=0,
    )

    assert first_context is not second_context
    assert first_context.messages is not second_context.messages
    assert first_context.state is not second_context.state
    assert first_context.patient_context is not second_context.patient_context
    assert first_payload is not second_payload
    assert first_payload.team is not second_payload.team
    assert first_payload.patient_context is not second_payload.patient_context
    assert first_payload.analysis_scope == "independent"
    assert second_payload.analysis_scope == "independent"
    assert not hasattr(first_payload, "other_agent_outputs")
    assert not hasattr(second_payload, "other_agent_outputs")


def test_background_runner_uses_a_fresh_session(
    task5_session,
    task5_session_factory,
) -> None:
    _, initiator_id, _, created = _setup_two_specialties(task5_session)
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
    created_sessions = []

    def factory():
        session = task5_session_factory()
        created_sessions.append(session)
        return session

    run_mdt_collaboration_background(
        created.id,
        task5_session.get_bind(),
        llm_client=fake,
        session_factory=factory,
    )

    assert len(created_sessions) == 1
    assert created_sessions[0] is not task5_session
    with task5_session_factory() as session:
        consultation = session.get(MdtConsultation, created.id)
        assert consultation is not None
        assert consultation.collaboration_status == 2
        assert consultation.ai_step == 2
        messages = MdtMessageService(session).list_doctor_messages(
            initiator_id,
            created.id,
            page=1,
            page_size=20,
        )
        assert messages.total == 2
