"""End-to-end in-memory tests for the Task 3 consultation flow."""

from __future__ import annotations

import json
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.ai.consultation.schemas import (
    RuntimeConsultationMessage,
)
from app.ai.consultation.service import (
    ConsultationFlowService,
    UnsafeMedicalClaimError,
)
from app.ai.context import RunContext
from app.ai.fake_llm import FakeLLM
from app.ai.llm import LLMError, LLMResponse
from app.schemas.ai_consultation import PatientMessageCreateRequest
from app.schemas.consultation_state import (
    ConsultationState,
    RedFlag,
)
from app.schemas.enums import (
    MessageSenderType,
    RiskLevel,
)

_INITIAL_PATIENT_MESSAGE = "最近两周反复胸口闷，感觉憋气，活动后更明显。"
_INITIAL_FACTS = {
    "symptoms": [
        {
            "name": "胸闷",
            "duration": "2周",
            "notes": "【诱因】活动后",
        }
    ]
}
_INITIAL_GAPS = [
    "发作频率",
    "严重程度",
    "伴随症状",
    "诱因与缓解因素",
    "相关既往病史",
]
_COMPLETE_FACTS = {
    "symptoms": [
        {
            "name": "胸闷",
            "duration": "2周",
            "severity": "中等，活动后明显",
            "notes": (
                "【频率】每天3次\n"
                "【伴随症状】否认胸痛、呼吸困难、头晕\n"
                "【诱因】活动后\n"
                "【缓解因素】休息后"
            ),
        }
    ],
    "medicalHistory": ["否认相关既往病史"],
}
_INITIAL_GUIDE_REPLY = "除了胸闷，您有没有胸痛、呼吸困难或头晕？"
_COMPLETE_GUIDE_REPLY = "本次问诊所需的信息已经收集完毕，可以结束问诊。"


def _response(payload: dict[str, object]) -> LLMResponse:
    return LLMResponse(
        content=json.dumps(payload, ensure_ascii=False)
    )


def _intake_response(
    facts: dict[str, object],
    *,
    unclear: list[str] | None = None,
) -> LLMResponse:
    return _response(
        {
            "newFacts": facts,
            "unclearInformation": unclear or [],
        }
    )


def _risk_response(
    level: str,
    *,
    advice: str | None = None,
    flags: list[dict[str, object]] | None = None,
) -> LLMResponse:
    return _response(
        {
            "riskLevel": level,
            "redFlags": flags or [],
            "urgentAdvice": advice,
        }
    )


def _guide_response(
    reply: str,
    next_topic: str | None,
    *,
    should_end: bool = False,
    end_reason: str | None = None,
    info_gaps: list[str] | None = None,
) -> LLMResponse:
    return _response(
        {
            "reply": reply,
            "informationGaps": info_gaps or [],
            "nextTopicKey": next_topic,
            "shouldSuggestEnd": should_end,
            "endReason": end_reason,
        }
    )


def _context(
    state: ConsultationState | None = None,
    *,
    consultation_id: int = 1001,
    patient_id: int = 2001,
) -> RunContext:
    return RunContext(
        consultation_id=consultation_id,
        patient_id=patient_id,
        state=state if state is not None else ConsultationState(),
    )


def _patient_message(content: str) -> PatientMessageCreateRequest:
    return PatientMessageCreateRequest(content=content)


def _service(fake: FakeLLM) -> ConsultationFlowService:
    return ConsultationFlowService(fake)


def _first_turn_responses(
    guide_response: LLMResponse | None = None,
) -> list[LLMResponse]:
    return [
        _intake_response(_INITIAL_FACTS),
        _risk_response("low"),
        (
            guide_response
            if guide_response is not None
            else _guide_response(
                _INITIAL_GUIDE_REPLY,
                "associated_symptoms",
                info_gaps=["Guide 自己声称的缺口"],
            )
        ),
    ]


def _request_payload(fake: FakeLLM, request_index: int) -> dict[str, object]:
    return json.loads(fake.requests[request_index].messages[1].content)


def _snapshot(context: RunContext) -> dict[str, object]:
    return context.model_dump(mode="json")


