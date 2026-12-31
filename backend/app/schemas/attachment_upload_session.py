"""Schemas for short-lived terminal-to-phone attachment upload sessions."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas.base import CamelModel


class AttachmentUploadSessionCreateRequest(CamelModel):
    """Terminal request to create a QR upload session for the current patient."""

    consultation_id: int | None = Field(default=None, ge=1)


class AttachmentUploadSessionCreated(CamelModel):
    """Private terminal response containing the one-time QR token."""

    id: int = Field(ge=1)
    session_no: str = Field(min_length=1, max_length=32)
    token: str = Field(min_length=1, max_length=256)
    expires_at: datetime
    expires_in_seconds: int = Field(ge=1)


class AttachmentUploadSessionItem(CamelModel):
    """One file already uploaded through a QR session."""

    upload_id: UUID
    kind: Literal["image", "file"]
    file_name: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(min_length=1, max_length=100)
    size_bytes: int = Field(gt=0)


class AttachmentUploadSessionInfo(CamelModel):
    """Authenticated terminal view of an upload session."""

    id: int = Field(ge=1)
    session_no: str = Field(min_length=1, max_length=32)
    consultation_id: int | None = Field(default=None, ge=1)
    expires_at: datetime
    attachments: list[AttachmentUploadSessionItem] = Field(default_factory=list)
    remaining: int = Field(ge=0)
    max_files: int = Field(ge=1)
    max_image_bytes: int = Field(ge=1)
    max_file_bytes: int = Field(ge=1)


class PublicAttachmentUploadSessionInfo(CamelModel):
    """Phone-safe upload session view; no patient or consultation identity."""

    expires_at: datetime
    attachments: list[AttachmentUploadSessionItem] = Field(default_factory=list)
    remaining: int = Field(ge=0)
    max_files: int = Field(ge=1)
    max_image_bytes: int = Field(ge=1)
    max_file_bytes: int = Field(ge=1)
