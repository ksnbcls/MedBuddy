"""Attachment upload, message binding, download, and idempotency tests."""

from __future__ import annotations

import base64
import json
import shutil
from pathlib import Path
from typing import Annotated
from uuid import uuid4

import pytest
from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.consultation.service import ConsultationFlowService
from app.ai.fake_llm import FakeLLM
from app.api.dependencies import (
    get_ai_attachment_service,
    get_consultation_flow_service,
)
from app.db.session import get_db
from app.main import app
from app.services.ai_attachment_service import AIAttachmentService
from task5_support import first_turn_llm_responses, seed_account

_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)
_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


@pytest.fixture()
def attachment_root():
    root = (
        Path(__file__).resolve().parents[1]
        / ".tmp"
        / f"attachments-{uuid4().hex}"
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


def _set_attachment_root(tmp_path) -> None:
    def _service(
        db: Annotated[Session, Depends(get_db)],
    ) -> AIAttachmentService:
        return AIAttachmentService(db, storage_root=tmp_path)

    app.dependency_overrides[get_ai_attachment_service] = _service


def _set_flow(flow: ConsultationFlowService) -> None:
    app.dependency_overrides[get_consultation_flow_service] = lambda: flow


def _create_consultation(client, headers) -> int:
    response = client.post(
        "/api/ai-consultations",
        headers=headers,
        json={"title": "附件问诊测试"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def _upload(client, headers, *, name: str, content: bytes, mime: str):
    return client.post(
        "/api/ai-consultations/attachments",
        headers={**headers, "Content-Type": mime},
        params={"fileName": name},
        content=content,
    )


def _send(
    client,
    headers,
    consultation_id: int,
    *,
    content: str,
    upload_ids: list[str],
    base_sequence_no: int = 0,
    client_message_id: str | None = None,
):
    return client.post(
        f"/api/ai-consultations/{consultation_id}/messages",
        headers=headers,
        json={
            "content": content,
            "baseSequenceNo": base_sequence_no,
            "clientMessageId": client_message_id or str(uuid4()),
            "attachmentUploadIds": upload_ids,
        },
    )


def test_image_upload_send_download_and_idempotent_replay(
    task5_client,
    task5_session,
    task5_session_factory,
    task5_token_service,
    attachment_root,
) -> None:
    account = seed_account(
        task5_session,
        username="attachment-image",
        role_code="patient",
        with_patient=True,
    )
    other = seed_account(
        task5_session,
        username="attachment-other",
        role_code="patient",
        with_patient=True,
    )
    _set_attachment_root(attachment_root)
    fake = FakeLLM(first_turn_llm_responses())
    _set_flow(ConsultationFlowService(fake))
    headers = _auth(_token(task5_token_service, account))
    other_headers = _auth(_token(task5_token_service, other))

    upload = _upload(
        task5_client,
        headers,
        name="rash.png",
        content=_PNG_BYTES,
        mime="image/png",
    )
    assert upload.status_code == 201
    upload_body = upload.json()
    assert upload_body["kind"] == "image"
    assert upload_body["fileName"] == "rash.png"
    assert upload_body["sizeBytes"] == len(_PNG_BYTES)

    consultation_id = _create_consultation(task5_client, headers)
    client_message_id = str(uuid4())
    response = _send(
        task5_client,
        headers,
        consultation_id,
        content="请看这张皮肤图片，最近反复胸口闷。",
        upload_ids=[upload_body["uploadId"]],
        client_message_id=client_message_id,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["patientMessage"]["contentType"] == "image"
    assert body["patientMessage"]["content"] == "请看这张皮肤图片，最近反复胸口闷。"
    assert len(body["patientMessage"]["attachments"]) == 1
    attachment = body["patientMessage"]["attachments"][0]
    assert attachment["kind"] == "image"
    assert attachment["fileName"] == "rash.png"
    assert attachment["mimeType"] == "image/png"
    assert fake.requests
    for request in fake.requests:
        payload = json.loads(request.messages[1].content)
        assert payload["input"]["patientContentType"] == "image"

    with task5_session_factory() as session:
        rows = session.execute(
            text(
                "SELECT original_filename, storage_key, mime_type, "
                "file_size_bytes, ai_consultation_message_id "
                "FROM file_resource"
            )
        ).mappings().all()
    assert len(rows) == 1
    assert rows[0]["original_filename"] == "rash.png"
    assert rows[0]["mime_type"] == "image/png"
    assert rows[0]["file_size_bytes"] == len(_PNG_BYTES)
    assert rows[0]["ai_consultation_message_id"] is not None
    assert (attachment_root / rows[0]["storage_key"]).read_bytes() == _PNG_BYTES

    messages = task5_client.get(
        f"/api/ai-consultations/{consultation_id}/messages",
        headers=headers,
    )
    assert messages.status_code == 200
    assert messages.json()["items"][0]["attachments"][0]["id"] == attachment["id"]

    download = task5_client.get(
        f"/api/ai-consultations/attachments/{attachment['id']}",
        headers=headers,
    )
    assert download.status_code == 200
    assert download.content == _PNG_BYTES
    assert download.headers["content-type"].startswith("image/png")
    denied = task5_client.get(
        f"/api/ai-consultations/attachments/{attachment['id']}",
        headers=other_headers,
    )
    assert denied.status_code == 404

    replay = _send(
        task5_client,
        headers,
        consultation_id,
        content="请看这张皮肤图片，最近反复胸口闷。",
        upload_ids=[upload_body["uploadId"]],
        client_message_id=client_message_id,
    )
    assert replay.status_code == 200
    assert replay.json()["patientMessage"]["id"] == body["patientMessage"]["id"]
    assert len(fake.requests) == 3
    with task5_session_factory() as session:
        row_count = session.execute(
            text("SELECT COUNT(*) FROM file_resource")
        ).scalar_one()
    assert row_count == 1


def test_pdf_upload_send_and_unsupported_file_rejected(
    task5_client,
    task5_session,
    task5_token_service,
    attachment_root,
) -> None:
    account = seed_account(
        task5_session,
        username="attachment-pdf",
        role_code="patient",
        with_patient=True,
    )
    _set_attachment_root(attachment_root)
    fake = FakeLLM(first_turn_llm_responses())
    _set_flow(ConsultationFlowService(fake))
    headers = _auth(_token(task5_token_service, account))

    invalid = _upload(
        task5_client,
        headers,
        name="not-allowed.exe",
        content=b"MZ" + b"\x00" * 20,
        mime="application/octet-stream",
    )
    assert invalid.status_code == 415

    upload = _upload(
        task5_client,
        headers,
        name="blood-test.pdf",
        content=_PDF_BYTES,
        mime="application/pdf",
    )
    assert upload.status_code == 201
    upload_body = upload.json()
    assert upload_body["kind"] == "file"
    assert upload_body["mimeType"] == "application/pdf"

    consultation_id = _create_consultation(task5_client, headers)
    response = _send(
        task5_client,
        headers,
        consultation_id,
        content="请查看这份检查报告，最近反复胸口闷。",
        upload_ids=[upload_body["uploadId"]],
    )

    assert response.status_code == 200
    body = response.json()
    assert body["patientMessage"]["contentType"] == "file"
    assert body["patientMessage"]["attachments"][0]["kind"] == "file"
    assert body["patientMessage"]["attachments"][0]["fileName"] == "blood-test.pdf"
    assert fake.requests
    for request in fake.requests:
        payload = json.loads(request.messages[1].content)
        assert payload["input"]["patientContentType"] == "file"
