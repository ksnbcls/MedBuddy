"""Deterministic tests for MDT stage 3B autonomous discussion orchestration."""

from __future__ import annotations

import threading
from datetime import UTC, datetime

from sqlalchemy import text

from app.ai.fake_llm import FakeLLM
from app.ai.llm import LLMError
from app.models.mdt import MdtConsultation, MdtFinalOpinion
from app.schemas.mdt_collaboration import (
    MdtDebateStatus,
    MdtIndependentAnalysisStatus,
)
from app.services.mdt_collaboration_background import (
    run_mdt_stage3_background,
)
from app.services.mdt_collaboration_service import MdtCollaborationService
from app.services.mdt_debate_service import MdtDebateService
from app.services.mdt_errors import (
    MdtConsultationConflictError,
    MdtConsultationStateError,
)
from app.services.mdt_message_service import MdtMessageService
from mdt_phase3b_support import (
    discussion_response,
    empty_target_selection_response,
    load_content,
    moderator_response,
    revision_response,
    setup_3a_completed,
    target_selection_response,
)
from mdt_phase3_support import (
    setup_completed_consultation,
    specialist_output_response,
)


def _setup_3a_four_agents(session):
    patient, initiator_id, invited, created = setup_completed_consultation(
        session,
        initiator_specialties=["心血管内科"],
        invited_specialties=[["皮肤科"], ["呼吸内科"], ["眼科"]],
        accepted_indices=(0, 1, 2),
    )
    fake = FakeLLM(
        [
            specialist_output_response(
                "mdt_cardiology_agent",
                "cardiology",
                opinion="CARDIO-INITIAL",
            ),
            specialist_output_response(
                "mdt_dermatology_agent",
                "dermatology",
                opinion="DERM-INITIAL",
            ),
            specialist_output_response(
                "mdt_ophthalmology_agent",
                "ophthalmology",
                opinion="OPHTH-INITIAL",
            ),
            specialist_output_response(
                "mdt_respiratory_agent",
                "respiratory",
                opinion="RESP-INITIAL",
            ),
        ]
    )
    content = MdtCollaborationService(
        session,
        fake,
    ).run_independent_analysis(created.id)
    assert content is not None
    assert content.analysis.status.value == "completed"
    return patient, initiator_id, invited, created, content


def _basic_debate_responses(initial_by_name):
    return [
        target_selection_response(
            "mdt_cardiology_agent",
            [
                (
                    "mdt_respiratory_agent",
                    "请说明呼吸专科对当前鉴别诊断的依据。",
                    "心血管专科认为呼吸系统风险可能影响治疗选择。",
                )
            ],
        ),
        target_selection_response(
            "mdt_respiratory_agent",
            [
                (
                    "mdt_cardiology_agent",
                    "请说明心血管专科对检查优先级的判断。",
                    "呼吸专科需要确认心血管风险是否会改变检查顺序。",
                )
            ],
        ),
        discussion_response(
            "mdt_respiratory_agent",
            text="RESP-RESPONSE",
            accepted=True,
            needs_revision=True,
        ),
        discussion_response(
            "mdt_cardiology_agent",
            text="CARDIO-RESPONSE",
            accepted=False,
        ),
        empty_target_selection_response("mdt_cardiology_agent"),
        empty_target_selection_response("mdt_respiratory_agent"),
        revision_response(
            "mdt_cardiology_agent",
            initial_by_name["mdt_cardiology_agent"],
            revised="CARDIO-REVISED",
            changed=True,
        ),
        revision_response(
            "mdt_respiratory_agent",
            initial_by_name["mdt_respiratory_agent"],
            revised="RESP-REVISED",
            changed=True,
        ),
        moderator_response(),
    ]


