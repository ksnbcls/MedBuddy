"""Per-run consultation context for the multi-agent runtime."""

from __future__ import annotations

from uuid import UUID, uuid4

from pydantic import Field, model_validator

from app.schemas.ai_consultation import ConsultationMessage
from app.schemas.base import CamelModel
from app.schemas.consultation_state import ConsultationState
from app.schemas.patient_clinical_context import PatientClinicalContext


class RunContext(CamelModel):
    """Mutable shared data owned by exactly one AI consultation run.

    A new instance must be created for each run. Caller-provided state and
    messages are deep-copied during validation so two runs can never share
    nested mutable objects, even when they are initialized from the same
    source values. Run data is never stored in module-level globals.

    ``risk_advice`` is runtime-only: Task 3 preserves the latest valid
    high/emergency advice here for report generation. It is not part of the
    persisted ``ConsultationState``.
    """

    run_id: UUID = Field(default_factory=uuid4)
    consultation_id: int = Field(ge=1)
    patient_id: int = Field(ge=1)
    state: ConsultationState = Field(default_factory=ConsultationState)
    messages: list[ConsultationMessage] = Field(default_factory=list)
    risk_advice: str | None = None
    patient_context: PatientClinicalContext | None = None

    @model_validator(mode="after")
    def deep_copy_initial_data(self) -> "RunContext":
        self.state = self.state.model_copy(deep=True)
        self.messages = [
            message.model_copy(deep=True) for message in self.messages
        ]
        if self.patient_context is not None:
            self.patient_context = self.patient_context.model_copy(deep=True)
        return self
