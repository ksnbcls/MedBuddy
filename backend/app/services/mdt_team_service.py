"""Deterministic MDT specialist team construction and snapshot persistence."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import and_, or_, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.doctor import Doctor
from app.models.mdt import MdtConsultationDoctor, MdtStageSummary
from app.schemas.mdt_collaboration import (
    MdtIndependentAnalysisContent,
    MdtIndependentAnalysisSnapshot,
    MdtIndependentAnalysisStatus,
    MdtTeamAgent,
    MdtTeamSnapshot,
    MdtTeamSourceDetail,
    MdtTeamSourceType,
    MdtTeamUnresolvedSpecialty,
)
from app.services.mdt_errors import (
    MdtConsultationStateError,
    MdtConsultationUnavailableError,
)

_INITIATOR_STATUSES = (1,)
_INVITED_ACTIVE_STATUSES = (1, 3, 4)
_NORMALIZE_PATTERN = re.compile(r"[\s\-_/·（）()、,，.。:：]+")
_STAGE_KIND = "mdt_independent_analysis"


@dataclass(frozen=True)
class _SpecialtyDefinition:
    specialty_id: str
    specialty_name: str
    aliases: tuple[str, ...]
    analysis_focus: str


_SPECIALTY_DEFINITIONS: tuple[_SpecialtyDefinition, ...] = (
    _SpecialtyDefinition(
        "general",
        "全科医学",
        ("全科", "全科医学", "全科医学科", "普通内科", "内科"),
        "从整体病情、共病和就医安全角度提出综合判断。",
    ),
    _SpecialtyDefinition(
        "cardiology",
        "心血管内科",
        (
            "心血管内科",
            "心内科",
            "心脏内科",
            "心血管",
            "冠心病",
            "高血压",
            "心律失常",
            "心力衰竭",
            "心肌病",
        ),
        "重点评估心血管疾病、胸痛、心律和心功能风险。",
    ),
    _SpecialtyDefinition(
        "respiratory",
        "呼吸内科",
        (
            "呼吸内科",
            "呼吸科",
            "呼吸",
            "哮喘",
            "慢阻肺",
            "慢性阻塞性肺疾病",
            "肺炎",
            "肺结节",
            "支气管炎",
        ),
        "重点评估呼吸系统疾病、氧合和感染风险。",
    ),
    _SpecialtyDefinition(
        "gastroenterology",
        "消化内科",
        (
            "消化内科",
            "消化科",
            "胃肠",
            "胃炎",
            "胃溃疡",
            "肝硬化",
            "肝炎",
            "肠炎",
            "胰腺炎",
        ),
        "重点评估消化系统疾病、营养和出血风险。",
    ),
    _SpecialtyDefinition(
        "endocrinology",
        "内分泌科",
        (
            "内分泌科",
            "内分泌",
            "糖尿病",
            "甲状腺",
            "骨质疏松",
            "垂体",
            "肾上腺",
        ),
        "重点评估内分泌代谢、血糖和激素相关风险。",
    ),
    _SpecialtyDefinition(
        "nephrology",
        "肾内科",
        ("肾内科", "肾病", "肾炎", "肾功能", "透析"),
        "重点评估肾功能、容量和肾脏相关风险。",
    ),
    _SpecialtyDefinition(
        "neurology",
        "神经内科",
        (
            "神经内科",
            "神经科",
            "脑梗",
            "脑卒中",
            "癫痫",
            "头痛",
            "帕金森",
            "认知障碍",
        ),
        "重点评估神经系统定位、卒中和神经功能风险。",
    ),
    _SpecialtyDefinition(
        "oncology",
        "肿瘤科",
        ("肿瘤科", "肿瘤", "癌症", "化疗", "靶向治疗"),
        "重点评估肿瘤疾病、治疗相关风险和随访需求。",
    ),
    _SpecialtyDefinition(
        "hematology",
        "血液科",
        ("血液科", "血液病", "贫血", "白血病", "淋巴瘤"),
        "重点评估血液系统疾病、出血和感染风险。",
    ),
    _SpecialtyDefinition(
        "rheumatology",
        "风湿免疫科",
        ("风湿免疫科", "风湿科", "类风湿", "红斑狼疮", "强直性脊柱炎"),
        "重点评估自身免疫和风湿性疾病。",
    ),
    _SpecialtyDefinition(
        "surgery",
        "普外科",
        ("普外科", "普通外科", "外科", "肝胆外科", "胃肠外科", "甲状腺外科", "乳腺外科"),
        "重点评估外科手术指征、围手术期和并发症风险。",
    ),
    _SpecialtyDefinition(
        "orthopedics",
        "骨科",
        ("骨科", "创伤骨科", "脊柱", "关节", "骨折"),
        "重点评估骨关节、创伤和活动功能风险。",
    ),
    _SpecialtyDefinition(
        "neurosurgery",
        "神经外科",
        ("神经外科", "脑外科"),
        "重点评估神经外科手术指征和神经系统风险。",
    ),
    _SpecialtyDefinition(
        "gynecology",
        "妇产科",
        ("妇产科", "妇科", "产科", "妇科肿瘤"),
        "重点评估妇产科疾病和妊娠相关风险。",
    ),
    _SpecialtyDefinition(
        "pediatrics",
        "儿科",
        ("儿科", "小儿科", "儿童"),
        "重点评估儿童生长发育、用药和风险特点。",
    ),
    _SpecialtyDefinition(
        "psychiatry",
        "精神心理科",
        ("精神科", "心理科", "精神心理", "精神心理科", "心理咨询", "抑郁", "焦虑"),
        "重点评估精神心理状态、用药和安全风险。",
    ),
    _SpecialtyDefinition(
        "dermatology",
        "皮肤科",
        ("皮肤科", "皮肤", "皮炎", "湿疹", "银屑病"),
        "重点评估皮肤损害、感染和系统性疾病线索。",
    ),
    _SpecialtyDefinition(
        "ophthalmology",
        "眼科",
        ("眼科", "眼底", "白内障", "青光眼", "视网膜"),
        "重点评估视功能、眼底和眼科急症风险。",
    ),
    _SpecialtyDefinition(
        "ent",
        "耳鼻喉科",
        ("耳鼻喉科", "耳鼻咽喉科", "耳鼻喉", "鼻窦炎", "中耳炎"),
        "重点评估耳鼻咽喉疾病和气道风险。",
    ),
    _SpecialtyDefinition(
        "urology",
        "泌尿外科",
        ("泌尿外科", "泌尿科", "泌尿系", "前列腺", "肾结石"),
        "重点评估泌尿系统疾病、梗阻和感染风险。",
    ),
    _SpecialtyDefinition(
        "pharmacy",
        "临床药学",
        ("临床药学", "药学", "药师", "用药", "药物", "用药安全"),
        "重点评估多重用药、相互作用、剂量和用药安全。",
    ),
    _SpecialtyDefinition(
        "radiology",
        "影像科",
        ("影像科", "放射科", "影像", "放射"),
        "重点评估影像检查选择、征象解释和随访建议。",
    ),
    _SpecialtyDefinition(
        "pathology",
        "病理科",
        ("病理科", "病理"),
        "重点评估病理诊断、取材和鉴别诊断需求。",
    ),
    _SpecialtyDefinition(
        "emergency",
        "急诊科",
        ("急诊科", "急诊"),
        "重点评估急危重症识别、时效和急诊处置。",
    ),
    _SpecialtyDefinition(
        "intensive_care",
        "重症医学科",
        ("重症医学科", "重症", "ICU"),
        "重点评估重症监测、器官支持和转归风险。",
    ),
    _SpecialtyDefinition(
        "rehabilitation",
        "康复医学科",
        ("康复医学科", "康复科", "康复"),
        "重点评估功能恢复、康复处方和长期管理。",
    ),
    _SpecialtyDefinition(
        "anesthesiology",
        "麻醉科",
        ("麻醉科", "麻醉"),
        "重点评估麻醉风险、围手术期管理和气道风险。",
    ),
    _SpecialtyDefinition(
        "infectious_disease",
        "感染科",
        ("感染科", "感染性疾病", "传染病"),
        "重点评估感染性疾病、抗菌治疗和隔离风险。",
    ),
)

_ALIAS_TO_DEFINITION: dict[str, _SpecialtyDefinition] = {}
for _definition in _SPECIALTY_DEFINITIONS:
    for _alias in _definition.aliases:
        _normalized = _NORMALIZE_PATTERN.sub("", _alias).casefold()
        if _normalized:
            if _normalized in _ALIAS_TO_DEFINITION:
                raise ValueError(
                    f"duplicate MDT specialty alias: {_alias!r}"
                )
            _ALIAS_TO_DEFINITION[_normalized] = _definition


def _normalize_specialty(value: str) -> str:
    return _NORMALIZE_PATTERN.sub("", value).casefold()


def resolve_specialty(value: str) -> _SpecialtyDefinition | None:
    """Resolve one exact normalized specialty alias without substring guessing."""

    normalized = _normalize_specialty(value)
    if not normalized:
        return None
    return _ALIAS_TO_DEFINITION.get(normalized)


class MdtTeamService:
    """Build the fixed team and persist/read its stage summary snapshot."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_or_create_team(self, consultation_id: int) -> MdtTeamSnapshot:
        existing = self.load_stage_content(consultation_id)
        if existing is not None:
            return existing[1].team

        team = self._build_team(consultation_id)
        now = datetime.now(UTC).replace(tzinfo=None)
        content = MdtIndependentAnalysisContent(
            team_version=team.team_version,
            created_at=now,
            updated_at=now,
            team=team,
            analysis=MdtIndependentAnalysisSnapshot(
                status=MdtIndependentAnalysisStatus.pending,
            ),
        )
        version = self._next_version(consultation_id)
        row = MdtStageSummary(
            consultation_id=consultation_id,
            version=version,
            status=0,
            content=content.model_dump(by_alias=True, mode="json"),
        )
        self._session.add(row)
        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            existing = self.load_stage_content(consultation_id)
            if existing is None:
                raise MdtConsultationStateError(
                    "MDT team snapshot could not be persisted"
                ) from exc
            return existing[1].team
        except SQLAlchemyError as exc:
            self._session.rollback()
            raise MdtConsultationUnavailableError(
                "MDT team persistence is unavailable"
            ) from exc
        return team

    def load_stage_content(
        self,
        consultation_id: int,
    ) -> tuple[MdtStageSummary, MdtIndependentAnalysisContent] | None:
        rows = self._session.scalars(
            select(MdtStageSummary)
            .where(MdtStageSummary.consultation_id == consultation_id)
            .order_by(MdtStageSummary.version.desc())
        ).all()
        for row in rows:
            raw = row.content
            if not isinstance(raw, dict):
                continue
            if raw.get("kind") != _STAGE_KIND:
                continue
            try:
                content = MdtIndependentAnalysisContent.model_validate(raw)
            except Exception as exc:
                raise MdtConsultationStateError(
                    "MDT 3A stage summary content is invalid"
                ) from exc
            return row, content
        return None

    def _next_version(self, consultation_id: int) -> int:
        versions = self._session.scalars(
            select(MdtStageSummary.version).where(
                MdtStageSummary.consultation_id == consultation_id
            )
        ).all()
        return (max(versions) + 1) if versions else 1

    def _build_team(self, consultation_id: int) -> MdtTeamSnapshot:
        now = datetime.now(UTC).replace(tzinfo=None)
        participants = self._session.execute(
            select(MdtConsultationDoctor, Doctor)
            .join(Doctor, Doctor.id == MdtConsultationDoctor.doctor_id)
            .where(
                MdtConsultationDoctor.consultation_id == consultation_id,
                or_(
                    and_(
                        MdtConsultationDoctor.role_type == 1,
                        MdtConsultationDoctor.participation_status.in_(
                            _INITIATOR_STATUSES
                        ),
                    ),
                    and_(
                        MdtConsultationDoctor.role_type == 2,
                        MdtConsultationDoctor.participation_status.in_(
                            _INVITED_ACTIVE_STATUSES
                        ),
                    ),
                ),
            )
            .order_by(
                MdtConsultationDoctor.role_type,
                MdtConsultationDoctor.id,
            )
        ).all()

        agents: dict[str, dict] = {}
        unresolved: list[MdtTeamUnresolvedSpecialty] = []
        for _, doctor in participants:
            resolved = self._resolve_doctor(doctor, unresolved)
            for definition, detail in resolved:
                slot = agents.setdefault(
                    definition.specialty_id,
                    {
                        "definition": definition,
                        "details": [],
                    },
                )
                if detail not in slot["details"]:
                    slot["details"].append(detail)

        team_agents: list[MdtTeamAgent] = []
        for specialty_id in sorted(agents):
            slot = agents[specialty_id]
            definition = slot["definition"]
            details: list[MdtTeamSourceDetail] = slot["details"]
            source_types = {detail.source_type for detail in details}
            if len(source_types) == 1:
                specialty_source = next(iter(source_types)).value
            else:
                specialty_source = "mixed"
            doctor_names = {
                detail.doctor_id: detail.doctor_name for detail in details
            }
            source_doctor_ids = sorted(doctor_names)
            team_agents.append(
                MdtTeamAgent(
                    agent_name=f"mdt_{specialty_id}_agent",
                    specialty_id=specialty_id,
                    specialty_name=definition.specialty_name,
                    source_doctor_ids=source_doctor_ids,
                    source_doctor_names=[
                        doctor_names[doctor_id]
                        for doctor_id in source_doctor_ids
                    ],
                    specialty_source=specialty_source,
                    source_details=details,
                    analysis_focus=definition.analysis_focus,
                )
            )

        return MdtTeamSnapshot(
            team_version=1,
            created_at=now,
            agents=team_agents,
            unresolved_specialties=unresolved,
        )

    def _resolve_doctor(
        self,
        doctor: Doctor,
        unresolved: list[MdtTeamUnresolvedSpecialty],
    ) -> list[tuple[_SpecialtyDefinition, MdtTeamSourceDetail]]:
        values: list[str] = []
        raw_specialties = doctor.specialties
        if isinstance(raw_specialties, str):
            if raw_specialties.strip():
                values = [raw_specialties]
        elif isinstance(raw_specialties, list):
            values = [
                value
                for value in raw_specialties
                if isinstance(value, str) and value.strip()
            ]
        elif raw_specialties is not None:
            unresolved.append(
                MdtTeamUnresolvedSpecialty(
                    doctor_id=doctor.id,
                    doctor_name=doctor.real_name,
                    source_type=MdtTeamSourceType.doctor_specialties,
                    source_value="",
                    reason="unsupported_specialties_format",
                )
            )

        resolved: list[tuple[_SpecialtyDefinition, MdtTeamSourceDetail]] = []
        if values:
            for value in values:
                definition = resolve_specialty(value)
                if definition is None:
                    unresolved.append(
                        MdtTeamUnresolvedSpecialty(
                            doctor_id=doctor.id,
                            doctor_name=doctor.real_name,
                            source_type=MdtTeamSourceType.doctor_specialties,
                            source_value=value.strip()[:200],
                            reason="unrecognized_specialty",
                        )
                    )
                    continue
                resolved.append(
                    (
                        definition,
                        MdtTeamSourceDetail(
                            doctor_id=doctor.id,
                            doctor_name=doctor.real_name,
                            source_type=MdtTeamSourceType.doctor_specialties,
                            source_value=value.strip()[:200],
                        ),
                    )
                )
            return resolved

        department_name = self._primary_department_name(doctor.id)
        if department_name:
            definition = resolve_specialty(department_name)
            if definition is None:
                unresolved.append(
                    MdtTeamUnresolvedSpecialty(
                        doctor_id=doctor.id,
                        doctor_name=doctor.real_name,
                        source_type=MdtTeamSourceType.primary_department,
                        source_value=department_name[:200],
                        reason="unrecognized_primary_department",
                    )
                )
            else:
                resolved.append(
                    (
                        definition,
                        MdtTeamSourceDetail(
                            doctor_id=doctor.id,
                            doctor_name=doctor.real_name,
                            source_type=MdtTeamSourceType.primary_department,
                            source_value=department_name[:200],
                        ),
                    )
                )
        else:
            unresolved.append(
                MdtTeamUnresolvedSpecialty(
                    doctor_id=doctor.id,
                    doctor_name=doctor.real_name,
                    source_type=MdtTeamSourceType.primary_department,
                    source_value="",
                    reason="missing_primary_department",
                )
            )
        return resolved

    def _primary_department_name(self, doctor_id: int) -> str | None:
        row = self._session.execute(
            text(
                "SELECT d.dept_name "
                "FROM doctor_affiliation AS a "
                "INNER JOIN department AS d "
                "  ON d.organization_id = a.organization_id "
                " AND d.id = a.department_id "
                "INNER JOIN organization AS o "
                "  ON o.id = a.organization_id "
                "WHERE a.doctor_id = :doctor_id "
                "  AND a.status = 1 "
                "  AND a.is_primary = 1 "
                "  AND d.status = 1 "
                "  AND o.status = 1 "
                "  AND (a.start_date IS NULL OR a.start_date <= CURDATE()) "
                "  AND (a.end_date IS NULL OR a.end_date >= CURDATE()) "
                "ORDER BY a.id "
                "LIMIT 1"
            ),
            {"doctor_id": doctor_id},
        ).scalar_one_or_none()
        if row is None:
            return None
        return str(row)
