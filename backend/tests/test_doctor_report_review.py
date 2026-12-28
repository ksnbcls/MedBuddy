"""Task 4 doctor AI report review, permission, audit, and concurrency tests."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.models.report import MedicalReport
from app.schemas.consultation_state import (
    ConsultationState,
    PatientReportedInfo,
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


def _seed_patient(session, username: str):
    return seed_account(
        session,
        username=username,
        role_code="patient",
        with_patient=True,
    )


def _seed_doctor(session, username: str):
    account = seed_account(
        session,
        username=username,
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
            "real_name": f"Doctor {username}",
        },
    )
    doctor_id = int(result.lastrowid)
    session.commit()
    return account, doctor_id


def _insert_relation(session, doctor_id: int, patient_id: int) -> None:
    session.execute(
        text(
            "INSERT INTO doctor_patient_relation "
            "(doctor_id, patient_id, initiator, status, handled_at) "
            "VALUES (:doctor_id, :patient_id, 'patient', 'accepted', "
            "CURRENT_TIMESTAMP)"
        ),
        {
            "doctor_id": doctor_id,
            "patient_id": patient_id,
        },
    )
    session.commit()


def _insert_consultation(session, patient_id: int) -> int:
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
        information_gaps=[],
        risk_level=RiskLevel.low,
        should_suggest_end=True,
    )
    result = session.execute(
        text(
            "INSERT INTO ai_consultation "
            "(consultation_no, patient_id, title, chief_complaint, "
            "state_json, skill_id, status, ended_at) "
            "VALUES (:consultation_no, :patient_id, :title, "
            ":chief_complaint, :state_json, 'general', 1, "
            "CURRENT_TIMESTAMP)"
        ),
        {
            "consultation_no": f"TEST-{uuid4().hex[:16].upper()}",
            "patient_id": patient_id,
            "title": "Task4 医生审核测试问诊",
            "chief_complaint": "反复胸闷两周",
            "state_json": serialize_consultation_state(state),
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


def _insert_report(
    session,
    *,
    patient_id: int,
    consultation_id: int,
    reviewer_doctor_id: int | None = None,
    preferred_reviewer_doctor_id: int | None = None,
) -> int:
    report = MedicalReport(
        report_no=f"RPT-AI-{uuid4().hex[:16].upper()}",
        report_type=1,
        patient_id=patient_id,
        ai_consultation_id=consultation_id,
        title="AI 问诊报告 · 医生审核测试",
        summary="测试报告摘要",
        report_content=_report_content().model_dump(
            by_alias=True,
            mode="json",
        ),
        review_status=0,
        reviewer_doctor_id=reviewer_doctor_id,
        preferred_reviewer_doctor_id=preferred_reviewer_doctor_id,
        version=1,
    )
    session.add(report)
    session.commit()
    return int(report.id)


def _insert_task(
    session,
    *,
    report_id: int,
    doctor_id: int,
    status: int = 0,
) -> int:
    if status == 0:
        result = session.execute(
            text(
                "INSERT INTO report_review_task "
                "(report_id, doctor_id, status) "
                "VALUES (:report_id, :doctor_id, 0)"
            ),
            {"report_id": report_id, "doctor_id": doctor_id},
        )
    else:
        result = session.execute(
            text(
                "INSERT INTO report_review_task "
                "(report_id, doctor_id, status, accepted_at) "
                "VALUES (:report_id, :doctor_id, 1, CURRENT_TIMESTAMP)"
            ),
            {"report_id": report_id, "doctor_id": doctor_id},
        )
    session.commit()
    return int(result.lastrowid)


def _insert_mdt_report(
    session,
    *,
    patient_id: int,
) -> int:
    consultation_id = int(
        session.execute(
            text(
                "INSERT INTO mdt_consultation "
                "(consultation_no, patient_id, topic, scheduled_at, status) "
                "VALUES (:consultation_no, :patient_id, :topic, "
                "CURRENT_TIMESTAMP, 2)"
            ),
            {
                "consultation_no": f"MDT-{uuid4().hex[:16].upper()}",
                "patient_id": patient_id,
                "topic": "Task4 MDT 过滤测试",
            },
        ).lastrowid
    )
    report = MedicalReport(
        report_no=f"RPT-MDT-{uuid4().hex[:16].upper()}",
        report_type=2,
        patient_id=patient_id,
        ai_consultation_id=None,
        mdt_consultation_id=consultation_id,
        title="MDT 会诊报告 · 测试",
        summary="测试 MDT 报告",
        report_content=_report_content().model_dump(
            by_alias=True,
            mode="json",
        ),
        review_status=0,
        version=1,
    )
    session.add(report)
    session.commit()
    return int(report.id)


def _report_row(session_factory, report_id: int) -> dict:
    with session_factory() as session:
        return dict(
            session.execute(
                text(
                    "SELECT review_status, reviewer_doctor_id, "
                    "reviewer_comment, review_started_at, reviewed_at, "
                    "published_at FROM medical_report WHERE id = :id"
                ),
                {"id": report_id},
            ).mappings().one()
        )


def _task_rows(session_factory, report_id: int) -> list[dict]:
    with session_factory() as session:
        return [
            dict(row)
            for row in session.execute(
                text(
                    "SELECT id, doctor_id, status, outcome, reason, "
                    "accepted_at, completed_at, closed_at "
                    "FROM report_review_task WHERE report_id = :id "
                    "ORDER BY id ASC"
                ),
                {"id": report_id},
            ).mappings().all()
        ]


def _audit_rows(session_factory, report_id: int) -> list[dict]:
    with session_factory() as session:
        return [
            dict(row)
            for row in session.execute(
                text(
                    "SELECT operator_account_id, operation_module, "
                    "operation_type, target_type, target_id, "
                    "operation_description, operation_result, detail "
                    "FROM audit_log WHERE target_type = 'MEDICAL_REPORT' "
                    "AND target_id = :id ORDER BY id ASC"
                ),
                {"id": report_id},
            ).mappings().all()
        ]


def _payment_count(session_factory, report_id: int) -> int:
    with session_factory() as session:
        return int(
            session.execute(
                text(
                    "SELECT COUNT(*) FROM payment_order "
                    "WHERE report_id = :id"
                ),
                {"id": report_id},
            ).scalar_one()
        )


def _pending(client, headers):
    return client.get(
        "/api/doctor/medical-reports/pending",
        headers=headers,
    )


def _detail(client, headers, report_id: int):
    return client.get(
        f"/api/doctor/medical-reports/{report_id}",
        headers=headers,
    )


def _approve(client, headers, report_id: int, payload=None):
    return client.post(
        f"/api/doctor/medical-reports/{report_id}/approve",
        headers=headers,
        json=payload,
    )


def _return(client, headers, report_id: int, payload=None):
    return client.post(
        f"/api/doctor/medical-reports/{report_id}/return",
        headers=headers,
        json=payload,
    )


def test_pending_queue_is_scoped_to_doctor_relationships(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient_a = _seed_patient(task5_session, "doctor-review-patient-a")
    patient_b = _seed_patient(task5_session, "doctor-review-patient-b")
    doctor_a, doctor_a_id = _seed_doctor(task5_session, "doctor-review-a")
    doctor_b, doctor_b_id = _seed_doctor(task5_session, "doctor-review-b")
    _insert_relation(task5_session, doctor_a_id, patient_a.patient_id)
    _insert_relation(task5_session, doctor_b_id, patient_b.patient_id)
    report_a = _insert_report(
        task5_session,
        patient_id=patient_a.patient_id,
        consultation_id=_insert_consultation(
            task5_session,
            patient_a.patient_id,
        ),
    )
    report_b = _insert_report(
        task5_session,
        patient_id=patient_b.patient_id,
        consultation_id=_insert_consultation(
            task5_session,
            patient_b.patient_id,
        ),
    )

    response_a = _pending(
        task5_client,
        _auth(_token(task5_token_service, doctor_a)),
    )
    response_b = _pending(
        task5_client,
        _auth(_token(task5_token_service, doctor_b)),
    )

    assert response_a.status_code == 200
    assert response_b.status_code == 200
    body_a = response_a.json()
    body_b = response_b.json()
    assert body_a["total"] == 1
    assert [item["id"] for item in body_a["items"]] == [report_a]
    assert "content" not in body_a["items"][0]
    assert body_b["total"] == 1
    assert [item["id"] for item in body_b["items"]] == [report_b]
    assert _detail(
        task5_client,
        _auth(_token(task5_token_service, doctor_a)),
        report_b,
    ).status_code == 404


def test_assigned_task_takes_precedence_over_relation(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient = _seed_patient(task5_session, "doctor-review-task-patient")
    related_doctor, related_doctor_id = _seed_doctor(
        task5_session,
        "doctor-review-related",
    )
    assigned_doctor, assigned_doctor_id = _seed_doctor(
        task5_session,
        "doctor-review-assigned",
    )
    _insert_relation(task5_session, related_doctor_id, patient.patient_id)
    report_id = _insert_report(
        task5_session,
        patient_id=patient.patient_id,
        consultation_id=_insert_consultation(
            task5_session,
            patient.patient_id,
        ),
    )
    _insert_task(
        task5_session,
        report_id=report_id,
        doctor_id=assigned_doctor_id,
        status=1,
    )

    related_pending = _pending(
        task5_client,
        _auth(_token(task5_token_service, related_doctor)),
    )
    assigned_pending = _pending(
        task5_client,
        _auth(_token(task5_token_service, assigned_doctor)),
    )

    assert related_pending.status_code == 200
    assert related_pending.json()["items"] == []
    assert assigned_pending.status_code == 200
    assert [item["id"] for item in assigned_pending.json()["items"]] == [
        report_id
    ]
    assert _detail(
        task5_client,
        _auth(_token(task5_token_service, related_doctor)),
        report_id,
    ).status_code == 404
    assert _detail(
        task5_client,
        _auth(_token(task5_token_service, assigned_doctor)),
        report_id,
    ).status_code == 200


def test_assigned_reviewer_can_access_without_relation(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient = _seed_patient(task5_session, "doctor-review-assigned-patient")
    doctor, doctor_id = _seed_doctor(
        task5_session,
        "doctor-review-formal",
    )
    report_id = _insert_report(
        task5_session,
        patient_id=patient.patient_id,
        consultation_id=_insert_consultation(
            task5_session,
            patient.patient_id,
        ),
        reviewer_doctor_id=doctor_id,
    )

    pending = _pending(
        task5_client,
        _auth(_token(task5_token_service, doctor)),
    )
    detail = _detail(
        task5_client,
        _auth(_token(task5_token_service, doctor)),
        report_id,
    )

    assert pending.status_code == 200
    assert [item["id"] for item in pending.json()["items"]] == [report_id]
    assert detail.status_code == 200


def test_doctor_detail_contains_full_draft_and_consultation_history(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient = _seed_patient(task5_session, "doctor-review-detail-patient")
    doctor, doctor_id = _seed_doctor(
        task5_session,
        "doctor-review-detail",
    )
    _insert_relation(task5_session, doctor_id, patient.patient_id)
    report_id = _insert_report(
        task5_session,
        patient_id=patient.patient_id,
        consultation_id=_insert_consultation(
            task5_session,
            patient.patient_id,
        ),
    )

    response = _detail(
        task5_client,
        _auth(_token(task5_token_service, doctor)),
        report_id,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["reviewStatus"] == "pending_review"
    assert body["content"]["summary"] == "本次问诊的测试报告摘要。"
    assert body["patient"]["realName"].startswith("Task5 ")
    assert body["patient"]["id"] == patient.patient_id
    assert body["consultation"]["status"] == "completed"
    assert [message["sequenceNo"] for message in body["messages"]] == [1, 2]
    assert body["messages"][0]["senderType"] == "patient"
    assert body["messages"][1]["senderType"] == "main_agent"


def test_approve_publishes_report_reuses_task_and_writes_audit(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    patient = _seed_patient(task5_session, "doctor-review-approve-patient")
    doctor, doctor_id = _seed_doctor(
        task5_session,
        "doctor-review-approve",
    )
    _insert_relation(task5_session, doctor_id, patient.patient_id)
    report_id = _insert_report(
        task5_session,
        patient_id=patient.patient_id,
        consultation_id=_insert_consultation(
            task5_session,
            patient.patient_id,
        ),
    )
    task_id = _insert_task(
        task5_session,
        report_id=report_id,
        doctor_id=doctor_id,
        status=0,
    )

    response = _approve(
        task5_client,
        _auth(_token(task5_token_service, doctor)),
        report_id,
        {"comment": "审核通过。"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["reviewStatus"] == "approved"
    assert body["reviewerDoctorId"] == doctor_id
    assert body["reviewerComment"] == "审核通过。"
    assert body["publishedAt"] is not None
    assert body["content"]["summary"] == "本次问诊的测试报告摘要。"

    row = _report_row(task5_session_factory, report_id)
    assert row["review_status"] == 1
    assert row["reviewer_doctor_id"] == doctor_id
    assert row["reviewer_comment"] == "审核通过。"
    assert row["review_started_at"] is not None
    assert row["reviewed_at"] is not None
    assert row["published_at"] is not None
    assert row["published_at"] >= row["reviewed_at"]

    tasks = _task_rows(task5_session_factory, report_id)
    assert len(tasks) == 1
    assert tasks[0]["id"] == task_id
    assert tasks[0]["status"] == 3
    assert tasks[0]["outcome"] == 1
    assert tasks[0]["accepted_at"] is not None
    assert tasks[0]["completed_at"] is not None
    assert tasks[0]["closed_at"] is not None

    audits = _audit_rows(task5_session_factory, report_id)
    assert len(audits) == 1
    assert audits[0]["operator_account_id"] == doctor.account_id
    assert audits[0]["operation_module"] == "DOCTOR_REVIEW"
    assert audits[0]["operation_type"] == "APPROVE"
    assert audits[0]["target_type"] == "MEDICAL_REPORT"
    assert audits[0]["target_id"] == report_id
    assert audits[0]["operation_result"] == 1
    detail = audits[0]["detail"]
    if isinstance(detail, str):
        detail = json.loads(detail)
    assert detail["reportId"] == report_id
    assert detail["reviewStatus"] == 1
    assert _payment_count(task5_session_factory, report_id) == 0


def test_approve_without_task_creates_completed_task(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    patient = _seed_patient(task5_session, "doctor-review-create-task-patient")
    doctor, doctor_id = _seed_doctor(
        task5_session,
        "doctor-review-create-task",
    )
    _insert_relation(task5_session, doctor_id, patient.patient_id)
    report_id = _insert_report(
        task5_session,
        patient_id=patient.patient_id,
        consultation_id=_insert_consultation(
            task5_session,
            patient.patient_id,
        ),
    )

    response = _approve(
        task5_client,
        _auth(_token(task5_token_service, doctor)),
        report_id,
    )

    assert response.status_code == 200
    rows = _task_rows(task5_session_factory, report_id)
    assert len(rows) == 1
    assert rows[0]["status"] == 3
    assert rows[0]["outcome"] == 1
    assert rows[0]["doctor_id"] == doctor_id


def test_return_requires_reason_and_records_return_without_publication(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    patient = _seed_patient(task5_session, "doctor-review-return-patient")
    doctor, doctor_id = _seed_doctor(
        task5_session,
        "doctor-review-return",
    )
    _insert_relation(task5_session, doctor_id, patient.patient_id)
    report_id = _insert_report(
        task5_session,
        patient_id=patient.patient_id,
        consultation_id=_insert_consultation(
            task5_session,
            patient.patient_id,
        ),
    )
    _insert_task(
        task5_session,
        report_id=report_id,
        doctor_id=doctor_id,
        status=1,
    )
    headers = _auth(_token(task5_token_service, doctor))

    missing = _return(task5_client, headers, report_id)
    blank = _return(
        task5_client,
        headers,
        report_id,
        {"reason": "   "},
    )
    response = _return(
        task5_client,
        headers,
        report_id,
        {"reason": "请补充检查依据。"},
    )

    assert missing.status_code == 422
    assert blank.status_code == 422
    assert response.status_code == 200
    body = response.json()
    assert body["reviewStatus"] == "returned"
    assert body["reviewerDoctorId"] == doctor_id
    assert body["reviewerComment"] == "请补充检查依据。"
    assert body["publishedAt"] is None

    row = _report_row(task5_session_factory, report_id)
    assert row["review_status"] == 2
    assert row["reviewer_doctor_id"] == doctor_id
    assert row["reviewer_comment"] == "请补充检查依据。"
    assert row["review_started_at"] is not None
    assert row["reviewed_at"] is not None
    assert row["published_at"] is None
    task = _task_rows(task5_session_factory, report_id)[0]
    assert task["status"] == 3
    assert task["outcome"] == 2
    audits = _audit_rows(task5_session_factory, report_id)
    assert len(audits) == 1
    assert audits[0]["operation_type"] == "RETURN"
    assert audits[0]["operation_result"] == 1
    assert _payment_count(task5_session_factory, report_id) == 0

    patient_view = task5_client.get(
        f"/api/medical-reports/{report_id}",
        headers=_auth(_token(task5_token_service, patient)),
    )
    assert patient_view.status_code == 200
    patient_body = patient_view.json()
    assert patient_body["reviewStatus"] == "returned"
    assert patient_body["contentAvailable"] is False
    assert patient_body["content"] is None
    assert patient_body["reviewerComment"] == "请补充检查依据。"


def test_already_reviewed_report_cannot_be_reviewed_again(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    patient = _seed_patient(task5_session, "doctor-review-repeat-patient")
    doctor, doctor_id = _seed_doctor(
        task5_session,
        "doctor-review-repeat",
    )
    _insert_relation(task5_session, doctor_id, patient.patient_id)
    headers = _auth(_token(task5_token_service, doctor))

    approved_report = _insert_report(
        task5_session,
        patient_id=patient.patient_id,
        consultation_id=_insert_consultation(
            task5_session,
            patient.patient_id,
        ),
    )
    assert _approve(task5_client, headers, approved_report).status_code == 200
    second_approve = _approve(task5_client, headers, approved_report)
    second_return = _return(
        task5_client,
        headers,
        approved_report,
        {"reason": "再次审核"},
    )

    returned_report = _insert_report(
        task5_session,
        patient_id=patient.patient_id,
        consultation_id=_insert_consultation(
            task5_session,
            patient.patient_id,
        ),
    )
    assert _return(
        task5_client,
        headers,
        returned_report,
        {"reason": "退回一次"},
    ).status_code == 200
    return_then_approve = _approve(
        task5_client,
        headers,
        returned_report,
    )

    assert second_approve.status_code == 409
    assert second_return.status_code == 409
    assert return_then_approve.status_code == 409
    assert len(_audit_rows(task5_session_factory, approved_report)) == 1
    assert len(_audit_rows(task5_session_factory, returned_report)) == 1


def test_review_endpoints_require_doctor_profile_and_authorized_report(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient = _seed_patient(task5_session, "doctor-review-auth-patient")
    unrelated, _ = _seed_doctor(task5_session, "doctor-review-unrelated")
    doctor_without_profile = seed_account(
        task5_session,
        username="doctor-review-no-profile",
        role_code="doctor",
        with_patient=False,
    )
    report_id = _insert_report(
        task5_session,
        patient_id=patient.patient_id,
        consultation_id=_insert_consultation(
            task5_session,
            patient.patient_id,
        ),
    )
    unrelated_headers = _auth(_token(task5_token_service, unrelated))
    patient_headers = _auth(_token(task5_token_service, patient))
    no_profile_headers = _auth(
        _token(task5_token_service, doctor_without_profile)
    )

    assert _pending(task5_client, patient_headers).status_code == 403
    assert _detail(
        task5_client,
        patient_headers,
        report_id,
    ).status_code == 403
    assert _approve(
        task5_client,
        patient_headers,
        report_id,
    ).status_code == 403
    assert _pending(
        task5_client,
        no_profile_headers,
    ).status_code == 403
    assert _pending(task5_client, unrelated_headers).status_code == 200
    assert _pending(
        task5_client,
        unrelated_headers,
    ).json()["items"] == []
    assert _detail(
        task5_client,
        unrelated_headers,
        report_id,
    ).status_code == 404
    assert _approve(
        task5_client,
        unrelated_headers,
        report_id,
    ).status_code == 404
    assert _return(
        task5_client,
        unrelated_headers,
        report_id,
        {"reason": "不应允许"},
    ).status_code == 404
    assert task5_client.get(
        "/api/doctor/medical-reports/pending"
    ).status_code == 401


def test_mdt_report_is_not_in_doctor_review_queue(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient = _seed_patient(task5_session, "doctor-review-mdt-patient")
    doctor, doctor_id = _seed_doctor(task5_session, "doctor-review-mdt")
    _insert_relation(task5_session, doctor_id, patient.patient_id)
    report_id = _insert_mdt_report(
        task5_session,
        patient_id=patient.patient_id,
    )
    headers = _auth(_token(task5_token_service, doctor))

    pending = _pending(task5_client, headers)
    detail = _detail(task5_client, headers, report_id)
    approve = _approve(task5_client, headers, report_id)

    assert pending.status_code == 200
    assert pending.json()["items"] == []
    assert detail.status_code == 404
    assert approve.status_code == 404


def test_concurrent_approvals_by_related_doctors_create_one_result(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    patient = _seed_patient(task5_session, "doctor-review-race-patient")
    doctor_a, doctor_a_id = _seed_doctor(task5_session, "doctor-review-race-a")
    doctor_b, doctor_b_id = _seed_doctor(task5_session, "doctor-review-race-b")
    _insert_relation(task5_session, doctor_a_id, patient.patient_id)
    _insert_relation(task5_session, doctor_b_id, patient.patient_id)
    report_id = _insert_report(
        task5_session,
        patient_id=patient.patient_id,
        consultation_id=_insert_consultation(
            task5_session,
            patient.patient_id,
        ),
    )
    barrier = Barrier(2)
    headers_a = _auth(_token(task5_token_service, doctor_a))
    headers_b = _auth(_token(task5_token_service, doctor_b))

    def approve_in_new_client(headers, start_barrier):
        with TestClient(app, raise_server_exceptions=False) as local_client:
            start_barrier.wait(timeout=15)
            return _approve(local_client, headers, report_id)

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(
            executor.map(
                lambda index: approve_in_new_client(
                    headers_a if index == 0 else headers_b,
                    barrier,
                ),
                range(2),
            )
        )

    assert sorted(response.status_code for response in responses) == [200, 409]
    row = _report_row(task5_session_factory, report_id)
    assert row["review_status"] == 1
    assert row["published_at"] is not None
    tasks = _task_rows(task5_session_factory, report_id)
    assert len(tasks) == 1
    assert tasks[0]["status"] == 3
    assert tasks[0]["outcome"] == 1
    assert len(_audit_rows(task5_session_factory, report_id)) == 1
