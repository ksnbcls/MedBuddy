"""Task 5 RunContext restore, V003 schema, and report-readiness tests."""

from __future__ import annotations

import json
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.ai.consultation.report_generator import ReportGenerator
from app.ai.fake_llm import FakeLLM
from app.ai.llm import LLMResponse
from app.schemas.ai_consultation import SendAIConsultationMessageRequest
from app.schemas.enums import RiskLevel
from app.services.ai_consultation_context import (
    load_restored_context,
    restore_report_context,
    serialize_consultation_state,
)
from app.services.ai_consultation_service import AIConsultationService
from app.services.consultation_errors import ConsultationStateError
from task5_support import (
    StubFlow,
    risk_state,
    seed_account,
)


def _insert_consultation(
    session,
    *,
    patient_id: int,
    state_json: str | None,
    risk_advice: str | None = None,
    skill_id: str | None = None,
    status: int = 0,
) -> int:
    result = session.execute(
        text(
            "INSERT INTO ai_consultation "
            "(consultation_no, patient_id, title, chief_complaint, state_json, "
            "skill_id, risk_advice, status) "
            "VALUES (:consultation_no, :patient_id, :title, :chief_complaint, "
            ":state_json, :skill_id, :risk_advice, :status)"
        ),
        {
            "consultation_no": f"AIC-TEST-{uuid4().hex[:12].upper()}",
            "patient_id": patient_id,
            "title": "Task5 context test",
            "chief_complaint": "持续胸痛",
            "state_json": state_json,
            "skill_id": skill_id,
            "risk_advice": risk_advice,
            "status": status,
        },
    )
    consultation_id = int(result.lastrowid)
    session.commit()
    return consultation_id


def _insert_message(
    session,
    *,
    consultation_id: int,
    sequence_no: int,
    sender_type: int,
    content: str,
    client_message_id: str | None = None,
) -> None:
    session.execute(
        text(
            "INSERT INTO ai_consultation_message "
            "(consultation_id, sender_type, agent_name, content_type, content, "
            "sequence_no, client_message_id) "
            "VALUES (:consultation_id, :sender_type, :agent_name, 1, :content, "
            ":sequence_no, :client_message_id)"
        ),
        {
            "consultation_id": consultation_id,
            "sender_type": sender_type,
            "agent_name": "guide_agent" if sender_type in (2, 3) else None,
            "content": content,
            "sequence_no": sequence_no,
            "client_message_id": client_message_id,
        },
    )
    session.commit()


def test_restores_state_messages_risk_advice_and_skill(
    task5_session,
) -> None:
    account = seed_account(
        task5_session,
        username="task5-context-patient",
        role_code="patient",
        with_patient=True,
    )
    state = risk_state(RiskLevel.high)
    state_json = serialize_consultation_state(state)
    risk_advice = "请尽快到医院进行医生评估。"
    consultation_id = _insert_consultation(
        task5_session,
        patient_id=account.patient_id,
        state_json=state_json,
        risk_advice=risk_advice,
        skill_id="chest_tightness",
    )
    _insert_message(
        task5_session,
        consultation_id=consultation_id,
        sequence_no=1,
        sender_type=1,
        content="持续胸痛一小时",
        client_message_id=str(uuid4()),
    )
    _insert_message(
        task5_session,
        consultation_id=consultation_id,
        sequence_no=2,
        sender_type=2,
        content="请立即就医。",
    )
    _insert_message(
        task5_session,
        consultation_id=consultation_id,
        sequence_no=3,
        sender_type=4,
        content="internal marker",
    )

    restored = load_restored_context(
        task5_session,
        consultation_id,
        patient_id=account.patient_id,
    )

    assert restored.context.consultation_id == consultation_id
    assert restored.context.patient_id == account.patient_id
    assert restored.context.state.risk_level == RiskLevel.high
    assert restored.context.state.patient_reported.chief_complaint == "持续胸痛"
    assert restored.context.risk_advice == risk_advice
    assert restored.skill_id == "chest_tightness"
    assert [message.sequence_no for message in restored.context.messages] == [
        1,
        2,
        3,
    ]
    assert [message.sender_type.value for message in restored.context.messages] == [
        "patient",
        "main_agent",
        "system",
    ]
    assert restored.last_sequence_no == 3
    second = load_restored_context(
        task5_session,
        consultation_id,
        patient_id=account.patient_id,
    )
    assert second.context.run_id != restored.context.run_id