def test_3b_success_persists_debate_revisions_and_moderator(
    task5_session,
) -> None:
    patient, initiator_id, _, created, initial_content = setup_3a_completed(
        task5_session
    )
    before_analysis = initial_content.analysis.model_dump(by_alias=True)
    before_team = initial_content.team.model_dump(by_alias=True)
    initial_by_name = {
        entry.agent_name: entry.output.initial_opinion
        for entry in initial_content.analysis.agents
    }
    fake = FakeLLM(_basic_debate_responses(initial_by_name))
    debate = MdtDebateService(task5_session, fake).run_debate(created.id)

    assert debate is not None
    assert debate.status == MdtDebateStatus.completed
    assert debate.round == 2
    assert debate.max_rounds == 3
    assert debate.team_version == 1
    assert debate.failed_agents == []
    assert debate.termination_reason == "no_questions"
    assert len(debate.interactions) == 2
    assert len(debate.agent_revisions) == 2
    assert debate.moderator_summary is not None
    assert debate.moderator_summary.consensus
    assert debate.moderator_summary.disagreements
    assert debate.moderator_summary.minority_opinions
    assert not hasattr(debate.moderator_summary, "votes")
    assert debate.llm_calls == 9
    assert len(fake.requests) == 9

    after_row, after = load_content(task5_session, created.id)
    assert after.team.model_dump(by_alias=True) == before_team
    assert after.analysis.model_dump(by_alias=True) == before_analysis
    assert after.analysis.waiting_for == "3B"
    assert after.debate is not None
    assert after.debate.status == MdtDebateStatus.completed
    assert after.debate.moderator_summary is not None
    assert after.debate.moderator_summary.final_opinion_draft

    consultation = task5_session.get(MdtConsultation, created.id)
    assert consultation is not None
    assert consultation.collaboration_status == 3
    assert consultation.ai_step == 4
    assert consultation.stage == 4
    assert consultation.ai_round == 0

    final_count = task5_session.execute(
        text(
            "SELECT COUNT(*) FROM mdt_final_opinion "
            "WHERE consultation_id = :id"
        ),
        {"id": created.id},
    ).scalar_one()
    assert final_count == 0

    messages = MdtMessageService(task5_session)
    doctor_history = messages.list_doctor_messages(
        initiator_id,
        created.id,
        page=1,
        page_size=50,
    )
    assert doctor_history.total == 9
    patient_history = messages.list_patient_messages(
        patient.patient_id,
        created.id,
        page=1,
        page_size=50,
    )
    assert patient_history.total == 0
    patient_after = messages.list_patient_messages(
        patient.patient_id,
        created.id,
        page=1,
        page_size=50,
        after_sequence_no=0,
    )
    assert patient_after.total == 0
    assert patient_after.items == []

    repeated = MdtDebateService(task5_session, fake)
    try:
        repeated.run_debate(created.id)
    except MdtConsultationStateError:
        pass
    else:
        raise AssertionError("completed 3B must not run again")
    assert len(fake.requests) == 9


def test_3b_preconditions_reject_incomplete_failed_and_empty_team(
    task5_session,
) -> None:
    _, _, _, created = setup_completed_consultation(
        task5_session,
        initiator_specialties=["心血管内科"],
        invited_specialties=[["呼吸内科"]],
    )
    try:
        MdtDebateService(task5_session, FakeLLM()).run_debate(created.id)
    except MdtConsultationStateError:
        pass
    else:
        raise AssertionError("3B must reject consultations without 3A data")

    _, _, _, failed_created = setup_completed_consultation(
        task5_session,
        initiator_specialties=["心血管内科"],
        invited_specialties=[["呼吸内科"]],
    )
    failed_fake = FakeLLM(
        [
            specialist_output_response(
                "mdt_cardiology_agent",
                "cardiology",
            ),
            LLMError("3A agent failed"),
        ]
    )
    failed_content = MdtCollaborationService(
        task5_session,
        failed_fake,
    ).run_independent_analysis(failed_created.id)
    assert failed_content is not None
    assert failed_content.analysis.status == MdtIndependentAnalysisStatus.failed
    try:
        MdtDebateService(task5_session, FakeLLM()).run_debate(
            failed_created.id
        )
    except MdtConsultationStateError:
        pass
    else:
        raise AssertionError("3B must reject a failed 3A result")

    _, _, _, empty_created = setup_completed_consultation(
        task5_session,
        initiator_specialties=["未知专科甲"],
        invited_specialties=[["未知专科乙"]],
    )
    empty_3a = MdtCollaborationService(
        task5_session,
        FakeLLM(),
    ).run_independent_analysis(empty_created.id)
    assert empty_3a is not None
    assert empty_3a.team.agents == []
    try:
        MdtDebateService(task5_session, FakeLLM()).run_debate(
            empty_created.id
        )
    except MdtConsultationStateError:
        pass
    else:
        raise AssertionError("3B must reject an empty fixed team")


