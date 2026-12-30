"""Schemas and deterministic coverage rules for the consultation flow."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field, field_validator, model_validator

from app.schemas.ai_consultation import ConsultationMessage
from app.schemas.base import CamelModel
from app.schemas.consultation_state import (
    ConsultationState,
    PatientReportedInfo,
    RedFlag,
)
from app.schemas.enums import MessageContentType, RiskLevel

GENERAL_SKILL_ID = "general"

_RISK_ORDER = {
    RiskLevel.low: 0,
    RiskLevel.moderate: 1,
    RiskLevel.high: 2,
    RiskLevel.emergency: 3,
}


class ConsultationEndReason(StrEnum):
    """Authoritative reason why the service suggests ending the consultation."""

    sufficient_information = "sufficient_information"
    emergency_risk = "emergency_risk"


class RuntimeConsultationMessage(ConsultationMessage):
    """In-memory message identified by a UUID rather than a database key.

    Task 3 does not persist messages. The inherited ``sequence_no`` is the
    ordering key inside the run; ``id`` is a runtime-only UUID and is not a
    MySQL primary key.
    """

    id: UUID = Field(default_factory=uuid4)


class TopicCompletionRule(CamelModel):
    """Declarative mapping from one skill topic to existing state data.

    All configured conditions must hold for the topic to be complete. An empty
    rule is intentionally never considered complete; information that cannot
    be assessed from the current state must not be treated as answered.
    """

    symptom_fields: list[Literal["duration", "severity"]] = Field(
        default_factory=list
    )
    note_tags: list[str] = Field(default_factory=list)
    reported_list_fields: list[
        Literal["medical_history", "allergies"]
    ] = Field(default_factory=list)

    @field_validator("note_tags")
    @classmethod
    def normalize_note_tags(cls, value: list[str]) -> list[str]:
        normalized = [tag.strip() for tag in value]
        if any(not tag for tag in normalized):
            raise ValueError("note tags must not be blank")
        if len(normalized) != len(set(normalized)):
            raise ValueError("note tags must be unique")
        return normalized


class SkillTopic(CamelModel):
    """One information topic required by a consultation skill."""

    key: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=80)
    label: str = Field(min_length=1, max_length=100)
    guidance: str = Field(min_length=1, max_length=1000)
    required: bool = True
    completion: TopicCompletionRule = Field(
        default_factory=TopicCompletionRule
    )


class ConsultationSkill(CamelModel):
    """Validated data-driven questioning rules for one chief complaint."""

    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=80)
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=1000)
    keywords: list[str] = Field(default_factory=list)
    topics: list[SkillTopic] = Field(min_length=1)
    red_flag_hints: list[str] = Field(default_factory=list)
    guide_prompt: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_topic_keys(self) -> "ConsultationSkill":
        keys = [topic.key for topic in self.topics]
        if len(keys) != len(set(keys)):
            raise ValueError("skill topic keys must be unique")
        return self


class IntakeAgentInput(CamelModel):
    patient_message: str = Field(min_length=1, max_length=2000)
    patient_content_type: MessageContentType = MessageContentType.text
    skill: ConsultationSkill


class IntakeAgentOutput(CamelModel):
    new_facts: PatientReportedInfo
    unclear_information: list[str] = Field(default_factory=list)


class RiskAgentInput(CamelModel):
    patient_message: str = Field(min_length=1, max_length=2000)
    patient_content_type: MessageContentType = MessageContentType.text
    skill: ConsultationSkill


class RiskAgentOutput(CamelModel):
    risk_level: RiskLevel
    red_flags: list[RedFlag] = Field(default_factory=list)
    urgent_advice: str | None = None

    @model_validator(mode="after")
    def validate_risk_consistency(self) -> "RiskAgentOutput":
        if self.urgent_advice is not None:
            self.urgent_advice = self.urgent_advice.strip() or None

        highest_red_flag = max(
            (_RISK_ORDER[flag.level] for flag in self.red_flags),
            default=-1,
        )
        if highest_red_flag > _RISK_ORDER[self.risk_level]:
            raise ValueError(
                "risk_level cannot be lower than the highest red-flag level"
            )
        if _RISK_ORDER[self.risk_level] >= _RISK_ORDER[RiskLevel.high]:
            if not self.urgent_advice:
                raise ValueError(
                    "high and emergency risk require urgent_advice"
                )
        return self


class GuideAgentInput(CamelModel):
    patient_message: str = Field(min_length=1, max_length=2000)
    patient_content_type: MessageContentType = MessageContentType.text
    skill: ConsultationSkill
    unclear_information: list[str] = Field(default_factory=list)
    risk_assessment: RiskAgentOutput
    missing_required_topics: list[SkillTopic]
    must_end: bool

    @model_validator(mode="after")
    def validate_completion_flag(self) -> "GuideAgentInput":
        if self.must_end and self.missing_required_topics:
            raise ValueError(
                "must_end requires that no required topics are missing"
            )
        if not self.must_end and not self.missing_required_topics:
            raise ValueError(
                "missing required topics require the consultation to continue"
            )
        return self


class GuideAgentOutput(CamelModel):
    reply: str = Field(min_length=1, max_length=4000)
    information_gaps: list[str] = Field(default_factory=list)
    next_topic_key: str | None = Field(default=None, max_length=80)
    should_suggest_end: bool
    end_reason: ConsultationEndReason | None = None

    @field_validator("reply")
    @classmethod
    def normalize_reply(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("reply must not be blank")
        return value

    @model_validator(mode="after")
    def validate_end_consistency(self) -> "GuideAgentOutput":
        if self.should_suggest_end:
            if self.end_reason is None:
                raise ValueError(
                    "end_reason is required when suggesting the end"
                )
            if self.next_topic_key is not None:
                raise ValueError(
                    "next_topic_key must be empty when suggesting the end"
                )
        else:
            if self.next_topic_key is None:
                raise ValueError(
                    "next_topic_key is required while the consultation continues"
                )
            if self.end_reason is not None:
                raise ValueError(
                    "end_reason must be empty while the consultation continues"
                )
        return self


class ConsultationTurnResult(CamelModel):
    """Internal result returned by the consultation flow service."""

    run_id: UUID
    consultation_id: int = Field(ge=1)
    skill_id: str = Field(min_length=1, max_length=80)
    reply: str = Field(min_length=1)
    state: ConsultationState
    next_topic_key: str | None = Field(default=None, max_length=80)
    information_gaps: list[str] = Field(default_factory=list)
    should_suggest_end: bool
    end_reason: ConsultationEndReason | None = None

    @model_validator(mode="after")
    def validate_end_consistency(self) -> "ConsultationTurnResult":
        if self.should_suggest_end:
            if self.end_reason is None:
                raise ValueError(
                    "end_reason is required when suggesting the end"
                )
            if self.next_topic_key is not None:
                raise ValueError(
                    "next_topic_key must be empty when suggesting the end"
                )
        else:
            if self.next_topic_key is None:
                raise ValueError(
                    "next_topic_key is required while the consultation continues"
                )
            if self.end_reason is not None:
                raise ValueError(
                    "end_reason must be empty while the consultation continues"
                )
        return self
