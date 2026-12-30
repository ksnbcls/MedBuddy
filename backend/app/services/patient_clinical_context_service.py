"""Load de-identified clinical background for the current patient."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.patient import Patient, PatientCase, PatientHealthProfile
from app.schemas.patient_clinical_context import (
    PatientCaseContext,
    PatientCaseFollowUpContext,
    PatientCaseMedicationContext,
    PatientClinicalContext,
    PatientDemographicsContext,
    PatientHealthProfileContext,
)

_MAX_RECENT_CASES = 5
_MAX_PROFILE_ITEMS = 20
_MAX_CASE_SYMPTOMS = 20
_MAX_CASE_MEDICATIONS = 8
_MAX_CASE_FOLLOW_UPS = 3

_GENDER_LABELS = {
    "male": "男",
    "female": "女",
    "unknown": "未知",
}
_VISIT_TYPE_LABELS = {
    "initial": "初诊",
    "follow_up": "复诊",
    "other": "其他",
}
_CASE_STATUS_LABELS = {
    "follow_up": "随访中",
    "pending_revisit": "待复诊",
    "closed": "已结案",
}


def _clean_text(value: Any, limit: int) -> str | None:
    if value is None:
        return None
    text = " ".join(str(value).split())
    if not text:
        return None
    return text[:limit]


def _clean_list(
    values: Any,
    *,
    limit: int,
    item_limit: int = 200,
) -> list[str]:
    if not isinstance(values, (list, tuple, set)):
        return []
    cleaned: list[str] = []
    for value in values:
        text = _clean_text(value, item_limit)
        if text and text not in cleaned:
            cleaned.append(text)
        if len(cleaned) >= limit:
            break
    return cleaned


def _clean_number(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _age_years(birth_date: date | None, today: date) -> int | None:
    if birth_date is None:
        return None
    age = (
        today.year
        - birth_date.year
        - ((today.month, today.day) < (birth_date.month, birth_date.day))
    )
    if age < 0 or age > 130:
        return None
    return age


def _visit_date(value: date | datetime) -> date:
    return value.date() if isinstance(value, datetime) else value


def _case_medications(
    values: Any,
) -> list[PatientCaseMedicationContext]:
    if not isinstance(values, list):
        return []
    medications: list[PatientCaseMedicationContext] = []
    seen: set[tuple[str, str | None, str | None]] = set()
    for item in values:
        if isinstance(item, dict):
            name = _clean_text(
                item.get("name")
                or item.get("drug")
                or item.get("medication"),
                200,
            )
            dosage = _clean_text(
                item.get("dosage") or item.get("dose"),
                100,
            )
            frequency = _clean_text(item.get("frequency"), 100)
        elif isinstance(item, str):
            name = _clean_text(item, 200)
            dosage = None
            frequency = None
        else:
            continue
        if not name:
            continue
        key = (name, dosage, frequency)
        if key in seen:
            continue
        seen.add(key)
        medications.append(
            PatientCaseMedicationContext(
                name=name,
                dosage=dosage,
                frequency=frequency,
            )
        )
        if len(medications) >= _MAX_CASE_MEDICATIONS:
            break
    return medications


def _case_follow_ups(values: Any) -> list[PatientCaseFollowUpContext]:
    if not isinstance(values, list):
        return []
    follow_ups: list[PatientCaseFollowUpContext] = []
    for item in values:
        if not isinstance(item, dict):
            continue
        follow_up_date = _clean_text(
            item.get("date") or item.get("followUpDate"),
            40,
        )
        note = _clean_text(
            item.get("note") or item.get("notes") or item.get("content"),
            300,
        )
        if not follow_up_date and not note:
            continue
        follow_ups.append(
            PatientCaseFollowUpContext(date=follow_up_date, note=note)
        )
        if len(follow_ups) >= _MAX_CASE_FOLLOW_UPS:
            break
    return follow_ups


def _case_context(case: PatientCase) -> PatientCaseContext:
    visit_type = case.visit_type
    status = case.status
    return PatientCaseContext(
        visit_date=_visit_date(case.visit_date),
        visit_type=_VISIT_TYPE_LABELS.get(visit_type, visit_type),
        status=_CASE_STATUS_LABELS.get(status, status),
        chief_complaint=_clean_text(case.chief_complaint, 300),
        symptoms=_clean_list(
            case.symptoms,
            limit=_MAX_CASE_SYMPTOMS,
            item_limit=120,
        ),
        diagnosis=_clean_text(case.diagnosis, 300),
        treatment=_clean_text(case.treatment, 600),
        medications=_case_medications(case.medications),
        follow_ups=_case_follow_ups(case.follow_ups),
        notes=_clean_text(case.notes, 600),
    )


def _health_profile_context(
    profile: PatientHealthProfile | None,
) -> PatientHealthProfileContext | None:
    if profile is None:
        return None
    return PatientHealthProfileContext(
        allergies=_clean_list(profile.allergies, limit=_MAX_PROFILE_ITEMS),
        chronic_diseases=_clean_list(
            profile.chronic_diseases,
            limit=_MAX_PROFILE_ITEMS,
        ),
        medical_history=_clean_list(
            profile.medical_history,
            limit=_MAX_PROFILE_ITEMS,
        ),
        surgeries=_clean_list(profile.surgeries, limit=_MAX_PROFILE_ITEMS),
    )


class PatientClinicalContextService:
    """Read-only loader for the patient's health profile and recent cases.

    Every query is scoped by the patient id taken from the authenticated
    patient/consultation. Account and contact fields are never selected into
    the prompt context.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def load(self, patient_id: int) -> PatientClinicalContext:
        patient = self._session.get(Patient, patient_id)
        demographics = PatientDemographicsContext()
        if patient is not None:
            demographics = PatientDemographicsContext(
                age_years=_age_years(patient.birth_date, date.today()),
                gender=_GENDER_LABELS.get(patient.gender, patient.gender),
                blood_type=(
                    patient.blood_type
                    if patient.blood_type in {"A", "B", "AB", "O"}
                    else None
                ),
                height_cm=_clean_number(patient.height_cm),
                weight_kg=_clean_number(patient.weight_kg),
            )

        profile = self._session.scalar(
            select(PatientHealthProfile).where(
                PatientHealthProfile.patient_id == patient_id
            )
        )
        cases = list(
            self._session.scalars(
                select(PatientCase)
                .where(PatientCase.patient_id == patient_id)
                .order_by(
                    PatientCase.visit_date.desc(),
                    PatientCase.id.desc(),
                )
                .limit(_MAX_RECENT_CASES)
            ).all()
        )
        return PatientClinicalContext(
            demographics=demographics,
            health_profile=_health_profile_context(profile),
            recent_cases=[_case_context(case) for case in cases],
        )