def test_3b_filters_invalid_self_dedupes_and_limits_distinct_targets(
    task5_session,
) -> None:
    _, _, _, created, initial_content = _setup_3a_four_agents(
        task5_session
    )
    initial_by_name = {
        entry.agent_name: entry.output.initial_opinion
        for entry in initial_content.analysis.agents
    }
    fake = FakeLLM(
        [
            target_selection_response(
                "mdt_cardiology_agent",
                [
                    ("mdt_nonexistent_agent", "NONEXISTENT", "invalid"),
                    ("mdt_cardiology_agent", "SELF", "invalid"),
                    ("mdt_dermatology_agent", "Q_D1", "R_D1"),
                    ("mdt_dermatology_agent", "Q_D2", "R_D2"),
                    ("mdt_respiratory_agent", "Q_R1", "R_R1"),
                    ("mdt_respiratory_agent", "Q_R2", "R_R2"),
                    ("mdt_ophthalmology_agent", "Q_O1", "R_O1"),
                ],
            ),
            empty_target_selection_response("mdt_dermatology_agent"),
            empty_target_selection_response("mdt_ophthalmology_agent"),
            empty_target_selection_response("mdt_respiratory_agent"),
            discussion_response("mdt_dermatology_agent", text="DERM-ANSWER"),
            discussion_response("mdt_respiratory_agent", text="RESP-ANSWER"),
            empty_target_selection_response("mdt_cardiology_agent"),
            empty_target_selection_response("mdt_dermatology_agent"),
            empty_target_selection_response("mdt_ophthalmology_agent"),
            empty_target_selection_response("mdt_respiratory_agent"),
            revision_response(
                "mdt_cardiology_agent",
                initial_by_name["mdt_cardiology_agent"],
            ),
            revision_response(
                "mdt_dermatology_agent",
                initial_by_name["mdt_dermatology_agent"],
            ),
            revision_response(
                "mdt_ophthalmology_agent",
                initial_by_name["mdt_ophthalmology_agent"],
            ),
            revision_response(
                "mdt_respiratory_agent",
                initial_by_name["mdt_respiratory_agent"],
            ),
            moderator_response(),
        ]
    )
    debate = MdtDebateService(task5_session, fake).run_debate(created.id)

    assert debate is not None
    assert debate.status == MdtDebateStatus.completed
    assert len(debate.interactions) == 2
    assert {
        interaction.source_agent for interaction in debate.interactions
    } == {"mdt_cardiology_agent"}
    assert {
        interaction.target_agent for interaction in debate.interactions
    } == {"mdt_dermatology_agent", "mdt_respiratory_agent"}
    assert {interaction.question for interaction in debate.interactions} == {
        "Q_D1",
        "Q_R1",
    }
    questions = {
        interaction.question for interaction in debate.interactions
    }
    assert "NONEXISTENT" not in questions
    assert "SELF" not in questions
    assert "Q_D2" not in questions
    assert "Q_R2" not in questions
    assert "Q_O1" not in questions
    assert len(fake.requests) == 15

    _, persisted = load_content(task5_session, created.id)
    assert persisted.debate is not None
    assert {
        interaction.question
        for interaction in persisted.debate.interactions
    } == {"Q_D1", "Q_R1"}


