"""ORM models mapped to the existing MedBuddy tables.

The mapped set grows only as needed by the current development task. Referenced
tables that are not yet mapped remain represented through their foreign-key
metadata. Those metadata-only foreign keys use ``use_alter=True`` so ORM table
ordering does not require the out-of-scope tables; no table creation or
migration is performed here, and the real database constraints are unchanged.
"""

from app.models.account import Account
from app.models.consultation import AIConsultation, AIConsultationMessage
from app.models.patient import Patient, PatientCase, PatientHealthProfile
from app.models.report import MedicalReport

__all__ = [
    "Account",
    "AIConsultation",
    "AIConsultationMessage",
    "MedicalReport",
    "Patient",
    "PatientCase",
    "PatientHealthProfile",
]
