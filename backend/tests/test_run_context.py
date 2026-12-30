"""Isolation and deep-copy tests for the per-run consultation context."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.ai import RunContext
from app.schemas import (
    ConsultationMessage,
    ConsultationState,
    MessageContentType,
    MessageSenderType,
    PatientReportedInfo,
    RiskLevel,
    SymptomInfo,
)
from app.schemas.patient_clinical_context import (
    PatientClinicalContext,
    PatientDemographicsContext,
    PatientHealthProfileContext,
)


def _context() -> RunContext:
    return RunContext(consultation_id=101, patient_id=202)


def _message(
    message_id: int = 1,
    sequence_no: int = 1,
    content: str = "咳嗽三天",
) -> ConsultationMessage:
    return ConsultationMessage(
        id=message_id,
        consultation_id=101,
        sequence_no=sequence_no,
        sender_type=MessageSenderType.patient,
        content_type=MessageContentType.text,
        content=content,
        created_at=datetime(2026, 1, 1, 8, 0),
    )


def test_run_context_initializes_ids_and_empty_shared_data() -> None:
    first = _context()
    second = _context()

    assert isinstance(first.run_id, UUID)
    assert first.run_id != second.run_id
    assert (first.consultation_id, first.patient_id) == (101, 202)
    assert first.state == ConsultationState()
    assert first.messages == []
    assert first.state is not second.state
    assert first.messages is not second.messages


def test_run_context_defaults_are_not_shared() -> None:
    first = _context()
    second = _context()

    first.state.patient_reported.chief_complaint = "胸闷"
    first.state.patient_reported.symptoms.append(SymptomInfo(name="胸闷"))
    first.messages.append(_message())

    assert second.state.patient_reported.chief_complaint is None
    assert second.state.patient_reported.symptoms == []
    assert second.messages == []


def test_run_context_deep_copies_supplied_state_and_messages() -> None:
    initial_state = ConsultationState(
        patient_reported=PatientReportedInfo(
            chief_complaint="咳嗽",
            symptoms=[SymptomInfo(name="咳嗽")],
        ),
        information_gaps=["体温"],
    )
    initial_messages = [_message()]
    context = RunContext(
        consultation_id=101,
        patient_id=202,
        state=initial_state,
        messages=initial_messages,
    )

    assert context.state is not initial_state
    assert (
        context.state.patient_reported.symptoms[0]
        is not initial_state.patient_reported.symptoms[0]
    )
    assert context.messages is not initial_messages
    assert context.messages[0] is not initial_messages[0]

    context.state.patient_reported.symptoms[0].notes = "changed"
    context.state.information_gaps.append("用药")
    context.messages[0].content = "changed"

    assert initial_state.patient_reported.symptoms[0].notes is None
    assert initial_state.information_gaps == ["体温"]
    assert initial_messages[0].content == "咳嗽三天"


def test_clinical_context_is_deep_copied_between_runs() -> None:
    patient_context = PatientClinicalContext(
        demographics=PatientDemographicsContext(age_years=42, gender="男"),
        health_profile=PatientHealthProfileContext(
            allergies=["青霉素过敏"],
            chronic_diseases=["高血压"],
        ),
    )
    first = RunContext(
        consultation_id=101,
        patient_id=202,
        patient_context=patient_context,
    )
    second = RunContext(
        consultation_id=101,
        patient_id=202,
        patient_context=patient_context,
    )

    first.patient_context.health_profile.allergies.append("磺胺类过敏")

    assert patient_context.health_profile.allergies == ["青霉素过敏"]
    assert second.patient_context.health_profile.allergies == ["青霉素过敏"]
    assert first.patient_context is not second.patient_context


def test_contexts_from_same_initial_objects_are_independent() -> None:
    initial_state = ConsultationState(
        patient_reported=PatientReportedInfo(chief_complaint="咳嗽")
    )
    initial_messages = [_message()]
    first = RunContext(
        consultation_id=101,
        patient_id=202,
        state=initial_state,
        messages=initial_messages,
    )
    second = RunContext(
        consultation_id=101,
        patient_id=202,
        state=initial_state,
        messages=initial_messages,
    )

    first.state.risk_level = RiskLevel.high
    first.messages.append(_message(message_id=2, sequence_no=2))

    assert second.state.risk_level == RiskLevel.low
    assert len(second.messages) == 1
    assert initial_state.risk_level == RiskLevel.low
    assert len(initial_messages) == 1


def test_run_context_rejects_invalid_ids() -> None:
    with pytest.raises(ValidationError):
        RunContext(consultation_id=0, patient_id=202)
    with pytest.raises(ValidationError):
        RunContext(consultation_id=101, patient_id=0)


def test_run_context_serializes_ids_and_shared_schemas() -> None:
    context = _context()

    payload = context.model_dump(by_alias=True, mode="json")

    assert payload["runId"] == str(context.run_id)
    assert payload["consultationId"] == 101
    assert payload["patientId"] == 202
    assert (
        payload["state"]["patientReported"]["chiefComplaint"] is None
    )
    assert payload["messages"] == []


def test_run_context_risk_advice_is_runtime_data() -> None:
    context = _context()

    assert context.risk_advice is None
    context.risk_advice = "历史高风险建议"
    payload = context.model_dump(by_alias=True, mode="json")

    assert payload["riskAdvice"] == "历史高风险建议"


def test_run_context_risk_advice_is_not_shared_between_runs() -> None:
    first = _context()
    second = _context()

    first.risk_advice = "高风险建议"

    assert second.risk_advice is None
