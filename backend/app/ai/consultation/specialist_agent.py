"""Specialty-specific Guide agents used after first-turn specialty routing."""

from __future__ import annotations

from app.ai.consultation.guide_agent import GuideAgent
from app.ai.consultation.specialty_registry import SpecialtyRegistry
from app.ai.context import RunContext
from app.ai.llm import LLMClient
from app.ai.protocol import AgentTask
from app.ai.consultation.schemas import GuideAgentInput, GuideAgentOutput


class SpecialistAgent(GuideAgent):
    """A Guide agent bound to exactly one specialty definition.

    The agent keeps the same validated Guide input/output contract and safety
    behavior as the generic GuideAgent. Its identity comes from the specialty
    id, and it refuses to handle a task whose Skill belongs to another
    specialty.
    """

    name = "specialist_agent"

    def __init__(self, llm_client: LLMClient, *, specialty_id: str) -> None:
        if not isinstance(specialty_id, str) or not specialty_id.strip():
            raise ValueError("specialty id must be a non-empty string")
        specialty_id = specialty_id.strip()
        super().__init__(llm_client)
        self.name = f"{specialty_id}_agent"
        self._specialty_id = specialty_id

    @property
    def specialty_id(self) -> str:
        return self._specialty_id

    def run(
        self,
        task: AgentTask[GuideAgentInput],
        context: RunContext,
    ) -> GuideAgentOutput:
        if task.payload.skill.id != self._specialty_id:
            raise ValueError(
                f"specialist agent {self.name!r} cannot handle skill "
                f"{task.payload.skill.id!r}"
            )
        return super().run(task, context)


class SpecialistAgentPool:
    """Build one reusable specialist agent instance per specialty."""

    def __init__(
        self,
        llm_client: LLMClient,
        specialty_registry: SpecialtyRegistry,
    ) -> None:
        self._agents = {
            skill.id: SpecialistAgent(
                llm_client,
                specialty_id=skill.id,
            )
            for skill in specialty_registry.skills
        }

    def get(self, skill_id: str) -> SpecialistAgent | None:
        return self._agents.get(skill_id)

    @property
    def agents(self) -> tuple[SpecialistAgent, ...]:
        return tuple(self._agents.values())