def test_3b_stops_at_three_rounds(task5_session) -> None:
    _, _, _, created, initial_content = setup_3a_completed(task5_session)
    initial_by_name = {
        entry.agent_name: entry.output.initial_opinion
        for entry in initial_content.analysis.agents
    }
    responses = []
    for _ in range(3):
        responses.extend(
            [
                target_selection_response(
                    "mdt_cardiology_agent",
                    [
                        (
                            "mdt_respiratory_agent",
                            "CARDIO-QUESTION",
                            "CARDIO-RATIONALE",
                        )
                    ],
                ),
                target_selection_response(
                    "mdt_respiratory_agent",
                    [
                        (
                            "mdt_cardiology_agent",
                            "RESP-QUESTION",
                            "RESP-RATIONALE",
                        )
                    ],
                ),
                discussion_response(
                    "mdt_respiratory_agent",
                    text="RESP-ANSWER",
                ),
                discussion_response(
                    "mdt_cardiology_agent",
                    text="CARDIO-ANSWER",
                ),
            ]
        )
    responses.extend(
        [
            revision_response(
                "mdt_cardiology_agent",
                initial_by_name["mdt_cardiology_agent"],
            ),
            revision_response(
                "mdt_respiratory_agent",
                initial_by_name["mdt_respiratory_agent"],
            ),
            moderator_response(),
        ]
    )
    fake = FakeLLM(responses)
    debate = MdtDebateService(task5_session, fake).run_debate(created.id)

    assert debate is not None
    assert debate.status == MdtDebateStatus.completed
    assert debate.round == 3
    assert debate.max_rounds == 3
    assert len(debate.interactions) == 6
    assert debate.termination_reason == "max_rounds"
    assert len(fake.requests) == 15


def test_3b_can_finish_early_when_no_question_is_proposed(
    task5_session,
) -> None:
    _, _, _, created, initial_content = setup_3a_completed(task5_session)
    initial_by_name = {
        entry.agent_name: entry.output.initial_opinion
        for entry in initial_content.analysis.agents
    }
    fake = FakeLLM(
        [
            empty_target_selection_response("mdt_cardiology_agent"),
            empty_target_selection_response("mdt_respiratory_agent"),
            revision_response(
                "mdt_cardiology_agent",
                initial_by_name["mdt_cardiology_agent"],
            ),
            revision_response(
                "mdt_respiratory_agent",
                initial_by_name["mdt_respiratory_agent"],
            ),
            moderator_response(),
        ]
    )
    debate = MdtDebateService(task5_session, fake).run_debate(created.id)

    assert debate is not None
    assert debate.status == MdtDebateStatus.completed
    assert debate.round == 1
    assert debate.interactions == []
    assert debate.termination_reason == "no_questions"
    assert debate.moderator_summary is not None
    assert len(fake.requests) == 5


def test_3b_single_agent_failure_keeps_success_but_does_not_complete(
    task5_session,
) -> None:
    patient, initiator_id, _, created, initial_content = setup_3a_completed(
        task5_session
    )
    before_analysis = initial_content.analysis.model_dump(by_alias=True)
    fake = FakeLLM(
        [
            target_selection_response(
                "mdt_cardiology_agent",
                [
                    (
                        "mdt_respiratory_agent",
                        "CARDIO-QUESTION",
                        "CARDIO-RATIONALE",
                    )
                ],
            ),
            LLMError("3B target selection failed"),
            discussion_response(
                "mdt_respiratory_agent",
                text="RESP-ANSWER-BEFORE-FAILURE",
            ),
        ]
    )
    debate = MdtDebateService(task5_session, fake).run_debate(created.id)

    assert debate is not None
    assert debate.status == MdtDebateStatus.failed
    assert debate.moderator_summary is None
    assert debate.agent_revisions == []
    assert len(debate.interactions) == 1
    assert debate.interactions[0].response is not None
    assert any(
        failure.agent_name == "mdt_respiratory_agent"
        and failure.phase == "target_selection"
        for failure in debate.failed_agents
    )
    assert debate.error_code == "agent_failures"
    assert len(fake.requests) == 3

    _, after = load_content(task5_session, created.id)
    assert after.analysis.model_dump(by_alias=True) == before_analysis
    consultation = task5_session.get(MdtConsultation, created.id)
    assert consultation is not None
    assert consultation.collaboration_status == 2
    assert consultation.ai_step == 2
    assert consultation.stage == 2

    final_count = task5_session.execute(
        text(
            "SELECT COUNT(*) FROM mdt_final_opinion "
            "WHERE consultation_id = :id"
        ),
        {"id": created.id},
    ).scalar_one()
    assert final_count == 0
    messages = MdtMessageService(task5_session)
    assert messages.list_doctor_messages(
        initiator_id,
        created.id,
        page=1,
        page_size=50,
    ).total == 4
    assert messages.list_patient_messages(
        patient.patient_id,
        created.id,
        page=1,
        page_size=50,
    ).total == 0

    try:
        MdtDebateService(task5_session, fake).run_debate(created.id)
    except MdtConsultationConflictError:
        pass
    else:
        raise AssertionError("failed 3B must not silently restart")
    assert len(fake.requests) == 3


