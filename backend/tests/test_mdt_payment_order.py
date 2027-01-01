"""MDT fee-order migration and AI-payment regression tests."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError, OperationalError

from app.schemas.enums import RiskLevel
from app.schemas.mdt import MdtConsultationCreateRequest
from app.schemas.report import (
    DEFAULT_REPORT_DISCLAIMER,
    ReportContent,
    ReportSection,
)
from app.services.mdt_consultation_service import MdtConsultationService
from mdt_support import (
    auth_headers,
    create_payload,
    link_doctor_patient,
    seed_doctor,
    seed_patient,
)


def _create_mdt_consultation(session, patient_id: int, doctor_id: int) -> int:
    link_doctor_patient(session, doctor_id, patient_id)
    request = MdtConsultationCreateRequest.model_validate(
        create_payload(patient_id)
    )
    return MdtConsultationService(session).create(doctor_id, request).id


def _seed_ai_report(session) -> tuple[object, int, int]:
    patient = seed_patient(session)
    _, reviewer_doctor_id = seed_doctor(session)
    now = datetime.now(UTC).replace(tzinfo=None)
    ai_id = session.execute(
        text(
            "INSERT INTO ai_consultation "
            "(consultation_no, patient_id, title, status) "
            "VALUES (:consultation_no, :patient_id, :title, 1)"
        ),
        {
            "consultation_no": f"AIC-{uuid4().hex[:12].upper()}",
            "patient_id": patient.patient_id,
            "title": "AI 报告支付回归测试",
        },
    ).lastrowid
    content = ReportContent(
        summary="AI 报告支付回归测试摘要。",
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
        recommended_department=None,
        disclaimer=DEFAULT_REPORT_DISCLAIMER,
    )
    report_id = session.execute(
        text(
            "INSERT INTO medical_report "
            "(report_no, report_type, patient_id, reviewer_doctor_id, "
            "ai_consultation_id, title, summary, report_content, review_status, "
            "review_started_at, reviewed_at, published_at, version) "
            "VALUES (:report_no, 1, :patient_id, :reviewer_doctor_id, "
            ":ai_consultation_id, :title, :summary, :report_content, 1, "
            ":review_started_at, :reviewed_at, :published_at, 1)"
        ),
        {
            "report_no": f"RPT-AI-{uuid4().hex[:12].upper()}",
            "patient_id": patient.patient_id,
            "reviewer_doctor_id": reviewer_doctor_id,
            "ai_consultation_id": int(ai_id),
            "title": "AI 报告支付回归测试",
            "summary": content.summary,
            "report_content": json.dumps(
                content.model_dump(by_alias=True, mode="json"),
                ensure_ascii=False,
            ),
            "review_started_at": now,
            "reviewed_at": now,
            "published_at": now,
        },
    ).lastrowid
    session.commit()
    return patient, reviewer_doctor_id, int(report_id)


def test_payment_order_schema_has_consultation_ownership(
    test_database_engine,
) -> None:
    inspector = inspect(test_database_engine)
    columns = {
        column["name"]: column
        for column in inspector.get_columns("payment_order")
    }
    assert columns["report_id"]["nullable"] is True
    assert columns["mdt_consultation_id"]["nullable"] is True
    assert columns["active_mdt_consultation_id"]["computed"] is not None
    assert "active_report_id" in columns
    unique_names = {
        constraint["name"]
        for constraint in inspector.get_unique_constraints("payment_order")
    }
    assert "uk_payment_order_active_mdt" in unique_names
    assert "uk_payment_order_active_report" in unique_names


def test_mdt_fee_order_can_be_created_before_report_and_is_unique_per_consultation(
    task5_session,
) -> None:
    patient = seed_patient(task5_session)
    _, doctor_id = seed_doctor(task5_session)
    consultation_id = _create_mdt_consultation(
        task5_session,
        patient.patient_id,
        doctor_id,
    )
    assert task5_session.execute(
        text("SELECT COUNT(*) FROM medical_report")
    ).scalar_one() == 0

    task5_session.execute(
        text(
            "INSERT INTO payment_order "
            "(order_no, mdt_consultation_id, amount, currency, status, "
            "price_source, paid_at) "
            "VALUES (:order_no, :mdt_consultation_id, 88.00, 'CNY', 1, 2, "
            "CURRENT_TIMESTAMP)"
        ),
        {
            "order_no": f"PAY-MDT-{uuid4().hex[:12].upper()}",
            "mdt_consultation_id": consultation_id,
        },
    )
    task5_session.commit()
    paid = task5_session.execute(
        text(
            "SELECT report_id, mdt_consultation_id, active_report_id, "
            "active_mdt_consultation_id, price_source, status "
            "FROM payment_order WHERE mdt_consultation_id = :id"
        ),
        {"id": consultation_id},
    ).mappings().one()
    assert paid["report_id"] is None
    assert paid["mdt_consultation_id"] == consultation_id
    assert paid["active_report_id"] is None
    assert paid["active_mdt_consultation_id"] == consultation_id
    assert paid["price_source"] == 2
    assert paid["status"] == 1

    with pytest.raises(IntegrityError):
        task5_session.execute(
            text(
                "INSERT INTO payment_order "
                "(order_no, mdt_consultation_id, amount, currency, status, "
                "price_source) "
                "VALUES (:order_no, :mdt_consultation_id, 88.00, 'CNY', 0, 2)"
            ),
            {
                "order_no": f"PAY-MDT-{uuid4().hex[:12].upper()}",
                "mdt_consultation_id": consultation_id,
            },
        )
    task5_session.rollback()


def test_mdt_order_cannot_link_a_report_and_ai_order_requires_a_report(
    task5_session,
) -> None:
    patient, _, report_id = _seed_ai_report(task5_session)
    _, doctor_id = seed_doctor(task5_session)
    consultation_id = _create_mdt_consultation(
        task5_session,
        patient.patient_id,
        doctor_id,
    )
    now = datetime.now(UTC).replace(tzinfo=None)

    with pytest.raises((IntegrityError, OperationalError)):
        task5_session.execute(
            text(
                "INSERT INTO payment_order "
                "(order_no, report_id, amount, currency, status, price_source, "
                "closed_at) "
                "VALUES (:order_no, :report_id, 88.00, 'CNY', 2, 2, :closed_at)"
            ),
            {
                "order_no": f"PAY-MDT-{uuid4().hex[:12].upper()}",
                "report_id": report_id,
                "closed_at": now,
            },
        )
    task5_session.rollback()

    with pytest.raises((IntegrityError, OperationalError)):
        task5_session.execute(
            text(
                "INSERT INTO payment_order "
                "(order_no, mdt_consultation_id, amount, currency, status, "
                "price_source) "
                "VALUES (:order_no, :mdt_consultation_id, 88.00, 'CNY', 0, 1)"
            ),
            {
                "order_no": f"PAY-AI-{uuid4().hex[:12].upper()}",
                "mdt_consultation_id": consultation_id,
            },
        )
    task5_session.rollback()


def test_paid_ai_report_order_still_unlocks_patient_report_content(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient, _, report_id = _seed_ai_report(task5_session)
    order_no = f"PAY-AI-{uuid4().hex[:12].upper()}"
    task5_session.execute(
        text(
            "INSERT INTO payment_order "
            "(order_no, report_id, amount, currency, status, price_source, "
            "paid_at) "
            "VALUES (:order_no, :report_id, 19.90, 'CNY', 1, 1, "
            "CURRENT_TIMESTAMP)"
        ),
        {"order_no": order_no, "report_id": report_id},
    )
    task5_session.commit()

    response = task5_client.get(
        f"/api/medical-reports/{report_id}",
        headers=auth_headers(task5_token_service, patient),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["reportType"] == "ai_consultation"
    assert body["contentAvailable"] is True
    assert body["content"]["summary"] == "AI 报告支付回归测试摘要。"
