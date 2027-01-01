"""Schemas for MDT stage 3C final-opinion doctor review."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import Field, field_validator

from app.schemas.base import CamelModel
from app.schemas.enums import MdtCollaborationStatus
from app.schemas.mdt_collaboration import MdtModeratorSummary


class MdtFinalOpinionStatus(StrEnum):
    """mdt_final_opinion.status: 0 draft, 1 reviewed, 2 confirmed."""

    draft = "draft"
    reviewed = "reviewed"
    confirmed = "confirmed"


class MdtFinalOpinionRead(CamelModel):
    """One final-opinion version visible to the initiating doctor."""

    id: int = Field(ge=1)
    consultation_id: int = Field(ge=1)
    version: int = Field(ge=1)
    status: MdtFinalOpinionStatus
    content: MdtModeratorSummary
    review_content: MdtModeratorSummary | None = None
    reviewed_by: int | None = Field(default=None, ge=1)
    reviewed_at: datetime | None = None
    confirmed_by: int | None = Field(default=None, ge=1)
    confirmed_at: datetime | None = None
    created_at: datetime


class MdtFinalOpinionUpdateRequest(CamelModel):
    """Doctor's edited final-opinion content, not yet confirmed."""

    review_content: MdtModeratorSummary


class MdtFinalOpinionConfirmRequest(CamelModel):
    """Optional doctor edit supplied together with explicit confirmation."""

    review_content: MdtModeratorSummary | None = None


class MdtFinalOpinionReturnRequest(CamelModel):
    """A return always requires a concrete reason."""

    reason: str = Field(min_length=1, max_length=2000)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("return reason must not be blank")
        return value


class MdtFinalOpinionReturnRead(CamelModel):
    """3C return result: preserved old opinion plus the new 3B round."""

    final_opinion: MdtFinalOpinionRead
    stage_version: int = Field(ge=1)
    discussion_round: int = Field(ge=1)
    collaboration_status: MdtCollaborationStatus
    ai_step: int = Field(ge=0, le=6)
    stage: int = Field(ge=1, le=5)
    return_reason: str = Field(min_length=1, max_length=2000)
    returned_by: int = Field(ge=1)
    returned_at: datetime
