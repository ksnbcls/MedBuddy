"""HTTP tests for MDT consultation foundation endpoints."""

from __future__ import annotations

from sqlalchemy import text

from mdt_support import (
    auth_headers,
    create_payload,
    link_doctor_patient,
    seed_doctor,
    seed_patient,
)


def test_doctor_creates_consultation_and_authorized_users_can_read_it(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient = seed_patient(task5_session)
    other_patient = seed_patient(task5_session)
    doctor_account, doctor_id = seed_doctor(task5_session)
    invited_account, invited_doctor_id = seed_doctor(task5_session)
    uninvited_account, _ = seed_doctor(task5_session)
    link_doctor_patient(task5_session, doctor_id, patient.patient_id)

    response = task5_client.post(
        "/api/doctor/mdt-consultations",
        headers=auth_headers(task5_token_service, doctor_account),
        json=create_payload(patient.patient_id, doctor_ids=[invited_doctor_id]),
    )

    assert response.status_code == 201
    body = response.json()
    consultation_id = body["id"]
    assert body["consultationNo"].startswith("MDT-")
    assert body["topic"] == "MDT 会诊基础测试"
    assert body["status"] == "scheduled"
    assert body["stage"] == 1
    assert body["patientParticipation"] == "invited"
    assert body["feeType"] == "paid"
    assert body["feeAmount"] == "88.00"
    assert body["patient"]["id"] == patient.patient_id
    assert [(item["id"], item["roleType"], item["participationStatus"]) for item in body["doctors"]] == [
        (doctor_id, "initiator", "accepted"),
        (invited_doctor_id, "participant", "pending_acceptance"),
    ]

    patient_headers = auth_headers(task5_token_service, patient)
    patient_list = task5_client.get("/api/mdt-consultations", headers=patient_headers)
    assert patient_list.status_code == 200
    assert patient_list.json()["total"] == 1
    assert patient_list.json()["items"][0]["id"] == consultation_id

    patient_detail = task5_client.get(
        f"/api/mdt-consultations/{consultation_id}",
        headers=patient_headers,
    )
    assert patient_detail.status_code == 200
    assert patient_detail.json()["id"] == consultation_id

    invited_headers = auth_headers(task5_token_service, invited_account)
    invited_list = task5_client.get(
        "/api/doctor/mdt-consultations",
        headers=invited_headers,
    )
    assert invited_list.status_code == 200
    assert invited_list.json()["total"] == 1
    invited_item = invited_list.json()["items"][0]
    assert invited_item["accessScope"] == "invitation"
    assert invited_item["topic"] == "MDT 会诊基础测试"
    assert invited_item["invitationDoctor"]["id"] == doctor_id
    assert "patient" not in invited_item
    assert "doctors" not in invited_item

    invited_detail = task5_client.get(
        f"/api/doctor/mdt-consultations/{consultation_id}",
        headers=invited_headers,
    )
    assert invited_detail.status_code == 200
    invited_body = invited_detail.json()
    assert invited_body["accessScope"] == "invitation"
    assert "patient" not in invited_body
    assert "reason" not in invited_body
    assert "chiefComplaint" not in invited_body
    assert "doctors" not in invited_body

    uninvited_headers = auth_headers(task5_token_service, uninvited_account)
    assert task5_client.get(
        f"/api/doctor/mdt-consultations/{consultation_id}",
        headers=uninvited_headers,
    ).status_code == 404
    assert task5_client.get(
        "/api/doctor/mdt-consultations",
        headers=uninvited_headers,
    ).json()["total"] == 0

    other_headers = auth_headers(task5_token_service, other_patient)
    assert task5_client.get(
        f"/api/mdt-consultations/{consultation_id}",
        headers=other_headers,
    ).status_code == 404
    assert task5_client.get(
        "/api/mdt-consultations",
        headers=other_headers,
    ).json()["total"] == 0

    with task5_session.bind.connect() as connection:
        participant_count = connection.execute(
            text(
                "SELECT COUNT(*) FROM mdt_consultation_doctor "
                "WHERE consultation_id = :consultation_id"
            ),
            {"consultation_id": consultation_id},
        ).scalar_one()
    assert participant_count == 2


def test_role_and_dependency_checks_are_enforced(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient = seed_patient(task5_session)
    doctor_account, _ = seed_doctor(task5_session)

    patient_headers = auth_headers(task5_token_service, patient)
    doctor_headers = auth_headers(task5_token_service, doctor_account)

    assert task5_client.post(
        "/api/doctor/mdt-consultations",
        headers=patient_headers,
        json=create_payload(patient.patient_id),
    ).status_code == 403
    assert task5_client.get(
        "/api/mdt-consultations",
        headers=doctor_headers,
    ).status_code == 403
    assert task5_client.get(
        "/api/doctor/mdt-consultations",
        headers=patient_headers,
    ).status_code == 403


def test_create_validation_errors_are_exposed_as_http_errors(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient = seed_patient(task5_session)
    doctor_account, doctor_id = seed_doctor(task5_session)
    _, inactive_doctor_id = seed_doctor(task5_session, status=0)
    link_doctor_patient(task5_session, doctor_id, patient.patient_id)
    headers = auth_headers(task5_token_service, doctor_account)

    zero_fee = task5_client.post(
        "/api/doctor/mdt-consultations",
        headers=headers,
        json=create_payload(patient.patient_id, feeAmount="0.00"),
    )
    assert zero_fee.status_code == 422

    missing_patient = task5_client.post(
        "/api/doctor/mdt-consultations",
        headers=headers,
        json=create_payload(999999),
    )
    assert missing_patient.status_code == 404

    initiator_invited = task5_client.post(
        "/api/doctor/mdt-consultations",
        headers=headers,
        json=create_payload(patient.patient_id, doctorIds=[doctor_id]),
    )
    assert initiator_invited.status_code == 422

    inactive_invited = task5_client.post(
        "/api/doctor/mdt-consultations",
        headers=headers,
        json=create_payload(
            patient.patient_id,
            doctorIds=[inactive_doctor_id],
        ),
    )
    assert inactive_invited.status_code == 422

    with task5_session.bind.connect() as connection:
        assert connection.execute(
            text("SELECT COUNT(*) FROM mdt_consultation")
        ).scalar_one() == 0


def test_create_patient_access_errors_are_uniform_404(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient = seed_patient(task5_session)
    doctor_account, doctor_id = seed_doctor(task5_session)
    headers = auth_headers(task5_token_service, doctor_account)

    missing = task5_client.post(
        "/api/doctor/mdt-consultations",
        headers=headers,
        json=create_payload(999999),
    )
    unauthorized = task5_client.post(
        "/api/doctor/mdt-consultations",
        headers=headers,
        json=create_payload(patient.patient_id),
    )
    assert missing.status_code == 404
    assert unauthorized.status_code == 404
    assert missing.json() == unauthorized.json()

    for relation_status in ("pending", "rejected", "cancelled"):
        link_doctor_patient(
            task5_session,
            doctor_id,
            patient.patient_id,
            status=relation_status,
        )
        response = task5_client.post(
            "/api/doctor/mdt-consultations",
            headers=headers,
            json=create_payload(patient.patient_id),
        )
        assert response.status_code == 404
        assert response.json() == missing.json()

    link_doctor_patient(task5_session, doctor_id, patient.patient_id)
    accepted = task5_client.post(
        "/api/doctor/mdt-consultations",
        headers=headers,
        json=create_payload(patient.patient_id),
    )
    assert accepted.status_code == 201
    assert accepted.json()["patient"]["id"] == patient.patient_id


def test_pending_invitation_is_limited_and_acceptance_restores_full_access(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    patient = seed_patient(task5_session)
    doctor_account, doctor_id = seed_doctor(task5_session)
    invited_account, invited_doctor_id = seed_doctor(task5_session)
    link_doctor_patient(task5_session, doctor_id, patient.patient_id)

    created = task5_client.post(
        "/api/doctor/mdt-consultations",
        headers=auth_headers(task5_token_service, doctor_account),
        json=create_payload(patient.patient_id, doctor_ids=[invited_doctor_id]),
    )
    assert created.status_code == 201
    consultation_id = created.json()["id"]
    invited_headers = auth_headers(task5_token_service, invited_account)

    pending = task5_client.get(
        f"/api/doctor/mdt-consultations/{consultation_id}",
        headers=invited_headers,
    )
    assert pending.status_code == 200
    pending_body = pending.json()
    assert pending_body["accessScope"] == "invitation"
    assert not any(
        key in pending_body
        for key in ("patient", "reason", "chiefComplaint", "doctors", "status")
    )

    task5_session.execute(
        text("UPDATE mdt_consultation SET status = 2 WHERE id = :id"),
        {"id": consultation_id},
    )
    task5_session.commit()
    for status_value in ("scheduled", "completed", "cancelled"):
        filtered = task5_client.get(
            f"/api/doctor/mdt-consultations?status={status_value}",
            headers=invited_headers,
        )
        assert filtered.status_code == 200
        filtered_body = filtered.json()
        assert filtered_body["total"] == 1
        assert filtered_body["items"][0]["id"] == consultation_id
        assert filtered_body["items"][0]["accessScope"] == "invitation"

    task5_session.execute(
        text(
            "UPDATE mdt_consultation_doctor "
            "SET participation_status = 1, responded_at = CURRENT_TIMESTAMP "
            "WHERE consultation_id = :consultation_id AND doctor_id = :doctor_id"
        ),
        {"consultation_id": consultation_id, "doctor_id": invited_doctor_id},
    )
    task5_session.commit()

    accepted = task5_client.get(
        f"/api/doctor/mdt-consultations/{consultation_id}",
        headers=invited_headers,
    )
    assert accepted.status_code == 200
    accepted_body = accepted.json()
    assert accepted_body["accessScope"] == "full"
    assert accepted_body["patient"]["id"] == patient.patient_id
    assert {item["id"] for item in accepted_body["doctors"]} == {
        doctor_id,
        invited_doctor_id,
    }

    task5_session.execute(
        text(
            "UPDATE mdt_consultation_doctor "
            "SET participation_status = 2, decline_reason = '时间冲突' "
            "WHERE consultation_id = :consultation_id AND doctor_id = :doctor_id"
        ),
        {"consultation_id": consultation_id, "doctor_id": invited_doctor_id},
    )
    task5_session.commit()

    assert task5_client.get(
        f"/api/doctor/mdt-consultations/{consultation_id}",
        headers=invited_headers,
    ).status_code == 404
    assert task5_client.get(
        "/api/doctor/mdt-consultations",
        headers=invited_headers,
    ).json()["total"] == 0