def test_first_turn_collects_facts_and_recomputes_deterministic_gaps() -> None:
    fake = FakeLLM(_first_turn_responses())
    context = _context()
    result = _service(fake).handle_patient_message(
        context,
        _patient_message(_INITIAL_PATIENT_MESSAGE),
    )

    assert result.skill_id == "chest_tightness"
    assert result.state.patient_reported.chief_complaint == (
        _INITIAL_PATIENT_MESSAGE
    )
    assert result.state.patient_reported.symptoms[0].duration == "2周"
    assert result.state.risk_level == RiskLevel.low
    assert context.risk_advice is None
    assert result.reply == _INITIAL_GUIDE_REPLY
    assert result.information_gaps == _INITIAL_GAPS
    assert result.state.information_gaps == _INITIAL_GAPS
    assert result.should_suggest_end is False
    assert result.next_topic_key == "associated_symptoms"
    assert result.end_reason is None

    assert len(fake.requests) == 3
    guide_input = _request_payload(fake, 2)["input"]
    assert {
        topic["key"]
        for topic in guide_input["missingRequiredTopics"]
    } == {
        "frequency",
        "severity",
        "associated_symptoms",
        "triggers_relievers",
        "medical_history",
    }
    assert guide_input["mustEnd"] is False

    assert len(context.messages) == 2
    patient_message, guide_message = context.messages
    assert isinstance(patient_message, RuntimeConsultationMessage)
    assert isinstance(guide_message, RuntimeConsultationMessage)
    assert isinstance(patient_message.id, UUID)
    assert isinstance(guide_message.id, UUID)
    assert patient_message.id != guide_message.id
    assert patient_message.sequence_no == 1
    assert guide_message.sequence_no == 2
    assert patient_message.sender_type == MessageSenderType.patient
    assert guide_message.sender_type == MessageSenderType.main_agent
    assert patient_message.content == _INITIAL_PATIENT_MESSAGE
    assert guide_message.content == _INITIAL_GUIDE_REPLY
    assert guide_message.agent_name == "guide_agent"


def test_second_turn_merges_facts_and_does_not_repeat_completed_topics() -> None:
    second_facts = {
        "symptoms": [
            {
                "name": "胸闷",
                "severity": "中等",
                "notes": (
                    "【频率】每天2到3次\n"
                    "【伴随症状】否认胸痛、呼吸困难，偶有头晕"
                ),
            }
        ]
    }
    responses = _first_turn_responses() + [
        _intake_response(second_facts),
        _risk_response("low"),
        _guide_response(
            "您以前有没有心肺疾病、高血压或做过类似检查？",
            "medical_history",
            info_gaps=["Guide 自己声称的缺口"],
        ),
    ]
    fake = FakeLLM(responses)
    context = _context()
    service = _service(fake)

    first = service.handle_patient_message(
        context,
        _patient_message(_INITIAL_PATIENT_MESSAGE),
    )
    second = service.handle_patient_message(
        context,
        _patient_message("每天两三次，中等程度，没有胸痛，偶有头晕。"),
    )

    assert first.next_topic_key == "associated_symptoms"
    assert second.next_topic_key == "medical_history"
    assert second.information_gaps == [
        "诱因与缓解因素",
        "相关既往病史",
    ]
    assert second.state.information_gaps == [
        "诱因与缓解因素",
        "相关既往病史",
    ]
    assert second.state.patient_reported.symptoms[0].severity == "中等"
    notes = second.state.patient_reported.symptoms[0].notes or ""
    assert "【诱因】活动后" in notes
    assert "【频率】每天2到3次" in notes
    assert "【伴随症状】否认胸痛、呼吸困难，偶有头晕" in notes
    assert "【缓解因素】" not in notes

    assert len(fake.requests) == 6
    second_guide_input = _request_payload(fake, 5)["input"]
    assert {
        topic["key"]
        for topic in second_guide_input["missingRequiredTopics"]
    } == {"triggers_relievers", "medical_history"}

    assert len(context.messages) == 4
    assert [message.sequence_no for message in context.messages] == [
        1,
        2,
        3,
        4,
    ]
    assert all(
        isinstance(message.id, UUID)
        for message in context.messages
    )
    assert len({message.id for message in context.messages}) == 4


