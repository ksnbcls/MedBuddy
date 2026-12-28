"""AI medical-report persistence, idempotency, and access-control tests."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai.consultation.report_generator import ReportGenerator
from app.ai.fake_llm import FakeLLM
from app.ai.llm import LLMError, LLMResponse
from app.api.dependencies import get_report_generator
from app.main import app
from app.models.report import MedicalReport
from app.schemas.consultation_state import (
    ConsultationState,
    PatientReportedInfo,
    RedFlag,
    SymptomInfo,
)
from app.schemas.enums import RiskLevel
from app.schemas.report import (
    DEFAULT_REPORT_DISCLAIMER,
    ReportContent,
    ReportSection,
)
from app.services.ai_consultation_context import serialize_consultation_state
from task5_support import seed_account


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _token(token_service, account) -> str:
    token, _ = token_service.create_access_token(account.account_id)
    return token


def _narrative() -> dict:
    return {
        "aiInferences": [
            {
                "statement": "建议关注胸闷持续时间和活动后变化",
                "basis": "患者自述反复胸闷",
                "confidence": "medium",
            }
        ],
        "generalAdvice": ["注意休息，避免剧烈活动。"],
        "followUp": ["如症状加重，请及时就医。"],
        "recommendedDepartment": "心血管内科",
    }


def _generator(response: LLMResponse | LLMError) -> ReportGenerator:
    return ReportGenerator(FakeLLM([response]))


def _successful_generator() -> ReportGenerator:
    return _generator(
        LLMResponse(
            content=json.dumps(_narrative(), ensure_ascii=False)
        )
    )


class _CountingReportGenerator:
    def __init__(self, inner: ReportGenerator) -> None:
        self._inner = inner
        self.calls = 0

    def generate(self, context) -> ReportContent:
        self.calls += 1
        return self._inner.generate(context)


class _BarrierReportGenerator:
    def __init__(self, barrier: Barrier) -> None:
        self._barrier = barrier

    def generate(self, context) -> ReportContent:
        self._barrier.wait(timeout=15)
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


def _set_report_generator(generator) -> None:
    app.dependency_overrides[get_report_generator] = lambda: generator


def _insert_consultation(
    session,
    patient_id: int,
    *,
    status: int = 1,
    should_end: bool = True,
    information_gaps: list[str] | None = None,
    risk_level: RiskLevel = RiskLevel.low,
    risk_advice: str | None = None,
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
        risk_level=risk_level,
        should_suggest_end=should_end,
    )
    if risk_level in {RiskLevel.high, RiskLevel.emergency}:
        state.red_flags = [
            RedFlag(
                symptom="持续胸痛",
                level=risk_level,
                rationale="需要优先评估的风险信号",
            )
        ]
    ended_at = (
        datetime.now(UTC).replace(tzinfo=None)
        if status in {1, 2}
        else None
    )
    result = session.execute(
        text(
            "INSERT INTO ai_consultation "
            "(consultation_no, patient_id, title, chief_complaint, "
            "state_json, skill_id, risk_advice, status, ended_at) "
            "VALUES (:consultation_no, :patient_id, :title, :chief_complaint, "
            ":state_json, 'general', :risk_advice, :status, :ended_at)"
        ),
        {
            "consultation_no": f"TEST-{uuid4().hex[:16].upper()}",
            "patient_id": patient_id,
            "title": "Task2 报告测试问诊",
            "chief_complaint": "反复胸闷两周",
            "state_json": serialize_consultation_state(state),
            "risk_advice": risk_advice,
            "status": status,
            "ended_at": ended_at,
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


def _report_content() -> ReportContent:
    return ReportContent(
        summary="本次问诊的测试报告摘要。",
        sections=[
            ReportSection(
                key="chief_complaint",
                title="主诉",
                items=["患者自述反复胸闷两周。"],
            )
        ],
        advice=["注意休息，症状加重时及时就医。"],
        conclusion="本报告为测试报告，需由医生结合面诊判断。",
        follow_up=["如症状变化，请及时复诊。"],
        information_gaps=[],
        risk_level=RiskLevel.low,
        recommended_department="心血管内科",
        disclaimer=DEFAULT_REPORT_DISCLAIMER,
    )


def _insert_report(
    session,
    *,
    patient_id: int,
    consultation_id: int,
    review_status: int = 0,
) -> int:
    report = MedicalReport(
        report_no=f"RPT-AI-{uuid4().hex[:16].upper()}",
        report_type=1,
        patient_id=patient_id,
        ai_consultation_id=consultation_id,
        title="AI 问诊报告 · 测试",
        summary="测试报告摘要",
        report_content=_report_content().model_dump(
            by_alias=True,
            mode="json",
        ),
        review_status=review_status,
        version=1,
    )
    session.add(report)
    session.commit()
    return int(report.id)


def _seed_doctor(session) -> int:
    account = seed_account(
        session,
        username=f"report-doctor-{uuid4().hex[:10]}",
        role_code="doctor",
        with_patient=False,
    )
    result = session.execute(
        text(
            "INSERT INTO doctor "
            "(account_id, doctor_no, real_name, gender, status) "
            "VALUES (:account_id, :doctor_no, :real_name, 'unknown', 1)"
        ),
        {
            "account_id": account.account_id,
            "doctor_no": f"D{uuid4().hex[:12].upper()}",
            "real_name": "Task2 测试医生",
        },
    )
    doctor_id = int(result.lastrowid)
    session.commit()
    return doctor_id


def _approve_report(
    session,
    report_id: int,
    doctor_id: int,
    *,
    publish: bool = True,
) -> None:
    published_at_sql = "CURRENT_TIMESTAMP" if publish else "NULL"
    session.execute(
        text(
            "UPDATE medical_report SET review_status = 1, "
            "reviewer_doctor_id = :doctor_id, "
            "review_started_at = CURRENT_TIMESTAMP, "
            "reviewed_at = CURRENT_TIMESTAMP, "
            f"published_at = {published_at_sql} "
            "WHERE id = :report_id"
        ),
        {"report_id": report_id, "doctor_id": doctor_id},
    )
    session.commit()


def _pay_report(session, report_id: int) -> None:
    session.execute(
        text(
            "INSERT INTO payment_order "
            "(order_no, report_id, amount, status, price_source, "
            "payment_channel, payment_trade_no, paid_at) "
            "VALUES (:order_no, :report_id, 19.90, 1, 1, "
            "'test', :trade_no, CURRENT_TIMESTAMP)"
        ),
        {
            "order_no": f"PAY-{uuid4().hex[:16].upper()}",
            "report_id": report_id,
            "trade_no": f"TRADE-{uuid4().hex[:16].upper()}",
        },
    )
    session.commit()


def _post_report(client, headers, consultation_id: int):
    return client.post(
        f"/api/ai-consultations/{consultation_id}/report",
        headers=headers,
    )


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


def test_completed_consultation_generates_and_persists_pending_report(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="report-generate",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )
    headers = _auth(_token(task5_token_service, account))
    _set_report_generator(_successful_generator())

    response = _post_report(
        task5_client,
        headers,
        consultation_id,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["reportNo"].startswith("RPT-AI-")
    assert body["reportType"] == "ai_consultation"
    assert body["aiConsultationId"] == consultation_id
    assert body["title"].startswith("AI 问诊报告 · ")
    assert body["reviewStatus"] == "pending_review"
    assert body["contentAvailable"] is False
    assert body["content"] is None

    with task5_session_factory() as session:
        row = session.execute(
            text(
                "SELECT report_type, patient_id, ai_consultation_id, "
                "review_status, reviewer_doctor_id, published_at, "
                "report_content, summary FROM medical_report "
                "WHERE id = :report_id"
            ),
            {"report_id": body["id"]},
        ).mappings().one()
        order_count = session.execute(
            text(
                "SELECT COUNT(*) FROM payment_order "
                "WHERE report_id = :report_id"
            ),
            {"report_id": body["id"]},
        ).scalar_one()

    assert row["report_type"] == 1
    assert row["patient_id"] == account.patient_id
    assert row["ai_consultation_id"] == consultation_id
    assert row["review_status"] == 0
    assert row["reviewer_doctor_id"] is None
    assert row["published_at"] is None
    stored_content = row["report_content"]
    if isinstance(stored_content, str):
        stored_content = json.loads(stored_content)
    parsed = ReportContent.model_validate(stored_content)
    assert row["summary"] == parsed.summary
    assert row["summary"]
    assert order_count == 0
    assert _report_count(task5_session_factory, consultation_id) == 1


def test_stored_report_content_is_valid_json_and_keeps_expected_structure(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="report-content",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )
    _set_report_generator(_successful_generator())
    response = _post_report(
        task5_client,
        _auth(_token(task5_token_service, account)),
        consultation_id,
    )
    assert response.status_code == 200
    report_id = response.json()["id"]

    with task5_session_factory() as session:
        row = session.execute(
            text(
                "SELECT report_content FROM medical_report "
                "WHERE id = :report_id"
            ),
            {"report_id": report_id},
        ).mappings().one()
    content = row["report_content"]
    if isinstance(content, str):
        content = json.loads(content)
    parsed = ReportContent.model_validate(content)
    assert parsed.risk_level == RiskLevel.low
    assert parsed.summary
    assert "胸闷" in parsed.summary
    assert parsed.sections[0].key == "chief_complaint"
    assert parsed.advice == ["注意休息，避免剧烈活动。"]
    assert content["disclaimer"] == DEFAULT_REPORT_DISCLAIMER
    assert "riskLevel" in content
    assert "informationGaps" in content


def test_duplicate_generation_returns_existing_without_second_model_call(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="report-duplicate",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )
    generator = _CountingReportGenerator(_successful_generator())
    _set_report_generator(generator)
    headers = _auth(_token(task5_token_service, account))

    first = _post_report(task5_client, headers, consultation_id)
    second = _post_report(task5_client, headers, consultation_id)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert generator.calls == 1
    assert _report_count(task5_session_factory, consultation_id) == 1


@pytest.mark.parametrize("status", [0, 2])
def test_generation_rejects_ongoing_or_cancelled_consultation(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
    status: int,
) -> None:
    account = seed_account(
        task5_session,
        username=f"report-status-{status}",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
        status=status,
    )
    headers = _auth(_token(task5_token_service, account))

    response = _post_report(task5_client, headers, consultation_id)

    assert response.status_code == 409
    assert _report_count(task5_session_factory, consultation_id) == 0


@pytest.mark.parametrize(
    ("should_end", "gaps"),
    [(False, []), (True, ["相关检查结果"])],
)
def test_generation_rejects_insufficient_completed_consultation(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
    should_end: bool,
    gaps: list[str],
) -> None:
    account = seed_account(
        task5_session,
        username=f"report-insufficient-{should_end}-{len(gaps)}",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
        should_end=should_end,
        information_gaps=gaps,
    )
    headers = _auth(_token(task5_token_service, account))

    response = _post_report(task5_client, headers, consultation_id)

    assert response.status_code == 409
    assert _report_count(task5_session_factory, consultation_id) == 0


def test_missing_or_foreign_consultation_returns_404(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    owner = seed_account(
        task5_session,
        username="report-cross-owner",
        role_code="patient",
        with_patient=True,
    )
    other = seed_account(
        task5_session,
        username="report-cross-other",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        owner.patient_id,
    )
    headers = _auth(_token(task5_token_service, other))

    foreign = _post_report(task5_client, headers, consultation_id)
    missing = _post_report(task5_client, headers, 999999999)

    assert foreign.status_code == 404
    assert missing.status_code == 404
    assert _report_count(task5_session_factory, consultation_id) == 0


def test_concurrent_generation_persists_one_report(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="report-concurrent",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )
    headers = _auth(_token(task5_token_service, account))
    barrier = Barrier(2)
    _set_report_generator(_BarrierReportGenerator(barrier))

    def send_in_new_client():
        with TestClient(app, raise_server_exceptions=False) as local_client:
            return _post_report(
                local_client,
                headers,
                consultation_id,
            )

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(lambda _: send_in_new_client(), range(2)))

    assert [response.status_code for response in responses] == [200, 200]
    assert len({response.json()["id"] for response in responses}) == 1
    assert _report_count(task5_session_factory, consultation_id) == 1


def test_llm_failure_does_not_create_report(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="report-llm-failure",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )
    _set_report_generator(
        _generator(LLMError("simulated report model failure"))
    )
    response = _post_report(
        task5_client,
        _auth(_token(task5_token_service, account)),
        consultation_id,
    )

    assert response.status_code == 503
    assert _report_count(task5_session_factory, consultation_id) == 0
    with task5_session_factory() as session:
        status = session.execute(
            text(
                "SELECT status FROM ai_consultation WHERE id = :id"
            ),
            {"id": consultation_id},
        ).scalar_one()
    assert status == 1


def test_invalid_report_model_output_does_not_create_report(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="report-invalid-schema",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )
    _set_report_generator(
        _generator(LLMResponse(content='{"aiInferences": "not-a-list"}'))
    )
    response = _post_report(
        task5_client,
        _auth(_token(task5_token_service, account)),
        consultation_id,
    )

    assert response.status_code == 502
    assert _report_count(task5_session_factory, consultation_id) == 0


def test_database_insert_failure_does_not_create_report(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
    monkeypatch,
) -> None:
    account = seed_account(
        task5_session,
        username="report-db-failure",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
    )
    _set_report_generator(_successful_generator())

    def fail_commit(self) -> None:
        raise SQLAlchemyError("simulated report insert failure")

    monkeypatch.setattr(Session, "commit", fail_commit)
    response = _post_report(
        task5_client,
        _auth(_token(task5_token_service, account)),
        consultation_id,
    )

    assert response.status_code == 503
    assert _report_count(task5_session_factory, consultation_id) == 0
    with task5_session_factory() as session:
        status = session.execute(
            text(
                "SELECT status FROM ai_consultation WHERE id = :id"
            ),
            {"id": consultation_id},
        ).scalar_one()
    assert status == 1


def test_high_risk_advice_is_preserved_in_stored_report(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    account = seed_account(
        task5_session,
        username="report-high-risk",
        role_code="patient",
        with_patient=True,
    )
    risk_advice = "高风险建议：请尽快前往医院急诊评估。"
    consultation_id = _insert_consultation(
        task5_session,
        account.patient_id,
        risk_level=RiskLevel.high,
        risk_advice=risk_advice,
    )
    _set_report_generator(_successful_generator())
    response = _post_report(
        task5_client,
        _auth(_token(task5_token_service, account)),
        consultation_id,
    )
    assert response.status_code == 200

    with task5_session_factory() as session:
        content = session.execute(
            text(
                "SELECT report_content FROM medical_report "
                "WHERE id = :report_id"
            ),
            {"report_id": response.json()["id"]},
        ).scalar_one()
    if isinstance(content, str):
        content = json.loads(content)
    assert content["riskLevel"] == "high"
    assert content["advice"] == [risk_advice]


def test_report_list_is_isolated_and_ignores_patient_id_query(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient_a = seed_account(
        task5_session,
        username="report-list-a",
        role_code="patient",
        with_patient=True,
    )
    patient_b = seed_account(
        task5_session,
        username="report-list-b",
        role_code="patient",
        with_patient=True,
    )
    consultation_a = _insert_consultation(
        task5_session,
        patient_a.patient_id,
    )
    consultation_b = _insert_consultation(
        task5_session,
        patient_b.patient_id,
    )
    report_a = _insert_report(
        task5_session,
        patient_id=patient_a.patient_id,
        consultation_id=consultation_a,
    )
    report_b = _insert_report(
        task5_session,
        patient_id=patient_b.patient_id,
        consultation_id=consultation_b,
    )

    listed = task5_client.get(
        f"/api/medical-reports?patientId={patient_b.patient_id}",
        headers=_auth(_token(task5_token_service, patient_a)),
    )
    other = task5_client.get(
        "/api/medical-reports",
        headers=_auth(_token(task5_token_service, patient_b)),
    )

    assert listed.status_code == 200
    body = listed.json()
    assert body["total"] == 1
    assert [item["id"] for item in body["items"]] == [report_a]
    assert "content" not in body["items"][0]
    assert other.status_code == 200
    assert [item["id"] for item in other.json()["items"]] == [report_b]


def test_report_detail_is_isolated_by_patient(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    owner = seed_account(
        task5_session,
        username="report-detail-owner",
        role_code="patient",
        with_patient=True,
    )
    other = seed_account(
        task5_session,
        username="report-detail-other",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        owner.patient_id,
    )
    report_id = _insert_report(
        task5_session,
        patient_id=owner.patient_id,
        consultation_id=consultation_id,
    )

    foreign = task5_client.get(
        f"/api/medical-reports/{report_id}",
        headers=_auth(_token(task5_token_service, other)),
    )
    own = task5_client.get(
        f"/api/medical-reports/{report_id}",
        headers=_auth(_token(task5_token_service, owner)),
    )

    assert foreign.status_code == 404
    assert own.status_code == 200
    assert own.json()["id"] == report_id


def test_pending_report_does_not_expose_content(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient = seed_account(
        task5_session,
        username="report-pending",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        patient.patient_id,
    )
    report_id = _insert_report(
        task5_session,
        patient_id=patient.patient_id,
        consultation_id=consultation_id,
    )

    response = task5_client.get(
        f"/api/medical-reports/{report_id}",
        headers=_auth(_token(task5_token_service, patient)),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["reviewStatus"] == "pending_review"
    assert body["contentAvailable"] is False
    assert body["content"] is None


def test_approved_unpaid_report_does_not_expose_content(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient = seed_account(
        task5_session,
        username="report-approved-unpaid",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        patient.patient_id,
    )
    report_id = _insert_report(
        task5_session,
        patient_id=patient.patient_id,
        consultation_id=consultation_id,
    )
    doctor_id = _seed_doctor(task5_session)
    _approve_report(task5_session, report_id, doctor_id)

    response = task5_client.get(
        f"/api/medical-reports/{report_id}",
        headers=_auth(_token(task5_token_service, patient)),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["reviewStatus"] == "approved"
    assert body["contentAvailable"] is False
    assert body["content"] is None


def test_paid_but_unapproved_report_does_not_expose_content(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient = seed_account(
        task5_session,
        username="report-paid-unapproved",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        patient.patient_id,
    )
    report_id = _insert_report(
        task5_session,
        patient_id=patient.patient_id,
        consultation_id=consultation_id,
    )
    _pay_report(task5_session, report_id)

    response = task5_client.get(
        f"/api/medical-reports/{report_id}",
        headers=_auth(_token(task5_token_service, patient)),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["reviewStatus"] == "pending_review"
    assert body["contentAvailable"] is False
    assert body["content"] is None


def test_approved_paid_unpublished_report_does_not_expose_content(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient = seed_account(
        task5_session,
        username="report-paid-unpublished",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        patient.patient_id,
    )
    report_id = _insert_report(
        task5_session,
        patient_id=patient.patient_id,
        consultation_id=consultation_id,
    )
    doctor_id = _seed_doctor(task5_session)
    _approve_report(task5_session, report_id, doctor_id, publish=False)
    _pay_report(task5_session, report_id)

    response = task5_client.get(
        f"/api/medical-reports/{report_id}",
        headers=_auth(_token(task5_token_service, patient)),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["reviewStatus"] == "approved"
    assert body["publishedAt"] is None
    assert body["contentAvailable"] is False
    assert body["content"] is None

    listed = task5_client.get(
        "/api/medical-reports",
        headers=_auth(_token(task5_token_service, patient)),
    )
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["items"]] == [report_id]
    assert listed.json()["items"][0]["contentAvailable"] is False


def test_approved_paid_report_exposes_content(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient = seed_account(
        task5_session,
        username="report-approved-paid",
        role_code="patient",
        with_patient=True,
    )
    consultation_id = _insert_consultation(
        task5_session,
        patient.patient_id,
    )
    report_id = _insert_report(
        task5_session,
        patient_id=patient.patient_id,
        consultation_id=consultation_id,
    )
    doctor_id = _seed_doctor(task5_session)
    _approve_report(task5_session, report_id, doctor_id)
    _pay_report(task5_session, report_id)

    response = task5_client.get(
        f"/api/medical-reports/{report_id}",
        headers=_auth(_token(task5_token_service, patient)),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["reviewStatus"] == "approved"
    assert body["contentAvailable"] is True
    assert isinstance(body["content"], dict)
    assert body["content"]["riskLevel"] == "low"
    assert body["content"]["summary"] == "本次问诊的测试报告摘要。"
    assert body["content"]["disclaimer"] == DEFAULT_REPORT_DISCLAIMER


def test_report_endpoints_require_patient_role(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    doctor = seed_account(
        task5_session,
        username="report-doctor-forbidden",
        role_code="doctor",
        with_patient=False,
    )
    headers = _auth(_token(task5_token_service, doctor))

    list_response = task5_client.get(
        "/api/medical-reports",
        headers=headers,
    )
    no_auth_list = task5_client.get("/api/medical-reports")
    no_auth_generate = task5_client.post(
        "/api/ai-consultations/999999/report"
    )

    assert list_response.status_code == 403
    assert no_auth_list.status_code == 401
    assert no_auth_generate.status_code == 401
