"""HTTP tests for MDT phase 2 participation, workflow and messages."""

from __future__ import annotations

from sqlalchemy import text

from mdt_support import (
    auth_headers,
    create_payload,
    link_doctor_patient,
    seed_doctor,
    seed_patient,
)


def _setup(
    task5_client,
    task5_session,
    task5_token_service,
    *,
    invited_count: int = 1,
    patient=None,
):
    patient = patient or seed_patient(task5_session)
    initiator_account, initiator_id = seed_doctor(task5_session)
    invited = [seed_doctor(task5_session) for _ in range(invited_count)]
    link_doctor_patient(task5_session, initiator_id, patient.patient_id)
    response = task5_client.post(
        "/api/doctor/mdt-consultations",
        headers=auth_headers(task5_token_service, initiator_account),
        json=create_payload(
            patient.patient_id,
            doctor_ids=[doctor_id for _, doctor_id in invited],
        ),
    )
    assert response.status_code == 201
    return {
        "patient": patient,
        "initiator": initiator_account,
        "initiator_id": initiator_id,
        "invited": invited,
        "consultation_id": response.json()["id"],
    }


def test_doctor_invitation_api_accept_decline_conflicts(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    setup = _setup(
        task5_client,
        task5_session,
        task5_token_service,
        invited_count=2,
    )
    patient = setup["patient"]
    uninvited_account, uninvited_id = seed_doctor(task5_session)
    consultation_id = setup["consultation_id"]
    invited0_account, invited0_id = setup["invited"][0]
    invited1_account, invited1_id = setup["invited"][1]

    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/accept",
        headers=auth_headers(task5_token_service, uninvited_account),
    ).status_code == 404
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/decline",
        headers=auth_headers(task5_token_service, uninvited_account),
        json={"reason": "非受邀医生"},
    ).status_code == 404
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/accept",
        headers=auth_headers(task5_token_service, setup["initiator"]),
    ).status_code == 409

    accepted = task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/accept",
        headers=auth_headers(task5_token_service, invited0_account),
    )
    assert accepted.status_code == 200
    accepted_body = accepted.json()
    assert accepted_body["accessScope"] == "full"
    assert next(
        item
        for item in accepted_body["doctors"]
        if item["id"] == invited0_id
    )["participationStatus"] == "accepted"
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/accept",
        headers=auth_headers(task5_token_service, invited0_account),
    ).status_code == 409
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/decline",
        headers=auth_headers(task5_token_service, invited0_account),
        json={"reason": "已接受后不能拒绝"},
    ).status_code == 409

    declined = task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/decline",
        headers=auth_headers(task5_token_service, invited1_account),
        json={"reason": "时间冲突"},
    )
    assert declined.status_code == 200
    declined_body = declined.json()
    assert declined_body["participationStatus"] == "declined"
    assert declined_body["declineReason"] == "时间冲突"
    assert declined_body["respondedAt"] is not None
    assert task5_client.get(
        f"/api/doctor/mdt-consultations/{consultation_id}",
        headers=auth_headers(task5_token_service, invited1_account),
    ).status_code == 404
    assert task5_client.get(
        "/api/doctor/mdt-consultations",
        headers=auth_headers(task5_token_service, invited1_account),
    ).json()["total"] == 0
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/decline",
        headers=auth_headers(task5_token_service, invited1_account),
        json={"reason": "重复拒绝"},
    ).status_code == 409

    assert patient.patient_id > 0
    assert uninvited_id > 0


