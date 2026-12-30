"""Task 3 completion, cancellation, and automatic report tests."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.ai.consultation.report_generator import ReportGenerator
from app.ai.fake_llm import FakeLLM
from app.ai.llm import LLMError, LLMResponse
from app.api.dependencies import (
    get_consultation_flow_service,
    get_report_generator,
)
from app.main import app
from app.schemas.consultation_state import (
    ConsultationState,
    PatientReportedInfo,
    SymptomInfo,
)
from app.schemas.enums import RiskLevel
from app.services.ai_consultation_context import serialize_consultation_state
from task5_support import StubFlow, seed_account


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _token(token_service, account) -> str:
    token, _ = token_service.create_access_token(account.account_id)
    return token


def _narrative() -> dict:
    return {
        "aiInferences": [
            {
                "statement": "建议关注胸闷的持续时间和活动后变化",
                "basis": "患者自述反复胸闷",
                "confidence": "medium",
            }
        ],
        "generalAdvice": ["注意休息，避免剧烈活动。"],
        "followUp": ["如症状加重，请及时就医。"],
        "recommendedDepartment": "心血管内科",
    }


def _successful_generator() -> ReportGenerator:
    return ReportGenerator(
        FakeLLM(
            [
                LLMResponse(
                    content=json.dumps(
                        _narrative(),
                        ensure_ascii=False,
                    )
                )
            ]
        )
    )


class _CountingReportGenerator:
    def __init__(self, inner: ReportGenerator) -> None:
        self._inner = inner
        self.calls = 0

    def generate(self, context):
        self.calls += 1
        return self._inner.generate(context)


class _RepeatableReportGenerator:
    def generate(self, context):
        return ReportGenerator(
            FakeLLM(
                [
                    LLMResponse(
                        content=json.dumps(
                            _narrative(),
                            ensure_ascii=False,
                        )
                    )
                ]
            )
        ).generate(context)


class _CommitObservingGenerator:
    def __init__(self, session_factory) -> None:
        self._session_factory = session_factory
        self.observed_statuses: list[int] = []

    def generate(self, context):
        with self._session_factory() as session:
            status = session.execute(
                text(
                    "SELECT status FROM ai_consultation WHERE id = :id"
                ),
                {"id": context.consultation_id},
            ).scalar_one()
        self.observed_statuses.append(int(status))
        return ReportGenerator(
            FakeLLM(
                [
                    LLMResponse(
                        content=json.dumps(
                            _narrative(),
                            ensure_ascii=False,
                        )
                    )
                ]
            )
        ).generate(context)


class _BlockingFlow(StubFlow):
    def __init__(self, entered: Event, release: Event, **kwargs) -> None:
        super().__init__(**kwargs)
        self._entered = entered
        self._release = release

    def handle_patient_message(
        self,
        context,
        patient_message,
        *,
        skill_id=None,
    ):
        self._entered.set()
        if not self._release.wait(timeout=15):
            raise RuntimeError("test flow release timed out")
        return super().handle_patient_message(
            context,
            patient_message,
            skill_id=skill_id,
        )


def _set_flow(flow) -> None:
    app.dependency_overrides[get_consultation_flow_service] = lambda: flow


def _set_report_generator(generator) -> None:
    app.dependency_overrides[get_report_generator] = lambda: generator


def _create(client, headers) -> int:
    response = client.post(
        "/api/ai-consultations",
        headers=headers,
        json={"title": "Task3 完成与报告测试"},
    )
    assert response.status_code == 201
    return response.json()["id"]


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


def _complete(
    client,
    headers,
    consultation_id: int,
    *,
    allow_incomplete: bool | None = None,
):
    kwargs = {}
    if allow_incomplete is not None:
        kwargs["json"] = {"allowIncomplete": allow_incomplete}
    return client.post(
        f"/api/ai-consultations/{consultation_id}/complete",
        headers=headers,
        **kwargs,
    )


def _cancel(client, headers, consultation_id: int):
    return client.post(
        f"/api/ai-consultations/{consultation_id}/cancel",
        headers=headers,
    )


def _retry_report(client, headers, consultation_id: int):
    return client.post(
        f"/api/ai-consultations/{consultation_id}/report",
        headers=headers,
    )


def _insert_consultation(
    session,
    patient_id: int,
    *,
    status: int = 0,
    should_end: bool = True,
    information_gaps: list[str] | None = None,
) -> int:
    state = ConsultationState(
        patient_reported=PatientReportedInfo(
            chief_complaint="反复胸闷两周",
            symptoms=[
                SymptomInfo(
                    name="胸闷",
                    duration="2周",
                    severity="中等",
                )
            ],
            medical_history=["否认相关既往病史"],
        ),
        information_gaps=list(information_gaps or []),
        risk_level=RiskLevel.low,
        should_suggest_end=should_end,
    )
    result = session.execute(
        text(
            "INSERT INTO ai_consultation "
            "(consultation_no, patient_id, title, chief_complaint, "
            "state_json, skill_id, status) "
            "VALUES (:consultation_no, :patient_id, :title, "
            ":chief_complaint, :state_json, 'general', :status)"
        ),
        {
            "consultation_no": f"TEST-{uuid4().hex[:16].upper()}",
            "patient_id": patient_id,
            "title": "Task3 完成测试问诊",
            "chief_complaint": "反复胸闷两周",
            "state_json": serialize_consultation_state(state),
            "status": status,
        },
    )
    consultation_id = int(result.lastrowid)
    session.execute(
        text(
            "INSERT INTO ai_consultation_message "
            "(consultation_id, sender_type, agent_name, content_type, "
            "content, sequence_no) VALUES "
            "(:cid, 1, NULL, 1, '我最近反复胸闷两周', 1), "
            "(:cid, 2, 'guide_agent', 1, '请补充胸闷相关信息。', 2)"
        ),
        {"cid": consultation_id},
    )
    session.commit()
    return consultation_id


def _report_count(session_factory, consultation_id: int) -> int:
    with session_factory() as session:
        return int(
            session.execute(
                text(
                    "SELECT COUNT(*) FROM medical_report "
                    "WHERE ai_consultation_id = :consultation_id"
                ),
                {"consultation_id": consultation_id},
            ).scalar_one()
        )


def _message_count(session_factory, consultation_id: int) -> int:
    with session_factory() as session:
        return int(
            session.execute(
                text(
                    "SELECT COUNT(*) FROM ai_consultation_message "
                    "WHERE consultation_id = :consultation_id"
                ),
                {"consultation_id": consultation_id},
            ).scalar_one()
        )


def _consultation_row(session_factory, consultation_id: int) -> dict:
    with session_factory() as session:
        return dict(
            session.execute(
                text(
                    "SELECT status, ended_at FROM ai_consultation "
                    "WHERE id = :id"
                ),
                {"id": consultation_id},
            ).mappings().one()
        )


def test_send_auto_completes_and_generates_report(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="task3-auto-send",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _create(task5_client, headers)
    _set_flow(
        StubFlow(
            reply="本次问诊信息已收集完整。",
            should_end=True,
            selected_skill_id="general",
        )
    )
    _set_report_generator(_successful_generator())

    response = _send(
        task5_client,
        headers,
        consultation_id,
        content="我现在没有更多需要补充的了。",
        base_sequence_no=0,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["consultation"]["status"] == "completed"
    assert body["consultation"]["endedAt"] is not None
    assert body["report"] is not None
    assert body["report"]["reviewStatus"] == "pending_review"
    assert body["report"]["aiConsultationId"] == consultation_id
    assert body["reportGenerationFailed"] is False
    assert _report_count(task5_session_factory, consultation_id) == 1
    assert _message_count(task5_session_factory, consultation_id) == 2


def test_automatic_report_runs_after_consultation_commit(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="task3-commit-order",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _create(task5_client, headers)
    generator = _CommitObservingGenerator(task5_session_factory)
    _set_flow(
        StubFlow(
            reply="问诊完成。",
            should_end=True,
            selected_skill_id="general",
        )
    )
    _set_report_generator(generator)

    response = _send(
        task5_client,
        headers,
        consultation_id,
        content="信息已经齐全。",
        base_sequence_no=0,
    )

    assert response.status_code == 200
    assert generator.observed_statuses == [1]
    assert _report_count(task5_session_factory, consultation_id) == 1


def test_auto_report_failure_keeps_completed_consultation_and_allows_retry(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="task3-auto-failure",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _create(task5_client, headers)
    _set_flow(
        StubFlow(
            reply="问诊完成，但报告生成会失败。",
            should_end=True,
            selected_skill_id="general",
        )
    )
    _set_report_generator(
        ReportGenerator(
            FakeLLM([LLMError("simulated automatic report failure")])
        )
    )

    failed = _send(
        task5_client,
        headers,
        consultation_id,
        content="信息已经齐全。",
        base_sequence_no=0,
    )

    assert failed.status_code == 200
    failed_body = failed.json()
    assert failed_body["consultation"]["status"] == "completed"
    assert failed_body["reportGenerationFailed"] is True
    assert failed_body["report"] is None
    assert failed_body["patientMessage"] is not None
    assert failed_body["replyMessage"] is not None
    assert _message_count(task5_session_factory, consultation_id) == 2
    assert _report_count(task5_session_factory, consultation_id) == 0

    _set_report_generator(_successful_generator())
    retry = _retry_report(task5_client, headers, consultation_id)

    assert retry.status_code == 200
    assert retry.json()["reviewStatus"] == "pending_review"
    assert _report_count(task5_session_factory, consultation_id) == 1


def test_repeated_completion_trigger_does_not_duplicate_report(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="task3-auto-duplicate",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _create(task5_client, headers)
    generator = _CountingReportGenerator(_successful_generator())
    _set_flow(
        StubFlow(
            reply="问诊完成。",
            should_end=True,
            selected_skill_id="general",
        )
    )
    _set_report_generator(generator)
    client_message_id = str(uuid4())

    first = _send(
        task5_client,
        headers,
        consultation_id,
        content="信息已经齐全。",
        base_sequence_no=0,
        client_message_id=client_message_id,
    )
    duplicate = _send(
        task5_client,
        headers,
        consultation_id,
        content="信息已经齐全。",
        base_sequence_no=0,
        client_message_id=client_message_id,
    )

    assert first.status_code == 200
    assert duplicate.status_code == 200
    assert duplicate.json()["report"]["id"] == first.json()["report"]["id"]
    assert generator.calls == 1
    assert _report_count(task5_session_factory, consultation_id) == 1


def test_complete_ongoing_consultation_and_generate_report(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="task3-complete",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )
    _set_report_generator(_successful_generator())

    response = _complete(task5_client, headers, consultation_id)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["endedAt"] is not None
    assert body["report"] is not None
    assert body["report"]["reviewStatus"] == "pending_review"
    assert body["reportGenerationFailed"] is False
    assert _message_count(task5_session_factory, consultation_id) == 2
    assert _report_count(task5_session_factory, consultation_id) == 1


def test_patient_can_end_early_and_report_keeps_information_gaps(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="task3-complete-early",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
        should_end=False,
        information_gaps=["相关检查结果"],
    )
    _set_report_generator(_successful_generator())

    response = _complete(
        task5_client,
        headers,
        consultation_id,
        allow_incomplete=True,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["shouldSuggestEnd"] is False
    assert body["informationGaps"] == ["相关检查结果"]
    assert body["report"] is not None
    assert body["report"]["reviewStatus"] == "pending_review"
    assert body["reportGenerationFailed"] is False
    assert _report_count(task5_session_factory, consultation_id) == 1

    with task5_session_factory() as session:
        raw_content = session.execute(
            text(
                "SELECT report_content FROM medical_report "
                "WHERE ai_consultation_id = :consultation_id"
            ),
            {"consultation_id": consultation_id},
        ).scalar_one()
    content = (
        json.loads(raw_content)
        if isinstance(raw_content, (str, bytes, bytearray))
        else raw_content
    )
    assert "相关检查结果" in content["informationGaps"]


@pytest.mark.parametrize(
    ("should_end", "gaps"),
    [(False, []), (True, ["相关检查结果"])],
)
def test_complete_rejects_insufficient_information(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
    should_end: bool,
    gaps: list[str],
) -> None:
    account = seed_account(
        task5_session,
        username=f"task3-insufficient-{should_end}-{len(gaps)}",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
        should_end=should_end,
        information_gaps=gaps,
    )

    response = _complete(task5_client, headers, consultation_id)

    assert response.status_code == 409
    assert "information" in response.json()["detail"].lower()
    row = _consultation_row(task5_session_factory, consultation_id)
    assert row["status"] == 0
    assert _report_count(task5_session_factory, consultation_id) == 0


def test_complete_is_idempotent(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="task3-complete-idempotent",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )
    generator = _CountingReportGenerator(_successful_generator())
    _set_report_generator(generator)

    first = _complete(task5_client, headers, consultation_id)
    first_row = _consultation_row(task5_session_factory, consultation_id)
    second = _complete(task5_client, headers, consultation_id)
    second_row = _consultation_row(task5_session_factory, consultation_id)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["report"]["id"] == second.json()["report"]["id"]
    assert first_row["ended_at"] == second_row["ended_at"]
    assert generator.calls == 1
    assert _report_count(task5_session_factory, consultation_id) == 1


def test_complete_missing_or_foreign_consultation_returns_404(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    owner = seed_account(
        task5_session,
        username="task3-complete-owner",
        role_code="patient",
        with_patient=True,
    )
    other = seed_account(
        task5_session,
        username="task3-complete-other",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        owner.patient_id,
    )
    headers = _auth(_token(task5_token_service, other))

    assert _complete(task5_client, headers, consultation_id).status_code == 404
    assert _complete(task5_client, headers, 999999999).status_code == 404


def test_completed_consultation_cannot_accept_new_messages(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="task3-completed-send",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )
    _set_report_generator(_successful_generator())
    assert _complete(task5_client, headers, consultation_id).status_code == 200

    response = _send(
        task5_client,
        headers,
        consultation_id,
        content="结束后继续发送。",
        base_sequence_no=2,
    )

    assert response.status_code == 409


def test_cancel_ongoing_consultation_preserves_history(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="task3-cancel",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )
    before_messages = _message_count(task5_session_factory, consultation_id)

    response = _cancel(task5_client, headers, consultation_id)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "cancelled"
    assert body["endedAt"] is not None
    assert _message_count(task5_session_factory, consultation_id) == before_messages
    assert _report_count(task5_session_factory, consultation_id) == 0


def test_cancelled_consultation_blocks_messages_reports_and_completion(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="task3-cancelled-blocks",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )
    assert _cancel(task5_client, headers, consultation_id).status_code == 200

    send = _send(
        task5_client,
        headers,
        consultation_id,
        content="取消后发送。",
        base_sequence_no=2,
    )
    report = _retry_report(task5_client, headers, consultation_id)
    complete = _complete(task5_client, headers, consultation_id)

    assert send.status_code == 409
    assert report.status_code == 409
    assert complete.status_code == 409
    assert _report_count(task5_session_factory, consultation_id) == 0
    assert _message_count(task5_session_factory, consultation_id) == 2


def test_cancel_is_idempotent(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="task3-cancel-idempotent",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )

    first = _cancel(task5_client, headers, consultation_id)
    first_row = _consultation_row(task5_session_factory, consultation_id)
    second = _cancel(task5_client, headers, consultation_id)
    second_row = _consultation_row(task5_session_factory, consultation_id)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["status"] == "cancelled"
    assert second.json()["status"] == "cancelled"
    assert first_row["ended_at"] == second_row["ended_at"]
    assert _report_count(task5_session_factory, consultation_id) == 0


def test_completed_consultation_cannot_be_cancelled(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="task3-completed-cancel",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )
    _set_report_generator(_successful_generator())
    assert _complete(task5_client, headers, consultation_id).status_code == 200

    response = _cancel(task5_client, headers, consultation_id)

    assert response.status_code == 409


def test_cancel_missing_or_foreign_consultation_returns_404(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    owner = seed_account(
        task5_session,
        username="task3-cancel-owner",
        role_code="patient",
        with_patient=True,
    )
    other = seed_account(
        task5_session,
        username="task3-cancel-other",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        owner.patient_id,
    )
    headers = _auth(_token(task5_token_service, other))

    assert _cancel(task5_client, headers, consultation_id).status_code == 404
    assert _cancel(task5_client, headers, 999999999).status_code == 404


def test_send_and_complete_race_does_not_overwrite_completion(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="task3-send-complete-race",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )
    entered = Event()
    release = Event()
    _set_flow(
        _BlockingFlow(
            entered,
            release,
            reply="并发发送回复",
        )
    )
    _set_report_generator(_successful_generator())

    def send_in_new_client():
        with TestClient(app, raise_server_exceptions=False) as local_client:
            return _send(
                local_client,
                headers,
                consultation_id,
                content="并发发送。",
                base_sequence_no=2,
            )

    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(send_in_new_client)
    try:
        assert entered.wait(timeout=15)
        completed = _complete(task5_client, headers, consultation_id)
    finally:
        release.set()
        send_response = future.result(timeout=20)
        executor.shutdown(wait=True)

    assert completed.status_code == 200
    assert send_response.status_code == 409
    row = _consultation_row(task5_session_factory, consultation_id)
    assert row["status"] == 1
    assert _report_count(task5_session_factory, consultation_id) == 1


def test_cancel_and_send_race_does_not_add_messages(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="task3-cancel-send-race",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )
    entered = Event()
    release = Event()
    _set_flow(
        _BlockingFlow(
            entered,
            release,
            reply="并发发送回复",
        )
    )

    def send_in_new_client():
        with TestClient(app, raise_server_exceptions=False) as local_client:
            return _send(
                local_client,
                headers,
                consultation_id,
                content="取消并发发送。",
                base_sequence_no=2,
            )

    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(send_in_new_client)
    try:
        assert entered.wait(timeout=15)
        cancelled = _cancel(task5_client, headers, consultation_id)
    finally:
        release.set()
        send_response = future.result(timeout=20)
        executor.shutdown(wait=True)

    assert cancelled.status_code == 200
    assert send_response.status_code == 409
    row = _consultation_row(task5_session_factory, consultation_id)
    assert row["status"] == 2
    assert _message_count(task5_session_factory, consultation_id) == 2
    assert _report_count(task5_session_factory, consultation_id) == 0


def test_concurrent_complete_requests_create_one_report(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="task3-concurrent-complete",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )
    _set_report_generator(_RepeatableReportGenerator())

    def complete_in_new_client():
        with TestClient(app, raise_server_exceptions=False) as local_client:
            return _complete(local_client, headers, consultation_id)

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(lambda _: complete_in_new_client(), range(2)))

    assert [response.status_code for response in responses] == [200, 200]
    report_ids = {
        response.json()["report"]["id"]
        for response in responses
        if response.json().get("report") is not None
    }
    assert len(report_ids) == 1
    row = _consultation_row(task5_session_factory, consultation_id)
    assert row["status"] == 1
    assert _report_count(task5_session_factory, consultation_id) == 1
