"""Shared deterministic helpers for MDT stage 3B tests."""

from __future__ import annotations

from app.ai.fake_llm import FakeLLM
from app.ai.llm import LLMResponse
from app.schemas.mdt_collaboration import (
    MdtDebateTarget,
    MdtDebateTargetSelectionOutput,
    MdtDiscussionResponseOutput,
    MdtModeratorSummary,
    MdtOpinionRevisionOutput,
)
from app.services.mdt_collaboration_service import MdtCollaborationService
from app.services.mdt_team_service import MdtTeamService
from mdt_phase3_support import (
    setup_completed_consultation,
    specialist_output_response,
)


def setup_3a_completed(
    session,
    *,
    fee_type: str = "paid",
    fee_amount: str = "88.00",
):
    """Create a completed consultation and a successful 3A independent run."""

    patient, initiator_id, invited, created = setup_completed_consultation(
        session,
        initiator_specialties=["心血管内科"],
        invited_specialties=[["呼吸内科"]],
        fee_type=fee_type,
        fee_amount=fee_amount,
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
        ]
    )
    content = MdtCollaborationService(
        session,
        fake,
    ).run_independent_analysis(created.id)
    assert content is not None
    assert content.analysis.status.value == "completed"
    assert content.analysis.waiting_for == "3B"
    return patient, initiator_id, invited, created, content


def target_selection_response(
    agent_name: str,
    targets: list[tuple[str, str, str]],
) -> LLMResponse:
    output = MdtDebateTargetSelectionOutput(
        agent_name=agent_name,
        targets=[
            MdtDebateTarget(
                target_agent=target_agent,
                question=question,
                rationale=rationale,
            )
            for target_agent, question, rationale in targets
        ],
    )
    return LLMResponse(content=output.model_dump_json(by_alias=True))


def empty_target_selection_response(agent_name: str) -> LLMResponse:
    return target_selection_response(agent_name, [])


def discussion_response(
    agent_name: str,
    *,
    text: str = "已回应质询，暂不改动本专业意见。",
    accepted: bool = False,
    needs_revision: bool = False,
) -> LLMResponse:
    output = MdtDiscussionResponseOutput(
        agent_name=agent_name,
        response=text,
        evidence=["病例背景与 3A 初步依据"],
        accepted_question=accepted,
        needs_revision=needs_revision,
    )
    return LLMResponse(content=output.model_dump_json(by_alias=True))


def revision_response(
    agent_name: str,
    original: str,
    *,
    revised: str | None = None,
    changed: bool = False,
) -> LLMResponse:
    output = MdtOpinionRevisionOutput(
        agent_name=agent_name,
        original_opinion=original,
        revised_opinion=revised if revised is not None else original,
        changes_made=["补充了讨论中提出的鉴别要点"] if changed else [],
        change_reason=(
            "讨论了新的鉴别要点，因此修正。"
            if changed
            else "没有收到足以改变本专业判断的新证据，维持原意见。"
        ),
        accepted_arguments=[],
        rejected_arguments=["对部分无充分证据的质疑未采纳"],
        remaining_uncertainty=["仍需结合后续检查结果"],
        updated_risk_points=["关注讨论中提出的风险"],
    )
    return LLMResponse(content=output.model_dump_json(by_alias=True))


def moderator_response(
    *,
    consensus: list[str] | None = None,
    disagreements: list[str] | None = None,
    minority: list[str] | None = None,
) -> LLMResponse:
    output = MdtModeratorSummary(
        overall_assessment="综合评估：基于固定团队 3A 初始意见和 3B 讨论形成。",
        consensus=consensus or ["两专科均关注患者的综合风险"],
        disagreements=disagreements or ["检查优先级仍存在不同意见"],
        minority_opinions=minority or ["保留呼吸专科的少数意见"],
        key_risks=["需要进一步明确鉴别诊断"],
        evidence_summary=["现有病例和会诊主诉提供主要依据"],
        suggested_examinations=["建议完善相关检查"],
        suggested_treatment=["建议结合检查结果制定治疗方案"],
        unresolved_issues=["部分检查尚未完成"],
        final_opinion_draft="供主治医生审核的最终意见草稿，尚非正式结论。",
    )
    return LLMResponse(content=output.model_dump_json(by_alias=True))


def load_content(session, consultation_id: int):
    loaded = MdtTeamService(session).load_stage_content(consultation_id)
    assert loaded is not None
    return loaded[0], loaded[1]
