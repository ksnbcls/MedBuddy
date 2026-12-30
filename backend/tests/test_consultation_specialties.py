"""Specialty routing and specialist Guide-agent tests."""

from __future__ import annotations

import json

import pytest

from app.ai.consultation.schemas import (
    GuideAgentInput,
    RiskAgentOutput,
)
from app.ai.consultation.service import ConsultationFlowService
from app.ai.consultation.skill_registry import (
    SkillRegistry,
    missing_required_topics,
)
from app.ai.consultation.specialist_agent import (
    SpecialistAgentPool,
)
from app.ai.consultation.specialty_registry import SpecialtyRegistry
from app.ai.consultation.specialty_router import SpecialtyRouter
from app.ai.context import RunContext
from app.ai.fake_llm import FakeLLM
from app.ai.llm import LLMResponse
from app.ai.protocol import AgentTask
from app.schemas.ai_consultation import PatientMessageCreateRequest
from app.schemas.consultation_state import ConsultationState
from app.schemas.enums import RiskLevel


def _response(payload: dict[str, object]) -> LLMResponse:
    return LLMResponse(content=json.dumps(payload, ensure_ascii=False))


def _intake_response(
    facts: dict[str, object] | None = None,
) -> LLMResponse:
    return _response(
        {
            "newFacts": facts or {},
            "unclearInformation": [],
        }
    )


def _risk_response() -> LLMResponse:
    return _response(
        {
            "riskLevel": "low",
            "redFlags": [],
            "urgentAdvice": None,
        }
    )


def _guide_response(
    reply: str,
    next_topic: str,
) -> LLMResponse:
    return _response(
        {
            "reply": reply,
            "informationGaps": [],
            "nextTopicKey": next_topic,
            "shouldSuggestEnd": False,
            "endReason": None,
        }
    )


def _context() -> RunContext:
    return RunContext(consultation_id=1001, patient_id=2001)


def test_specialty_catalog_is_independent_from_base_skill_catalog() -> None:
    base = SkillRegistry()
    specialties = SpecialtyRegistry()

    assert {skill.id for skill in base.skills} == {
        "general",
        "chest_tightness",
    }
    assert {skill.id for skill in specialties.skills} == {
        "cardiology",
        "dermatology",
        "neurology",
        "ophthalmology",
        "pharmacy",
        "respiratory",
    }
    assert "皮肤科" in specialties.get("dermatology").guide_prompt
    assert "眼科" in specialties.get("ophthalmology").guide_prompt
    assert "心血管" in specialties.get("cardiology").guide_prompt
    assert "呼吸内科" in specialties.get("respiratory").guide_prompt
    assert "神经内科" in specialties.get("neurology").guide_prompt
    assert "用药安全" in specialties.get("pharmacy").guide_prompt


def test_router_prefers_specialty_then_falls_back_to_base_skill() -> None:
    router = SpecialtyRouter(SkillRegistry(), SpecialtyRegistry())

    assert router.select("我的手臂出现皮疹").id == "dermatology"
    assert router.select("右眼疼痛两天了").id == "ophthalmology"
    assert router.select("最近反复胸闷").id == "cardiology"
    assert router.select("最近胸痛、心慌").id == "cardiology"
    assert router.select("最近咳嗽、低热三天").id == "respiratory"
    assert router.select("这几天头晕并且手脚麻木").id == "neurology"
    assert router.select("我在吃阿司匹林，担心药物相互作用").id == "pharmacy"
    assert router.select("胸口闷，感觉憋气").id == "chest_tightness"
    assert router.select("我最近总是牙疼").id == "general"
    assert router.get("cardiology").id == "cardiology"
    assert router.get("general").id == "general"

    with pytest.raises(KeyError, match="Unknown consultation skill"):
        router.get("not-a-skill")


def test_specialist_pool_binds_agent_names_and_refuses_other_skills() -> None:
    specialty_registry = SpecialtyRegistry()
    pool = SpecialistAgentPool(FakeLLM(), specialty_registry)
    dermatology = pool.get("dermatology")
    ophthalmology = pool.get("ophthalmology")

    assert dermatology is not None
    assert ophthalmology is not None
    assert dermatology.name == "dermatology_agent"
    assert dermatology.specialty_id == "dermatology"
    assert ophthalmology.name == "ophthalmology_agent"
    for specialty_id in (
        "cardiology",
        "respiratory",
        "neurology",
        "pharmacy",
    ):
        agent = pool.get(specialty_id)
        assert agent is not None
        assert agent.name == f"{specialty_id}_agent"
        assert agent.specialty_id == specialty_id
    assert pool.get("general") is None

    eye_skill = specialty_registry.get("ophthalmology")
    context = _context()
    guide_input = GuideAgentInput(
        patient_message="右眼疼痛",
        skill=eye_skill,
        risk_assessment=RiskAgentOutput(risk_level=RiskLevel.low),
        missing_required_topics=missing_required_topics(
            eye_skill,
            ConsultationState(),
        ),
        must_end=False,
    )
    task = AgentTask[GuideAgentInput](
        run_id=context.run_id,
        consultation_id=context.consultation_id,
        source_agent="consultation_flow",
        target_agent=dermatology.name,
        intent="guide_consultation",
        payload=guide_input,
    )

    with pytest.raises(ValueError, match="cannot handle skill"):
        dermatology.execute(task, context)