def test_3b_target_response_failure_preserves_question_but_not_success(
    task5_session,
) -> None:
    patient, initiator_id, _, created, initial_content = setup_3a_completed(
        task5_session
    )
    before_analysis = initial_content.analysis.model_dump(by_alias=True)
    fake = FakeLLM(
        [
            target_selection_response(
                "mdt_cardiology_agent",
                [
                    (
                        "mdt_respiratory_agent",
                        "CARDIO-QUESTION",
                        "CARDIO-RATIONALE",
                    )
                ],
            ),
            empty_target_selection_response("mdt_respiratory_agent"),
            LLMError("3B response failed"),
        ]
    )
    debate = MdtDebateService(task5_session, fake).run_debate(created.id)

    assert debate is not None
    assert debate.status == MdtDebateStatus.failed
    assert debate.moderator_summary is None
    assert debate.agent_revisions == []
    assert len(debate.interactions) == 1
    interaction = debate.interactions[0]
    assert interaction.source_agent == "mdt_cardiology_agent"
    assert interaction.target_agent == "mdt_respiratory_agent"
    assert interaction.response is None
    assert interaction.error is not None
    assert any(
        failure.agent_name == "mdt_respiratory_agent"
        and failure.phase == "response"
        for failure in debate.failed_agents
    )
    _, after = load_content(task5_session, created.id)
    assert after.analysis.model_dump(by_alias=True) == before_analysis
    messages = MdtMessageService(task5_session)
    assert messages.list_doctor_messages(
        initiator_id,
        created.id,
        page=1,
        page_size=50,
    ).total == 3
    assert messages.list_patient_messages(
        patient.patient_id,
        created.id,
        page=1,
        page_size=50,
    ).total == 0


def test_3b_does_not_rebuild_3a_team_after_doctor_specialties_change(
    task5_session,
) -> None:
    _, initiator_id, invited, created, initial_content = setup_3a_completed(
        task5_session
    )
    before_team = initial_content.team.model_dump(by_alias=True)
    task5_session.execute(
        text("UPDATE doctor SET specialties = :specialties WHERE id = :id"),
        {"specialties": '["皮肤科"]', "id": initiator_id},
    )
    task5_session.execute(
        text("UPDATE doctor SET specialties = :specialties WHERE id = :id"),
        {"specialties": '["眼科"]', "id": invited[0][1]},
    )
    task5_session.commit()
    initial_by_name = {
        entry.agent_name: entry.output.initial_opinion
        for entry in initial_content.analysis.agents
    }
    fake = FakeLLM(_basic_debate_responses(initial_by_name))
    debate = MdtDebateService(task5_session, fake).run_debate(created.id)
    assert debate is not None
    assert debate.status == MdtDebateStatus.completed
    _, after = load_content(task5_session, created.id)
    assert after.team.model_dump(by_alias=True) == before_team
    assert {agent.agent_name for agent in after.team.agents} == {
        "mdt_cardiology_agent",
        "mdt_respiratory_agent",
    }


