"""MDT 3C service tests: final opinion, re-discussion, payment and report."""

from __future__ import annotations

import threading

from sqlalchemy import select, text

from app.ai.fake_llm import FakeLLM
from app.models.mdt import MdtConsultation, MdtFinalOpinion, MdtStageSummary
from app.models.report import MedicalReport
from app.schemas.enums import ReportReviewStatus, ReportType
from app.schemas.mdt_final_opinion import (
    MdtFinalOpinionConfirmRequest,
    MdtFinalOpinionReturnRequest,
    MdtFinalOpinionStatus,
    MdtFinalOpinionUpdateRequest,
)
from app.schemas.mdt_payment import MdtPaymentOrderStatus
from app.services.doctor_report_errors import DoctorReportNotFoundError
from app.services.doctor_report_review_service import DoctorReportReviewService
from app.services.medical_report_service import MedicalReportService
from app.services.mdt_debate_service import MdtDebateService
from app.services.mdt_errors import (
    MdtConsultationConflictError,
    MdtConsultationForbiddenError,
    MdtConsultationNotFoundError,
    MdtConsultationStateError,
)
from app.services.mdt_final_opinion_service import MdtFinalOpinionService
from app.services.mdt_payment_service import MdtPaymentService
from app.services.mdt_report_service import MdtReportService
from app.services.medical_report_errors import MedicalReportNotFoundError
from mdt_phase3_support import setup_completed_consultation
from mdt_support import link_doctor_patient, seed_doctor, seed_patient
from mdt_phase3c_support import (
    basic_3b_responses,
    review_content,
    setup_3b_completed,
    setup_final_confirmed,
)


def _doctor_account_id(session, doctor_id: int) -> int:
    row = session.execute(
        text("SELECT account_id FROM doctor WHERE id = :id"),
        {"id": doctor_id},
    ).mappings().one()
    return int(row["account_id"])


def test_final_opinion_lifecycle_confirm_and_report(task5_session) -> None:
    (
        patient,
        initiator_id,
        _,
        created,
        initial_content,
        _,
    ) = setup_3b_completed(task5_session)
    service = MdtFinalOpinionService(task5_session)

    draft = service.get_or_create_draft(initiator_id, created.id)
    assert draft.status == MdtFinalOpinionStatus.draft
    assert draft.review_content is None
    assert draft.confirmed_by is None
    assert draft.version == 1

    edited = service.save_review(
        initiator_id,
        created.id,
        MdtFinalOpinionUpdateRequest(review_content=review_content()),
    )
    assert edited.status == MdtFinalOpinionStatus.reviewed
    assert edited.review_content is not None
    assert edited.review_content.final_opinion_draft == "主治医生确认后的最终意见草稿。"
    assert edited.reviewed_by == initiator_id
    assert edited.confirmed_by is None

    confirmed = service.confirm(
        initiator_id,
        created.id,
        MdtFinalOpinionConfirmRequest(),
    )
    assert confirmed.status == MdtFinalOpinionStatus.confirmed
    assert confirmed.confirmed_by == initiator_id
    assert confirmed.confirmed_at is not None
    consultation = task5_session.get(MdtConsultation, created.id)
    assert consultation is not None
    assert consultation.collaboration_status == 5
    assert consultation.ai_step == 5
    assert consultation.stage == 5

    report = MdtReportService(task5_session).generate_report(
        initiator_id,
        created.id,
    )
    assert report.report_type == ReportType.mdt_consultation
    assert report.review_status == ReportReviewStatus.pending_review
    assert report.reviewer_doctor_id == initiator_id
    assert report.mdt_consultation_id == created.id
    stored = task5_session.get(MedicalReport, report.id)
    assert stored is not None
    assert stored.report_type == 2
    assert stored.ai_consultation_id is None
    assert stored.mdt_consultation_id == created.id
    assert "mdt_cardiology_agent" not in str(stored.report_content)
    assert "interactions" not in str(stored.report_content)
    assert "agentRevisions" not in str(stored.report_content)
    assert "主治医生确认后的最终意见草稿。" in str(stored.report_content)
    assert "供主治医生审核的最终意见草稿，尚非正式结论。" not in str(
        stored.report_content
    )
    assert task5_session.execute(
        text("SELECT COUNT(*) FROM payment_order WHERE report_id = :id"),
        {"id": report.id},
    ).scalar_one() == 0


