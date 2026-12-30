"""Task 5 API, MySQL persistence, concurrency, and idempotency tests."""

from __future__ import annotations

import io
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.error import HTTPError
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai.consultation.service import ConsultationFlowService
from app.ai.fake_llm import FakeLLM
from app.ai.llm import LLMError, LLMResponse
from app.ai.openai_compatible import OpenAICompatibleLLMClient
from app.api.dependencies import get_consultation_flow_service
from app.main import app
from app.schemas.ai_consultation import SendAIConsultationMessageRequest
from app.schemas.enums import RiskLevel
from app.services.ai_consultation_context import (
    load_restored_context,
    parse_consultation_state,
)
from app.services.ai_consultation_service import AIConsultationService
from task5_support import (
    BarrierFlow,
    StubFlow,
    first_turn_llm_responses,
    seed_account,
)

_INITIAL_MESSAGE = "最近两周反复胸口闷，感觉憋气，活动后更明显。"


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _token(token_service, account) -> str:
    token, _ = token_service.create_access_token(account.account_id)
    return token


def _set_flow(flow) -> None:
    app.dependency_overrides[get_consultation_flow_service] = lambda: flow


def _create(client, headers, *, title: str = "Task5 consultation", chief=None):
    body = {"title": title}
    if chief is not None:
        body["chiefComplaint"] = chief
    return client.post("/api/ai-consultations", headers=headers, json=body)


def _send(
    client,
    headers,
    consultation_id: int,
    *,
    content: str,
    base_sequence_no: int,
    client_message_id: str | None = None,
):
    return client.post(
        f"/api/ai-consultations/{consultation_id}/messages",
        headers=headers,
        json={
            "content": content,
            "baseSequenceNo": base_sequence_no,
            "clientMessageId": client_message_id or str(uuid4()),
        },
    )


def _seed_patient(session, username: str):
    return seed_account(
        session,
        username=username,
        role_code="patient",
        with_patient=True,
    )


def _db_messages(session_factory, consultation_id: int):
    with session_factory() as session:
        return session.execute(
            text(
                "SELECT id, sender_type, content, sequence_no, client_message_id "
                "FROM ai_consultation_message "
                "WHERE consultation_id = :consultation_id "
                "ORDER BY sequence_no"
            ),
            {"consultation_id": consultation_id},
        ).mappings().all()


