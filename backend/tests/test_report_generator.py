"""In-memory report generation tests for Task 4."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from app.ai.consultation.report_generator import ReportGenerator
from app.ai.consultation.schemas import RuntimeConsultationMessage
from app.ai.context import RunContext
from app.ai.fake_llm import FakeLLM
from app.ai.llm import LLMError, LLMResponse
from app.ai.medical_safety import UnsafeMedicalClaimError
from app.schemas.consultation_state import (
    AIInference,
    ConsultationState,
    MedicationInfo,
    PatientReportedInfo,
    RedFlag,
    SymptomInfo,
)
from app.schemas.enums import (
    ConfidenceLevel,
    MessageContentType,
    MessageSenderType,
    RiskLevel,
)
from app.schemas.patient_clinical_context import (
    PatientCaseContext,
    PatientCaseMedicationContext,
    PatientClinicalContext,
    PatientDemographicsContext,
    PatientHealthProfileContext,
)
from app.schemas.report import (
    DEFAULT_REPORT_DISCLAIMER,
    ReportContent,
)

_CONSULTATION_ID = 501
_PATIENT_ID = 601
_PATIENT_MESSAGE = "最近两周反复胸闷，活动后更明显。"
_HIGH_RISK_ADVICE = "请尽快到医院进行医生评估。"
_EMERGENCY_ADVICE = "请立即前往急诊并联系急救服务。"
_FACT_SECTION_KEYS = (
    "chief_complaint",
    "present_illness",
    "symptoms",
    "medical_history",
    "medications",
    "allergies",
)


def _patient_reported() -> PatientReportedInfo:
    return PatientReportedInfo(
        chief_complaint="反复胸闷两周",
        symptoms=[
            SymptomInfo(
                name="胸闷",
                duration="2周",
                severity="中等",
                notes=(
                    "【频率】每天3次\n"
                    "【伴随症状】否认胸痛、呼吸困难\n"
                    "【诱因】活动后\n"
                    "【缓解因素】休息后"
                ),
            )
        ],
        medications=[
            MedicationInfo(
                name="示例用药",
                dosage="5mg",
                frequency="每日1次",
            )
        ],
        allergies=["否认药物过敏"],
        medical_history=["否认相关既往病史"],
    )


def _default_ai_inference() -> AIInference:
    return AIInference(
        statement="建议关注活动后胸闷的变化",
        basis="患者自述活动后更明显",
        confidence=ConfidenceLevel.low,
    )


def _state(
    *,
    risk_level: RiskLevel = RiskLevel.low,
    patient_reported: PatientReportedInfo | None = None,
    ai_inferences: list[AIInference] | None = None,
    information_gaps: list[str] | None = None,
    red_flags: list[RedFlag] | None = None,
) -> ConsultationState:
    return ConsultationState(
        patient_reported=(
            patient_reported
            if patient_reported is not None
            else _patient_reported()
        ),
        ai_inferences=(
            ai_inferences
            if ai_inferences is not None
            else [_default_ai_inference()]
        ),
        information_gaps=(
            information_gaps
            if information_gaps is not None
            else ["相关检查结果"]
        ),
        red_flags=red_flags or [],
        risk_level=risk_level,
    )


def _message(
    sender_type: MessageSenderType,
    content: str,
    *,
    sequence_no: int = 1,
    agent_name: str | None = None,
) -> RuntimeConsultationMessage:
    return RuntimeConsultationMessage(
        consultation_id=_CONSULTATION_ID,
        sequence_no=sequence_no,
        sender_type=sender_type,
        agent_name=agent_name,
        content_type=MessageContentType.text,
        content=content,
        created_at=datetime(2026, 1, 1, 8, 0, tzinfo=UTC),
    )


def _context(
    state: ConsultationState | None = None,
    *,
    risk_advice: str | None = None,
    messages: list[RuntimeConsultationMessage] | None = None,
    patient_context: PatientClinicalContext | None = None,
) -> RunContext:
    return RunContext(
        consultation_id=_CONSULTATION_ID,
        patient_id=_PATIENT_ID,
        state=state if state is not None else ConsultationState(),
        messages=messages or [],
        risk_advice=risk_advice,
        patient_context=patient_context,
    )


def _narrative_payload() -> dict[str, object]:
    return {
        "aiInferences": [
            {
                "statement": "建议由医生结合现有信息评估胸闷原因",
                "basis": "患者自述活动后胸闷",
                "confidence": "low",
            }
        ],
        "generalAdvice": ["注意休息，如症状加重请及时就医。"],
        "followUp": ["如症状变化，请及时复诊。"],
        "recommendedDepartment": "心血管内科",
    }


def _response(payload: dict[str, object]) -> LLMResponse:
    return LLMResponse(
        content=json.dumps(payload, ensure_ascii=False)
    )


def _request_payload(fake: FakeLLM) -> dict[str, object]:
    return json.loads(fake.requests[0].messages[1].content)


def _section(report: ReportContent, key: str):
    return next(section for section in report.sections if section.key == key)


def _section_text(report: ReportContent, key: str) -> str:
    return "\n".join(_section(report, key).items)


def _facts_text(report: ReportContent) -> str:
    return "\n".join(
        _section_text(report, key)
        for key in _FACT_SECTION_KEYS
    )


def _snapshot(context: RunContext) -> dict[str, object]:
    # Serialize runtime messages by their concrete type; RunContext's base
    # schema types the message id as an integer, while Task 3 uses UUIDs.
    return {
        "run_id": str(context.run_id),
        "consultation_id": context.consultation_id,
        "patient_id": context.patient_id,
        "state": context.state.model_dump(mode="json"),
        "messages": [
            message.model_dump(mode="json")
            for message in context.messages
        ],
        "risk_advice": context.risk_advice,
        "patient_context": (
            context.patient_context.model_dump(mode="json")
            if context.patient_context is not None
            else None
        ),
    }


def _valid_context_not_mutated(
    context: RunContext,
    before: dict[str, object],
) -> None:
    assert _snapshot(context) == before


def test_generates_structured_report_from_state_and_narrative() -> None:
    state = _state()
    context = _context(
        state,
        messages=[
            _message(
                MessageSenderType.patient,
                _PATIENT_MESSAGE,
            )
        ],
    )
    fake = FakeLLM([_response(_narrative_payload())])
    before = _snapshot(context)

    report = ReportGenerator(fake).generate(context)

    assert isinstance(report, ReportContent)
    assert [section.key for section in report.sections] == [
        "chief_complaint",
        "present_illness",
        "symptoms",
        "medical_history",
        "medications",
        "allergies",
        "risk",
        "information_gaps",
        "ai_analysis",
    ]
    assert all(section.items for section in report.sections)
    assert report.risk_level == RiskLevel.low
    assert report.information_gaps == ["相关检查结果"]
    assert report.advice == ["注意休息，如症状加重请及时就医。"]
    assert report.follow_up == ["如症状变化，请及时复诊。"]
    assert report.recommended_department == "心血管内科"
    assert report.disclaimer == DEFAULT_REPORT_DISCLAIMER
    assert "AI 辅助" in report.summary
    assert "不能替代医生诊断" in report.conclusion
    assert _section(report, "chief_complaint").items == ["反复胸闷两周"]
    assert "病程：2周" in _section_text(report, "present_illness")
    assert "病程：2周" in _section_text(report, "symptoms")
    assert "示例用药" in _section_text(report, "medications")
    assert "否认药物过敏" in _section_text(report, "allergies")
    assert "否认相关既往病史" in _section_text(report, "medical_history")
    assert "尚未明确" not in _section_text(report, "present_illness")

    ai_section = _section(report, "ai_analysis")
    assert "AI推测" in ai_section.title
    assert "未由患者确认" in ai_section.title
    assert "非诊断" in ai_section.title
    ai_text = "\n".join(ai_section.items)
    assert "建议关注活动后胸闷的变化" in ai_text
    assert "建议由医生结合现有信息评估胸闷原因" in ai_text
    assert "置信度：低" in ai_text

    assert len(fake.requests) == 1
    payload = _request_payload(fake)
    assert payload["conversation"][0]["senderType"] == "patient"
    notes = payload["currentState"]["patientReported"]["symptoms"][0][
        "notes"
    ]
    assert "【" not in notes
    assert "频率：每天3次" in notes
    _valid_context_not_mutated(context, before)
    assert "【频率】每天3次" in (
        context.state.patient_reported.symptoms[0].notes or ""
    )


def test_backend_clinical_background_stays_separate_from_current_facts() -> None:
    patient_context = PatientClinicalContext(
        demographics=PatientDemographicsContext(
            age_years=42,
            gender="男",
            blood_type="A",
        ),
        health_profile=PatientHealthProfileContext(
            allergies=["青霉素过敏"],
            chronic_diseases=["高血压"],
            medical_history=["2018年确诊高血压"],
            surgeries=["2023年阑尾切除术"],
        ),
        recent_cases=[
            PatientCaseContext(
                visit_date=date(2026, 1, 1),
                visit_type="复诊",
                status="随访中",
                chief_complaint="偶有头晕",
                symptoms=["头晕"],
                diagnosis="高血压 2 级",
                treatment="调整降压方案",
                medications=[
                    PatientCaseMedicationContext(
                        name="硝苯地平控释片",
                        dosage="30 mg",
                        frequency="每日一次",
                    )
                ],
                follow_ups=[
                    {
                        "date": "2026-12-20",
                        "note": "复诊评估血压",
                    }
                ],
                notes="继续监测血压",
            )
        ],
    )
    context = _context(
        _state(),
        messages=[
            _message(MessageSenderType.patient, _PATIENT_MESSAGE),
        ],
        patient_context=patient_context,
    )
    fake = FakeLLM([_response(_narrative_payload())])

    report = ReportGenerator(fake).generate(context)

    assert [section.key for section in report.sections] == [
        "chief_complaint",
        "present_illness",
        "symptoms",
        "medical_history",
        "medications",
        "allergies",
        "patient_background",
        "risk",
        "information_gaps",
        "ai_analysis",
    ]
    background = _section(report, "patient_background")
    assert "非本次问诊采集" in background.title
    background_text = _section_text(report, "patient_background")
    assert "青霉素过敏" in background_text
    assert "高血压 2 级" in background_text
    assert "硝苯地平控释片" in background_text
    assert "历史病例 1" in background_text
    assert "青霉素过敏" not in _facts_text(report)

    payload = _request_payload(fake)
    assert payload["patientContext"]["healthProfile"]["allergies"] == [
        "青霉素过敏"
    ]
    assert payload["patientContext"]["recentCases"][0]["diagnosis"] == (
        "高血压 2 级"
    )


def test_model_ai_inferences_stay_out_of_patient_facts() -> None:
    state = _state(
        ai_inferences=[
            AIInference(
                statement="已有AI推测标记ABC",
                basis="患者自述胸闷",
                confidence=ConfidenceLevel.low,
            )
        ]
    )
    narrative = _narrative_payload()
    narrative["aiInferences"][0]["statement"] = "模型AI推测标记XYZ"
    context = _context(
        state,
        messages=[
            _message(MessageSenderType.patient, _PATIENT_MESSAGE)
        ],
    )

    report = ReportGenerator(
        FakeLLM([_response(narrative)])
    ).generate(context)

    facts = _facts_text(report)
    assert "已有AI推测标记ABC" not in facts
    assert "模型AI推测标记XYZ" not in facts
    ai_text = _section_text(report, "ai_analysis")
    assert "已有AI推测标记ABC" in ai_text
    assert "模型AI推测标记XYZ" in ai_text


def test_missing_information_is_not_filled_as_none_or_normal() -> None:
    state = ConsultationState(
        patient_reported=PatientReportedInfo(),
        ai_inferences=[],
        information_gaps=[],
        risk_level=RiskLevel.low,
    )
    context = _context(
        state,
        messages=[
            _message(
                MessageSenderType.patient,
                "我最近不太舒服。",
            )
        ],
    )

    report = ReportGenerator(
        FakeLLM([_response(_narrative_payload())])
    ).generate(context)

    facts = _facts_text(report)
    assert "本次问诊尚未采集到明确主诉" in facts
    assert "本次问诊结构化记录中尚未采集到现病经过" in facts
    assert "本次问诊结构化记录中尚未采集到明确症状信息" in facts
    assert "本次问诊结构化记录中尚未采集到既往病史信息" in facts
    assert "本次问诊结构化记录中尚未采集到明确用药信息" in facts
    assert "本次问诊结构化记录中尚未采集到过敏史信息" in facts
    assert "正常" not in facts
    assert "无" not in facts
    assert report.information_gaps == []


def test_notes_markers_are_cleaned_without_mutating_source() -> None:
    state = _state()
    context = _context(
        state,
        messages=[
            _message(MessageSenderType.patient, _PATIENT_MESSAGE)
        ],
    )

    report = ReportGenerator(
        FakeLLM([_response(_narrative_payload())])
    ).generate(context)

    present = _section_text(report, "present_illness")
    assert "【" not in present
    assert "】" not in present
    assert "频率：每天3次" in present
    assert "伴随症状：否认胸痛、呼吸困难" in present
    assert "诱因：活动后" in present
    assert "缓解因素：休息后" in present
    assert "【频率】每天3次" in (
        context.state.patient_reported.symptoms[0].notes or ""
    )


@pytest.mark.parametrize(
    ("risk_level", "risk_advice", "risk_label"),
    [
        (RiskLevel.high, _HIGH_RISK_ADVICE, "高风险"),
        (RiskLevel.emergency, _EMERGENCY_ADVICE, "紧急风险"),
    ],
)
def test_risk_level_red_flags_and_saved_advice_are_inherited(
    risk_level: RiskLevel,
    risk_advice: str,
    risk_label: str,
) -> None:
    state = _state(
        risk_level=risk_level,
        red_flags=[
            RedFlag(
                symptom="活动后胸闷伴气短",
                level=risk_level,
                rationale="需要尽快评估",
            )
        ],
    )
    context = _context(
        state,
        risk_advice=risk_advice,
        messages=[
            _message(MessageSenderType.patient, _PATIENT_MESSAGE)
        ],
    )

    report = ReportGenerator(
        FakeLLM([_response(_narrative_payload())])
    ).generate(context)

    assert report.risk_level == risk_level
    assert report.advice == [risk_advice]
    assert "注意休息" not in "\n".join(report.advice)
    risk_text = _section_text(report, "risk")
    assert f"当前风险等级：{risk_label}" in risk_text
    assert "活动后胸闷伴气短" in risk_text
    assert f"风险等级：{risk_label}" in risk_text
    assert risk_label in report.summary
    assert f"当前为{risk_label}" in report.conclusion


@pytest.mark.parametrize(
    "risk_level",
    [RiskLevel.high, RiskLevel.emergency],
)
def test_high_or_emergency_without_saved_advice_fails_before_model(
    risk_level: RiskLevel,
) -> None:
    state = _state(
        risk_level=risk_level,
        red_flags=[
            RedFlag(
                symptom="活动后胸闷伴气短",
                level=risk_level,
                rationale="需要尽快评估",
            )
        ],
    )
    context = _context(
        state,
        messages=[
            _message(MessageSenderType.patient, _PATIENT_MESSAGE)
        ],
    )
    fake = FakeLLM([_response(_narrative_payload())])

    with pytest.raises(ValueError, match="risk_advice"):
        ReportGenerator(fake).generate(context)

    assert fake.requests == []


def _invalid_model_content(kind: str) -> str:
    if kind == "invalid_json":
        return "not-json"
    payload = _narrative_payload()
    if kind == "extra_field":
        payload["summary"] = "模型试图覆盖摘要"
        payload["riskLevel"] = "low"
    elif kind == "confirmed_by_patient":
        payload["aiInferences"][0]["confirmedByPatient"] = True
    return json.dumps(payload, ensure_ascii=False)


@pytest.mark.parametrize(
    "kind",
    ["invalid_json", "extra_field", "confirmed_by_patient"],
)
def test_invalid_model_outputs_do_not_produce_a_report(
    kind: str,
) -> None:
    state = _state()
    context = _context(
        state,
        messages=[
            _message(MessageSenderType.patient, _PATIENT_MESSAGE)
        ],
    )
    fake = FakeLLM(
        [LLMResponse(content=_invalid_model_content(kind))]
    )
    before = _snapshot(context)

    with pytest.raises(ValidationError):
        ReportGenerator(fake).generate(context)

    assert len(fake.requests) == 1
    _valid_context_not_mutated(context, before)


def _unsafe_narrative(kind: str) -> dict[str, object]:
    payload = _narrative_payload()
    if kind == "ai_statement":
        payload["aiInferences"][0]["statement"] = (
            "已经排除严重疾病，可以放心。"
        )
    elif kind == "ai_basis":
        payload["aiInferences"][0]["basis"] = "无需就医"
    elif kind == "general_advice":
        payload["generalAdvice"] = ["无需就医"]
    elif kind == "follow_up":
        payload["followUp"] = ["患者已经确诊为肺炎。"]
    return payload


@pytest.mark.parametrize(
    "kind",
    ["ai_statement", "ai_basis", "general_advice", "follow_up"],
)
def test_unsafe_model_text_is_blocked(kind: str) -> None:
    context = _context(
        _state(),
        messages=[
            _message(MessageSenderType.patient, _PATIENT_MESSAGE)
        ],
    )
    fake = FakeLLM([_response(_unsafe_narrative(kind))])
    before = _snapshot(context)

    with pytest.raises(UnsafeMedicalClaimError):
        ReportGenerator(fake).generate(context)

    assert len(fake.requests) == 1
    _valid_context_not_mutated(context, before)


def test_safe_uncertainty_language_is_not_blocked() -> None:
    narrative = _narrative_payload()
    narrative["aiInferences"][0]["statement"] = (
        "目前不能排除严重疾病，也尚未确诊为肺炎，需医生进一步评估。"
    )
    narrative["aiInferences"][0]["basis"] = "现有信息仍然有限"
    narrative["generalAdvice"] = ["尚未确诊，请医生评估。"]

    report = ReportGenerator(
        FakeLLM([_response(narrative)])
    ).generate(
        _context(
            _state(),
            messages=[
                _message(MessageSenderType.patient, _PATIENT_MESSAGE)
            ],
        )
    )

    assert "目前不能排除严重疾病" in _section_text(
        report, "ai_analysis"
    )
    assert report.advice == ["尚未确诊，请医生评估。"]


def test_unsafe_saved_risk_advice_is_rejected_before_model() -> None:
    state = _state(
        risk_level=RiskLevel.high,
        red_flags=[
            RedFlag(
                symptom="持续胸痛",
                level=RiskLevel.high,
                rationale="需要尽快评估",
            )
        ],
    )
    context = _context(
        state,
        risk_advice="患者已经确诊为肺炎，无需就医。",
        messages=[
            _message(MessageSenderType.patient, _PATIENT_MESSAGE)
        ],
    )
    fake = FakeLLM([_response(_narrative_payload())])

    with pytest.raises(UnsafeMedicalClaimError):
        ReportGenerator(fake).generate(context)

    assert fake.requests == []


def test_empty_context_is_rejected_before_model() -> None:
    context = RunContext(
        consultation_id=_CONSULTATION_ID,
        patient_id=_PATIENT_ID,
    )
    fake = FakeLLM([_response(_narrative_payload())])

    with pytest.raises(ValueError, match="reportable content"):
        ReportGenerator(fake).generate(context)

    assert fake.requests == []


def test_model_failure_returns_no_partial_report() -> None:
    context = _context(
        _state(),
        messages=[
            _message(MessageSenderType.patient, _PATIENT_MESSAGE)
        ],
    )
    fake = FakeLLM([LLMError("report model timeout")])
    before = _snapshot(context)

    with pytest.raises(LLMError, match="report model timeout"):
        ReportGenerator(fake).generate(context)

    assert len(fake.requests) == 1
    _valid_context_not_mutated(context, before)


def test_report_model_only_receives_public_conversation() -> None:
    state = _state()
    context = _context(
        state,
        messages=[
            _message(
                MessageSenderType.patient,
                "患者公开消息",
                sequence_no=1,
            ),
            _message(
                MessageSenderType.main_agent,
                "主Agent公开回复",
                sequence_no=2,
                agent_name="guide_agent",
            ),
            _message(
                MessageSenderType.specialist_agent,
                "内部专科分析不应进入报告模型",
                sequence_no=3,
                agent_name="specialist",
            ),
            _message(
                MessageSenderType.system,
                "内部系统标记不应进入报告模型",
                sequence_no=4,
            ),
        ],
    )
    fake = FakeLLM([_response(_narrative_payload())])

    ReportGenerator(fake).generate(context)

    payload = _request_payload(fake)
    conversation = payload["conversation"]
    assert {item["senderType"] for item in conversation} == {
        "patient",
        "main_agent",
    }
    conversation_text = json.dumps(conversation, ensure_ascii=False)
    assert "内部专科分析不应进入报告模型" not in conversation_text
    assert "内部系统标记不应进入报告模型" not in conversation_text
