"""Unit tests for the three concrete consultation agents."""

from __future__ import annotations

import json
from typing import TypeVar

import pytest
from pydantic import ValidationError

from app.ai.consultation.guide_agent import GuideAgent
from app.ai.consultation.intake_agent import IntakeAgent
from app.ai.consultation.risk_agent import RiskAgent
from app.ai.consultation.schemas import (
    GuideAgentInput,
    GuideAgentOutput,
    IntakeAgentInput,
    IntakeAgentOutput,
    RiskAgentInput,
    RiskAgentOutput,
)
from app.ai.consultation.skill_registry import (
    SkillRegistry,
    missing_required_topics,
)
from app.ai.context import RunContext
from app.ai.fake_llm import FakeLLM
from app.ai.llm import LLMResponse
from app.ai.protocol import AgentTask
from app.schemas.base import CamelModel
from app.schemas.consultation_state import ConsultationState
from app.schemas.enums import RiskLevel

PayloadT = TypeVar("PayloadT", bound=CamelModel)


class OtherInput(CamelModel):
    text: str


def _context() -> RunContext:
    return RunContext(consultation_id=301, patient_id=401)


def _tracked_task(
    target_agent: str,
    payload: PayloadT,
    context: RunContext,
) -> AgentTask[PayloadT]:
    return AgentTask[PayloadT](
        run_id=context.run_id,
        consultation_id=context.consultation_id,
        source_agent="test",
        target_agent=target_agent,
        intent="test",
        payload=payload,
    )


def _response(payload: dict[str, object]) -> LLMResponse:
    return LLMResponse(
        content=json.dumps(payload, ensure_ascii=False)
    )


def _user_payload(fake: FakeLLM) -> dict[str, object]:
    user_message = fake.requests[0].messages[1]
    return json.loads(user_message.content)


def _chest_skill():
    return SkillRegistry().get("chest_tightness")


def test_concrete_agents_declare_their_own_models() -> None:
    assert IntakeAgent.input_model is IntakeAgentInput
    assert IntakeAgent.output_model is IntakeAgentOutput
    assert RiskAgent.input_model is RiskAgentInput
    assert RiskAgent.output_model is RiskAgentOutput
    assert GuideAgent.input_model is GuideAgentInput
    assert GuideAgent.output_model is GuideAgentOutput


def test_intake_agent_extracts_structured_facts_without_mutating_state() -> None:
    fake = FakeLLM(
        [
            _response(
                {
                    "newFacts": {
                        "chiefComplaint": "胸闷",
                        "symptoms": [
                            {
                                "name": "胸闷",
                                "duration": "2周",
                                "notes": (
                                    "【频率】每天3次\n"
                                    "【伴随症状】否认胸痛"
                                ),
                            }
                        ],
                        "medicalHistory": ["否认相关既往病史"],
                    },
                    "unclearInformation": ["具体诱因尚未说明"],
                }
            )
        ]
    )
    context = _context()
    task = _tracked_task(
        "intake_agent",
        IntakeAgentInput(
            patient_message="我胸闷两周了，每天大概三次，没有胸痛。",
            skill=_chest_skill(),
        ),
        context,
    )

    result = IntakeAgent(fake).execute(task, context)

    assert isinstance(result.payload, IntakeAgentOutput)
    assert result.agent_name == "intake_agent"
    assert result.payload.new_facts.symptoms[0].duration == "2周"
    assert (
        "【频率】每天3次"
        in result.payload.new_facts.symptoms[0].notes
    )
    assert result.payload.unclear_information == ["具体诱因尚未说明"]
    assert context.state.patient_reported.symptoms == []
    assert context.messages == []
    assert len(fake.requests) == 1
    intake_user_payload = _user_payload(fake)
    assert intake_user_payload["input"]["patientMessage"].startswith(
        "我胸闷"
    )
    assert "guidePrompt" not in intake_user_payload["input"]["skill"]


def test_risk_agent_accepts_emergency_with_urgent_advice() -> None:
    fake = FakeLLM(
        [
            _response(
                {
                    "riskLevel": "emergency",
                    "redFlags": [
                        {
                            "symptom": "持续剧烈胸痛",
                            "level": "emergency",
                            "rationale": "需要立即急诊评估",
                        }
                    ],
                    "urgentAdvice": "请立即拨打急救电话或前往急诊。",
                }
            )
        ]
    )
    context = _context()

    result = RiskAgent(fake).execute(
        _tracked_task(
            "risk_agent",
            RiskAgentInput(
                patient_message="突然持续剧烈胸痛。",
                skill=_chest_skill(),
            ),
            context,
        ),
        context,
    )

    assert result.payload.risk_level == RiskLevel.emergency
    assert result.payload.red_flags[0].symptom == "持续剧烈胸痛"
    assert result.payload.urgent_advice == "请立即拨打急救电话或前往急诊。"
    risk_user_payload = _user_payload(fake)
    assert (
        risk_user_payload["input"]["skill"]["redFlagHints"]
        == _chest_skill().red_flag_hints
    )
    assert "guidePrompt" not in risk_user_payload["input"]["skill"]


