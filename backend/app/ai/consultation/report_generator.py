"""Deterministically assemble a consultation report around model analysis."""

from __future__ import annotations

import re
from typing import Any

from app.ai.consultation.prompting import (
    build_llm_request,
    public_message_history,
    read_prompt,
    require_llm_client,
    serialize_patient_context,
)
from app.ai.consultation.report_schemas import ReportNarrative
from app.ai.context import RunContext
from app.ai.llm import LLMClient
from app.ai.medical_safety import assert_safe_report_text
from app.schemas.consultation_state import (
    AIInference,
    ConsultationState,
    PatientReportedInfo,
    SymptomInfo,
)
from app.schemas.enums import (
    ConfidenceLevel,
    MessageSenderType,
    RiskLevel,
)
from app.schemas.patient_clinical_context import PatientClinicalContext
from app.schemas.report import (
    DEFAULT_REPORT_DISCLAIMER,
    ReportContent,
    ReportSection,
)

_RISK_LABELS = {
    RiskLevel.low: "低风险",
    RiskLevel.moderate: "中风险",
    RiskLevel.high: "高风险",
    RiskLevel.emergency: "紧急风险",
}
_CONFIDENCE_LABELS = {
    ConfidenceLevel.low: "低",
    ConfidenceLevel.medium: "中",
    ConfidenceLevel.high: "高",
}
_NOTE_TAG_RE = re.compile(r"【([^】]+)】[：:]?")
_SAFE_GENERAL_ADVICE = (
    "根据目前问诊信息，建议关注症状变化；如症状明显加重或出现新的不适，"
    "请及时就医。"
)


def _risk_label(level: RiskLevel) -> str:
    return _RISK_LABELS[level]


def _is_present(value: str | None) -> bool:
    return bool(value and value.strip())


def _clean_notes(notes: str | None) -> str | None:
    """Turn Task 3 evidence markers into readable labels without mutating state."""

    if not _is_present(notes):
        return None
    cleaned = _NOTE_TAG_RE.sub(r"\1：", notes or "")
    cleaned = re.sub(r"\s*\n\s*", "；", cleaned).strip()
    return cleaned or None


def _has_patient_facts(reported: PatientReportedInfo) -> bool:
    return bool(
        _is_present(reported.chief_complaint)
        or reported.symptoms
        or reported.medications
        or reported.allergies
        or reported.medical_history
    )


def _has_reportable_content(context: RunContext) -> bool:
    has_patient_message = any(
        message.sender_type == MessageSenderType.patient
        and _is_present(message.content)
        for message in context.messages
    )
    return has_patient_message or _has_patient_facts(
        context.state.patient_reported
    )


def _required_risk_advice(context: RunContext) -> str | None:
    if context.state.risk_level not in {
        RiskLevel.high,
        RiskLevel.emergency,
    }:
        return None
    if not _is_present(context.risk_advice):
        raise ValueError(
            "high or emergency risk requires a non-empty risk_advice"
        )
    return context.risk_advice


def _validate_ai_inference(inference: AIInference) -> None:
    assert_safe_report_text(inference.statement)
    assert_safe_report_text(inference.basis)


def _validate_context_model_text(
    context: RunContext,
    risk_advice: str | None,
) -> None:
    for inference in context.state.ai_inferences:
        _validate_ai_inference(inference)
    for flag in context.state.red_flags:
        assert_safe_report_text(flag.symptom)
        if _is_present(flag.rationale):
            assert_safe_report_text(flag.rationale)
    if risk_advice:
        assert_safe_report_text(risk_advice)


def _validate_narrative(narrative: ReportNarrative) -> None:
    for inference in narrative.ai_inferences:
        _validate_ai_inference(inference)
    for text in narrative.general_advice:
        assert_safe_report_text(text)
    for text in narrative.follow_up:
        assert_safe_report_text(text)
    if narrative.recommended_department:
        assert_safe_report_text(narrative.recommended_department)


def _sentence(text: str) -> str:
    value = text.strip()
    if not value:
        return ""
    if value.endswith(("。", "！", "？", "；", ".", "!", "?")):
        return value
    return f"{value}。"


def _format_symptom(
    symptom: SymptomInfo,
    *,
    include_notes: bool,
) -> str:
    parts = [symptom.name.strip()]
    if _is_present(symptom.duration):
        parts.append(f"病程：{symptom.duration.strip()}")
    if _is_present(symptom.severity):
        parts.append(f"严重程度：{symptom.severity.strip()}")
    if include_notes:
        cleaned_notes = _clean_notes(symptom.notes)
        if cleaned_notes:
            parts.append(cleaned_notes)
    return "；".join(parts)