def test_all_required_topics_complete_and_guide_closes() -> None:
    fake = FakeLLM(
        [
            _intake_response(_COMPLETE_FACTS),
            _risk_response("low"),
            _guide_response(
                _COMPLETE_GUIDE_REPLY,
                None,
                should_end=True,
                end_reason="sufficient_information",
            ),
        ]
    )
    context = _context()
    result = _service(fake).handle_patient_message(
        context,
        _patient_message(_INITIAL_PATIENT_MESSAGE),
    )

    assert result.information_gaps == []
    assert result.state.information_gaps == []
    assert result.should_suggest_end is True
    assert result.state.should_suggest_end is True
    assert result.next_topic_key is None
    assert result.end_reason == "sufficient_information"
    assert result.reply == _COMPLETE_GUIDE_REPLY
    guide_input = _request_payload(fake, 2)["input"]
    assert guide_input["missingRequiredTopics"] == []
    assert guide_input["mustEnd"] is True
    assert context.messages[-1].agent_name == "guide_agent"


def test_guide_cannot_end_early_when_required_topics_remain() -> None:
    fake = FakeLLM(
        _first_turn_responses(
            _guide_response(
                "信息已经足够，可以结束。",
                None,
                should_end=True,
                end_reason="sufficient_information",
            )
        )
    )
    context = _context()
    result = _service(fake).handle_patient_message(
        context,
        _patient_message(_INITIAL_PATIENT_MESSAGE),
    )

    assert result.should_suggest_end is False
    assert result.next_topic_key == "frequency"
    assert result.end_reason is None
    assert result.information_gaps == _INITIAL_GAPS
    assert result.reply == "请补充一下关于「发作频率」的情况。"
    assert context.messages[-1].content == result.reply
    assert context.messages[-1].agent_name == "consultation_flow"


def test_guide_cannot_continue_when_required_topics_are_complete() -> None:
    fake = FakeLLM(
        [
            _intake_response(_COMPLETE_FACTS),
            _risk_response("low"),
            _guide_response(
                "还需要继续补充。",
                "medical_history",
            ),
        ]
    )
    context = _context()
    result = _service(fake).handle_patient_message(
        context,
        _patient_message(_INITIAL_PATIENT_MESSAGE),
    )

    assert result.should_suggest_end is True
    assert result.state.should_suggest_end is True
    assert result.next_topic_key is None
    assert result.end_reason == "sufficient_information"
    assert result.information_gaps == []
    assert result.reply != "还需要继续补充。"
    assert "关键信息已收集完整" in result.reply
    assert context.messages[-1].agent_name == "consultation_flow"


def test_emergency_skips_guide_and_emits_urgent_prompt() -> None:
    fake = FakeLLM(
        [
            _intake_response(_INITIAL_FACTS),
            _risk_response(
                "emergency",
                advice="请立即前往急诊并联系急救服务。",
                flags=[
                    {
                        "symptom": "持续剧烈胸痛",
                        "level": "emergency",
                        "rationale": "需要立即进行急诊评估",
                    }
                ],
            ),
        ]
    )
    context = _context()
    result = _service(fake).handle_patient_message(
        context,
        _patient_message(_INITIAL_PATIENT_MESSAGE),
    )

    assert len(fake.requests) == 2
    assert context.risk_advice == "请立即前往急诊并联系急救服务。"
    assert result.state.risk_level == RiskLevel.emergency
    assert result.should_suggest_end is True
    assert result.state.should_suggest_end is True
    assert result.end_reason == "emergency_risk"
    assert result.next_topic_key is None
    assert result.reply == (
        "检测到需要立即处理的紧急风险信号。\n"
        "请立即前往急诊并联系急救服务。"
    )
    assert result.information_gaps == _INITIAL_GAPS
    assert len(context.messages) == 2
    assert context.messages[-1].sender_type == (
        MessageSenderType.main_agent
    )
    assert context.messages[-1].agent_name == "consultation_flow"


def test_existing_emergency_keeps_emergency_advice_over_new_high_risk() -> None:
    emergency_state = ConsultationState(
        risk_level=RiskLevel.emergency,
        red_flags=[
            RedFlag(
                symptom="持续胸痛",
                level=RiskLevel.emergency,
                rationale="既往已识别的紧急信号",
            )
        ],
    )
    fake = FakeLLM(
        [
            _intake_response({}),
            _risk_response(
                "high",
                advice="请尽快到医院就诊。",
                flags=[
                    {
                        "symptom": "持续胸痛",
                        "level": "high",
                        "rationale": "仍需尽快评估",
                    }
                ],
            ),
        ]
    )
    context = _context(emergency_state)
    result = _service(fake).handle_patient_message(
        context,
        _patient_message("我继续说一下胸闷。"),
    )

    assert len(fake.requests) == 2
    assert result.state.risk_level == RiskLevel.emergency
    assert "请立即前往急诊或联系急救服务" in result.reply
    assert "请尽快到医院就诊" not in result.reply
    assert result.end_reason == "emergency_risk"