@pytest.mark.parametrize("risk_level", ["high", "emergency"])
def test_risk_agent_rejects_high_risk_without_urgent_advice(
    risk_level: str,
) -> None:
    fake = FakeLLM(
        [
            _response(
                {
                    "riskLevel": risk_level,
                    "redFlags": [
                        {
                            "symptom": "呼吸困难",
                            "level": risk_level,
                            "rationale": "需要优先处理",
                        }
                    ],
                    "urgentAdvice": None,
                }
            )
        ]
    )
    context = _context()

    with pytest.raises(ValidationError, match="urgent_advice"):
        RiskAgent(fake).execute(
            _tracked_task(
                "risk_agent",
                RiskAgentInput(
                    patient_message="喘不过气。",
                    skill=_chest_skill(),
                ),
                context,
            ),
            context,
        )


def test_risk_agent_rejects_risk_below_red_flag_level() -> None:
    fake = FakeLLM(
        [
            _response(
                {
                    "riskLevel": "low",
                    "redFlags": [
                        {
                            "symptom": "晕厥",
                            "level": "emergency",
                            "rationale": "意识丧失",
                        }
                    ],
                    "urgentAdvice": None,
                }
            )
        ]
    )
    context = _context()

    with pytest.raises(ValidationError, match="lower than"):
        RiskAgent(fake).execute(
            _tracked_task(
                "risk_agent",
                RiskAgentInput(
                    patient_message="刚才晕倒了。",
                    skill=_chest_skill(),
                ),
                context,
            ),
            context,
        )


def test_guide_agent_selects_from_missing_topics() -> None:
    fake = FakeLLM(
        [
            _response(
                {
                    "reply": "胸闷一般每次持续多久？",
                    "informationGaps": ["发作频率"],
                    "nextTopicKey": "frequency",
                    "shouldSuggestEnd": False,
                    "endReason": None,
                }
            )
        ]
    )
    context = _context()
    skill = _chest_skill()
    missing = missing_required_topics(skill, ConsultationState())
    guide_input = GuideAgentInput(
        patient_message="我就是觉得胸闷。",
        skill=skill,
        unclear_information=["是否伴随危险症状尚不明确"],
        risk_assessment=RiskAgentOutput(risk_level=RiskLevel.low),
        missing_required_topics=missing,
        must_end=False,
    )

    result = GuideAgent(fake).execute(
        _tracked_task("guide_agent", guide_input, context),
        context,
    )

    assert result.payload.next_topic_key == "frequency"
    assert result.payload.should_suggest_end is False
    user_payload = _user_payload(fake)
    assert {
        topic["key"]
        for topic in user_payload["input"]["missingRequiredTopics"]
    } == {topic.key for topic in missing}
    assert "guidePrompt" not in user_payload["input"]["skill"]
    assert "胸闷主诉的动态追问原则" in fake.requests[0].messages[0].content
    assert len(fake.requests) == 1


def test_guide_agent_rejects_inconsistent_end_fields() -> None:
    fake = FakeLLM(
        [
            _response(
                {
                    "reply": "您可以结束问诊了。",
                    "informationGaps": [],
                    "nextTopicKey": "frequency",
                    "shouldSuggestEnd": True,
                    "endReason": "sufficient_information",
                }
            )
        ]
    )
    context = _context()
    skill = _chest_skill()
    guide_input = GuideAgentInput(
        patient_message="我胸闷。",
        skill=skill,
        risk_assessment=RiskAgentOutput(risk_level=RiskLevel.low),
        missing_required_topics=missing_required_topics(
            skill, ConsultationState()
        ),
        must_end=False,
    )

    with pytest.raises(ValidationError, match="next_topic_key must be empty"):
        GuideAgent(fake).execute(
            _tracked_task("guide_agent", guide_input, context),
            context,
        )


@pytest.mark.parametrize(
    ("agent_cls", "target_agent", "expected_model"),
    [
        (IntakeAgent, "intake_agent", "IntakeAgentInput"),
        (RiskAgent, "risk_agent", "RiskAgentInput"),
        (GuideAgent, "guide_agent", "GuideAgentInput"),
    ],
)
def test_concrete_agents_reject_wrong_pydantic_input(
    agent_cls,
    target_agent: str,
    expected_model: str,
) -> None:
    fake = FakeLLM()
    context = _context()
    task = _tracked_task(
        target_agent,
        OtherInput(text="wrong input model"),
        context,
    )

    with pytest.raises(TypeError, match=expected_model):
        agent_cls(fake).execute(task, context)

    assert fake.requests == []


def test_agent_requires_an_llm_client() -> None:
    context = _context()
    task = _tracked_task(
        "intake_agent",
        IntakeAgentInput(
            patient_message="我胸闷。",
            skill=_chest_skill(),
        ),
        context,
    )

    with pytest.raises(RuntimeError, match="LLMClient"):
        IntakeAgent().execute(task, context)