def test_patient_participation_api_accept_decline_join_leave(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    setup = _setup(task5_client, task5_session, task5_token_service)
    patient = setup["patient"]
    consultation_id = setup["consultation_id"]
    other_patient = seed_patient(task5_session)
    patient_headers = auth_headers(task5_token_service, patient)
    other_headers = auth_headers(task5_token_service, other_patient)

    assert task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/accept",
        headers=other_headers,
    ).status_code == 404
    assert task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/join",
        headers=other_headers,
    ).status_code == 404
    assert task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/leave",
        headers=other_headers,
    ).status_code == 404
    assert task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/decline",
        headers=other_headers,
        json={"reason": "非本人"},
    ).status_code == 404
    assert task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/join",
        headers=patient_headers,
    ).status_code == 409

    accepted = task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/accept",
        headers=patient_headers,
    )
    assert accepted.status_code == 200
    accepted_body = accepted.json()
    assert accepted_body["patientParticipation"] == "accepted"
    assert accepted_body["feeConfirmedAmount"] == "88.00"
    assert accepted_body["feeConfirmedAt"] is not None
    assert task5_session.execute(
        text("SELECT COUNT(*) FROM payment_order")
    ).scalar_one() == 0
    assert task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/accept",
        headers=patient_headers,
    ).status_code == 409
    assert task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/decline",
        headers=patient_headers,
        json={"reason": "接受后不能拒绝"},
    ).status_code == 409
    assert task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/leave",
        headers=patient_headers,
    ).status_code == 409

    joined = task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/join",
        headers=patient_headers,
    )
    assert joined.status_code == 200
    assert joined.json()["patientParticipation"] == "joined"
    assert joined.json()["status"] == "scheduled"
    assert task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/join",
        headers=patient_headers,
    ).status_code == 409
    left = task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/leave",
        headers=patient_headers,
    )
    assert left.status_code == 200
    assert left.json()["patientParticipation"] == "accepted"
    assert left.json()["status"] == "scheduled"
    assert task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/leave",
        headers=patient_headers,
    ).status_code == 409

    second = _setup(
        task5_client,
        task5_session,
        task5_token_service,
        patient=patient,
    )
    second_id = second["consultation_id"]
    declined = task5_client.post(
        f"/api/mdt-consultations/{second_id}/decline",
        headers=patient_headers,
        json={"reason": "暂不接受"},
    )
    assert declined.status_code == 200
    declined_body = declined.json()
    assert declined_body["patientParticipation"] == "declined"
    assert declined_body["patientDeclineReason"] == "暂不接受"
    assert task5_client.get(
        f"/api/mdt-consultations/{second_id}",
        headers=patient_headers,
    ).json()["status"] == "scheduled"
    assert task5_client.post(
        f"/api/mdt-consultations/{second_id}/decline",
        headers=patient_headers,
        json={"reason": "重复拒绝"},
    ).status_code == 409
    assert task5_client.post(
        f"/api/mdt-consultations/{second_id}/accept",
        headers=patient_headers,
    ).status_code == 409
    assert task5_client.post(
        f"/api/mdt-consultations/{second_id}/join",
        headers=patient_headers,
    ).status_code == 409
    assert task5_client.post(
        f"/api/mdt-consultations/{second_id}/messages",
        headers=patient_headers,
        json={"content": "拒绝后不能发送"},
    ).status_code == 409

    legacy = _setup(
        task5_client,
        task5_session,
        task5_token_service,
        patient=patient,
    )
    task5_session.execute(
        text(
            "UPDATE mdt_consultation "
            "SET patient_participation = 0 WHERE id = :id"
        ),
        {"id": legacy["consultation_id"]},
    )
    task5_session.commit()
    legacy_accept = task5_client.post(
        f"/api/mdt-consultations/{legacy['consultation_id']}/accept",
        headers=patient_headers,
    )
    assert legacy_accept.status_code == 200
    assert legacy_accept.json()["patientParticipation"] == "accepted"


