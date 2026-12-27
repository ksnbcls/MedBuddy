"""Model-output contract for the report narrative stage.

This is not a second report domain model. The final report still uses the
existing ``ReportContent`` schema; this DTO only limits what the report model
is allowed to contribute.
"""

from __future__ import annotations

from pydantic import Field

from app.schemas.base import CamelModel
from app.schemas.consultation_state import AIInference


class ReportNarrative(CamelModel):
    """The only report fields the model may generate."""

    ai_inferences: list[AIInference] = Field(default_factory=list)
    general_advice: list[str] = Field(default_factory=list)
    follow_up: list[str] = Field(default_factory=list)
    recommended_department: str | None = Field(default=None, max_length=100)