def _patient_sections(state: ConsultationState) -> list[ReportSection]:
    reported = state.patient_reported
    chief_complaint = reported.chief_complaint
    if _is_present(chief_complaint):
        chief_items = [chief_complaint.strip()]
    else:
        chief_items = ["本次问诊尚未采集到明确主诉。"]

    if reported.symptoms:
        present_items = [
            f"患者自述：{_format_symptom(symptom, include_notes=True)}"
            for symptom in reported.symptoms
        ]
        symptom_items = [
            f"症状：{_format_symptom(symptom, include_notes=False)}"
            for symptom in reported.symptoms
        ]
    else:
        present_items = [
            "本次问诊结构化记录中尚未采集到现病经过的明确描述。"
        ]
        symptom_items = [
            "本次问诊结构化记录中尚未采集到明确症状信息。"
        ]

    history = [
        item.strip()
        for item in reported.medical_history
        if _is_present(item)
    ]
    history_items = history or [
        "本次问诊结构化记录中尚未采集到既往病史信息。"
    ]

    medication_items = []
    for medication in reported.medications:
        parts = [medication.name.strip()]
        if _is_present(medication.dosage):
            parts.append(f"剂量：{medication.dosage.strip()}")
        if _is_present(medication.frequency):
            parts.append(f"频率：{medication.frequency.strip()}")
        medication_items.append(f"用药：{'；'.join(parts)}")
    if not medication_items:
        medication_items = [
            "本次问诊结构化记录中尚未采集到明确用药信息。"
        ]

    allergy_items = [
        item.strip()
        for item in reported.allergies
        if _is_present(item)
    ] or ["本次问诊结构化记录中尚未采集到过敏史信息。"]

    return [
        ReportSection(
            key="chief_complaint",
            title="主诉",
            items=chief_items,
        ),
        ReportSection(
            key="present_illness",
            title="现病情况（患者自述）",
            items=present_items,
        ),
        ReportSection(
            key="symptoms",
            title="症状信息（患者自述）",
            items=symptom_items,
        ),
        ReportSection(
            key="medical_history",
            title="既往病史（患者自述）",
            items=history_items,
        ),
        ReportSection(
            key="medications",
            title="用药情况（患者自述）",
            items=medication_items,
        ),
        ReportSection(
            key="allergies",
            title="过敏史（患者自述）",
            items=allergy_items,
        ),
    ]


def _join_record_items(items: list[str]) -> str:
    return "、".join(item.strip() for item in items if item.strip())


def _patient_background_section(
    patient_context: PatientClinicalContext | None,
) -> list[ReportSection]:
    """Render backend clinical records separately from current patient facts."""

    if patient_context is None:
        return []
    profile = patient_context.health_profile
    cases = patient_context.recent_cases
    profile_has_data = profile is not None and any(
        (
            profile.allergies,
            profile.chronic_diseases,
            profile.medical_history,
            profile.surgeries,
        )
    )
    if not profile_has_data and not cases:
        return []

    items = [
        "以下内容来自患者后台健康档案与历史病例，仅作参考，"
        "不等同于本次问诊患者自述。"
    ]
    demographics = patient_context.demographics
    demographic_parts = []
    if demographics.age_years is not None:
        demographic_parts.append(f"年龄：{demographics.age_years} 岁")
    if demographics.gender:
        demographic_parts.append(f"性别：{demographics.gender}")
    if demographics.blood_type:
        demographic_parts.append(f"血型：{demographics.blood_type}")
    if demographics.height_cm is not None:
        demographic_parts.append(f"身高：{demographics.height_cm:g} cm")
    if demographics.weight_kg is not None:
        demographic_parts.append(f"体重：{demographics.weight_kg:g} kg")
    if demographic_parts:
        items.append(f"基本信息：{'；'.join(demographic_parts)}。")

    if profile is not None:
        profile_parts = []
        for label, values in (
            ("过敏史", profile.allergies),
            ("慢性病", profile.chronic_diseases),
            ("既往史", profile.medical_history),
            ("手术史", profile.surgeries),
        ):
            text = _join_record_items(values)
            if text:
                profile_parts.append(f"{label}：{text}")
        if profile_parts:
            items.append(f"后台健康档案：{'；'.join(profile_parts)}。")
        else:
            items.append("后台健康档案：未记录明确内容。")
    else:
        items.append("后台健康档案：未记录。")

    for index, case in enumerate(cases, start=1):
        parts = [
            f"历史病例 {index}：{case.visit_date.isoformat()}"
            f"（{case.visit_type}，{case.status}）"
        ]
        if case.chief_complaint:
            parts.append(f"主诉：{case.chief_complaint}")
        if case.symptoms:
            parts.append(f"症状：{_join_record_items(case.symptoms)}")
        if case.diagnosis:
            parts.append(f"诊断记录：{case.diagnosis}")
        if case.treatment:
            parts.append(f"处理：{case.treatment}")
        medication_parts = []
        for medication in case.medications:
            detail = medication.name
            if medication.dosage:
                detail += f"（{medication.dosage}"
                if medication.frequency:
                    detail += f"，{medication.frequency}"
                detail += "）"
            elif medication.frequency:
                detail += f"（{medication.frequency}）"
            medication_parts.append(detail)
        if medication_parts:
            parts.append(f"用药：{'、'.join(medication_parts)}")
        follow_up_parts = []
        for follow_up in case.follow_ups:
            detail = "：".join(
                item
                for item in (follow_up.date, follow_up.note)
                if item
            )
            if detail:
                follow_up_parts.append(detail)
        if follow_up_parts:
            parts.append(f"随访：{'；'.join(follow_up_parts)}")
        if case.notes:
            parts.append(f"备注：{case.notes}")
        items.append("；".join(parts))

    return [
        ReportSection(
            key="patient_background",
            title="后台健康档案与历史病例（非本次问诊采集）",
            items=items,
        )
    ]