def test_create_consultation_is_patient_owned_and_does_not_call_llm(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = _seed_patient(task5_session, "task5-create-patient")
    flow = StubFlow()
    _set_flow(flow)
    headers = _auth(_token(task5_token_service, account))

    response = _create(
        task5_client,
        headers,
        title="胸痛咨询",
        chief="持续胸痛",
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "胸痛咨询"
    assert body["chiefComplaint"] == "持续胸痛"
    assert body["status"] == "ongoing"
    assert body["riskLevel"] is None
    assert body["lastSequenceNo"] == 0
    assert body["shouldSuggestEnd"] is False
    assert body["informationGaps"] == []
    assert "patientId" not in body
    assert "stateJson" not in body
    assert "skillId" not in body
    assert flow.calls == []

    with task5_session_factory() as session:
        row = session.execute(
            text(
                "SELECT patient_id, chief_complaint, state_json, skill_id, "
                "risk_advice, status FROM ai_consultation WHERE id = :id"
            ),
            {"id": body["id"]},
        ).mappings().one()
        message_count = session.execute(
            text(
                "SELECT COUNT(*) FROM ai_consultation_message "
                "WHERE consultation_id = :id"
            ),
            {"id": body["id"]},
        ).scalar_one()
    assert row["patient_id"] == account.patient_id
    assert row["chief_complaint"] == "持续胸痛"
    assert row["skill_id"] is None
    assert row["risk_advice"] is None
    assert row["status"] == 0
    assert parse_consultation_state(row["state_json"]).patient_reported.chief_complaint == (
        "持续胸痛"
    )
    assert message_count == 0


def test_send_runs_real_flow_persists_two_messages_and_state(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = _seed_patient(task5_session, "task5-send-real")
    headers = _auth(_token(task5_token_service, account))
    created = _create(task5_client, headers)
    consultation_id = created.json()["id"]
    fake = FakeLLM(first_turn_llm_responses())
    _set_flow(ConsultationFlowService(fake))

    response = _send(
        task5_client,
        headers,
        consultation_id,
        content=_INITIAL_MESSAGE,
        base_sequence_no=0,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["patientMessage"]["sequenceNo"] == 1
    assert body["patientMessage"]["senderType"] == "patient"
    assert body["patientMessage"]["content"] == _INITIAL_MESSAGE
    assert body["patientMessage"]["consultationId"] == consultation_id
    assert body["patientMessage"]["id"] >= 1
    assert body["replyMessage"]["sequenceNo"] == 2
    assert body["replyMessage"]["senderType"] == "main_agent"
    assert body["replyMessage"]["content"] == (
        "除了胸闷，您有没有胸痛、呼吸困难或头晕？"
    )
    assert body["consultation"]["lastSequenceNo"] == 2
    assert body["consultation"]["riskLevel"] == "low"
    assert body["consultation"]["status"] == "ongoing"
    assert body["consultation"]["shouldSuggestEnd"] is False
    assert body["consultation"]["informationGaps"]
    assert len(fake.requests) == 3

    messages = _db_messages(task5_session_factory, consultation_id)
    assert [(row["sequence_no"], row["sender_type"]) for row in messages] == [
        (1, 1),
        (2, 2),
    ]
    with task5_session_factory() as session:
        restored = load_restored_context(
            session,
            consultation_id,
            patient_id=account.patient_id,
        )
    assert restored.skill_id == "chest_tightness"
    assert restored.context.state.patient_reported.chief_complaint == _INITIAL_MESSAGE
    assert restored.context.state.patient_reported.symptoms[0].name == "胸闷"
    assert restored.context.risk_advice is None
    assert restored.last_sequence_no == 2


def test_specialty_route_is_persisted_and_locked_for_later_turns(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = _seed_patient(task5_session, "task5-specialty-lock")
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _create(task5_client, headers).json()["id"]
    first_fake = FakeLLM(
        [
            LLMResponse(
                content=json.dumps(
                    {
                        "newFacts": {
                            "symptoms": [
                                {
                                    "name": "皮疹",
                                    "duration": "3天",
                                }
                            ]
                        },
                        "unclearInformation": [],
                    },
                    ensure_ascii=False,
                )
            ),
            LLMResponse(
                content=json.dumps(
                    {
                        "riskLevel": "low",
                        "redFlags": [],
                        "urgentAdvice": None,
                    },
                    ensure_ascii=False,
                )
            ),
            LLMResponse(
                content=json.dumps(
                    {
                        "reply": "皮疹主要分布在哪些部位？",
                        "informationGaps": [],
                        "nextTopicKey": "distribution",
                        "shouldSuggestEnd": False,
                        "endReason": None,
                    },
                    ensure_ascii=False,
                )
            ),
        ]
    )
    _set_flow(ConsultationFlowService(first_fake))
    first = _send(
        task5_client,
        headers,
        consultation_id,
        content="我的手臂出现皮疹，已经三天了。",
        base_sequence_no=0,
    )
    assert first.status_code == 200
    assert first.json()["replyMessage"]["agentName"] == "dermatology_agent"

    with task5_session_factory() as session:
        first_row = session.execute(
            text(
                "SELECT skill_id FROM ai_consultation WHERE id = :id"
            ),
            {"id": consultation_id},
        ).mappings().one()
    assert first_row["skill_id"] == "dermatology"

    locked_flow = StubFlow()
    _set_flow(locked_flow)
    second = _send(
        task5_client,
        headers,
        consultation_id,
        content="现在眼睛也疼痛了。",
        base_sequence_no=2,
    )

    assert second.status_code == 200
    assert locked_flow.calls == [
        ("dermatology", "现在眼睛也疼痛了。")
    ]
    with task5_session_factory() as session:
        second_row = session.execute(
            text(
                "SELECT skill_id FROM ai_consultation WHERE id = :id"
            ),
            {"id": consultation_id},
        ).mappings().one()
    assert second_row["skill_id"] == "dermatology"


def test_skill_is_stable_completion_is_automatic_and_completed_blocks_new_messages(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = _seed_patient(task5_session, "task5-skill-complete")
    headers = _auth(_token(task5_token_service, account))
    created = _create(task5_client, headers)
    consultation_id = created.json()["id"]
    _set_flow(ConsultationFlowService(FakeLLM(first_turn_llm_responses())))
    first = _send(
        task5_client,
        headers,
        consultation_id,
        content=_INITIAL_MESSAGE,
        base_sequence_no=0,
    )
    assert first.status_code == 200

    completion_flow = StubFlow(
        reply="本次问诊所需信息已收集完整，可以结束。",
        should_end=True,
        selected_skill_id="general",
    )
    _set_flow(completion_flow)
    second_id = str(uuid4())
    second = _send(
        task5_client,
        headers,
        consultation_id,
        content="我现在需要结束问诊。",
        base_sequence_no=2,
        client_message_id=second_id,
    )

    assert second.status_code == 200
    second_body = second.json()
    assert completion_flow.calls == [("chest_tightness", "我现在需要结束问诊。")]
    assert second_body["consultation"]["status"] == "completed"
    assert second_body["consultation"]["endedAt"] is not None
    assert second_body["consultation"]["lastSequenceNo"] == 4

    duplicate = _send(
        task5_client,
        headers,
        consultation_id,
        content="我现在需要结束问诊。",
        base_sequence_no=2,
        client_message_id=second_id,
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["patientMessage"]["id"] == second_body["patientMessage"]["id"]
    assert len(completion_flow.calls) == 1

    third = _send(
        task5_client,
        headers,
        consultation_id,
        content="结束后再次发送。",
        base_sequence_no=4,
    )
    assert third.status_code == 409
    assert len(completion_flow.calls) == 1

    with task5_session_factory() as session:
        row = session.execute(
            text(
                "SELECT status, ended_at, skill_id FROM ai_consultation "
                "WHERE id = :id"
            ),
            {"id": consultation_id},
        ).mappings().one()
        restored = load_restored_context(
            session,
            consultation_id,
            patient_id=account.patient_id,
        )
        message_count = session.execute(
            text(
                "SELECT COUNT(*) FROM ai_consultation_message "
                "WHERE consultation_id = :id"
            ),
            {"id": consultation_id},
        ).scalar_one()
    assert row["status"] == 1
    assert row["ended_at"] is not None
    assert row["skill_id"] == "chest_tightness"
    assert message_count == 4
    assert restored.last_sequence_no == 4


def test_idempotent_retry_and_stale_sequence(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = _seed_patient(task5_session, "task5-idempotent")
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _create(task5_client, headers).json()["id"]
    flow = StubFlow()
    _set_flow(flow)
    key = str(uuid4())

    first = _send(
        task5_client,
        headers,
        consultation_id,
        content="第一条消息",
        base_sequence_no=0,
        client_message_id=key,
    )
    assert first.status_code == 200
    first_body = first.json()
    assert len(flow.calls) == 1

    replay = _send(
        task5_client,
        headers,
        consultation_id,
        content="第一条消息",
        base_sequence_no=0,
        client_message_id=key,
    )
    assert replay.status_code == 200
    assert replay.json()["patientMessage"]["id"] == first_body["patientMessage"]["id"]
    assert replay.json()["replyMessage"]["id"] == first_body["replyMessage"]["id"]
    assert len(flow.calls) == 1

    conflict = _send(
        task5_client,
        headers,
        consultation_id,
        content="不同内容",
        base_sequence_no=0,
        client_message_id=key,
    )
    assert conflict.status_code == 409
    assert len(flow.calls) == 1

    stale = _send(
        task5_client,
        headers,
        consultation_id,
        content="第二条消息",
        base_sequence_no=0,
    )
    assert stale.status_code == 409
    assert len(flow.calls) == 1
    assert len(_db_messages(task5_session_factory, consultation_id)) == 2


def test_model_failure_does_not_persist_a_partial_turn(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = _seed_patient(task5_session, "task5-model-failure")
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _create(task5_client, headers).json()["id"]
    _set_flow(
        ConsultationFlowService(
            FakeLLM([LLMError("provider timeout with internal detail")])
        )
    )

    response = _send(
        task5_client,
        headers,
        consultation_id,
        content="这次模型会失败",
        base_sequence_no=0,
    )

    assert response.status_code == 503
    assert "internal detail" not in response.text
    assert _db_messages(task5_session_factory, consultation_id) == []
    with task5_session_factory() as session:
        state_json = session.execute(
            text("SELECT state_json FROM ai_consultation WHERE id = :id"),
            {"id": consultation_id},
        ).scalar_one()
    assert parse_consultation_state(state_json).patient_reported.chief_complaint is None


def test_invalid_model_output_maps_to_502_without_writes(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = _seed_patient(task5_session, "task5-invalid-model")
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _create(task5_client, headers).json()["id"]
    _set_flow(
        ConsultationFlowService(
            FakeLLM([LLMResponse(content="not valid JSON")])
        )
    )

    response = _send(
        task5_client,
        headers,
        consultation_id,
        content="模型返回非法内容",
        base_sequence_no=0,
    )

    assert response.status_code == 502
    assert "not valid JSON" not in response.text
    assert _db_messages(task5_session_factory, consultation_id) == []


def test_provider_failure_does_not_leak_api_key_in_api_response_or_logs(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
    caplog,
) -> None:
    account = _seed_patient(task5_session, "task5-key-leak")
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _create(task5_client, headers).json()["id"]
    secret = "sk-task5-api-key-must-stay-private"

    def fail_opener(request, timeout):
        raise HTTPError(
            request.full_url,
            500,
            "provider failure",
            hdrs=None,
            fp=io.BytesIO(b"provider error"),
        )

    client = OpenAICompatibleLLMClient(
        api_key=secret,
        base_url="https://api.example.test/v1",
        model="deepseek-chat",
        opener=fail_opener,
    )
    _set_flow(ConsultationFlowService(client))

    with caplog.at_level("DEBUG"):
        response = _send(
            task5_client,
            headers,
            consultation_id,
            content="触发模型错误",
            base_sequence_no=0,
        )

    assert response.status_code == 503
    assert secret not in response.text
    assert secret not in caplog.text
    assert _db_messages(task5_session_factory, consultation_id) == []


def test_unknown_persisted_skill_is_an_explicit_error_not_a_fallback(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = _seed_patient(task5_session, "task5-missing-skill")
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _create(task5_client, headers).json()["id"]
    with task5_session_factory() as session:
        session.execute(
            text(
                "UPDATE ai_consultation SET skill_id = 'missing_skill' "
                "WHERE id = :id"
            ),
            {"id": consultation_id},
        )
        session.commit()
    fake = FakeLLM(first_turn_llm_responses())
    _set_flow(ConsultationFlowService(fake))

    response = _send(
        task5_client,
        headers,
        consultation_id,
        content="使用已不存在的 Skill",
        base_sequence_no=0,
    )

    assert response.status_code == 503
    assert "skill" in response.json()["detail"].lower()
    assert len(fake.requests) == 0
    assert _db_messages(task5_session_factory, consultation_id) == []


def test_database_commit_failure_rolls_back_turn(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
    monkeypatch,
) -> None:
    account = _seed_patient(task5_session, "task5-commit-failure")
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _create(task5_client, headers).json()["id"]
    _set_flow(StubFlow())

    def fail_commit(self) -> None:
        raise SQLAlchemyError("simulated commit failure")

    monkeypatch.setattr(Session, "commit", fail_commit)
    response = _send(
        task5_client,
        headers,
        consultation_id,
        content="事务应回滚",
        base_sequence_no=0,
    )

    assert response.status_code == 503
    assert _db_messages(task5_session_factory, consultation_id) == []
    with task5_session_factory() as session:
        state_json = session.execute(
            text("SELECT state_json FROM ai_consultation WHERE id = :id"),
            {"id": consultation_id},
        ).scalar_one()
    assert parse_consultation_state(state_json).patient_reported.chief_complaint is None


def test_turn_risk_advice_is_persisted_but_not_exposed_in_api(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = _seed_patient(task5_session, "task5-risk-advice")
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _create(task5_client, headers).json()["id"]
    risk_advice = "请尽快到医院进行医生评估。"
    _set_flow(
        StubFlow(
            risk_level=RiskLevel.high,
            risk_advice=risk_advice,
        )
    )

    response = _send(
        task5_client,
        headers,
        consultation_id,
        content="持续胸痛",
        base_sequence_no=0,
    )

    assert response.status_code == 200
    assert response.json()["consultation"]["riskLevel"] == "high"
    assert "riskAdvice" not in response.json()
    with task5_session_factory() as session:
        row = session.execute(
            text(
                "SELECT risk_advice, state_json FROM ai_consultation "
                "WHERE id = :id"
            ),
            {"id": consultation_id},
        ).mappings().one()
        restored = load_restored_context(
            session,
            consultation_id,
            patient_id=account.patient_id,
        )
    assert row["risk_advice"] == risk_advice
    assert restored.context.risk_advice == risk_advice
    assert restored.context.state.risk_level == RiskLevel.high


def test_consultation_completed_during_model_execution_is_not_overwritten(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = _seed_patient(task5_session, "task5-complete-during-llm")
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _create(task5_client, headers).json()["id"]

    class CompletingFlow(StubFlow):
        def handle_patient_message(
            self,
            context,
            patient_message,
            *,
            skill_id=None,
        ):
            with task5_session_factory() as session:
                AIConsultationService(
                    session,
                    StubFlow(
                        reply="已由另一请求结束。",
                        should_end=True,
                        selected_skill_id="general",
                    ),
                ).send(
                    account.patient_id,
                    consultation_id,
                    SendAIConsultationMessageRequest(
                        content="另一个请求先完成问诊",
                        base_sequence_no=0,
                        client_message_id=uuid4(),
                    ),
                )
            return super().handle_patient_message(
                context,
                patient_message,
                skill_id=skill_id,
            )

    _set_flow(CompletingFlow(reply="过期请求的回复"))
    response = _send(
        task5_client,
        headers,
        consultation_id,
        content="模型执行期间问诊被结束",
        base_sequence_no=0,
    )

    assert response.status_code == 409
    with task5_session_factory() as session:
        row = session.execute(
            text(
                "SELECT status, state_json FROM ai_consultation "
                "WHERE id = :id"
            ),
            {"id": consultation_id},
        ).mappings().one()
    assert row["status"] == 1
    assert parse_consultation_state(row["state_json"]).patient_reported.chief_complaint == (
        "另一个请求先完成问诊"
    )
    assert len(_db_messages(task5_session_factory, consultation_id)) == 2


def test_concurrent_turns_from_the_same_base_only_persist_one_pair(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = _seed_patient(task5_session, "task5-concurrent")
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _create(task5_client, headers).json()["id"]
    barrier = Barrier(2)
    flow = BarrierFlow(barrier, reply="并发回复")
    _set_flow(flow)

    def send_in_new_client(content: str):
        with TestClient(app, raise_server_exceptions=False) as local_client:
            return _send(
                local_client,
                headers,
                consultation_id,
                content=content,
                base_sequence_no=0,
            )

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(
            executor.map(send_in_new_client, ["并发消息 A", "并发消息 B"])
        )

    assert sorted(response.status_code for response in responses) == [200, 409]
    assert len(flow.calls) == 2
    assert len(_db_messages(task5_session_factory, consultation_id)) == 2


def test_concurrent_same_idempotency_key_persists_one_pair(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = _seed_patient(task5_session, "task5-concurrent-key")
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _create(task5_client, headers).json()["id"]
    barrier = Barrier(2)
    flow = BarrierFlow(barrier, reply="同一幂等键的并发回复")
    _set_flow(flow)
    client_message_id = str(uuid4())

    def send_in_new_client():
        with TestClient(app, raise_server_exceptions=False) as local_client:
            return _send(
                local_client,
                headers,
                consultation_id,
                content="同一幂等消息",
                base_sequence_no=0,
                client_message_id=client_message_id,
            )

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(lambda _: send_in_new_client(), range(2)))

    assert [response.status_code for response in responses] == [200, 200]
    bodies = [response.json() for response in responses]
    assert bodies[0]["patientMessage"]["id"] == bodies[1]["patientMessage"]["id"]
    assert bodies[0]["replyMessage"]["id"] == bodies[1]["replyMessage"]["id"]
    assert len(flow.calls) == 2
    assert len(_db_messages(task5_session_factory, consultation_id)) == 2


def test_list_detail_history_pagination_and_patient_isolation(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    patient_a = _seed_patient(task5_session, "task5-list-a")
    patient_b = _seed_patient(task5_session, "task5-list-b")
    headers_a = _auth(_token(task5_token_service, patient_a))
    headers_b = _auth(_token(task5_token_service, patient_b))

    first_a = _create(task5_client, headers_a, title="A 第一").json()
    second_a = _create(task5_client, headers_a, title="A 第二").json()
    created_b = _create(task5_client, headers_b, title="B 唯一").json()

    page_one = task5_client.get(
        "/api/ai-consultations?page=1&pageSize=1",
        headers=headers_a,
    )
    assert page_one.status_code == 200
    assert page_one.json()["page"] == 1
    assert page_one.json()["pageSize"] == 1
    assert page_one.json()["total"] == 2
    assert len(page_one.json()["items"]) == 1
    assert {item["id"] for item in page_one.json()["items"]} <= {
        first_a["id"],
        second_a["id"],
    }
    page_two = task5_client.get(
        "/api/ai-consultations?page=2&pageSize=1",
        headers=headers_a,
    )
    assert page_two.json()["total"] == 2
    assert page_two.json()["items"][0]["id"] != page_one.json()["items"][0]["id"]
    completed = task5_client.get(
        "/api/ai-consultations?status=completed",
        headers=headers_a,
    )
    assert completed.status_code == 200
    assert completed.json()["total"] == 0
    ongoing = task5_client.get(
        "/api/ai-consultations?status=ongoing",
        headers=headers_a,
    )
    assert ongoing.json()["total"] == 2

    list_b = task5_client.get("/api/ai-consultations", headers=headers_b)
    assert list_b.json()["total"] == 1
    assert list_b.json()["items"][0]["id"] == created_b["id"]
    spoofed_query = task5_client.get(
        f"/api/ai-consultations?patientId={patient_b.patient_id}",
        headers=headers_a,
    )
    assert spoofed_query.status_code == 200
    assert spoofed_query.json()["total"] == 2
    assert {item["id"] for item in spoofed_query.json()["items"]} <= {
        first_a["id"],
        second_a["id"],
    }
    assert task5_client.get(
        f"/api/ai-consultations/{created_b['id']}",
        headers=headers_a,
    ).status_code == 404
    assert task5_client.get(
        f"/api/ai-consultations/{created_b['id']}/messages",
        headers=headers_a,
    ).status_code == 404

    flow = StubFlow(reply="公开回复")
    _set_flow(flow)
    send = _send(
        task5_client,
        headers_a,
        first_a["id"],
        content="患者消息",
        base_sequence_no=0,
    )
    assert send.status_code == 200

    with task5_session_factory() as session:
        session.execute(
            text(
                "INSERT INTO ai_consultation_message "
                "(consultation_id, sender_type, agent_name, content_type, content, "
                "sequence_no, client_message_id) VALUES (:cid, 3, 'specialist', 1, "
                "'内部专科消息', 3, NULL), (:cid, 4, NULL, 1, '内部系统消息', 4, NULL)"
            ),
            {"cid": first_a["id"]},
        )
        session.commit()

    detail = task5_client.get(
        f"/api/ai-consultations/{first_a['id']}",
        headers=headers_a,
    )
    assert detail.status_code == 200
    assert detail.json()["lastSequenceNo"] == 4
    assert "stateJson" not in detail.json()
    assert "skillId" not in detail.json()
    assert "riskAdvice" not in detail.json()

    history = task5_client.get(
        f"/api/ai-consultations/{first_a['id']}/messages",
        headers=headers_a,
    )
    assert history.status_code == 200
    assert [item["sequenceNo"] for item in history.json()["items"]] == [1, 2]
    assert [item["senderType"] for item in history.json()["items"]] == [
        "patient",
        "main_agent",
    ]
    assert history.json()["hasMore"] is False

    first_page = task5_client.get(
        f"/api/ai-consultations/{first_a['id']}/messages"
        "?afterSequenceNo=0&limit=1",
        headers=headers_a,
    )
    assert first_page.json()["hasMore"] is True
    assert first_page.json()["nextAfterSequenceNo"] == 1
    second_page = task5_client.get(
        f"/api/ai-consultations/{first_a['id']}/messages"
        "?afterSequenceNo=1&limit=1",
        headers=headers_a,
    )
    assert second_page.json()["items"][0]["sequenceNo"] == 2
    assert second_page.json()["hasMore"] is False
    assert second_page.json()["nextAfterSequenceNo"] is None


def test_invalid_fields_and_payloads_are_rejected(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    account = _seed_patient(task5_session, "task5-validation")
    headers = _auth(_token(task5_token_service, account))

    create_extra = task5_client.post(
        "/api/ai-consultations",
        headers=headers,
        json={"title": "非法字段", "patientId": account.patient_id},
    )
    assert create_extra.status_code == 422

    consultation_id = _create(task5_client, headers).json()["id"]
    _set_flow(StubFlow())
    send_extra = task5_client.post(
        f"/api/ai-consultations/{consultation_id}/messages",
        headers=headers,
        json={
            "content": "消息",
            "baseSequenceNo": 0,
            "clientMessageId": str(uuid4()),
            "senderType": "patient",
        },
    )
    assert send_extra.status_code == 422
    bad_uuid = _send(
        task5_client,
        headers,
        consultation_id,
        content="消息",
        base_sequence_no=0,
        client_message_id="not-a-uuid",
    )
    assert bad_uuid.status_code == 422
    negative_base = _send(
        task5_client,
        headers,
        consultation_id,
        content="消息",
        base_sequence_no=-1,
    )
    assert negative_base.status_code == 422


def test_damaged_state_returns_basic_reads_but_send_conflicts(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = _seed_patient(task5_session, "task5-damaged-api")
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _create(task5_client, headers).json()["id"]
    with task5_session_factory() as session:
        session.execute(
            text(
                "UPDATE ai_consultation SET state_json = JSON_OBJECT() "
                "WHERE id = :id"
            ),
            {"id": consultation_id},
        )
        session.commit()
    flow = StubFlow()
    _set_flow(flow)

    detail = task5_client.get(
        f"/api/ai-consultations/{consultation_id}",
        headers=headers,
    )
    listing = task5_client.get("/api/ai-consultations", headers=headers)
    send = _send(
        task5_client,
        headers,
        consultation_id,
        content="损坏状态不能继续",
        base_sequence_no=0,
    )

    assert detail.status_code == 200
    assert detail.json()["riskLevel"] is None
    assert listing.status_code == 200
    assert send.status_code == 409
    assert flow.calls == []
