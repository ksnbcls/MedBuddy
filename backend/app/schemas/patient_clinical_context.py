"""Read-only clinical background loaded from the patient's backend records.

The context is intentionally de-identified: it never carries account data,
contact details, emergency contacts, case numbers, or doctor identifiers.
It is prompt background, not a patient-reported fact for the current visit.
"""

from __future__ import annotations

from datetime import date

from pydantic import Field

from app.schemas.base import CamelModel


class PatientDemographicsContext(CamelModel):
    age_years: int | None = Field(default=None, ge=0, le=130)
    gender: str | None = Field(default=None, max_length=16)
    blood_type: str | None = Field(default=None, max_length=8)
    height_cm: float | None = Field(default=None, ge=30, le=300)
    weight_kg: float | None = Field(default=None, ge=1, le=500)


class PatientHealthProfileContext(CamelModel):
    allergies: list[str] = Field(default_factory=list)
    chronic_diseases: list[str] = Field(default_factory=list)
    medical_history: list[str] = Field(default_factory=list)
    surgeries: list[str] = Field(default_factory=list)


class PatientCaseMedicationContext(CamelModel):
    name: str = Field(min_length=1, max_length=200)
    dosage: str | None = Field(default=None, max_length=100)
    frequency: str | None = Field(default=None, max_length=100)


class PatientCaseFollowUpContext(CamelModel):
    date: str | None = Field(default=None, max_length=40)
    note: str | None = Field(default=None, max_length=300)


class PatientCaseContext(CamelModel):
    visit_date: date
    visit_type: str = Field(max_length=20)
    status: str = Field(max_length=20)
    chief_complaint: str | None = Field(default=None, max_length=300)
    symptoms: list[str] = Field(default_factory=list)
    diagnosis: str | None = Field(default=None, max_length=300)
    treatment: str | None = Field(default=None, max_length=600)
    medications: list[PatientCaseMedicationContext] = Field(default_factory=list)
    follow_ups: list[PatientCaseFollowUpContext] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=600)


class PatientClinicalContext(CamelModel):
    demographics: PatientDemographicsContext = Field(
        default_factory=PatientDemographicsContext
    )
    health_profile: PatientHealthProfileContext | None = None
    recent_cases: list[PatientCaseContext] = Field(default_factory=list)