def _risk_section(state: ConsultationState) -> ReportSection:
    items = [f"当前风险等级：{_risk_label(state.risk_level)}。"]
    for flag in state.red_flags:
        item = (
            f"危险信号：{flag.symptom.strip()}"
            f"（风险等级：{_risk_label(flag.level)}"
        )
        if _is_present(flag.rationale):
            item += f"；依据：{flag.rationale.strip()}"
        items.append(f"{item}）")
    if not state.red_flags:
        if state.risk_level in {RiskLevel.high, RiskLevel.emergency}:
            items.append(
                "本次结构化评估未记录危险信号明细；"
                "请以报告中的就医建议为准。"
            )
        else:
            items.append(
                "本次风险评估未记录明确危险信号；"
                "该结果不能排除严重疾病，仍需医生判断。"
            )
    return ReportSection(
        key="risk",
        title="风险等级与危险信号",
        items=items,
    )


def _information_gap_section(state: ConsultationState) -> ReportSection:
    gaps = [
        item.strip()
        for item in state.information_gaps
        if _is_present(item)
    ]
    items = gaps or [
        "本次问诊未记录到必填主题的信息缺口；"
        "这不代表全部医学信息已采集。"
    ]
    return ReportSection(
        key="information_gaps",
        title="尚未明确的信息",
        items=items,
    )


def _ai_section(
    state: ConsultationState,
    narrative: ReportNarrative,
) -> ReportSection:
    items: list[str] = []
    seen: set[tuple[str, str]] = set()
    for inference in [
        *state.ai_inferences,
        *narrative.ai_inferences,
    ]:
        key = (inference.statement.strip(), inference.basis.strip())
        if key in seen:
            continue
        seen.add(key)
        items.append(
            "AI推测（未由患者确认，非诊断）："
            f"{_sentence(inference.statement)}"
            f"依据：{_sentence(inference.basis)}"
            f"置信度：{_CONFIDENCE_LABELS[inference.confidence]}。"
        )
    if not items:
        items = ["本次问诊未生成额外 AI 推测；请由医生进一步判断。"]
    return ReportSection(
        key="ai_analysis",
        title="AI 分析与关注方向（AI推测，未由患者确认，非诊断）",
        items=items,
    )


def _summary(state: ConsultationState) -> str:
    reported = state.patient_reported
    chief = (
        reported.chief_complaint.strip()
        if _is_present(reported.chief_complaint)
        else "尚未采集到明确主诉"
    )
    parts = [f"本次问诊主诉为“{chief}”。"]
    if reported.symptoms:
        parts.append(
            f"结构化记录到 {len(reported.symptoms)} 条患者自述症状。"
        )
    else:
        parts.append("结构化记录中尚未采集到症状信息。")
    parts.append(
        f"当前 AI 风险评估为{_risk_label(state.risk_level)}。"
    )
    gaps = [
        item.strip()
        for item in state.information_gaps
        if _is_present(item)
    ]
    if gaps:
        parts.append(f"尚未明确的信息包括：{'、'.join(gaps)}。")
    else:
        parts.append(
            "本次问诊未记录必填主题的信息缺口；"
            "这不代表全部医学信息均已采集。"
        )
    if state.risk_level in {RiskLevel.high, RiskLevel.emergency}:
        parts.append("请优先遵循报告中的就医建议。")
    parts.append("本报告由 AI 辅助整理，需医生审核。")
    return "".join(parts)


