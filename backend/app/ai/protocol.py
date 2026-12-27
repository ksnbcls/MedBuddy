"""Structured handoff envelopes shared by runtime and agents."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Generic, TypeVar
from uuid import UUID, uuid4

from pydantic import Field

from app.schemas.base import CamelModel

InputPayloadT = TypeVar("InputPayloadT", bound=CamelModel)
OutputPayloadT = TypeVar("OutputPayloadT", bound=CamelModel)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class AgentTask(CamelModel, Generic[InputPayloadT]):
    """Inbound task for one Agent; it is also the handoff envelope.

    ``payload`` is always a concrete Pydantic model rather than an arbitrary
    dictionary. The current consultation state is supplied separately through
    ``RunContext`` and is identified by the run and consultation IDs here.
    """

    task_id: UUID = Field(default_factory=uuid4)
    run_id: UUID
    consultation_id: int = Field(ge=1)
    source_agent: str = Field(min_length=1, max_length=100)
    target_agent: str = Field(min_length=1, max_length=100)
    intent: str = Field(min_length=1, max_length=100)
    payload: InputPayloadT
    created_at: datetime = Field(default_factory=_utc_now)


class AgentResult(CamelModel, Generic[OutputPayloadT]):
    """Structured output of one Agent execution.

    The result keeps the task, run, and consultation associations so it can be
    linked back to the originating handoff without embedding arbitrary data.
    """

    task_id: UUID
    run_id: UUID
    consultation_id: int = Field(ge=1)
    agent_name: str = Field(min_length=1, max_length=100)
    payload: OutputPayloadT
    created_at: datetime = Field(default_factory=_utc_now)
