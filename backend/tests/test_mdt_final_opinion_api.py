"""HTTP tests for MDT 3C final-opinion, payment, report and patient flows."""

from __future__ import annotations

from types import SimpleNamespace

from sqlalchemy import select, text

from app.ai.fake_llm import FakeLLM
from app.api.dependencies import get_mdt_rediscussion_background_runner
from app.main import app
from app.models.mdt import MdtFinalOpinion, MdtStageSummary
from app.services.mdt_collaboration_background import (
    run_mdt_rediscussion_background,
)
from app.services.mdt_report_service import MdtReportService
from mdt_phase3_support import setup_completed_consultation
from mdt_phase3c_support import (
    basic_3b_responses,
    review_content,
    setup_3b_completed,
    setup_final_confirmed,
)
from mdt_support import auth_headers, seed_patient


def _doctor_account(session, doctor_id: int) -> SimpleNamespace:
    account_id = session.execute(
        text("SELECT account_id FROM doctor WHERE id = :id"),
        {"id": doctor_id},
    ).scalar_one()
    return SimpleNamespace(account_id=int(account_id))


def test_final_opinion_report_review_and_patient_api(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient, initiator_id, invited, created, _, _ = setup_3b_completed(
        task5_session
    )
    initiator = _doctor_account(task5_session, initiator_id)
    doctor_headers = auth_headers(task5_token_service, initiator)
    invited_headers = auth_headers(task5_token_service, invited[0][0])
    patient_headers = auth_headers(task5_token_service, patient)
    final_url = f"/api/doctor/mdt-consultations/{created.id}/final-opinion"

    draft = task5_client.get(final_url, headers=doctor_headers)
    assert draft.status_code == 200
    assert draft.json()["status"] == "draft"
    assert task5_client.get(final_url, headers=invited_headers).status_code == 403
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{created.id}/report",
        headers=doctor_headers,
    ).status_code == 409

    edited = task5_client.put(
        final_url,
        headers=doctor_headers,
        json={"reviewContent": review_content().model_dump(by_alias=True)},
    )
    assert edited.status_code == 200
    assert edited.json()["status"] == "reviewed"
    confirmed = task5_client.post(
        f"{final_url}/confirm",
        headers=doctor_headers,
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "confirmed"
    assert confirmed.json()["confirmedBy"] == initiator_id
    confirmed_read = task5_client.get(final_url, headers=doctor_headers)
    assert confirmed_read.status_code == 200
    assert confirmed_read.json()["status"] == "confirmed"
    assert task5_client.post(
        f"{final_url}/confirm",
        headers=doctor_headers,
    ).status_code == 409

    generated = task5_client.post(
        f"/api/doctor/mdt-consultations/{created.id}/report",
        headers=doctor_headers,
    )
    assert generated.status_code == 200
    report_id = generated.json()["id"]
    assert generated.json()["reportType"] == "mdt_consultation"
    assert generated.json()["reviewStatus"] == "pending_review"
    repeated = task5_client.post(
        f"/api/doctor/mdt-consultations/{created.id}/report",
        headers=doctor_headers,
    )
    assert repeated.status_code == 200
    assert repeated.json()["id"] == report_id
    assert task5_session.execute(
        text(
            "SELECT COUNT(*) FROM payment_order WHERE report_id = :id"
        ),
        {"id": report_id},
    ).scalar_one() == 0

    pending = task5_client.get(
        "/api/doctor/medical-reports/pending",
        headers=doctor_headers,
    )
    assert pending.status_code == 200
    assert any(item["id"] == report_id for item in pending.json()["items"])
    detail = task5_client.get(
        f"/api/doctor/medical-reports/{report_id}",
        headers=doctor_headers,
    )
    assert detail.status_code == 200
    body = detail.json()
    assert body["reportType"] == "mdt_consultation"
    assert body["mdtConsultationId"] == created.id
    assert body["mdtConsultation"]["id"] == created.id
    assert body["consultation"] is None
    assert body["messages"] == []
    assert task5_client.get(
        f"/api/doctor/medical-reports/{report_id}",
        headers=invited_headers,
    ).status_code == 404

    no_patient = task5_client.get(
        "/api/medical-reports",
        headers=patient_headers,
    )
    assert no_patient.status_code == 200
    assert all(item["id"] != report_id for item in no_patient.json()["items"])
    assert task5_client.get(
        f"/api/medical-reports/{report_id}",
        headers=patient_headers,
    ).status_code == 404

    approved = task5_client.post(
        f"/api/doctor/medical-reports/{report_id}/approve",
        headers=doctor_headers,
        json={},
    )
    assert approved.status_code == 200
    assert approved.json()["reviewStatus"] == "approved"
    assert approved.json()["publishedAt"] is not None

    patient_list = task5_client.get(
        "/api/medical-reports",
        headers=patient_headers,
    )
    assert patient_list.status_code == 200
    assert any(item["id"] == report_id for item in patient_list.json()["items"])
    unpaid = task5_client.get(
        f"/api/medical-reports/{report_id}",
        headers=patient_headers,
    )
    assert unpaid.status_code == 200
    assert unpaid.json()["contentAvailable"] is False
    assert unpaid.json()["content"] is None

    paid = task5_client.post(
        f"/api/mdt-consultations/{created.id}/fee-order/pay",
        headers=patient_headers,
    )
    assert paid.status_code == 200
    assert paid.json()["status"] == "paid"
    paid_detail = task5_client.get(
        f"/api/medical-reports/{report_id}",
        headers=patient_headers,
    )
    assert paid_detail.status_code == 200
    assert paid_detail.json()["contentAvailable"] is True
    assert paid_detail.json()["content"] is not None

    other_patient = seed_patient(task5_session)
    other_headers = auth_headers(task5_token_service, other_patient)
    assert task5_client.get(
        f"/api/medical-reports/{report_id}",
        headers=other_headers,
    ).status_code == 404


def test_report_review_return_api_hides_mdt_report(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient, initiator_id, _, created, _, _ = setup_final_confirmed(
        task5_session
    )
    report = MdtReportService(task5_session).generate_report(
        initiator_id,
        created.id,
    )
    initiator = _doctor_account(task5_session, initiator_id)
    doctor_headers = auth_headers(task5_token_service, initiator)
    patient_headers = auth_headers(task5_token_service, patient)
    returned = task5_client.post(
        f"/api/doctor/medical-reports/{report.id}/return",
        headers=doctor_headers,
        json={"reason": "MDT 报告内容需要调整"},
    )
    assert returned.status_code == 200
    assert returned.json()["reviewStatus"] == "returned"
    assert returned.json()["publishedAt"] is None
    assert task5_client.get(
        f"/api/medical-reports/{report.id}",
        headers=patient_headers,
    ).status_code == 404


def test_return_api_appends_round_with_background_and_preserves_history(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
) -> None:
    _, initiator_id, _, created, initial_content, old_debate = setup_3b_completed(
        task5_session
    )
    initiator = _doctor_account(task5_session, initiator_id)
    headers = auth_headers(task5_token_service, initiator)
    old_stage = task5_session.scalars(
        select(MdtStageSummary)
        .where(MdtStageSummary.consultation_id == created.id)
        .order_by(MdtStageSummary.version.desc())
    ).first()
    assert old_stage is not None
    old_stage_content = dict(old_stage.content)
    initial_by_name = {
        entry.agent_name: entry.output.initial_opinion
        for entry in initial_content.analysis.agents
    }
    fake = FakeLLM(basic_3b_responses(initial_by_name))

    def runner(consultation_id: int, bind) -> None:
        run_mdt_rediscussion_background(
            consultation_id,
            bind,
            llm_client=fake,
            session_factory=task5_session_factory,
        )

    app.dependency_overrides[get_mdt_rediscussion_background_runner] = (
        lambda: runner
    )
    response = task5_client.post(
        f"/api/doctor/mdt-consultations/{created.id}/final-opinion/return",
        headers=headers,
        json={"reason": "需要补充呼吸专科的风险判断"},
    )
    assert response.status_code == 200
    assert response.json()["discussionRound"] == 1
    assert response.json()["stageVersion"] == 2
    assert response.json()["collaborationStatus"] == "revising"
    assert response.json()["returnReason"] == "需要补充呼吸专科的风险判断"

    with task5_session_factory() as check_session:
        rows = check_session.scalars(
            select(MdtStageSummary)
            .where(MdtStageSummary.consultation_id == created.id)
            .order_by(MdtStageSummary.version)
        ).all()
        assert len(rows) == 2
        assert dict(rows[0].content) == old_stage_content
        assert rows[1].content["doctorReturnReason"] == "需要补充呼吸专科的风险判断"
        assert rows[1].content["previousModeratorSummary"] is not None
        assert rows[1].content["debate"]["status"] == "completed"
        assert rows[1].content["team"] == initial_content.team.model_dump(
            by_alias=True,
            mode="json",
        )
        old_final = check_session.scalars(
            select(MdtFinalOpinion)
            .where(MdtFinalOpinion.consultation_id == created.id)
            .order_by(MdtFinalOpinion.version)
        ).first()
        assert old_final is not None
        old_final_id = old_final.id
    assert old_debate.moderator_summary is not None
    final_read = task5_client.get(
        f"/api/doctor/mdt-consultations/{created.id}/final-opinion",
        headers=headers,
    )
    assert final_read.status_code == 200
    assert final_read.json()["version"] == 2
    assert final_read.json()["id"] != old_final_id


def test_payment_api_paid_free_idempotent_and_patient_scoped(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient, _, _, created = setup_completed_consultation(
        task5_session,
        initiator_specialties=["心血管内科"],
        invited_specialties=[["呼吸内科"]],
    )
    headers = auth_headers(task5_token_service, patient)
    first = task5_client.get(
        f"/api/mdt-consultations/{created.id}/fee-order",
        headers=headers,
    )
    assert first.status_code == 200
    assert first.json()["paymentRequired"] is True
    order = first.json()["order"]
    assert order["priceSource"] == 2
    assert order["status"] == "pending"
    second = task5_client.get(
        f"/api/mdt-consultations/{created.id}/fee-order",
        headers=headers,
    )
    assert second.status_code == 200
    assert second.json()["order"]["id"] == order["id"]

    paid = task5_client.post(
        f"/api/mdt-consultations/{created.id}/fee-order/pay",
        headers=headers,
    )
    assert paid.status_code == 200
    assert paid.json()["status"] == "paid"
    repeated = task5_client.post(
        f"/api/mdt-consultations/{created.id}/fee-order/pay",
        headers=headers,
    )
    assert repeated.status_code == 200
    assert repeated.json()["id"] == paid.json()["id"]
    assert repeated.json()["status"] == "paid"

    other_patient = seed_patient(task5_session)
    other_headers = auth_headers(task5_token_service, other_patient)
    assert task5_client.post(
        f"/api/mdt-consultations/{created.id}/fee-order/pay",
        headers=other_headers,
    ).status_code == 404

    free_patient, _, _, free_created = setup_completed_consultation(
        task5_session,
        initiator_specialties=["心血管内科"],
        invited_specialties=[["呼吸内科"]],
        fee_type="free",
        fee_amount="0.00",
    )
    free_headers = auth_headers(task5_token_service, free_patient)
    free = task5_client.get(
        f"/api/mdt-consultations/{free_created.id}/fee-order",
        headers=free_headers,
    )
    assert free.status_code == 200
    assert free.json()["paymentRequired"] is False
    assert free.json()["order"] is None
    assert task5_client.post(
        f"/api/mdt-consultations/{free_created.id}/fee-order/pay",
        headers=free_headers,
    ).status_code == 409