def test_report_generation_is_initiator_only(task5_session) -> None:
    _, initiator_id, invited, created, _, final = setup_final_confirmed(
        task5_session
    )
    assert final.status == MdtFinalOpinionStatus.confirmed
    try:
        MdtReportService(task5_session).generate_report(
            invited[0][1],
            created.id,
        )
    except MdtConsultationForbiddenError:
        pass
    else:
        raise AssertionError("non-initiating doctor must not generate MDT report")


def test_final_opinion_rejects_non_initiator_and_incomplete_state(
    task5_session,
) -> None:
    patient, initiator_id, invited, created, _, _ = setup_3b_completed(
        task5_session
    )
    invited_id = invited[0][1]
    service = MdtFinalOpinionService(task5_session)
    try:
        service.get_or_create_draft(invited_id, created.id)
    except MdtConsultationForbiddenError:
        pass
    else:
        raise AssertionError("non-initiating doctor must not read final opinion")

    try:
        service.get_or_create_draft(999999, created.id)
    except MdtConsultationNotFoundError:
        pass
    else:
        raise AssertionError("unrelated doctor must not read final opinion")

    draft = service.get_or_create_draft(initiator_id, created.id)
    assert draft.status == MdtFinalOpinionStatus.draft
    report_service = MdtReportService(task5_session)
    try:
        report_service.generate_report(initiator_id, created.id)
    except MdtConsultationConflictError:
        pass
    else:
        raise AssertionError("unconfirmed final opinion cannot generate report")

    service.confirm(initiator_id, created.id, MdtFinalOpinionConfirmRequest())
    try:
        service.confirm(initiator_id, created.id, MdtFinalOpinionConfirmRequest())
    except (MdtConsultationConflictError, MdtConsultationStateError):
        pass
    else:
        raise AssertionError("confirmed final opinion must not be confirmed twice")

    try:
        service.save_review(
            initiator_id,
            created.id,
            MdtFinalOpinionUpdateRequest(review_content=review_content()),
        )
    except (MdtConsultationConflictError, MdtConsultationStateError):
        pass
    else:
        raise AssertionError("confirmed final opinion must not be modified")
    assert patient.patient_id > 0


