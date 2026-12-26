"""Pydantic schema tests for the AI consultation data model."""

from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from app.schemas import (
    DEFAULT_CONSULTATION_TITLE,
    DEFAULT_REPORT_DISCLAIMER,
    AIInference,
    ConfidenceLevel,
    ConsultationCreateRequest,
    ConsultationMessage,
    ConsultationState,
    ConsultationStatus,
    MedicationInfo,
    MessageContentType,
    MessageSenderType,
    PatientMessageCreateRequest,
    PatientReportedInfo,
    RedFlag,
    ReportContent,
    ReportReviewStatus,
    ReportSection,
    ReportType,
    RiskLevel,
    SymptomInfo,
)


def test_consultation_create_request_defaults_and_normalizes() -> None:
    request = ConsultationCreateRequest(chief_complaint="  胸闷、气短  ")

    assert request.title == DEFAULT_CONSULTATION_TITLE
    assert request.chief_complaint == "胸闷、气短"

    empty_complaint = ConsultationCreateRequest(chief_complaint="   ")
    assert empty_complaint.chief_complaint is None


def test_consultation_create_request_rejects_blank_title() -> None:
    with pytest.raises(ValidationError):
        ConsultationCreateRequest(title="   ")


def test_message_request_trims_and_rejects_blank_content() -> None:
    request = PatientMessageCreateRequest(content="  咳嗽三天  ")
    assert request.content == "咳嗽三天"

    with pytest.raises(ValidationError):
        PatientMessageCreateRequest(content="   ")

    with pytest.raises(ValidationError):
        PatientMessageCreateRequest(content="x" * 2001)


def test_message_serializes_with_camel_case_and_internal_sender() -> None:
    message = ConsultationMessage(
        id=7,
        consultation_id=3,
        sequence_no=2,
        sender_type=MessageSenderType.system,
        agent_name="consultation_state",
        content_type=MessageContentType.text,
        content='{"riskLevel":"low"}',
        created_at=datetime(2026, 12, 26, 10, 30),
    )

    payload = message.model_dump(by_alias=True, mode="json")

    assert payload["consultationId"] == 3
    assert payload["sequenceNo"] == 2
    assert payload["senderType"] == "system"
    assert payload["contentType"] == "text"
    assert payload["agentName"] == "consultation_state"
    assert payload["createdAt"].startswith("2026-12-26T10:30")


def test_message_schema_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        PatientMessageCreateRequest(content="症状", patient_id=1)


def test_state_keeps_patient_facts_and_ai_inferences_separate() -> None:
    state = ConsultationState(
        patient_reported=PatientReportedInfo(
            chief_complaint="咳嗽三天",
            symptoms=[
                SymptomInfo(name="咳嗽", duration="3天", severity="轻度"),
            ],
            medications=[MedicationInfo(name="氨氯地平", dosage="5 mg")],
            allergies=["青霉素"],
            medical_history=["高血压"],
        ),
        ai_inferences=[
            AIInference(
                statement="可能与上呼吸道感染有关",
                basis="咳嗽伴低热三天",
                confidence=ConfidenceLevel.low,
            )
        ],
        information_gaps=["缺少体温记录"],
        red_flags=[RedFlag(symptom="呼吸困难", level=RiskLevel.emergency)],
        risk_level=RiskLevel.high,
        should_suggest_end=False,
    )

    payload = state.model_dump(by_alias=True, mode="json")

    assert payload["patientReported"]["chiefComplaint"] == "咳嗽三天"
    assert payload["patientReported"]["symptoms"][0]["duration"] == "3天"
    assert payload["aiInferences"][0]["confirmedByPatient"] is False
    assert payload["informationGaps"] == ["缺少体温记录"]
    assert payload["redFlags"][0]["level"] == "emergency"
    assert payload["shouldSuggestEnd"] is False


def test_ai_inference_cannot_mark_itself_as_patient_confirmed() -> None:
    with pytest.raises(ValidationError):
        AIInference(
            statement="可能为肺炎",
            basis="咳嗽、发热",
            confidence=ConfidenceLevel.low,
            confirmed_by_patient=True,
        )


def test_report_content_serialization_and_default_disclaimer() -> None:
    report = ReportContent(
        summary="本次问诊主要了解咳嗽、低热和用药情况。",
        sections=[
            ReportSection(
                key="patient_reported",
                title="患者自述",
                items=["咳嗽三天", "低热"],
            ),
            ReportSection(
                key="information_gaps",
                title="信息缺口",
                items=["缺少体温记录"],
            ),
        ],
        advice=["监测体温，必要时就医"],
        conclusion="目前信息不足以作出确定判断。",
        follow_up=["如症状加重，请及时就医"],
        information_gaps=["缺少体温记录"],
        risk_level=RiskLevel.moderate,
        recommended_department="呼吸内科",
    )

    payload = report.model_dump(by_alias=True, mode="json")

    assert payload["summary"].startswith("本次问诊")
    assert payload["sections"][0]["key"] == "patient_reported"
    assert payload["followUp"] == ["如症状加重，请及时就医"]
    assert payload["informationGaps"] == ["缺少体温记录"]
    assert payload["recommendedDepartment"] == "呼吸内科"
    assert payload["disclaimer"] == DEFAULT_REPORT_DISCLAIMER
    assert "不能替代医生诊断" in payload["disclaimer"]


def test_report_content_requires_nonempty_sections_and_unique_keys() -> None:
    with pytest.raises(ValidationError):
        ReportContent(summary="摘要", sections=[], conclusion="结论")

    with pytest.raises(ValidationError):
        ReportContent(
            summary="摘要",
            sections=[
                ReportSection(key="same", title="A", items=["a"]),
                ReportSection(key="same", title="B", items=["b"]),
            ],
            conclusion="结论",
        )


def test_semantic_enum_labels() -> None:
    assert [status.value for status in ConsultationStatus] == [
        "ongoing",
        "completed",
        "cancelled",
    ]
    assert [sender.value for sender in MessageSenderType] == [
        "patient",
        "main_agent",
        "specialist_agent",
        "system",
    ]
    assert [content.value for content in MessageContentType] == [
        "text",
        "image",
        "file",
    ]
    assert [report_type.value for report_type in ReportType] == [
        "ai_consultation",
        "mdt_consultation",
    ]
    assert [status.value for status in ReportReviewStatus] == [
        "pending_review",
        "approved",
        "returned",
        "reviewing",
    ]
