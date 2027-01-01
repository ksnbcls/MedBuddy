"""Schemas for MDT stage 3A team snapshots and independent analyses."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import Field, field_validator

from app.schemas.base import CamelModel
from app.schemas.enums import MdtMessageSenderType
from app.schemas.patient_clinical_context import PatientClinicalContext


class MdtIndependentAnalysisStatus(StrEnum):
    """3A analysis lifecycle recorded inside the stage summary JSON."""

    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class MdtAgentAnalysisStatus(StrEnum):
    """Per-agent independent analysis status."""

    pending = "pending"
    completed = "completed"
    failed = "failed"


class MdtTeamSourceType(StrEnum):
    """Where a canonical specialty was resolved from."""

    doctor_specialties = "doctor_specialties"
    primary_department = "primary_department"


class MdtTeamSourceDetail(CamelModel):
    """One source value contributed by one participating doctor."""

    doctor_id: int = Field(ge=1)
    doctor_name: str = Field(min_length=1, max_length=64)
    source_type: MdtTeamSourceType
    source_value: str = Field(min_length=1, max_length=200)


class MdtTeamAgent(CamelModel):
    """One fixed specialty agent created from participating doctors."""

    agent_name: str = Field(min_length=1, max_length=100)
    specialty_id: str = Field(min_length=1, max_length=80)
    specialty_name: str = Field(min_length=1, max_length=100)
    source_doctor_ids: list[int] = Field(min_length=1)
    source_doctor_names: list[str] = Field(min_length=1)
    specialty_source: str = Field(min_length=1, max_length=40)
    source_details: list[MdtTeamSourceDetail] = Field(default_factory=list)
    analysis_focus: str = Field(min_length=1, max_length=500)


class MdtTeamUnresolvedSpecialty(CamelModel):
    """A specialty value that was not mapped; never silently discarded."""

    doctor_id: int = Field(ge=1)
    doctor_name: str = Field(min_length=1, max_length=64)
    source_type: MdtTeamSourceType
    source_value: str = Field(min_length=0, max_length=200)
    reason: str = Field(min_length=1, max_length=200)


class MdtTeamSnapshot(CamelModel):
    """Immutable MDT specialist team snapshot saved for later rounds."""

    team_version: int = Field(ge=1)
    created_at: datetime
    agents: list[MdtTeamAgent] = Field(default_factory=list)
    unresolved_specialties: list[MdtTeamUnresolvedSpecialty] = Field(
        default_factory=list
    )


class MdtPublicMessageContext(CamelModel):
    """Patient-visible message shown to an MDT specialist agent."""

    sequence_no: int = Field(ge=1)
    sender_type: MdtMessageSenderType
    sender_name: str = Field(min_length=1, max_length=100)
    content: str
    created_at: datetime


class MdtSpecialistInput(CamelModel):
    """Independent context for exactly one fixed specialty agent."""

    agent_name: str = Field(min_length=1, max_length=100)
    specialty_id: str = Field(min_length=1, max_length=80)
    specialty_name: str = Field(min_length=1, max_length=100)
    analysis_focus: str = Field(min_length=1, max_length=500)
    team_version: int = Field(ge=1)
    round: int = Field(ge=0)
    consultation_topic: str = Field(min_length=1, max_length=200)
    consultation_reason: str | None = Field(default=None, max_length=10000)
    chief_complaint: str | None = Field(default=None, max_length=10000)
    scheduled_at: datetime
    patient_context: PatientClinicalContext
    public_messages: list[MdtPublicMessageContext] = Field(
        default_factory=list
    )
    team: MdtTeamSnapshot
    analysis_scope: Literal["independent"] = "independent"


class MdtSpecialistAnalysisOutput(CamelModel):
    """Structured independent opinion returned by one specialist agent."""

    agent_name: str = Field(min_length=1, max_length=100)
    specialty: str = Field(min_length=1, max_length=80)
    initial_opinion: str = Field(min_length=1, max_length=8000)
    evidence: list[str] = Field(default_factory=list)
    uncertainty: list[str] = Field(default_factory=list)
    risk_points: list[str] = Field(default_factory=list)
    suggested_discussion_targets: list[str] = Field(default_factory=list)
    questions_for_discussion: list[str] = Field(default_factory=list)

    @field_validator("agent_name", "specialty", "initial_opinion")
    @classmethod
    def normalize_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value must not be blank")
        return value


class MdtIndependentAgentAnalysis(CamelModel):
    """One persisted result/failure for one team agent."""

    agent_name: str = Field(min_length=1, max_length=100)
    specialty_id: str = Field(min_length=1, max_length=80)
    status: MdtAgentAnalysisStatus
    task_id: str | None = None
    output: MdtSpecialistAnalysisOutput | None = None
    error: str | None = Field(default=None, max_length=1000)
    attempted_at: datetime


class MdtIndependentAnalysisSnapshot(CamelModel):
    """Structured state of the 3A independent analysis run."""

    status: MdtIndependentAnalysisStatus
    started_at: datetime | None = None
    finished_at: datetime | None = None
    agents: list[MdtIndependentAgentAnalysis] = Field(default_factory=list)
    failed_agents: list[str] = Field(default_factory=list)
    error_code: str | None = Field(default=None, max_length=100)
    error_summary: str | None = Field(default=None, max_length=2000)
    retryable: bool = False
    waiting_for: str | None = Field(default=None, max_length=40)


class MdtDebateStatus(StrEnum):
    """3B debate lifecycle recorded inside the shared stage summary JSON."""

    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class MdtDebateTarget(CamelModel):
    """One autonomous question proposed by a specialist agent."""

    target_agent: str = Field(min_length=1, max_length=100)
    question: str = Field(min_length=1, max_length=8000)
    rationale: str = Field(min_length=1, max_length=8000)


class MdtDebateTargetSelectionOutput(CamelModel):
    """Structured target selection returned by one fixed team agent."""

    agent_name: str = Field(min_length=1, max_length=100)
    targets: list[MdtDebateTarget] = Field(default_factory=list)

    @field_validator("agent_name")
    @classmethod
    def normalize_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value must not be blank")
        return value


class MdtDiscussionResponseOutput(CamelModel):
    """Structured reply from the agent that was questioned."""

    agent_name: str = Field(min_length=1, max_length=100)
    response: str = Field(min_length=1, max_length=12000)
    evidence: list[str] = Field(default_factory=list)
    accepted_question: bool = False
    needs_revision: bool = False

    @field_validator("agent_name", "response")
    @classmethod
    def normalize_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value must not be blank")
        return value


class MdtOpinionRevisionOutput(CamelModel):
    """One agent's explicit revision after the debate rounds."""

    agent_name: str = Field(min_length=1, max_length=100)
    original_opinion: str = Field(min_length=1, max_length=8000)
    revised_opinion: str = Field(min_length=1, max_length=8000)
    changes_made: list[str] = Field(default_factory=list)
    change_reason: str = Field(min_length=1, max_length=8000)
    accepted_arguments: list[str] = Field(default_factory=list)
    rejected_arguments: list[str] = Field(default_factory=list)
    remaining_uncertainty: list[str] = Field(default_factory=list)
    updated_risk_points: list[str] = Field(default_factory=list)

    @field_validator(
        "agent_name",
        "original_opinion",
        "revised_opinion",
        "change_reason",
    )
    @classmethod
    def normalize_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value must not be blank")
        return value