def test_return_preserves_history_and_appends_a_new_round(
    task5_session,
) -> None:
    (
        _,
        initiator_id,
        _,
        created,
        initial_content,
        old_debate,
    ) = setup_3b_completed(task5_session)
    service = MdtFinalOpinionService(task5_session)
    old_final = service.get_or_create_draft(initiator_id, created.id)
    old_stage = task5_session.scalars(
        select(MdtStageSummary)
        .where(MdtStageSummary.consultation_id == created.id)
        .order_by(MdtStageSummary.version.desc())
    ).first()
    assert old_stage is not None
    old_stage_content = dict(old_stage.content)

    returned = service.return_for_rediscussion(
        initiator_id,
        created.id,
        MdtFinalOpinionReturnRequest(reason="需要补充呼吸专科的风险判断"),
    )
    assert returned.discussion_round == 1
    assert returned.stage_version == 2
    try:
        service.return_for_rediscussion(
            initiator_id,
            created.id,
            MdtFinalOpinionReturnRequest(reason="重复退回不应创建新轮次"),
        )
    except MdtConsultationStateError:
        pass
    else:
        raise AssertionError("duplicate return must not append a second round")
    assert returned.return_reason == "需要补充呼吸专科的风险判断"
    assert returned.collaboration_status.value == "revising"
    assert returned.final_opinion.id == old_final.id

    rows = task5_session.scalars(
        select(MdtStageSummary)
        .where(MdtStageSummary.consultation_id == created.id)
        .order_by(MdtStageSummary.version)
    ).all()
    assert len(rows) == 2
    assert dict(rows[0].content) == old_stage_content
    new_content = rows[1].content
    assert new_content["doctorReturnReason"] == "需要补充呼吸专科的风险判断"
    assert new_content["round"] == 1
    assert new_content["debate"]["status"] == "pending"
    assert new_content["previousModeratorSummary"] is not None
    assert new_content["previousModeratorSummary"][
        "finalOpinionDraft"
    ] == old_debate.moderator_summary.final_opinion_draft
    assert new_content["team"] == initial_content.team.model_dump(
        by_alias=True,
        mode="json",
    )
    assert task5_session.get(MdtStageSummary, old_stage.id).content == old_stage_content

    initial_by_name = {
        entry.agent_name: entry.output.initial_opinion
        for entry in initial_content.analysis.agents
    }
    new_debate = MdtDebateService(
        task5_session,
        FakeLLM(basic_3b_responses(initial_by_name)),
    ).run_debate(created.id)
    assert new_debate is not None
    assert new_debate.status.value == "completed"
    assert new_debate.team_version == 1
    assert new_debate.moderator_summary is not None
    current = task5_session.scalars(
        select(MdtStageSummary)
        .where(MdtStageSummary.consultation_id == created.id)
        .order_by(MdtStageSummary.version.desc())
    ).first()
    assert current is not None
    assert current.version == 2
    assert current.content["debate"]["status"] == "completed"
    assert dict(rows[0].content) == old_stage_content
    assert old_debate.moderator_summary is not None

    new_final = service.get_or_create_draft(initiator_id, created.id)
    assert new_final.version == 2
    assert new_final.id != old_final.id
    assert task5_session.get(MdtFinalOpinion, old_final.id) is not None


def test_payment_order_is_patient_scoped_single_and_idempotent(
    task5_session,
) -> None:
    patient, _, _, created = setup_completed_consultation(
        task5_session,
        initiator_specialties=["心血管内科"],
        invited_specialties=[["呼吸内科"]],
    )
    other_patient = seed_patient(task5_session)
    service = MdtPaymentService(task5_session)
    first = service.get_fee_order(patient.patient_id, created.id)
    assert first.payment_required is True
    assert first.order is not None
    assert first.order.status == MdtPaymentOrderStatus.pending
    assert first.order.price_source == 2
    assert first.order.amount == first.fee_amount
    assert first.order.mdt_consultation_id == created.id
    second = service.get_fee_order(patient.patient_id, created.id)
    assert second.order is not None
    assert second.order.id == first.order.id
    assert task5_session.execute(
        text("SELECT COUNT(*) FROM payment_order WHERE mdt_consultation_id = :id"),
        {"id": created.id},
    ).scalar_one() == 1

    paid = service.pay_fee(patient.patient_id, created.id)
    assert paid.status == MdtPaymentOrderStatus.paid
    assert paid.paid_at is not None
    again = service.pay_fee(patient.patient_id, created.id)
    assert again.id == paid.id
    assert again.status == MdtPaymentOrderStatus.paid
    try:
        service.pay_fee(other_patient.patient_id, created.id)
    except MdtConsultationNotFoundError:
        pass
    else:
        raise AssertionError("another patient must not pay this order")

    free_patient, _, _, free_created = setup_completed_consultation(
        task5_session,
        initiator_specialties=["心血管内科"],
        invited_specialties=[["呼吸内科"]],
        fee_type="free",
        fee_amount="0.00",
    )
    free = service.get_fee_order(free_patient.patient_id, free_created.id)
    assert free.payment_required is False
    assert free.order is None
    assert task5_session.execute(
        text("SELECT COUNT(*) FROM payment_order WHERE mdt_consultation_id = :id"),
        {"id": free_created.id},
    ).scalar_one() == 0
    try:
        service.pay_fee(free_patient.patient_id, free_created.id)
    except MdtConsultationConflictError:
        pass
    else:
        raise AssertionError("free MDT consultation must not be paid")


