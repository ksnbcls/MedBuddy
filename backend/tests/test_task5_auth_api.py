"""Task 5 account login, token validation, and patient authorization tests."""

from __future__ import annotations

import pytest
from sqlalchemy import text

import app.services.auth_service as auth_service_module
from app.services.auth_service import AuthenticationError, AuthService
from task5_support import TEST_PASSWORD, seed_account


def _login(client, account: str, password: str = TEST_PASSWORD):
    return client.post(
        "/api/auth/login",
        json={"account": account, "password": password},
    )


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_patient_login_resolves_identity_and_grants_own_api_access(
    task5_client,
    task5_session,
) -> None:
    identity = seed_account(
        task5_session,
        username="task5-auth-patient",
        role_code="patient",
        with_patient=True,
        phone="13800009001",
    )

    response = _login(task5_client, "task5-auth-patient")

    assert response.status_code == 200
    body = response.json()
    assert body["tokenType"] == "Bearer"
    assert body["expiresIn"] == 3600
    assert body["accountId"] == identity.account_id
    assert body["role"] == "patient"
    assert body["patientId"] == identity.patient_id
    assert body["name"] == "Task5 task5-auth-patient"
    assert body["token"]
    assert "password" not in body

    list_response = task5_client.get(
        "/api/ai-consultations",
        headers=_auth(body["token"]),
    )
    assert list_response.status_code == 200
    assert list_response.json() == {
        "items": [],
        "page": 1,
        "pageSize": 20,
        "total": 0,
    }

    phone_login = _login(task5_client, "13800009001")
    assert phone_login.status_code == 200
    assert phone_login.json()["patientId"] == identity.patient_id


def test_invalid_password_and_inactive_account_are_rejected(
    task5_client,
    task5_session,
) -> None:
    seed_account(
        task5_session,
        username="task5-auth-active",
        role_code="patient",
        with_patient=True,
    )
    seed_account(
        task5_session,
        username="task5-auth-disabled",
        role_code="patient",
        with_patient=True,
        status=0,
    )

    wrong = _login(task5_client, "task5-auth-active", "wrong-password")
    assert wrong.status_code == 401
    assert "wrong-password" not in wrong.text

    missing = _login(task5_client, "task5-auth-missing-account")
    assert missing.status_code == 401
    assert missing.json() == wrong.json()

    disabled = _login(task5_client, "task5-auth-disabled")
    assert disabled.status_code == 401


def test_unknown_account_still_incurs_password_hash_work(
    monkeypatch,
    task5_session,
) -> None:
    calls: list[str] = []

    def fake_verify(password: str, encoded_hash: str) -> bool:
        calls.append(encoded_hash)
        return False

    monkeypatch.setattr(auth_service_module, "verify_password", fake_verify)
    with pytest.raises(AuthenticationError):
        AuthService(task5_session).login(
            "task5-auth-unknown",
            TEST_PASSWORD,
        )

    assert len(calls) == 1


def test_non_patient_can_login_but_is_forbidden_from_patient_api(
    task5_client,
    task5_session,
) -> None:
    seed_account(
        task5_session,
        username="task5-auth-doctor",
        role_code="doctor",
    )

    login = _login(task5_client, "task5-auth-doctor")
    assert login.status_code == 200
    body = login.json()
    assert body["role"] == "doctor"
    assert body["patientId"] is None

    response = task5_client.get(
        "/api/ai-consultations",
        headers=_auth(body["token"]),
    )
    assert response.status_code == 403


def test_patient_role_without_patient_profile_is_forbidden(
    task5_client,
    task5_session,
) -> None:
    seed_account(
        task5_session,
        username="task5-auth-orphan",
        role_code="patient",
        with_patient=False,
    )

    response = _login(task5_client, "task5-auth-orphan")
    assert response.status_code == 403


def test_unauthenticated_patient_api_returns_401(task5_client) -> None:
    response = task5_client.get("/api/ai-consultations")
    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"


def test_expired_and_tampered_tokens_are_rejected(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    identity = seed_account(
        task5_session,
        username="task5-auth-token",
        role_code="patient",
        with_patient=True,
    )
    expired, _ = task5_token_service.create_access_token(
        identity.account_id,
        ttl_seconds=-1,
    )
    valid, _ = task5_token_service.create_access_token(identity.account_id)
    parts = valid.split(".")
    parts[2] = ("A" if parts[2][0] != "A" else "B") + parts[2][1:]
    tampered = ".".join(parts)

    assert task5_client.get(
        "/api/ai-consultations",
        headers=_auth(expired),
    ).status_code == 401
    assert task5_client.get(
        "/api/ai-consultations",
        headers=_auth(tampered),
    ).status_code == 401


def test_existing_token_is_rejected_after_account_is_disabled(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    identity = seed_account(
        task5_session,
        username="task5-auth-disable-after-token",
        role_code="patient",
        with_patient=True,
    )
    token, _ = task5_token_service.create_access_token(identity.account_id)
    assert task5_client.get(
        "/api/ai-consultations",
        headers=_auth(token),
    ).status_code == 200

    task5_session.execute(
        text("UPDATE account SET status = 0 WHERE id = :account_id"),
        {"account_id": identity.account_id},
    )
    task5_session.commit()

    assert task5_client.get(
        "/api/ai-consultations",
        headers=_auth(token),
    ).status_code == 401


def test_existing_token_loses_patient_access_when_role_is_removed(
    task5_client,
    task5_session,
    task5_token_service,
) -> None:
    identity = seed_account(
        task5_session,
        username="task5-auth-role-removed",
        role_code="patient",
        with_patient=True,
    )
    token, _ = task5_token_service.create_access_token(identity.account_id)
    assert task5_client.get(
        "/api/ai-consultations",
        headers=_auth(token),
    ).status_code == 200

    task5_session.execute(
        text(
            "DELETE FROM account_role WHERE account_id = :account_id"
        ),
        {"account_id": identity.account_id},
    )
    task5_session.commit()

    assert task5_client.get(
        "/api/ai-consultations",
        headers=_auth(token),
    ).status_code == 403


def test_login_does_not_echo_credentials(task5_client, task5_session) -> None:
    seed_account(
        task5_session,
        username="task5-auth-echo",
        role_code="patient",
        with_patient=True,
    )
    response = _login(task5_client, "task5-auth-echo", "wrong-password")

    assert response.status_code == 401
    assert "wrong-password" not in response.text
    assert "task5-auth-echo" not in response.text
