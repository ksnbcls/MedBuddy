"""Load skills and verify deterministic coverage against existing state."""

from __future__ import annotations

import json
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.ai.consultation.schemas import (
    ConsultationSkill,
    SkillTopic,
    TopicCompletionRule,
)
from app.ai.consultation.skill_registry import (
    SkillRegistry,
    is_topic_complete,
    missing_required_topics,
)
from app.schemas.consultation_state import (
    ConsultationState,
    PatientReportedInfo,
    SymptomInfo,
)


def _rich_chest_state() -> ConsultationState:
    return ConsultationState(
        patient_reported=PatientReportedInfo(
            chief_complaint="反复胸闷",
            symptoms=[
                SymptomInfo(
                    name="胸闷",
                    duration="2周",
                    severity="中等，活动后明显",
                    notes=(
                        "【频率】每天3到4次\n"
                        "【伴随症状】否认胸痛、呼吸困难、头晕\n"
                        "【诱因】活动后\n"
                        "【缓解因素】休息后"
                    ),
                )
            ],
            medical_history=["否认相关既往病史"],
        )
    )


def _topic(skill: ConsultationSkill, key: str) -> SkillTopic:
    return next(topic for topic in skill.topics if topic.key == key)


def _load_skill(registry: SkillRegistry, skill_id: str) -> ConsultationSkill:
    return registry.get(skill_id)


@contextmanager
def _skill_temp_dir() -> Iterator[Path]:
    base = Path(__file__).resolve().parent.parent / ".test-tmp"
    base.mkdir(parents=True, exist_ok=True)
    root = base / f"skills-{uuid4().hex}"
    root.mkdir()
    try:
        yield root
    finally:
        shutil.rmtree(root, ignore_errors=True)
        try:
            base.rmdir()
        except OSError:
            pass


def _write_skill(
    root: Path,
    *,
    skill_id: str,
    keywords: list[str],
    topic_key: str,
    topic_label: str,
) -> None:
    skill_dir = root / skill_id
    skill_dir.mkdir(parents=True)
    metadata = {
        "id": skill_id,
        "name": topic_label,
        "description": f"{topic_label}的测试 Skill",
        "keywords": keywords,
        "topics": [
            {
                "key": topic_key,
                "label": topic_label,
                "guidance": "确认相关情况。",
                "required": True,
                "completion": {"symptom_fields": ["duration"]},
            }
        ],
    }
    (skill_dir / "skill.json").write_text(
        json.dumps(metadata, ensure_ascii=False),
        encoding="utf-8",
    )
    (skill_dir / "guide.md").write_text(
        "根据缺失主题动态追问。",
        encoding="utf-8",
    )


def test_default_skills_load_with_required_chest_topics() -> None:
    registry = SkillRegistry()
    assert {skill.id for skill in registry.skills} == {
        "general",
        "chest_tightness",
    }

    chest = _load_skill(registry, "chest_tightness")
    assert {
        topic.key for topic in chest.topics
    } == {
        "onset_course",
        "frequency",
        "severity",
        "associated_symptoms",
        "triggers_relievers",
        "medical_history",
    }
    assert all(topic.required for topic in chest.topics)
    assert chest.guide_prompt.strip()


def test_skill_selection_uses_keywords_and_general_fallback() -> None:
    registry = SkillRegistry()

    assert registry.select("最近反复胸闷、气短").id == "chest_tightness"
    assert registry.select("我最近总是牙疼").id == "general"


def test_chest_topics_map_to_existing_state_fields() -> None:
    chest = SkillRegistry().get("chest_tightness")

    assert _topic(chest, "onset_course").completion.symptom_fields == [
        "duration"
    ]
    assert _topic(chest, "frequency").completion.note_tags == ["频率"]
    assert _topic(chest, "severity").completion.symptom_fields == [
        "severity"
    ]
    assert _topic(chest, "associated_symptoms").completion.note_tags == [
        "伴随症状"
    ]
    assert _topic(
        chest, "triggers_relievers"
    ).completion.note_tags == ["诱因", "缓解因素"]
    assert _topic(
        chest, "medical_history"
    ).completion.reported_list_fields == ["medical_history"]


def test_rich_state_completes_all_required_topics() -> None:
    chest = SkillRegistry().get("chest_tightness")
    state = _rich_chest_state()

    assert missing_required_topics(chest, state) == []
    assert all(is_topic_complete(topic, state) for topic in chest.topics)