def test_high_risk_calls_guide_but_puts_advice_first() -> None:
    fake = FakeLLM(
        [
            _intake_response(_INITIAL_FACTS),
            _risk_response(
                "high",
                advice="请尽快到医院就诊评估。",
                flags=[
                    {
                        "symptom": "活动后胸闷伴气短",
                        "level": "high",
                        "rationale": "需要尽快由医生评估",
                    }
                ],
            ),
            _guide_response(
                _INITIAL_GUIDE_REPLY,
                "associated_symptoms",
            ),
        ]
    )
    context = _context()
    result = _service(fake).handle_patient_message(
        context,
        _patient_message(_INITIAL_PATIENT_MESSAGE),
    )

    assert len(fake.requests) == 3
    assert context.risk_advice == "请尽快到医院就诊评估。"
    assert result.state.risk_level == RiskLevel.high
    assert result.reply == (
        "请尽快到医院就诊评估。\n\n" + _INITIAL_GUIDE_REPLY
    )
    assert result.should_suggest_end is False
    guide_input = _request_payload(fake, 2)["input"]
    assert guide_input["riskAssessment"]["riskLevel"] == "high"
    assert (
        guide_input["riskAssessment"]["urgentAdvice"]
        == "请尽快到医院就诊评估。"
    )


def test_risk_level_never_downgrades_between_turns() -> None:
    high_state = ConsultationState(
        risk_level=RiskLevel.high,
        red_flags=[
            RedFlag(
                symptom="胸痛",
                level=RiskLevel.high,
                rationale="既往已识别的高风险信号",
            )
        ],
    )
    fake = FakeLLM(
        [
            _intake_response(_INITIAL_FACTS),
            _risk_response("low"),
            _guide_response(
                _INITIAL_GUIDE_REPLY,
                "associated_symptoms",
            ),
        ]
    )
    context = _context(high_state)
    result = _service(fake).handle_patient_message(
        context,
        _patient_message(_INITIAL_PATIENT_MESSAGE),
    )

    assert result.state.risk_level == RiskLevel.high
    assert result.state.red_flags[0].symptom == "胸痛"
    assert result.reply.startswith(
        "您目前的情况存在需要尽快就医评估的风险信号"
    )
    assert result.reply.endswith(_INITIAL_GUIDE_REPLY)
    guide_input = _request_payload(fake, 2)["input"]
    assert guide_input["riskAssessment"]["riskLevel"] == "high"
    assert guide_input["riskAssessment"]["urgentAdvice"]


def test_existing_emergency_is_not_overwritten_by_later_ordinary_turn() -> None:
    emergency_state = ConsultationState(
        risk_level=RiskLevel.emergency,
        red_flags=[
            RedFlag(
                symptom="持续胸痛",
                level=RiskLevel.emergency,
                rationale="既往已识别的紧急信号",
            )
        ],
    )
    fake = FakeLLM(
        [
            _intake_response({}),
            _risk_response("low"),
        ]
    )
    context = _context(emergency_state)
    result = _service(fake).handle_patient_message(
        context,
        _patient_message("我继续说一下胸闷。"),
    )

    assert len(fake.requests) == 2
    assert result.state.risk_level == RiskLevel.emergency
    assert result.should_suggest_end is True
    assert result.end_reason == "emergency_risk"
    assert result.next_topic_key is None
    assert result.reply.startswith(
        "检测到需要立即处理的紧急风险信号。"
    )
    assert result.reply.endswith(
        "不要等待普通问诊继续。"
    )


def test_risk_provider_failure_preserves_context() -> None:
    high_state = ConsultationState(
        risk_level=RiskLevel.high,
        red_flags=[
            RedFlag(
                symptom="胸痛",
                level=RiskLevel.high,
                rationale="既往已识别的高风险信号",
            )
        ],
    )
    fake = FakeLLM(
        [
            _intake_response(_INITIAL_FACTS),
            LLMError("risk provider timeout"),
        ]
    )
    context = _context(high_state)
    before = _snapshot(context)

    with pytest.raises(LLMError, match="risk provider timeout"):
        _service(fake).handle_patient_message(
            context,
            _patient_message(_INITIAL_PATIENT_MESSAGE),
        )

    assert len(fake.requests) == 2
    assert _snapshot(context) == before
    assert context.state.risk_level == RiskLevel.high