def _conclusion(state: ConsultationState) -> str:
    if state.risk_level == RiskLevel.emergency:
        risk_text = "当前为紧急风险，请立即遵循报告中的紧急就医建议。"
    elif state.risk_level == RiskLevel.high:
        risk_text = "当前为高风险，请尽快遵循报告中的就医建议。"
    else:
        risk_text = ""
    return (
        "本报告由 AI 辅助整理，不能替代医生诊断，"
        "也不能据此排除严重疾病；上述内容不构成确诊结论。"
        f"{risk_text}具体判断需由医生结合面诊和检查作出。"
    )


def _report_advice(
    state: ConsultationState,
    narrative: ReportNarrative,
    risk_advice: str | None,
) -> list[str]:
    if state.risk_level in {RiskLevel.high, RiskLevel.emergency}:
        if not risk_advice:
            raise ValueError(
                "high or emergency risk requires a non-empty risk_advice"
            )
        return [risk_advice]
    advice = [
        text.strip()
        for text in narrative.general_advice
        if _is_present(text)
    ]
    return advice or [_SAFE_GENERAL_ADVICE]


class ReportGenerator:
    """Generate one ReportContent from a completed in-memory consultation."""

    def __init__(self, llm_client: LLMClient) -> None:
        self._llm_client = require_llm_client(
            llm_client,
            "report_generator",
        )

    def generate(self, context: RunContext) -> ReportContent:
        if not _has_reportable_content(context):
            raise ValueError(
                "consultation context has no reportable content"
            )
        risk_advice = _required_risk_advice(context)
        _validate_context_model_text(context, risk_advice)

        public_messages = public_message_history(context)
        narrative = self._generate_narrative(context, public_messages)
        _validate_narrative(narrative)

        report = self._build_report(context, narrative, risk_advice)
        if report.risk_level != context.state.risk_level:
            raise RuntimeError("report risk level escaped the state snapshot")
        if report.disclaimer != DEFAULT_REPORT_DISCLAIMER:
            raise RuntimeError("report disclaimer was overwritten")
        if (
            context.state.risk_level
            in {RiskLevel.high, RiskLevel.emergency}
            and risk_advice not in report.advice
        ):
            raise RuntimeError("saved risk advice was not preserved")
        return report

    def _generate_narrative(
        self,
        context: RunContext,
        public_messages: list[dict[str, Any]],
    ) -> ReportNarrative:
        prompt_state = context.state.model_copy(deep=True)
        for symptom in prompt_state.patient_reported.symptoms:
            symptom.notes = _clean_notes(symptom.notes)
        request = build_llm_request(
            read_prompt("report.md"),
            ReportNarrative,
            {
                "currentState": prompt_state.model_dump(
                    by_alias=True,
                    mode="json",
                ),
                "conversation": public_messages,
                "riskAdvice": context.risk_advice,
                "patientContext": serialize_patient_context(context),
            },
        )
        response = self._llm_client.generate(request)
        return ReportNarrative.model_validate_json(response.content)

    def _build_report(
        self,
        context: RunContext,
        narrative: ReportNarrative,
        risk_advice: str | None,
    ) -> ReportContent:
        state = context.state
        sections = [
            *_patient_sections(state),
            *_patient_background_section(context.patient_context),
            _risk_section(state),
            _information_gap_section(state),
            _ai_section(state, narrative),
        ]
        advice = _report_advice(state, narrative, risk_advice)
        follow_up = [
            text.strip()
            for text in narrative.follow_up
            if _is_present(text)
        ]
        department = (
            narrative.recommended_department.strip()
            if _is_present(narrative.recommended_department)
            else None
        )
        return ReportContent(
            summary=_summary(state),
            sections=sections,
            advice=advice,
            conclusion=_conclusion(state),
            follow_up=follow_up,
            information_gaps=list(state.information_gaps),
            risk_level=state.risk_level,
            recommended_department=department,
            disclaimer=DEFAULT_REPORT_DISCLAIMER,
        )