def test_report_generator_accepts_restored_high_risk_context(
    task5_session,
) -> None:
    account = seed_account(
        task5_session,
        username="task5-report-context-patient",
        role_code="patient",
        with_patient=True,
    )
    risk_advice = "请尽快到医院进行医生评估。"
    consultation_id = _insert_consultation(
        task5_session,
        patient_id=account.patient_id,
        state_json=serialize_consultation_state(risk_state(RiskLevel.high)),
        risk_advice=risk_advice,
        skill_id="chest_tightness",
    )
    _insert_message(
        task5_session,
        consultation_id=consultation_id,
        sequence_no=1,
        sender_type=1,
        content="持续胸痛一小时",
    )
    _insert_message(
        task5_session,
        consultation_id=consultation_id,
        sequence_no=2,
        sender_type=2,
        content="请尽快就医。",
    )
    narrative = json.dumps(
        {
            "aiInferences": [
                {
                    "statement": "建议由医生进一步评估胸痛原因",
                    "basis": "患者自述持续胸痛",
                    "confidence": "low",
                }
            ],
            "generalAdvice": [],
            "followUp": [],
            "recommendedDepartment": None,
        },
        ensure_ascii=False,
    )
    context = restore_report_context(
        task5_session,
        consultation_id,
        patient_id=account.patient_id,
    )
    report = ReportGenerator(FakeLLM([LLMResponse(content=narrative)])).generate(
        context
    )

    assert report.risk_level == RiskLevel.high
    assert report.advice == [risk_advice]
    assert report.disclaimer


@pytest.mark.parametrize(
    "state_json",
    [
        None,
        "{}",
        '{"patientReported": {"symptoms": "not-a-list"}}',
    ],
)
def test_missing_or_corrupt_state_is_rejected(
    task5_session,
    state_json: str | None,
) -> None:
    account = seed_account(
        task5_session,
        username=f"task5-bad-state-{uuid4().hex[:12]}",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        patient_id=account.patient_id,
        state_json=state_json,
    )

    with pytest.raises(ConsultationStateError):
        load_restored_context(
            task5_session,
            consultation_id,
            patient_id=account.patient_id,
        )
    with pytest.raises(ConsultationStateError):
        restore_report_context(
            task5_session,
            consultation_id,
            patient_id=account.patient_id,
        )


def test_damaged_state_still_allows_basic_read_but_not_flow(
    task5_session,
) -> None:
    account = seed_account(
        task5_session,
        username="task5-read-damaged",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        patient_id=account.patient_id,
        state_json="{}",
    )
    flow = StubFlow()
    service = AIConsultationService(task5_session, flow)

    detail = service.get_detail(account.patient_id, consultation_id)
    listing = service.list(
        account.patient_id,
        page=1,
        page_size=20,
    )

    assert detail.risk_level is None
    assert listing.total == 1
    assert listing.items[0].risk_level is None
    with pytest.raises(ConsultationStateError):
        service.send(
            account.patient_id,
            consultation_id,
            SendAIConsultationMessageRequest(
                content="继续问诊",
                base_sequence_no=0,
                client_message_id=uuid4(),
            ),
        )
    assert flow.calls == []


def test_v003_columns_and_unique_index_are_present(task5_session) -> None:
    columns = {
        row[0]
        for row in task5_session.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'medbuddy_test' "
                "AND table_name IN ('ai_consultation', 'ai_consultation_message')"
            )
        ).all()
    }
    indexes = {
        row[0]
        for row in task5_session.execute(
            text(
                "SELECT index_name FROM information_schema.statistics "
                "WHERE table_schema = 'medbuddy_test' "
                "AND table_name = 'ai_consultation_message'"
            )
        ).all()
    }

    assert {
        "state_json",
        "skill_id",
        "risk_advice",
        "client_message_id",
    } <= columns
    assert "uk_ai_message_client" in indexes
