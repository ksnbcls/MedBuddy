"""QR attachment upload sessions: expiry, ownership, limits, and staging."""

from __future__ import annotations

import base64
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated
from uuid import uuid4

import pytest
from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.consultation.service import ConsultationFlowService
from app.api.dependencies import (
    get_ai_attachment_service,
    get_consultation_flow_service,
)
from app.db.session import get_db
from app.main import app
from app.services.ai_attachment_service import AIAttachmentService
from task5_support import StubFlow, seed_account

_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)
_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


@pytest.fixture()
def attachment_root():
    root = (
        Path(__file__).resolve().parents[1]
        / ".tmp"
        / f"upload-sessions-{uuid4().hex}"
    )
    root.mkdir(parents=True, exist_ok=True)
    try:
        yield root
    finally:
        shutil.rmtree(root, ignore_errors=True)


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _token(token_service, account) -> str:
    token, _ = token_service.create_access_token(account.account_id)
    return token


def _set_attachment_root(root: Path) -> None:
    def _service(
        db: Annotated[Session, Depends(get_db)],
    ) -> AIAttachmentService:
        return AIAttachmentService(db, storage_root=root)

    app.dependency_overrides[get_ai_attachment_service] = _service


def _set_flow(flow: ConsultationFlowService | StubFlow) -> None:
    app.dependency_overrides[get_consultation_flow_service] = lambda: flow