def test_report_review_publication_and_patient_visibility(task5_session) -> None:
    (
        patient,
        initiator_id,
        invited,
        created,
        _,
        _,
    ) = setup_3b_completed(task5_session)
    final_service = MdtFinalOpinionService(task5_session)
    final_service.get_or_create_draft(initiator_id, created.id)
    final_service.save_review(
        initiator_id,
        created.id,
        MdtFinalOpinionUpdateRequest(review_content=review_content()),
    )
    final_service.confirm(initiator_id, created.id, MdtFinalOpinionConfirmRequest())
    report = MdtReportService(task5_session).generate_report(
        initiator_id,
        created.id,
    )
    reviewer = DoctorReportReviewService(task5_session)
    pending = reviewer.list_pending(initiator_id, page=1, page_size=20)
    assert any(item.id == report.id for item in pending.items)
    invited_doctor_id = invited[0][1]
    try:
        reviewer.get_detail(invited_doctor_id, report.id)
    except DoctorReportNotFoundError:
        pass
    else:
        raise AssertionError("only designated attending doctor can view MDT report")

    _, related_doctor_id = seed_doctor(task5_session)
    link_doctor_patient(task5_session, related_doctor_id, patient.patient_id)
    try:
        reviewer.get_detail(related_doctor_id, report.id)
    except DoctorReportNotFoundError:
        pass
    else:
        raise AssertionError(
            "patient relation must not grant MDT report review access"
        )

    detail = reviewer.get_detail(initiator_id, report.id)
    assert detail.mdt_consultation is not None
    assert detail.mdt_consultation.id == created.id
    assert detail.consultation is None
    assert detail.messages == []
    assert detail.content.conclusion

    approved = reviewer.approve(
        initiator_id,
        _doctor_account_id(task5_session, initiator_id),
        report.id,
        comment="MDT 报告审核通过",
    )
    assert approved.review_status == ReportReviewStatus.approved
    assert approved.published_at is not None
    audit = task5_session.execute(
        text(
            "SELECT operation_description, detail FROM audit_log "
            "WHERE target_type = 'MEDICAL_REPORT' AND target_id = :id "
            "ORDER BY id DESC LIMIT 1"
        ),
        {"id": report.id},
    ).mappings().one()
    assert "MDT 会诊报告" in audit["operation_description"]
    assert '"reportType": 2' in audit["detail"]

    reports = MedicalReportService(task5_session, None)  # type: ignore[arg-type]
    patient_list = reports.list_reports(
        patient.patient_id,
        page=1,
        page_size=20,
    )
    assert any(item.id == report.id for item in patient_list.items)
    unpaid = reports.get_report(patient.patient_id, report.id)
    assert unpaid.content_available is False
    assert unpaid.content is None

    MdtPaymentService(task5_session).pay_fee(patient.patient_id, created.id)
    paid = reports.get_report(patient.patient_id, report.id)
    assert paid.content_available is True
    assert paid.content is not None
    assert paid.content.conclusion
    other_patient = seed_patient(task5_session)
    try:
        reports.get_report(other_patient.patient_id, report.id)
    except MedicalReportNotFoundError:
        pass
    else:
        raise AssertionError("another patient must not view this report")


def test_return_uses_doctor_modified_previous_final_as_new_context(
    task5_session,
) -> None:
    _, initiator_id, _, created, initial_content, _ = setup_3b_completed(
        task5_session
    )
    service = MdtFinalOpinionService(task5_session)
    service.get_or_create_draft(initiator_id, created.id)
    service.save_review(
        initiator_id,
        created.id,
        MdtFinalOpinionUpdateRequest(review_content=review_content()),
    )
    returned = service.return_for_rediscussion(
        initiator_id,
        created.id,
        MdtFinalOpinionReturnRequest(reason="需要围绕医生修改点继续讨论"),
    )
    assert returned.stage_version == 2
    new_stage = task5_session.scalars(
        select(MdtStageSummary)
        .where(
            MdtStageSummary.consultation_id == created.id,
            MdtStageSummary.version == 2,
        )
    ).first()
    assert new_stage is not None
    assert new_stage.content["previousModeratorSummary"][
        "finalOpinionDraft"
    ] == "主治医生确认后的最终意见草稿。"
    assert initial_content.analysis.status.value == "completed"