class MdtModeratorSummary(CamelModel):
    """Independent Moderator synthesis; never a vote count or final approval."""

    overall_assessment: str = Field(min_length=1, max_length=12000)
    consensus: list[str] = Field(default_factory=list)
    disagreements: list[str] = Field(default_factory=list)
    minority_opinions: list[str] = Field(default_factory=list)
    key_risks: list[str] = Field(default_factory=list)
    evidence_summary: list[str] = Field(default_factory=list)
    suggested_examinations: list[str] = Field(default_factory=list)
    suggested_treatment: list[str] = Field(default_factory=list)
    unresolved_issues: list[str] = Field(default_factory=list)
    final_opinion_draft: str = Field(min_length=1, max_length=16000)

    @field_validator("overall_assessment", "final_opinion_draft")
    @classmethod
    def normalize_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value must not be blank")
        return value


class MdtDebateInteraction(CamelModel):
    """One traceable source question and target response."""

    round: int = Field(ge=1, le=3)
    source_agent: str = Field(min_length=1, max_length=100)
    target_agent: str = Field(min_length=1, max_length=100)
    question: str = Field(min_length=1, max_length=8000)
    rationale: str = Field(min_length=1, max_length=8000)
    response: MdtDiscussionResponseOutput | None = None
    error: str | None = Field(default=None, max_length=1000)


class MdtDebateFailure(CamelModel):
    """Failure metadata for one phase/agent of the 3B run."""

    agent_name: str = Field(min_length=1, max_length=100)
    phase: str = Field(min_length=1, max_length=40)
    error: str = Field(min_length=1, max_length=1000)


class MdtDebateCaseContext(CamelModel):
    """Shared case context supplied to 3B agents and the Moderator."""

    consultation_topic: str = Field(min_length=1, max_length=200)
    consultation_reason: str | None = Field(default=None, max_length=10000)
    chief_complaint: str | None = Field(default=None, max_length=10000)
    scheduled_at: datetime
    patient_context: PatientClinicalContext
    public_messages: list[MdtPublicMessageContext] = Field(
        default_factory=list
    )
    team: MdtTeamSnapshot
    doctor_return_reason: str | None = Field(default=None, max_length=2000)
    previous_moderator_summary: MdtModeratorSummary | None = None