def _create_consultation(client, headers) -> int:
    response = client.post(
        "/api/ai-consultations",
        headers=headers,
        json={"title": "扫码附件测试"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def _create_session(client, headers, consultation_id: int | None) -> dict:
    payload = {} if consultation_id is None else {"consultationId": consultation_id}
    response = client.post(
        "/api/attachment-upload-sessions",
        headers=headers,
        json=payload,
    )
    assert response.status_code == 201
    return response.json()


def _public_upload(
    client,
    token: str,
    *,
    name: str,
    content: bytes,
    mime: str,
):
    return client.post(
        f"/api/attachment-upload-sessions/public/{token}/attachments",
        headers={"Content-Type": mime},
        params={"fileName": name},
        content=content,
    )


def test_qr_session_upload_poll_revoke_and_send(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
    attachment_root,
) -> None:
    account = seed_account(
        task5_session,
        username="qr-upload-patient",
        role_code="patient",
        with_patient=True,
    )
    other = seed_account(
        task5_session,
        username="qr-upload-other",
        role_code="patient",
        with_patient=True,
    )
    _set_attachment_root(attachment_root)
    _set_flow(StubFlow(reply="已收到附件，请继续补充。"))

    headers = _auth(_token(task5_token_service, account))
    other_headers = _auth(_token(task5_token_service, other))
    consultation_id = _create_consultation(task5_client, headers)
    created = _create_session(
        task5_client,
        headers,
        consultation_id,
    )
    token = created["token"]
    session_id = created["id"]

    public_info = task5_client.get(
        f"/api/attachment-upload-sessions/public/{token}"
    )
    assert public_info.status_code == 200
    assert public_info.json()["attachments"] == []
    assert public_info.json()["remaining"] == 5
    assert "token" not in public_info.json()

    upload = _public_upload(
        task5_client,
        token,
        name="rash.png",
        content=_PNG_BYTES,
        mime="image/png",
    )
    assert upload.status_code == 201
    upload_body = upload.json()
    assert upload_body["kind"] == "image"
    assert upload_body["fileName"] == "rash.png"

    polled = task5_client.get(
        f"/api/attachment-upload-sessions/{session_id}",
        headers=headers,
    )
    assert polled.status_code == 200
    assert polled.json()["attachments"][0]["uploadId"] == upload_body["uploadId"]
    assert polled.json()["remaining"] == 4

    denied = task5_client.get(
        f"/api/attachment-upload-sessions/{session_id}",
        headers=other_headers,
    )
    assert denied.status_code == 404

    with task5_session_factory() as session:
        stored = session.execute(
            text(
                "SELECT token_hash, patient_id, consultation_id "
                "FROM attachment_upload_session"
            )
        ).mappings().one()
    assert stored["token_hash"] != token
    assert len(stored["token_hash"]) == 64
    assert stored["patient_id"] == account.patient_id
    assert stored["consultation_id"] == consultation_id

    revoked = task5_client.delete(
        f"/api/attachment-upload-sessions/{session_id}",
        headers=headers,
    )
    assert revoked.status_code == 204
    assert (
        task5_client.get(
            f"/api/attachment-upload-sessions/public/{token}"
        ).status_code
        == 410
    )
    assert (
        _public_upload(
            task5_client,
            token,
            name="after-close.pdf",
            content=_PDF_BYTES,
            mime="application/pdf",
        ).status_code
        == 410
    )

    send = task5_client.post(
        f"/api/ai-consultations/{consultation_id}/messages",
        headers=headers,
        json={
            "content": "请看这张图片。",
            "baseSequenceNo": 0,
            "clientMessageId": str(uuid4()),
            "attachmentUploadIds": [upload_body["uploadId"]],
        },
    )
    assert send.status_code == 200, send.text
    assert send.json()["patientMessage"]["attachments"][0]["fileName"] == "rash.png"


def test_qr_session_limits_expiry_and_unknown_tokens(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
    attachment_root,
) -> None:
    account = seed_account(
        task5_session,
        username="qr-upload-limits",
        role_code="patient",
        with_patient=True,
    )
    headers = _auth(_token(task5_token_service, account))
    _set_attachment_root(attachment_root)
    created = _create_session(task5_client, headers, consultation_id=None)
    token = created["token"]
    session_id = created["id"]

    assert (
        task5_client.get(
            "/api/attachment-upload-sessions/public/not-a-real-token"
        ).status_code
        == 404
    )
    unsupported = _public_upload(
        task5_client,
        token,
        name="bad.exe",
        content=b"MZ" + b"\x00" * 20,
        mime="application/octet-stream",
    )
    assert unsupported.status_code == 415

    for index in range(5):
        uploaded = _public_upload(
            task5_client,
            token,
            name=f"report-{index}.pdf",
            content=_PDF_BYTES,
            mime="application/pdf",
        )
        assert uploaded.status_code == 201
    full = _public_upload(
        task5_client,
        token,
        name="report-5.pdf",
        content=_PDF_BYTES,
        mime="application/pdf",
    )
    assert full.status_code == 409

    with task5_session_factory() as session:
        session.execute(
            text(
                "UPDATE attachment_upload_session "
                "SET created_at = :created, expires_at = :expired "
                "WHERE id = :session_id"
            ),
            {
                "expired": datetime.now(UTC).replace(tzinfo=None)
                - timedelta(minutes=5),
                "created": datetime.now(UTC).replace(tzinfo=None)
                - timedelta(minutes=10),
                "session_id": session_id,
            },
        )
        session.commit()

    expired_info = task5_client.get(
        f"/api/attachment-upload-sessions/public/{token}"
    )
    assert expired_info.status_code == 410
    expired_poll = task5_client.get(
        f"/api/attachment-upload-sessions/{session_id}",
        headers=headers,
    )
    assert expired_poll.status_code == 410
    expired_upload = _public_upload(
        task5_client,
        token,
        name="too-late.pdf",
        content=_PDF_BYTES,
        mime="application/pdf",
    )
    assert expired_upload.status_code == 410


def test_qr_session_without_consultation_can_attach_to_first_message(
    task5_client,
    task5_session,
    task5_token_service,
    attachment_root,
) -> None:
    account = seed_account(
        task5_session,
        username="qr-upload-first-message",
        role_code="patient",
        with_patient=True,
    )
    _set_attachment_root(attachment_root)
    _set_flow(StubFlow(reply="已收到检查单，请继续补充。"))
    headers = _auth(_token(task5_token_service, account))

    created = _create_session(task5_client, headers, consultation_id=None)
    uploaded = _public_upload(
        task5_client,
        created["token"],
        name="first-visit.png",
        content=_PNG_BYTES,
        mime="image/png",
    )
    assert uploaded.status_code == 201
    consultation_id = _create_consultation(task5_client, headers)

    send = task5_client.post(
        f"/api/ai-consultations/{consultation_id}/messages",
        headers=headers,
        json={
            "content": "第一次问诊，先上传一张图片。",
            "baseSequenceNo": 0,
            "clientMessageId": str(uuid4()),
            "attachmentUploadIds": [uploaded.json()["uploadId"]],
        },
    )
    assert send.status_code == 200, send.text
    assert send.json()["patientMessage"]["attachments"][0]["fileName"] == "first-visit.png"


def test_qr_session_rejects_another_patients_consultation(
    task5_client,
    task5_session,
    task5_token_service,
    attachment_root,
) -> None:
    owner = seed_account(
        task5_session,
        username="qr-owner",
        role_code="patient",
        with_patient=True,
    )
    other = seed_account(
        task5_session,
        username="qr-intruder",
        role_code="patient",
        with_patient=True,
    )
    _set_attachment_root(attachment_root)
    owner_headers = _auth(_token(task5_token_service, owner))
    other_headers = _auth(_token(task5_token_service, other))
    consultation_id = _create_consultation(task5_client, owner_headers)

    response = task5_client.post(
        "/api/attachment-upload-sessions",
        headers=other_headers,
        json={"consultationId": consultation_id},
    )
    assert response.status_code == 404

    created = _create_session(task5_client, owner_headers, consultation_id)
    assert (
        task5_client.delete(
            f"/api/attachment-upload-sessions/{created['id']}",
            headers=other_headers,
        ).status_code
        == 404
    )
