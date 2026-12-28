"""File-backed skill registry and deterministic topic-coverage checks."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from app.ai.consultation.schemas import (
    GENERAL_SKILL_ID,
    ConsultationSkill,
    SkillTopic,
)
from app.schemas.consultation_state import ConsultationState

DEFAULT_SKILLS_DIR = Path(__file__).resolve().parent / "skills"


class SkillRegistry:
    """Load immutable questioning rules from skill directories.

    The default registry keeps the original skill catalog and requires the
    general fallback. Specialty registries may load an independent catalog and
    disable that requirement; they then return ``None`` when no specialty
    keyword matches.
    """

    def __init__(
        self,
        skills_dir: Path | None = None,
        *,
        require_general: bool = True,
    ) -> None:
        self._skills_dir = skills_dir or DEFAULT_SKILLS_DIR
        self._require_general = require_general
        self._skills = self._load_skills()

    def _load_skills(self) -> dict[str, ConsultationSkill]:
        if not self._skills_dir.is_dir():
            raise FileNotFoundError(
                f"Skill directory does not exist: {self._skills_dir}"
            )

        skills: dict[str, ConsultationSkill] = {}
        for skill_dir in sorted(self._skills_dir.iterdir()):
            if not skill_dir.is_dir():
                continue

            metadata_path = skill_dir / "skill.json"
            prompt_path = skill_dir / "guide.md"
            if not metadata_path.is_file():
                raise FileNotFoundError(
                    f"Missing skill metadata: {metadata_path}"
                )
            if not prompt_path.is_file():
                raise FileNotFoundError(f"Missing skill prompt: {prompt_path}")

            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            if not isinstance(metadata, dict):
                raise ValueError(
                    f"Skill metadata must be a JSON object: {metadata_path}"
                )
            if metadata.get("id") != skill_dir.name:
                raise ValueError(
                    f"Skill id must match its directory name: {skill_dir}"
                )
            metadata["guide_prompt"] = prompt_path.read_text(encoding="utf-8")

            try:
                skill = ConsultationSkill.model_validate(metadata)
            except ValidationError as exc:
                raise ValueError(
                    f"Invalid skill definition: {metadata_path}"
                ) from exc

            if skill.id in skills:
                raise ValueError(f"Duplicate skill id: {skill.id}")
            skills[skill.id] = skill

        if self._require_general and GENERAL_SKILL_ID not in skills:
            raise ValueError(
                f"The fallback skill {GENERAL_SKILL_ID!r} must exist"
            )
        return skills

    @property
    def skills(self) -> tuple[ConsultationSkill, ...]:
        return tuple(self._skills.values())

    def get(self, skill_id: str) -> ConsultationSkill:
        try:
            return self._skills[skill_id]
        except KeyError as exc:
            raise KeyError(f"Unknown consultation skill: {skill_id}") from exc

    def select(self, chief_complaint: str) -> ConsultationSkill | None:
        """Select the most keyword-specific skill.

        The base registry falls back to ``general``. A specialty registry has no
        general fallback and returns ``None`` when no specialty matches.
        """

        normalized = chief_complaint.casefold()
        matches: list[tuple[int, str, ConsultationSkill]] = []
        for skill in self._skills.values():
            score = sum(
                1
                for keyword in skill.keywords
                if keyword.casefold() in normalized
            )
            if score:
                matches.append((score, skill.id, skill))

        if not matches:
            return self._skills.get(GENERAL_SKILL_ID)

        matches.sort(key=lambda item: (-item[0], item[1]))
        return matches[0][2]


def _note_marker(tag: str) -> str:
    return f"【{tag}】"


def is_topic_complete(topic: SkillTopic, state: ConsultationState) -> bool:
    """Return whether one topic has explicit evidence in the current state.

    Conditions are evaluated only from ``ConsultationState``. An empty rule is
    deliberately never complete, and a topic without explicit patient evidence
    stays incomplete. Narrative answers use the explicit ``【tag】`` markers in
    ``SymptomInfo.notes`` (or an explicit denial entry in a reported list).
    """

    rule = topic.completion
    symptoms = state.patient_reported.symptoms
    checks: list[bool] = []

    for field_name in rule.symptom_fields:
        checks.append(
            any(
                bool(getattr(symptom, field_name, None))
                for symptom in symptoms
            )
        )

    combined_notes = "\n".join(
        (symptom.notes or "") for symptom in symptoms
    )
    for tag in rule.note_tags:
        checks.append(_note_marker(tag) in combined_notes)

    for field_name in rule.reported_list_fields:
        values = getattr(state.patient_reported, field_name)
        checks.append(bool(values))

    return bool(checks) and all(checks)


def missing_required_topics(
    skill: ConsultationSkill,
    state: ConsultationState,
) -> list[SkillTopic]:
    """Return required topics that lack deterministic patient evidence."""

    return [
        topic
        for topic in skill.topics
        if topic.required and not is_topic_complete(topic, state)
    ]
