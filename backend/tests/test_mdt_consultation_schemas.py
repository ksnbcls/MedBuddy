"""Validation tests for MDT consultation request schemas."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.enums import MdtFeeType
from app.schemas.mdt import MdtConsultationCreateRequest


def _request(**overrides) -> MdtConsultationCreateRequest:
    payload = {
        "patientId": 1,
        "topic": "  MDT 会诊  ",
        "reason": " 病情需要  ",
        "scheduledAt": "2027-02-01T10:00:00",
        "feeType": "paid",
        "feeAmount": "88.00",
        "doctorIds": [2, 3],
    }
    payload.update(overrides)
    return MdtConsultationCreateRequest.model_validate(payload)


def test_request_accepts_camel_case_and_normalizes_text() -> None:
    request = _request()

    assert request.patient_id == 1
    assert request.topic == "MDT 会诊"
    assert request.reason == "病情需要"
    assert request.fee_type == MdtFeeType.paid
    assert request.fee_amount == Decimal("88.00")
    assert request.doctor_ids == [2, 3]


def test_request_converts_aware_schedule_to_naive_utc() -> None:
    request = _request(scheduledAt="2027-02-01T18:00:00+08:00")

    assert request.scheduled_at == datetime(2027, 2, 1, 10, 0)


def test_free_consultation_requires_zero_fee() -> None:
    request = _request(feeType="free", feeAmount="0.00")
    assert request.fee_type == MdtFeeType.free

    with pytest.raises(ValidationError, match="free MDT consultation"):
        _request(feeType="free", feeAmount="1.00")


def test_paid_consultation_requires_positive_fee() -> None:
    with pytest.raises(ValidationError, match="paid MDT consultation"):
        _request(feeType="paid", feeAmount="0.00")


def test_duplicate_or_blank_fields_are_rejected() -> None:
    with pytest.raises(ValidationError, match="doctor ids must be unique"):
        _request(doctorIds=[2, 2])

    with pytest.raises(ValidationError, match="topic must not be blank"):
        _request(topic="   ")

    with pytest.raises(ValidationError):
        _request(feeAmount="88.001")