def test_invalid_risk_output_does_not_default_to_low() -> None:
    high_state = ConsultationState(
        risk_level=RiskLevel.high,
        red_flags=[
            RedFlag(
                symptom="胸痛",
                level=RiskLevel.high,
                rationale="既往已识别的高风险信号",
            )
        ],
    )
    fake = FakeLLM(
        [
            _intake_response(_INITIAL_FACTS),
            _response(
                {
                    "riskLevel": "high",
                    "redFlags": [
                        {
                            "symptom": "胸痛",
                            "level": "high",
                            "rationale": "需要处理",
                        }
                    ],
                    "urgentAdvice": None,
                }
            ),
        ]
    )
    context = _context(high_state)
    before = _snapshot(context)

    with pytest.raises(ValidationError, match="urgent_advice"):
        _service(fake).handle_patient_message(
            context,
            _patient_message(_INITIAL_PATIENT_MESSAGE),
        )

    assert len(fake.requests) == 2
    assert _snapshot(context) == before
    assert context.state.risk_level == RiskLevel.high


def test_guide_provider_failure_preserves_context() -> None:
    fake = FakeLLM(
        [
            _intake_response(_INITIAL_FACTS),
            _risk_response("low"),
            LLMError("guide provider timeout"),
        ]
    )
    context = _context()
    before = _snapshot(context)

    with pytest.raises(LLMError, match="guide provider timeout"):
        _service(fake).handle_patient_message(
            context,
            _patient_message(_INITIAL_PATIENT_MESSAGE),
        )

    assert len(fake.requests) == 3
    assert _snapshot(context) == before


@pytest.mark.parametrize(
    "unsafe_reply",
    [
        "已经排除严重疾病，可以放心。",
        "已经排除了严重疾病，可以放心。",
        "排除了严重疾病，可以放心。",
        "目前没有严重疾病，可以放心。",
    ],
)
def test_unsafe_exclusion_claim_is_not_committed(
    unsafe_reply: str,
) -> None:
    fake = FakeLLM(
        _first_turn_responses(
            _guide_response(
                unsafe_reply,
                "associated_symptoms",
            )
        )
    )
    context = _context()
    before = _snapshot(context)

    with pytest.raises(UnsafeMedicalClaimError):
        _service(fake).handle_patient_message(
            context,
            _patient_message(_INITIAL_PATIENT_MESSAGE),
        )

    assert len(fake.requests) == 3
    assert _snapshot(context) == before


def test_two_consultation_contexts_are_isolated() -> None:
    tooth_facts = {
        "symptoms": [
            {
                "name": "牙痛",
                "duration": "2天",
            }
        ]
    }
    fake = FakeLLM(
        [
            *_first_turn_responses(),
            _intake_response(tooth_facts),
            _risk_response("low"),
            _guide_response(
                "除了牙痛，还有没有其他不舒服？",
                "associated_symptoms",
            ),
        ]
    )
    service = _service(fake)
    chest_context = _context(consultation_id=1001, patient_id=2001)
    tooth_context = _context(consultation_id=1002, patient_id=2002)

    chest_result = service.handle_patient_message(
        chest_context,
        _patient_message(_INITIAL_PATIENT_MESSAGE),
    )
    tooth_result = service.handle_patient_message(
        tooth_context,
        _patient_message("我牙疼两天了。"),
    )

    assert chest_result.skill_id == "chest_tightness"
    assert tooth_result.skill_id == "general"
    assert [
        symptom.name
        for symptom in chest_result.state.patient_reported.symptoms
    ] == ["胸闷"]
    assert [
        symptom.name
        for symptom in tooth_result.state.patient_reported.symptoms
    ] == ["牙痛"]
    assert len(chest_context.messages) == 2
    assert len(tooth_context.messages) == 2
    assert chest_context.messages[0].content == _INITIAL_PATIENT_MESSAGE
    assert tooth_context.messages[0].content == "我牙疼两天了。"
    assert chest_context.messages[0].id != tooth_context.messages[0].id
    assert len(fake.requests) == 6