def test_flow_routes_skin_complaint_to_dermatology_agent() -> None:
    fake = FakeLLM(
        [
            _intake_response(
                {
                    "symptoms": [
                        {
                            "name": "皮疹",
                            "duration": "3天",
                        }
                    ]
                }
            ),
            _risk_response(),
            _guide_response(
                "皮疹主要分布在哪些部位？",
                "distribution",
            ),
        ]
    )
    service = ConsultationFlowService(fake)
    context = _context()

    result = service.handle_patient_message(
        context,
        PatientMessageCreateRequest(
            content="我的手臂出现皮疹，已经三天了。"
        ),
    )

    assert result.skill_id == "dermatology"
    assert result.next_topic_key == "distribution"
    assert context.messages[-1].agent_name == "dermatology_agent"
    assert "皮肤科" in fake.requests[2].messages[0].content


def test_flow_routes_eye_complaint_to_ophthalmology_agent() -> None:
    fake = FakeLLM(
        [
            _intake_response(
                {
                    "symptoms": [
                        {
                            "name": "眼痛",
                            "duration": "2天",
                        }
                    ]
                }
            ),
            _risk_response(),
            _guide_response(
                "是左眼、右眼还是双眼不舒服？",
                "laterality",
            ),
        ]
    )
    service = ConsultationFlowService(fake)
    context = _context()

    result = service.handle_patient_message(
        context,
        PatientMessageCreateRequest(
            content="我右眼疼痛，眼睛发红，已经两天了。"
        ),
    )

    assert result.skill_id == "ophthalmology"
    assert result.next_topic_key == "laterality"
    assert context.messages[-1].agent_name == "ophthalmology_agent"
    assert "眼科" in fake.requests[2].messages[0].content


def test_flow_routes_chest_symptoms_to_cardiology_agent() -> None:
    fake = FakeLLM(
        [
            _intake_response(
                {
                    "symptoms": [
                        {
                            "name": "胸痛",
                            "duration": "2周",
                        }
                    ]
                }
            ),
            _risk_response(),
            _guide_response(
                "胸痛在什么情况下更容易出现？",
                "character",
            ),
        ]
    )
    service = ConsultationFlowService(fake)
    context = _context()

    result = service.handle_patient_message(
        context,
        PatientMessageCreateRequest(
            content="最近两周反复胸痛、心慌，活动后更明显。"
        ),
    )

    assert result.skill_id == "cardiology"
    assert result.next_topic_key == "character"
    assert context.messages[-1].agent_name == "cardiology_agent"
    assert "心血管" in fake.requests[2].messages[0].content


def test_locked_specialty_does_not_reroute_on_later_eye_symptoms() -> None:
    fake = FakeLLM(
        [
            _intake_response(
                {
                    "symptoms": [
                        {
                            "name": "皮疹",
                            "duration": "3天",
                        }
                    ]
                }
            ),
            _risk_response(),
            _guide_response(
                "皮疹主要分布在哪些部位？",
                "distribution",
            ),
            _intake_response(),
            _risk_response(),
            _guide_response(
                "皮疹有没有明显瘙痒或疼痛？",
                "associated_symptoms",
            ),
        ]
    )
    service = ConsultationFlowService(fake)
    context = _context()

    first = service.handle_patient_message(
        context,
        PatientMessageCreateRequest(
            content="我的手臂出现皮疹，已经三天了。"
        ),
    )
    second = service.handle_patient_message(
        context,
        PatientMessageCreateRequest(
            content="现在眼睛也疼痛了。"
        ),
        skill_id="dermatology",
    )

    assert first.skill_id == "dermatology"
    assert second.skill_id == "dermatology"
    assert context.messages[-1].agent_name == "dermatology_agent"
    assert "皮肤科" in fake.requests[5].messages[0].content
