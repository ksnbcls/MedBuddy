"""Deterministic first-turn specialty routing for the fixed consultation flow."""

from __future__ import annotations

from app.ai.consultation.schemas import ConsultationSkill
from app.ai.consultation.skill_registry import SkillRegistry
from app.ai.consultation.specialty_registry import SpecialtyRegistry


class SpecialtyRouter:
    """Route complaints to a specialty first, then the base Skill catalog.

    Routing is intentionally deterministic: specialty keyword matching takes
    precedence, and no LLM call is added to the fixed main controller. The
    router also resolves a persisted ``skill_id`` so later turns reuse the
    first-turn specialty without rerouting.
    """

    def __init__(
        self,
        skill_registry: SkillRegistry,
        specialty_registry: SpecialtyRegistry,
    ) -> None:
        base_ids = {skill.id for skill in skill_registry.skills}
        specialty_ids = {skill.id for skill in specialty_registry.skills}
        overlap = base_ids & specialty_ids
        if overlap:
            raise ValueError(
                "Specialty ids must not overlap base skill ids: "
                f"{sorted(overlap)}"
            )
        self._skill_registry = skill_registry
        self._specialty_registry = specialty_registry

    def select(self, chief_complaint: str) -> ConsultationSkill:
        specialty = self._specialty_registry.select(chief_complaint)
        if specialty is not None:
            return specialty

        skill = self._skill_registry.select(chief_complaint)
        if skill is None:
            raise KeyError(
                "No consultation skill is configured for this complaint"
            )
        return skill

    def get(self, skill_id: str) -> ConsultationSkill:
        try:
            return self._specialty_registry.get(skill_id)
        except KeyError:
            pass
        try:
            return self._skill_registry.get(skill_id)
        except KeyError:
            pass
        raise KeyError(f"Unknown consultation skill: {skill_id}")