class MdtDebateTargetSelectionInput(CamelModel):
    """Input for one agent to autonomously choose discussion targets."""

    agent_name: str = Field(min_length=1, max_length=100)
    specialty_id: str = Field(min_length=1, max_length=80)
    specialty_name: str = Field(min_length=1, max_length=100)
    round: int = Field(ge=1, le=3)
    case_context: MdtDebateCaseContext
    own_opinion: MdtSpecialistAnalysisOutput
    other_opinions: list[MdtSpecialistAnalysisOutput] = Field(
        default_factory=list
    )
    prior_interactions: list[MdtDebateInteraction] = Field(
        default_factory=list
    )


class MdtDiscussionResponseInput(CamelModel):
    """Input for a questioned agent to respond and assess the challenge."""

    agent_name: str = Field(min_length=1, max_length=100)
    specialty_id: str = Field(min_length=1, max_length=80)
    specialty_name: str = Field(min_length=1, max_length=100)
    round: int = Field(ge=1, le=3)
    case_context: MdtDebateCaseContext
    own_opinion: MdtSpecialistAnalysisOutput
    other_opinions: list[MdtSpecialistAnalysisOutput] = Field(
        default_factory=list
    )
    source_agent: str = Field(min_length=1, max_length=100)
    source_specialty: str = Field(min_length=1, max_length=100)
    source_opinion: MdtSpecialistAnalysisOutput
    question: str = Field(min_length=1, max_length=8000)
    rationale: str = Field(min_length=1, max_length=8000)
    prior_interactions: list[MdtDebateInteraction] = Field(
        default_factory=list
    )


class MdtOpinionRevisionInput(CamelModel):
    """Input for one agent to revise its own opinion after the debate."""

    agent_name: str = Field(min_length=1, max_length=100)
    specialty_id: str = Field(min_length=1, max_length=80)
    specialty_name: str = Field(min_length=1, max_length=100)
    case_context: MdtDebateCaseContext
    original_opinion: MdtSpecialistAnalysisOutput
    other_opinions: list[MdtSpecialistAnalysisOutput] = Field(
        default_factory=list
    )
    interactions: list[MdtDebateInteraction] = Field(default_factory=list)


class MdtModeratorInput(CamelModel):
    """Input for the independent Moderator after all team revisions."""

    case_context: MdtDebateCaseContext
    initial_opinions: list[MdtSpecialistAnalysisOutput] = Field(
        default_factory=list
    )
    revisions: list[MdtOpinionRevisionOutput] = Field(default_factory=list)
    interactions: list[MdtDebateInteraction] = Field(default_factory=list)


class MdtDebateSnapshot(CamelModel):
    """Structured 3B state stored beside the immutable 3A team/analysis."""

    status: MdtDebateStatus = MdtDebateStatus.pending
    round: int = Field(default=0, ge=0)
    max_rounds: int = Field(default=3, ge=1, le=3)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    team_version: int = Field(ge=1)
    interactions: list[MdtDebateInteraction] = Field(default_factory=list)
    agent_revisions: list[MdtOpinionRevisionOutput] = Field(
        default_factory=list
    )
    moderator_summary: MdtModeratorSummary | None = None
    failed_agents: list[MdtDebateFailure] = Field(default_factory=list)
    error_code: str | None = Field(default=None, max_length=100)
    error_summary: str | None = Field(default=None, max_length=2000)
    max_interactions_per_agent_per_round: int = Field(default=2, ge=1)
    max_llm_calls: int = Field(default=100, ge=1)
    llm_calls: int = Field(default=0, ge=0)
    termination_reason: str | None = Field(default=None, max_length=100)


class MdtIndependentAnalysisContent(CamelModel):
    """Stable mdt_stage_summary.content structure shared by 3A, 3B and 3C."""

    schema_version: int = Field(default=1, ge=1)
    kind: Literal["mdt_independent_analysis"] = "mdt_independent_analysis"
    stage: Literal["3A"] = "3A"
    round: int = Field(default=0, ge=0)
    team_version: int = Field(ge=1)
    created_at: datetime
    updated_at: datetime
    team: MdtTeamSnapshot
    analysis: MdtIndependentAnalysisSnapshot
    debate: MdtDebateSnapshot | None = None
    doctor_return_reason: str | None = Field(default=None, max_length=2000)
    returned_by: int | None = Field(default=None, ge=1)
    returned_at: datetime | None = None
    previous_moderator_summary: MdtModeratorSummary | None = None