def test_second_return_appends_third_round_and_preserves_all_history(
    task5_session,
) -> None:
    _, initiator_id, _, created, initial_content, _ = setup_3b_completed(
        task5_session
    )
    initial_by_name = {
        entry.agent_name: entry.output.initial_opinion
        for entry in initial_content.analysis.agents
    }
    final_service = MdtFinalOpinionService(task5_session)
    final_service.get_or_create_draft(initiator_id, created.id)
    for _ in range(2):
        returned = final_service.return_for_rediscussion(
            initiator_id,
            created.id,
            MdtFinalOpinionReturnRequest(reason="继续补充会诊依据"),
        )
        assert returned.collaboration_status.value == "revising"
        debate = MdtDebateService(
            task5_session,
            FakeLLM(basic_3b_responses(initial_by_name)),
        ).run_debate(created.id)
        assert debate is not None
        assert debate.status.value == "completed"

    rows = task5_session.scalars(
        select(MdtStageSummary)
        .where(MdtStageSummary.consultation_id == created.id)
        .order_by(MdtStageSummary.version)
    ).all()
    assert [row.version for row in rows] == [1, 2, 3]
    assert all(row.content["debate"]["status"] == "completed" for row in rows)
    assert rows[1].content["doctorReturnReason"] == "继续补充会诊依据"
    assert rows[2].content["doctorReturnReason"] == "继续补充会诊依据"
    assert rows[1].content["previousModeratorSummary"] is not None
    assert rows[2].content["previousModeratorSummary"] is not None
    current_final = final_service.get_or_create_draft(initiator_id, created.id)
    assert current_final.version == 3
    assert task5_session.execute(
        text(
            "SELECT COUNT(*) FROM mdt_final_opinion "
            "WHERE consultation_id = :id"
        ),
        {"id": created.id},
    ).scalar_one() == 3


def test_rediscussion_background_reentry_does_not_append_history(
    task5_session,
) -> None:
    _, initiator_id, _, created, initial_content, _ = setup_3b_completed(
        task5_session
    )
    initial_by_name = {
        entry.agent_name: entry.output.initial_opinion
        for entry in initial_content.analysis.agents
    }
    service = MdtFinalOpinionService(task5_session)
    service.get_or_create_draft(initiator_id, created.id)
    service.return_for_rediscussion(
        initiator_id,
        created.id,
        MdtFinalOpinionReturnRequest(reason="需要重新评估"),
    )
    MdtDebateService(
        task5_session,
        FakeLLM(basic_3b_responses(initial_by_name)),
    ).run_debate(created.id)
    before = task5_session.execute(
        text(
            "SELECT COUNT(*) FROM mdt_stage_summary "
            "WHERE consultation_id = :id"
        ),
        {"id": created.id},
    ).scalar_one()
    try:
        MdtDebateService(task5_session, FakeLLM()).run_debate(created.id)
    except MdtConsultationStateError:
        pass
    else:
        raise AssertionError("completed rediscussion must not run again")
    after = task5_session.execute(
        text(
            "SELECT COUNT(*) FROM mdt_stage_summary "
            "WHERE consultation_id = :id"
        ),
        {"id": created.id},
    ).scalar_one()
    assert before == after == 2
    patient, initiator_id, _, created, _, final = setup_final_confirmed(
        task5_session,
        fee_type="free",
        fee_amount="0.00",
    )
    assert final.status == MdtFinalOpinionStatus.confirmed
    report = MdtReportService(task5_session).generate_report(
        initiator_id,
        created.id,
    )
    report_row = task5_session.get(MedicalReport, report.id)
    assert report_row is not None
    assert report_row.review_status == 0
    reports = MedicalReportService(task5_session, None)  # type: ignore[arg-type]
    try:
        reports.get_report(patient.patient_id, report.id)
    except MedicalReportNotFoundError:
        pass
    else:
        raise AssertionError("unapproved MDT report must not be visible")

    reviewer = DoctorReportReviewService(task5_session)
    reviewer.approve(
        initiator_id,
        _doctor_account_id(task5_session, initiator_id),
        report.id,
    )
    task5_session.expire_all()
    free_detail = reports.get_report(patient.patient_id, report.id)
    assert free_detail.content_available is True
    assert free_detail.content is not None