def test_missing_or_unclear_evidence_stays_incomplete() -> None:
    chest = SkillRegistry().get("chest_tightness")
    state = ConsultationState(
        patient_reported=PatientReportedInfo(
            chief_complaint="胸闷",
            symptoms=[SymptomInfo(name="胸闷")],
        )
    )

    missing = {topic.key for topic in missing_required_topics(chest, state)}
    assert missing == {
        "onset_course",
        "frequency",
        "severity",
        "associated_symptoms",
        "triggers_relievers",
        "medical_history",
    }


def test_explicit_patient_denials_complete_mapped_topics() -> None:
    chest = SkillRegistry().get("chest_tightness")
    state = ConsultationState(
        patient_reported=PatientReportedInfo(
            symptoms=[
                SymptomInfo(
                    name="胸闷",
                    notes=(
                        "【伴随症状】否认胸痛、呼吸困难、头晕\n"
                        "【诱因】无明显诱因\n"
                        "【缓解因素】否认缓解因素"
                    ),
                )
            ],
            medical_history=["否认相关既往病史"],
        )
    )

    assert is_topic_complete(
        _topic(chest, "associated_symptoms"), state
    )
    assert is_topic_complete(
        _topic(chest, "triggers_relievers"), state
    )
    assert is_topic_complete(
        _topic(chest, "medical_history"), state
    )
    assert is_topic_complete(
        _topic(chest, "frequency"), state
    ) is False


def test_both_trigger_and_reliever_tags_are_required() -> None:
    chest = SkillRegistry().get("chest_tightness")
    topic = _topic(chest, "triggers_relievers")
    with_trigger = ConsultationState(
        patient_reported=PatientReportedInfo(
            symptoms=[
                SymptomInfo(name="胸闷", notes="【诱因】活动后")
            ]
        )
    )
    with_both = ConsultationState(
        patient_reported=PatientReportedInfo(
            symptoms=[
                SymptomInfo(
                    name="胸闷",
                    notes="【诱因】活动后\n【缓解因素】休息后",
                )
            ]
        )
    )

    assert is_topic_complete(topic, with_trigger) is False
    assert is_topic_complete(topic, with_both) is True


def test_empty_completion_rule_is_never_assumed_complete() -> None:
    topic = SkillTopic(
        key="unassessable",
        label="暂时无法判断的信息",
        guidance="需要额外结构化信息。",
        required=True,
        completion=TopicCompletionRule(),
    )
    state = _rich_chest_state()

    assert is_topic_complete(topic, state) is False


def test_registry_loads_extensible_custom_skill_directory() -> None:
    with _skill_temp_dir() as tmp_path:
        _write_skill(
            tmp_path,
            skill_id="general",
            keywords=[],
            topic_key="course",
            topic_label="通用病程",
        )
        _write_skill(
            tmp_path,
            skill_id="toothache",
            keywords=["牙痛"],
            topic_key="tooth_course",
            topic_label="牙痛病程",
        )

        registry = SkillRegistry(tmp_path)

        assert {skill.id for skill in registry.skills} == {
            "general",
            "toothache",
        }
        assert registry.select("这两天牙痛").id == "toothache"
        assert registry.select("最近乏力").id == "general"


def test_registry_requires_general_skill() -> None:
    with _skill_temp_dir() as tmp_path:
        _write_skill(
            tmp_path,
            skill_id="toothache",
            keywords=["牙痛"],
            topic_key="tooth_course",
            topic_label="牙痛病程",
        )

        with pytest.raises(ValueError, match="general"):
            SkillRegistry(tmp_path)


def test_registry_rejects_missing_guide_prompt() -> None:
    with _skill_temp_dir() as tmp_path:
        _write_skill(
            tmp_path,
            skill_id="general",
            keywords=[],
            topic_key="course",
            topic_label="通用病程",
        )
        (tmp_path / "general" / "guide.md").unlink()

        with pytest.raises(FileNotFoundError, match="guide.md"):
            SkillRegistry(tmp_path)


def test_skill_rejects_duplicate_topic_keys() -> None:
    topic = SkillTopic(
        key="course",
        label="病程",
        guidance="确认病程。",
        completion=TopicCompletionRule(symptom_fields=["duration"]),
    )

    with pytest.raises(ValidationError, match="unique"):
        ConsultationSkill(
            id="duplicate",
            name="重复",
            description="重复主题测试",
            topics=[topic, topic],
            guide_prompt="追问",
        )
