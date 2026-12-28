"""Registry for specialty-agent questioning rules."""

from __future__ import annotations

from pathlib import Path

from app.ai.consultation.skill_registry import SkillRegistry

DEFAULT_SPECIALTIES_DIR = (
    Path(__file__).resolve().parent / "specialties"
)


class SpecialtyRegistry(SkillRegistry):
    """Load specialty definitions without requiring a general fallback.

    Specialty definitions use the same validated ConsultationSkill format as
    regular skills, but live in their own directory. A specialty registry has
    no general fallback: when no specialty keyword matches, ``select`` returns
    ``None`` so the main controller can fall back to the base skill registry.
    """

    def __init__(self, specialties_dir: Path | None = None) -> None:
        super().__init__(
            specialties_dir or DEFAULT_SPECIALTIES_DIR,
            require_general=False,
        )
        if not self.skills:
            raise ValueError(
                f"Specialty directory has no definitions: "
                f"{self._skills_dir}"
            )