def test_high_history_risk_advice_survives_moderate_follow_up() -> None:
    historical_advice = "历史高风险建议：请尽快到医院评估。"
    high_state = ConsultationState(
        risk_level=RiskLevel.high,
        red_flags=[
            RedFlag(
                symptom="胸痛",
                level=RiskLevel.high,
                rationale="既往已识别的高风险信号",
            )
        ],
    )
    fake = FakeLLM(
        [
            _intake_response(_INITIAL_FACTS),
            _risk_response("moderate"),
            _guide_response(
                _INITIAL_GUIDE_REPLY,
                "associated_symptoms",
            ),
        ]
    )
    context = _context(high_state)
    context.risk_advice = historical_advice
    result = _service(fake).handle_patient_message(
        context,
        _patient_message(_INITIAL_PATIENT_MESSAGE),
    )

    assert result.state.risk_level == RiskLevel.high
    assert context.risk_advice == historical_advice
    assert result.reply.startswith(historical_advice)
    guide_input = _request_payload(fake, 2)["input"]
    assert guide_input["riskAssessment"]["riskLevel"] == "high"
    assert (
        guide_input["riskAssessment"]["urgentAdvice"]
        == historical_advice
    )


def test_emergency_history_risk_advice_survives_high_follow_up() -> None:
    historical_advice = "历史紧急建议：请立即前往急诊。"
    emergency_state = ConsultationState(
        risk_level=RiskLevel.emergency,
        red_flags=[
            RedFlag(
                symptom="持续胸痛",
                level=RiskLevel.emergency,
                rationale="既往已识别的紧急信号",
            )
        ],
    )
    fake = FakeLLM(
        [
            _intake_response({}),
            _risk_response(
                "high",
                advice="请尽快到医院就诊。",
                flags=[
                    {
                        "symptom": "持续胸痛",
                        "level": "high",
                        "rationale": "仍需尽快评估",
                    }
                ],
            ),
        ]
    )
    context = _context(emergency_state)
    context.risk_advice = historical_advice
    result = _service(fake).handle_patient_message(
        context,
        _patient_message("我继续说一下胸闷。"),
    )

    assert len(fake.requests) == 2
    assert context.risk_advice == historical_advice
    assert result.state.risk_level == RiskLevel.emergency
    assert result.reply == (
        "检测到需要立即处理的紧急风险信号。\n"
        f"{historical_advice}"
    )
    assert "请尽快到医院就诊" not in result.reply


def test_emergency_upgrade_replaces_historical_high_advice() -> None:
    historical_advice = "历史高风险建议：请尽快就医。"
    emergency_advice = "请立即前往急诊并联系急救服务。"
    high_state = ConsultationState(
        risk_level=RiskLevel.high,
        red_flags=[
            RedFlag(
                symptom="胸痛",
                level=RiskLevel.high,
                rationale="既往已识别的高风险信号",
            )
        ],
    )
    fake = FakeLLM(
        [
            _intake_response(_INITIAL_FACTS),
            _risk_response(
                "emergency",
                advice=emergency_advice,
                flags=[
                    {
                        "symptom": "持续胸痛",
                        "level": "emergency",
                        "rationale": "需要立即评估",
                    }
                ],
            ),
        ]
    )
    context = _context(high_state)
    context.risk_advice = historical_advice
    result = _service(fake).handle_patient_message(
        context,
        _patient_message(_INITIAL_PATIENT_MESSAGE),
    )

    assert len(fake.requests) == 2
    assert context.risk_advice == emergency_advice
    assert result.state.risk_level == RiskLevel.emergency
    assert result.reply == (
        "检测到需要立即处理的紧急风险信号。\n"
        f"{emergency_advice}"
    )
    assert historical_advice not in result.reply


def test_failed_risk_assessment_does_not_clear_risk_advice() -> None:
    historical_advice = "历史高风险建议：请尽快就医。"
    high_state = ConsultationState(
        risk_level=RiskLevel.high,
        red_flags=[
            RedFlag(
                symptom="胸痛",
                level=RiskLevel.high,
                rationale="既往已识别的高风险信号",
            )
        ],
    )
    fake = FakeLLM(
        [
            _intake_response(_INITIAL_FACTS),
            LLMError("risk provider timeout"),
        ]
    )
    context = _context(high_state)
    context.risk_advice = historical_advice
    before = _snapshot(context)

    with pytest.raises(LLMError, match="risk provider timeout"):
        _service(fake).handle_patient_message(
            context,
            _patient_message(_INITIAL_PATIENT_MESSAGE),
        )

    assert len(fake.requests) == 2
    assert _snapshot(context) == before
    assert context.risk_advice == historical_advice