def test_lifecycle_api_requires_initiator_and_preconditions(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    setup = _setup(
        task5_client,
        task5_session,
        task5_token_service,
        invited_count=2,
    )
    patient = setup["patient"]
    consultation_id = setup["consultation_id"]
    patient_headers = auth_headers(task5_token_service, patient)
    initiator_headers = auth_headers(
        task5_token_service,
        setup["initiator"],
    )
    invited0_account, invited0_id = setup["invited"][0]
    invited0_headers = auth_headers(task5_token_service, invited0_account)
    uninvited_account, _ = seed_doctor(task5_session)
    uninvited_headers = auth_headers(task5_token_service, uninvited_account)

    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/start",
        headers=initiator_headers,
    ).status_code == 409
    assert task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/accept",
        headers=patient_headers,
    ).status_code == 200
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/start",
        headers=initiator_headers,
    ).status_code == 409
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/accept",
        headers=invited0_headers,
    ).status_code == 200
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/start",
        headers=invited0_headers,
    ).status_code == 403
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/start",
        headers=uninvited_headers,
    ).status_code == 404
    started = task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/start",
        headers=initiator_headers,
    )
    assert started.status_code == 200
    assert started.json()["status"] == "in_progress"
    assert started.json()["startedAt"] is not None
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/start",
        headers=initiator_headers,
    ).status_code == 409
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/complete",
        headers=invited0_headers,
    ).status_code == 403
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/cancel",
        headers=invited0_headers,
    ).status_code == 403
    completed = task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/complete",
        headers=initiator_headers,
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert completed.json()["endedAt"] is not None
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/complete",
        headers=initiator_headers,
    ).status_code == 409
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/cancel",
        headers=initiator_headers,
    ).status_code == 409
    assert task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/join",
        headers=patient_headers,
    ).status_code == 409
    assert task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/messages",
        headers=patient_headers,
        json={"content": "结束后不能发送"},
    ).status_code == 409
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/messages",
        headers=initiator_headers,
        json={"content": "结束后不能发送"},
    ).status_code == 409

    started_setup = _setup(
        task5_client,
        task5_session,
        task5_token_service,
        patient=patient,
    )
    started_id = started_setup["consultation_id"]
    started_patient_headers = auth_headers(task5_token_service, patient)
    assert task5_client.post(
        f"/api/mdt-consultations/{started_id}/accept",
        headers=started_patient_headers,
    ).status_code == 200
    started_invited_account, _ = started_setup["invited"][0]
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{started_id}/accept",
        headers=auth_headers(task5_token_service, started_invited_account),
    ).status_code == 200
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{started_id}/start",
        headers=auth_headers(task5_token_service, started_setup["initiator"]),
    ).status_code == 200
    cancelled = task5_client.post(
        f"/api/doctor/mdt-consultations/{started_id}/cancel",
        headers=auth_headers(task5_token_service, started_setup["initiator"]),
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["endedAt"] is not None
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{started_id}/cancel",
        headers=auth_headers(task5_token_service, started_setup["initiator"]),
    ).status_code == 409

    scheduled_setup = _setup(
        task5_client,
        task5_session,
        task5_token_service,
        patient=patient,
    )
    scheduled_id = scheduled_setup["consultation_id"]
    scheduled_cancel = task5_client.post(
        f"/api/doctor/mdt-consultations/{scheduled_id}/cancel",
        headers=auth_headers(
            task5_token_service,
            scheduled_setup["initiator"],
        ),
    )
    assert scheduled_cancel.status_code == 200
    assert scheduled_cancel.json()["status"] == "cancelled"
    assert scheduled_cancel.json()["endedAt"] is None


