"""Shared deterministic helpers for MDT stage 3C tests."""

from __future__ import annotations

from app.ai.fake_llm import FakeLLM
from app.schemas.mdt_collaboration import MdtModeratorSummary
from app.schemas.mdt_final_opinion import (
    MdtFinalOpinionConfirmRequest,
    MdtFinalOpinionUpdateRequest,
)
from app.services.mdt_debate_service import MdtDebateService
from app.services.mdt_final_opinion_service import MdtFinalOpinionService
from mdt_phase3b_support import (
    discussion_response,
    empty_target_selection_response,
    moderator_response,
    revision_response,
    setup_3a_completed,
    target_selection_response,
)


def basic_3b_responses(initial_by_name):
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


def setup_3b_completed(
    session,
    *,
    fee_type: str = "paid",
    fee_amount: str = "88.00",
):
    patient, initiator_id, invited, created, initial_content = setup_3a_completed(
        session,
        fee_type=fee_type,
        fee_amount=fee_amount,
    )
    initial_by_name = {
        entry.agent_name: entry.output.initial_opinion
        for entry in initial_content.analysis.agents
    }
    fake = FakeLLM(basic_3b_responses(initial_by_name))
    debate = MdtDebateService(session, fake).run_debate(created.id)
    assert debate is not None
    assert debate.status.value == "completed"
    return patient, initiator_id, invited, created, initial_content, debate


def review_content() -> MdtModeratorSummary:
    return MdtModeratorSummary(
        overall_assessment="主治医生复核后的 MDT 综合评估。",
        consensus=["两专科确认共同风险"],
        disagreements=["检查顺序仍有不同看法"],
        minority_opinions=["保留呼吸专科的少数意见"],
        key_risks=["需要关注呼吸系统风险"],
        evidence_summary=["基于会诊主诉和讨论证据"],
        suggested_examinations=["完善胸部影像"],
        suggested_treatment=["结合检查结果制定方案"],
        unresolved_issues=["部分结果待回报"],
        final_opinion_draft="主治医生确认后的最终意见草稿。",
    )


def setup_final_confirmed(session, *, fee_type: str = "paid", fee_amount: str = "88.00"):
    (
        patient,
        initiator_id,
        invited,
        created,
        initial_content,
        _,
    ) = setup_3b_completed(
        session,
        fee_type=fee_type,
        fee_amount=fee_amount,
    )
    service = MdtFinalOpinionService(session)
    service.get_or_create_draft(initiator_id, created.id)
    service.save_review(
        initiator_id,
        created.id,
        MdtFinalOpinionUpdateRequest(review_content=review_content()),
    )
    final = service.confirm(
        initiator_id,
        created.id,
        MdtFinalOpinionConfirmRequest(),
    )
    assert final.status.value == "confirmed"
    return patient, initiator_id, invited, created, initial_content, final