def test_3b_prepare_pending_then_claim_runs(task5_session) -> None:
    _, _, _, created, initial_content = setup_3a_completed(task5_session)
    pending = MdtDebateService(
        task5_session,
        FakeLLM(),
    ).prepare_pending(created.id)
    assert pending.status == MdtDebateStatus.pending
    assert pending.round == 0
    assert pending.max_rounds == 3
    assert pending.started_at is None
    assert pending.interactions == []
    assert pending.moderator_summary is None
    consultation = task5_session.get(MdtConsultation, created.id)
    assert consultation is not None
    assert consultation.collaboration_status == 2
    assert consultation.ai_step == 2
    assert consultation.stage == 2

    initial_by_name = {
        entry.agent_name: entry.output.initial_opinion
        for entry in initial_content.analysis.agents
    }
    fake = FakeLLM(_basic_debate_responses(initial_by_name))
    debate = MdtDebateService(task5_session, fake).run_debate(created.id)
    assert debate is not None
    assert debate.status == MdtDebateStatus.completed
    assert len(fake.requests) == 9


def test_3b_moderator_failure_does_not_publish_a_summary(
    task5_session,
) -> None:
    _, _, _, created, initial_content = setup_3a_completed(task5_session)
    initial_by_name = {
        entry.agent_name: entry.output.initial_opinion
        for entry in initial_content.analysis.agents
    }
    fake = FakeLLM(
        [
            empty_target_selection_response("mdt_cardiology_agent"),
            empty_target_selection_response("mdt_respiratory_agent"),
            revision_response(
                "mdt_cardiology_agent",
                initial_by_name["mdt_cardiology_agent"],
            ),
            revision_response(
                "mdt_respiratory_agent",
                initial_by_name["mdt_respiratory_agent"],
            ),
            LLMError("Moderator failed"),
        ]
    )
    debate = MdtDebateService(task5_session, fake).run_debate(created.id)

    assert debate is not None
    assert debate.status == MdtDebateStatus.failed
    assert debate.moderator_summary is None
    assert len(debate.agent_revisions) == 2
    assert any(
        failure.agent_name == "mdt_moderator_agent"
        and failure.phase == "moderator"
        for failure in debate.failed_agents
    )
    consultation = task5_session.get(MdtConsultation, created.id)
    assert consultation is not None
    assert consultation.collaboration_status == 2
    assert consultation.ai_step == 2
    assert consultation.stage == 2


def test_3b_does_not_overwrite_existing_final_opinion(
    task5_session,
) -> None:
    _, initiator_id, _, created, initial_content = setup_3a_completed(
        task5_session
    )
    now = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
    original_content = {"caseSummary": "original-ai", "risks": ["r1"]}
    original_review = {"caseSummary": "doctor-confirmed", "risks": ["r2"]}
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
    initial_by_name = {
        entry.agent_name: entry.output.initial_opinion
        for entry in initial_content.analysis.agents
    }
    fake = FakeLLM(_basic_debate_responses(initial_by_name))
    debate = MdtDebateService(task5_session, fake).run_debate(created.id)
    assert debate is not None
    assert debate.status == MdtDebateStatus.completed
    task5_session.expire_all()
    stored = task5_session.get(MdtFinalOpinion, final_id)
    assert stored is not None
    assert stored.status == 2
    assert stored.content == original_content
    assert stored.review_content == original_review
    assert stored.confirmed_by == initiator_id
    assert stored.confirmed_at == now


