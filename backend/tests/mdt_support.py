"""Shared helpers for MDT consultation and payment foundation tests."""

from __future__ import annotations

import json
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from task5_support import SeededAccount, seed_account


def seed_doctor(
    session: Session,
    *,
    username: str | None = None,
    status: int = 1,
    title: str = "主任医师",
    specialties: list[str] | None = None,
) -> tuple[SeededAccount, int]:
    """Create one active doctor account and its doctor profile."""

    account = seed_account(
        session,
        username=username or f"mdt-doctor-{uuid4().hex[:8]}",
        role_code="doctor",
    )
    result = session.execute(
        text(
            "INSERT INTO doctor "
            "(account_id, doctor_no, real_name, gender, title, specialties, status) "
            "VALUES (:account_id, :doctor_no, :real_name, 'unknown', :title, "
            ":specialties, :status)"
        ),
        {
            "account_id": account.account_id,
            "doctor_no": f"D{uuid4().hex[:10].upper()}",
            "real_name": f"MDT 医生 {account.username}",
            "title": title,
            "specialties": (
                json.dumps(specialties, ensure_ascii=False)
                if specialties is not None
                else None
            ),
            "status": status,
        },
    )
    session.commit()
    return account, int(result.lastrowid)


def seed_patient(
    session: Session,
    *,
    username: str | None = None,
) -> SeededAccount:
    return seed_account(
        session,
        username=username or f"mdt-patient-{uuid4().hex[:8]}",
        role_code="patient",
        with_patient=True,
    )


def link_doctor_patient(
    session: Session,
    doctor_id: int,
    patient_id: int,
    *,
    status: str = "accepted",
) -> None:
    """Create or update one doctor-patient relation for authorization tests."""

    session.execute(
        text(
            "INSERT INTO doctor_patient_relation "
            "(doctor_id, patient_id, initiator, status, handled_at) "
            "VALUES (:doctor_id, :patient_id, 'doctor', :status, "
            "CASE WHEN :status = 'pending' THEN NULL ELSE CURRENT_TIMESTAMP END) "
            "ON DUPLICATE KEY UPDATE "
            "status = :status, "
            "handled_at = CASE WHEN :status = 'pending' THEN NULL "
            "ELSE CURRENT_TIMESTAMP END"
        ),
        {
            "doctor_id": doctor_id,
            "patient_id": patient_id,
            "status": status,
        },
    )
    session.commit()


def auth_headers(token_service, account: SeededAccount) -> dict[str, str]:
    token, _ = token_service.create_access_token(account.account_id)
    return {"Authorization": f"Bearer {token}"}


def create_payload(
    patient_id: int,
    *,
    doctor_ids: list[int] | None = None,
    **overrides,
) -> dict:
    payload = {
        "patientId": patient_id,
        "topic": "MDT 会诊基础测试",
        "reason": "需要多学科联合评估",
        "scheduledAt": "2027-02-01T10:00:00",
        "feeType": "paid",
        "feeAmount": "88.00",
        "chiefComplaint": "反复胸闷两周",
        "inviteMessage": "请参与本次会诊",
        "doctorIds": list(doctor_ids or []),
    }
    payload.update(overrides)
    return payload