def test_message_api_visibility_pagination_and_identity(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    setup = _setup(
        task5_client,
        task5_session,
        task5_token_service,
        invited_count=3,
    )
    patient = setup["patient"]
    consultation_id = setup["consultation_id"]
    patient_headers = auth_headers(task5_token_service, patient)
    initiator_headers = auth_headers(
        task5_token_service,
        setup["initiator"],
    )
    invited0_account, invited0_id = setup["invited"][0]
    invited1_account, invited1_id = setup["invited"][1]
    invited2_account, invited2_id = setup["invited"][2]

    assert task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/accept",
        headers=patient_headers,
    ).status_code == 200
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/accept",
        headers=auth_headers(task5_token_service, invited0_account),
    ).status_code == 200
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/decline",
        headers=auth_headers(task5_token_service, invited1_account),
        json={"reason": "不参与"},
    ).status_code == 200

    doctor_message = task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/messages",
        headers=initiator_headers,
        json={"content": "医生公开消息"},
    )
    assert doctor_message.status_code == 201
    doctor_body = doctor_message.json()
    assert doctor_body["senderType"] == "doctor"
    assert doctor_body["senderId"] == setup["initiator_id"]
    assert doctor_body["visibilityType"] == "public"
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/messages",
        headers=initiator_headers,
        json={
            "content": "尝试伪造发送者",
            "senderType": "ai_primary",
            "doctorId": 999999,
            "patientId": 999999,
            "visibilityType": "internal",
        },
    ).status_code == 422

    patient_message = task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/messages",
        headers=patient_headers,
        json={"content": "患者公开消息"},
    )
    assert patient_message.status_code == 201
    patient_body = patient_message.json()
    assert patient_body["senderType"] == "patient"
    assert patient_body["senderId"] == patient.patient_id
    assert patient_body["visibilityType"] == "public"
    assert task5_client.post(
        f"/api/mdt-consultations/{consultation_id}/messages",
        headers=patient_headers,
        json={
            "content": "尝试伪造患者发送者",
            "senderType": "ai_primary",
            "doctorId": 999999,
            "patientId": 999999,
            "visibilityType": "internal",
        },
    ).status_code == 422

    task5_session.execute(
        text(
            "INSERT INTO mdt_consultation_message "
            "(consultation_id, sender_type, doctor_id, agent_name, "
            "message_category, visibility_type, review_status, content_type, "
            "content, sequence_no, content_origin, occurred_at) VALUES "
            "(:consultation_id, 3, NULL, '主智能体', 1, 1, 2, 1, "
            "'AI公开已审核', 3, 1, CURRENT_TIMESTAMP), "
            "(:consultation_id, 3, NULL, '主智能体', 1, 2, 0, 1, "
            "'AI内部讨论', 4, 1, CURRENT_TIMESTAMP), "
            "(:consultation_id, 4, NULL, '专业智能体', 1, 1, 1, 1, "
            "'AI待审核', 5, 1, CURRENT_TIMESTAMP), "
            "(:consultation_id, 1, :doctor_id, NULL, 1, 2, 0, 1, "
            "'医生内部讨论', 6, 1, CURRENT_TIMESTAMP)"
        ),
        {
            "consultation_id": consultation_id,
            "doctor_id": setup["initiator_id"],
        },
    )
    task5_session.commit()

    patient_history = task5_client.get(
        f"/api/mdt-consultations/{consultation_id}/messages",
        headers=patient_headers,
    )
    assert patient_history.status_code == 200
    patient_items = patient_history.json()["items"]
    assert [item["sequenceNo"] for item in patient_items] == [1, 2, 3]
    assert [item["senderType"] for item in patient_items] == [
        "doctor",
        "patient",
        "ai_primary",
    ]
    assert all(item["visibilityType"] == "public" for item in patient_items)

    doctor_history = task5_client.get(
        f"/api/doctor/mdt-consultations/{consultation_id}/messages",
        headers=initiator_headers,
        params={"pageSize": 2, "page": 1},
    )
    assert doctor_history.status_code == 200
    assert doctor_history.json()["total"] == 6
    assert [
        item["sequenceNo"] for item in doctor_history.json()["items"]
    ] == [1, 2]
    doctor_page_2 = task5_client.get(
        f"/api/doctor/mdt-consultations/{consultation_id}/messages",
        headers=initiator_headers,
        params={"pageSize": 2, "page": 2},
    )
    assert [
        item["sequenceNo"] for item in doctor_page_2.json()["items"]
    ] == [3, 4]
    after = task5_client.get(
        f"/api/doctor/mdt-consultations/{consultation_id}/messages",
        headers=initiator_headers,
        params={"afterSequenceNo": 3},
    )
    assert after.json()["total"] == 3
    assert [item["sequenceNo"] for item in after.json()["items"]] == [4, 5, 6]
    assert task5_client.get(
        f"/api/mdt-consultations/{consultation_id}/messages",
        headers=patient_headers,
        params={"afterSequenceNo": 3},
    ).json()["total"] == 0

    assert task5_client.get(
        f"/api/doctor/mdt-consultations/{consultation_id}/messages",
        headers=auth_headers(task5_token_service, invited2_account),
    ).status_code == 404
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/messages",
        headers=auth_headers(task5_token_service, invited2_account),
        json={"content": "待接受医生不能发送"},
    ).status_code == 404
    assert task5_client.get(
        f"/api/doctor/mdt-consultations/{consultation_id}/messages",
        headers=auth_headers(task5_token_service, invited1_account),
    ).status_code == 404
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/messages",
        headers=auth_headers(task5_token_service, invited1_account),
        json={"content": "拒绝医生不能发送"},
    ).status_code == 404
    other_patient = seed_patient(task5_session)
    assert task5_client.get(
        f"/api/mdt-consultations/{consultation_id}/messages",
        headers=auth_headers(task5_token_service, other_patient),
    ).status_code == 404
    outsider_account, _ = seed_doctor(task5_session)
    assert task5_client.get(
        f"/api/doctor/mdt-consultations/{consultation_id}/messages",
        headers=auth_headers(task5_token_service, outsider_account),
    ).status_code == 404
    assert task5_client.post(
        f"/api/doctor/mdt-consultations/{consultation_id}/messages",
        headers=auth_headers(task5_token_service, outsider_account),
        json={"content": "非参与医生不能发送"},
    ).status_code == 404

    assert invited0_id > 0
    assert invited2_id > 0