def test_stage3_background_continues_successful_3a_into_3b(
    task5_session,
    task5_session_factory,
) -> None:
    _, _, _, created = setup_completed_consultation(
        task5_session,
        initiator_specialties=["心血管内科"],
        invited_specialties=[["呼吸内科"]],
    )
    fake = FakeLLM(
        [
            specialist_output_response(
                "mdt_cardiology_agent",
                "cardiology",
                opinion="CARDIO-INITIAL",
            ),
            specialist_output_response(
                "mdt_respiratory_agent",
                "respiratory",
                opinion="RESPIRATORY-INITIAL",
            ),
            *_basic_debate_responses(
                {
                    "mdt_cardiology_agent": "CARDIO-INITIAL",
                    "mdt_respiratory_agent": "RESPIRATORY-INITIAL",
                }
            ),
        ]
    )
    run_mdt_stage3_background(
        created.id,
        task5_session.get_bind(),
        llm_client=fake,
        session_factory=task5_session_factory,
    )

    with task5_session_factory() as session:
        consultation = session.get(MdtConsultation, created.id)
        assert consultation is not None
        assert consultation.collaboration_status == 3
        assert consultation.ai_step == 4
        assert consultation.stage == 4
        _, content = load_content(session, created.id)
        assert content.analysis.status.value == "completed"
        assert content.analysis.waiting_for == "3B"
        assert content.debate is not None
        assert content.debate.status == MdtDebateStatus.completed
        assert content.debate.moderator_summary is not None
    assert len(fake.requests) == 11
    # Re-entering the lightweight stage-3 runner after 3B completion must not
    # duplicate the debate or its messages.
    run_mdt_stage3_background(
        created.id,
        task5_session.get_bind(),
        llm_client=fake,
        session_factory=task5_session_factory,
    )
    assert len(fake.requests) == 11
    with task5_session_factory() as session:
        _, content = load_content(session, created.id)
        assert content.debate is not None
        assert content.debate.status == MdtDebateStatus.completed
        assert len(content.debate.interactions) == 2


def test_stage3_background_does_not_start_3b_after_failed_3a(
    task5_session,
    task5_session_factory,
) -> None:
    _, _, _, created = setup_completed_consultation(
        task5_session,
        initiator_specialties=["心血管内科"],
        invited_specialties=[["呼吸内科"]],
    )
    fake = FakeLLM(
        [
            specialist_output_response(
                "mdt_cardiology_agent",
                "cardiology",
            ),
            LLMError("3A specialist failed"),
        ]
    )
    run_mdt_stage3_background(
        created.id,
        task5_session.get_bind(),
        llm_client=fake,
        session_factory=task5_session_factory,
    )
    with task5_session_factory() as session:
        consultation = session.get(MdtConsultation, created.id)
        assert consultation is not None
        assert consultation.collaboration_status == 2
        assert consultation.ai_step == 2
        assert consultation.stage == 2
        _, content = load_content(session, created.id)
        assert content.analysis.status == MdtIndependentAnalysisStatus.failed
        assert content.debate is None
    assert len(fake.requests) == 2


def test_3b_concurrent_claim_allows_only_one_winner(
    task5_session,
    task5_session_factory,
) -> None:
    _, _, _, created, initial_content = setup_3a_completed(task5_session)
    initial_by_name = {
        entry.agent_name: entry.output.initial_opinion
        for entry in initial_content.analysis.agents
    }
    fake_a = FakeLLM(_basic_debate_responses(initial_by_name))
    fake_b = FakeLLM(_basic_debate_responses(initial_by_name))
    barrier = threading.Barrier(2)
    results: list[object] = []
    errors: list[Exception] = []

    def worker(fake):
        session = task5_session_factory()
        try:
            service = MdtDebateService(session, fake)
            barrier.wait()
            results.append(service.run_debate(created.id))
        except Exception as exc:
            errors.append(exc)
        finally:
            session.close()

    threads = [
        threading.Thread(target=worker, args=(fake_a,)),
        threading.Thread(target=worker, args=(fake_b,)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(results) == 1
    assert results[0] is not None
    assert len(errors) == 1
    assert isinstance(
        errors[0],
        (MdtConsultationConflictError, MdtConsultationStateError),
    )
    assert len(fake_a.requests) + len(fake_b.requests) == 9
