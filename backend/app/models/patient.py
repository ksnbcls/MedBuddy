"""ORM mappings for the existing patient-related tables (no DDL)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    FetchedValue,
    ForeignKey,
    Index,
    JSON,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import BIGINT, DECIMAL, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.account import Account


class Patient(Base):
    __tablename__ = "patient"
    __table_args__ = (
        UniqueConstraint("account_id", name="uk_patient_account_id"),
        UniqueConstraint("patient_no", name="uk_patient_patient_no"),
        Index("idx_patient_real_name", "real_name"),
        Index("idx_patient_phone", "phone"),
        CheckConstraint("gender IN ('male', 'female', 'unknown')", name="chk_patient_gender"),
        CheckConstraint(
            "blood_type IS NULL OR blood_type IN ('A', 'B', 'AB', 'O', 'unknown')",
            name="chk_patient_blood_type",
        ),
        CheckConstraint(
            "height_cm IS NULL OR (height_cm >= 30 AND height_cm <= 300)",
            name="chk_patient_height_cm",
        ),
        CheckConstraint(
            "weight_kg IS NULL OR (weight_kg >= 1 AND weight_kg <= 500)",
            name="chk_patient_weight_kg",
        ),
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), primary_key=True, autoincrement=True
    )
    account_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "account.id",
            name="fk_patient_account",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=False,
    )
    patient_no: Mapped[str] = mapped_column(String(32), nullable=False)
    real_name: Mapped[str] = mapped_column(String(64), nullable=False)
    gender: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'unknown'")
    )
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    blood_type: Mapped[str | None] = mapped_column(String(8), nullable=True)
    height_cm: Mapped[Decimal | None] = mapped_column(DECIMAL(5, 2), nullable=True)
    weight_kg: Mapped[Decimal | None] = mapped_column(DECIMAL(5, 2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
        server_onupdate=FetchedValue(),
    )

    account: Mapped[Account] = relationship("Account")
    health_profile: Mapped["PatientHealthProfile | None"] = relationship(
        "PatientHealthProfile",
        back_populates="patient",
        uselist=False,
    )
    cases: Mapped[list["PatientCase"]] = relationship(
        "PatientCase",
        back_populates="patient",
    )


class PatientHealthProfile(Base):
    __tablename__ = "patient_health_profile"
    __table_args__ = (
        UniqueConstraint("patient_id", name="uk_health_profile_patient_id"),
        CheckConstraint(
            "message_notification IN (0, 1)",
            name="chk_health_message_notification",
        ),
        CheckConstraint(
            "report_notification IN (0, 1)",
            name="chk_health_report_notification",
        ),
        CheckConstraint(
            "follow_up_notification IN (0, 1)",
            name="chk_health_follow_up_notification",
        ),
        CheckConstraint(
            "share_medical_records IN (0, 1)",
            name="chk_health_share_medical_records",
        ),
        CheckConstraint(
            "research_consent IN (0, 1)",
            name="chk_health_research_consent",
        ),
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), primary_key=True, autoincrement=True
    )
    patient_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "patient.id",
            name="fk_health_profile_patient",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=False,
    )
    allergies: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    chronic_diseases: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    medical_history: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    surgeries: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    emergency_contact_name: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    emergency_contact_relation: Mapped[str | None] = mapped_column(
        String(32), nullable=True
    )
    emergency_contact_phone: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )
    message_notification: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("1")
    )
    report_notification: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("1")
    )
    follow_up_notification: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("0")
    )
    share_medical_records: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("0")
    )
    research_consent: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("0")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
        server_onupdate=FetchedValue(),
    )

    patient: Mapped[Patient] = relationship("Patient", back_populates="health_profile")


class PatientCase(Base):
    __tablename__ = "patient_case"
    __table_args__ = (
        UniqueConstraint("case_no", name="uk_patient_case_case_no"),
        Index("idx_patient_case_patient_visit", "patient_id", "visit_date"),
        Index("idx_patient_case_department_id", "department_id"),
        Index("idx_patient_case_doctor_id", "doctor_id"),
        Index("idx_patient_case_status", "status"),
        CheckConstraint(
            "visit_type IN ('initial', 'follow_up', 'other')",
            name="chk_patient_case_visit_type",
        ),
        CheckConstraint(
            "status IN ('follow_up', 'pending_revisit', 'closed')",
            name="chk_patient_case_status",
        ),
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), primary_key=True, autoincrement=True
    )
    patient_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "patient.id",
            name="fk_patient_case_patient",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=False,
    )
    case_no: Mapped[str] = mapped_column(String(32), nullable=False)
    visit_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    department_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "department.id",
            name="fk_patient_case_department",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
            use_alter=True,
        ),
        nullable=True,
    )
    doctor_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "doctor.id",
            name="fk_patient_case_doctor",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
            use_alter=True,
        ),
        nullable=True,
    )
    visit_type: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'other'")
    )
    chief_complaint: Mapped[str | None] = mapped_column(Text, nullable=True)
    symptoms: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    diagnosis: Mapped[str | None] = mapped_column(String(500), nullable=True)
    treatment: Mapped[str | None] = mapped_column(Text, nullable=True)
    medications: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSON, nullable=True
    )
    follow_ups: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSON, nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default=text("'follow_up'")
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
        server_onupdate=FetchedValue(),
    )

    patient: Mapped[Patient] = relationship("Patient", back_populates="cases")