def test_report_review_return_hides_report_from_patient(task5_session) -> None:
    patient, initiator_id, _, created, _, _ = setup_final_confirmed(task5_session)
    report = MdtReportService(task5_session).generate_report(
        initiator_id,
        created.id,
    )
    reviewer = DoctorReportReviewService(task5_session)
    returned = reviewer.return_report(
        initiator_id,
        _doctor_account_id(task5_session, initiator_id),
        report.id,
        reason="报告内容需要调整",
    )
    assert returned.review_status == ReportReviewStatus.returned
    assert returned.published_at is None
    reports = MedicalReportService(task5_session, None)  # type: ignore[arg-type]
    try:
        reports.get_report(patient.patient_id, report.id)
    except MedicalReportNotFoundError:
        pass
    else:
        raise AssertionError("returned MDT report must not be visible to patient")


def test_concurrent_final_confirmation_only_one_succeeds(
    task5_session,
    task5_session_factory,
) -> None:
    _, initiator_id, _, created, _, _ = setup_3b_completed(task5_session)
    MdtFinalOpinionService(task5_session).get_or_create_draft(
        initiator_id,
        created.id,
    )
    barrier = threading.Barrier(2)
    successes: list[object] = []
    errors: list[Exception] = []

    def worker():
        session = task5_session_factory()
        try:
            barrier.wait()
            successes.append(
                MdtFinalOpinionService(session).confirm(
                    initiator_id,
                    created.id,
                    MdtFinalOpinionConfirmRequest(),
                )
            )
        except Exception as exc:
            errors.append(exc)
        finally:
            session.close()

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(successes) == 1
    assert len(errors) == 1
    assert task5_session.execute(
        text(
            "SELECT COUNT(*) FROM mdt_final_opinion "
            "WHERE consultation_id = :id AND status = 2"
        ),
        {"id": created.id},
    ).scalar_one() == 1


def test_concurrent_report_generation_returns_one_report(
    task5_session,
    task5_session_factory,
) -> None:
    _, initiator_id, _, created, _, _ = setup_final_confirmed(task5_session)
    barrier = threading.Barrier(2)
    report_ids: list[int] = []
    errors: list[Exception] = []

    def worker():
        session = task5_session_factory()
        try:
            barrier.wait()
            report_ids.append(
                MdtReportService(session).generate_report(
                    initiator_id,
                    created.id,
                ).id
            )
        except Exception as exc:
            errors.append(exc)
        finally:
            session.close()

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert len(report_ids) == 2
    assert len(set(report_ids)) == 1
    assert task5_session.execute(
        text(
            "SELECT COUNT(*) FROM medical_report "
            "WHERE mdt_consultation_id = :id AND report_type = 2"
        ),
        {"id": created.id},
    ).scalar_one() == 1


def test_concurrent_payment_order_creation_reuses_one_order(
    task5_session,
    task5_session_factory,
) -> None:
    patient, _, _, created = setup_completed_consultation(
        task5_session,
        initiator_specialties=["心血管内科"],
        invited_specialties=[["呼吸内科"]],
    )
    barrier = threading.Barrier(2)
    order_ids: list[int] = []
    errors: list[Exception] = []

    def worker():
        session = task5_session_factory()
        try:
            barrier.wait()
            order = MdtPaymentService(session).get_fee_order(
                patient.patient_id,
                created.id,
            ).order
            order_ids.append(order.id if order is not None else 0)
        except Exception as exc:
            errors.append(exc)
        finally:
            session.close()

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert len(order_ids) == 2
    assert len(set(order_ids)) == 1
    with task5_session_factory() as check_session:
        assert check_session.execute(
            text(
                "SELECT COUNT(*) FROM payment_order "
                "WHERE mdt_consultation_id = :id AND status IN (0, 1)"
            ),
            {"id": created.id},
        ).scalar_one() == 1
