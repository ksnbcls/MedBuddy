"""ORM mapping for the existing medical_report table (no DDL)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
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
from sqlalchemy.dialects.mysql import BIGINT, INTEGER, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.consultation import AIConsultation
from app.models.patient import Patient


class MedicalReport(Base):
    __tablename__ = "medical_report"
    __table_args__ = (
        UniqueConstraint("report_no", name="uk_medical_report_no"),
        UniqueConstraint("ai_consultation_id", name="uk_medical_report_ai_source"),
        UniqueConstraint("mdt_consultation_id", name="uk_medical_report_mdt_source"),
        Index(
            "idx_medical_report_patient_status",
            "patient_id",
            "review_status",
            "published_at",
        ),
        Index(
            "idx_medical_report_reviewer_status",
            "reviewer_doctor_id",
            "review_status",
        ),
        Index(
            "idx_medical_report_type_status",
            "report_type",
            "review_status",
            "updated_at",
        ),
        Index(
            "idx_medical_report_preferred_reviewer",
            "preferred_reviewer_doctor_id",
        ),
        Index(
            "idx_medical_report_recommended_department",
            "recommended_department_id",
        ),
        CheckConstraint("report_type IN (1, 2)", name="chk_medical_report_type"),
        CheckConstraint(
            "("
            "(report_type = 1 AND ai_consultation_id IS NOT NULL "
            "AND mdt_consultation_id IS NULL) "
            "OR "
            "(report_type = 2 AND mdt_consultation_id IS NOT NULL "
            "AND ai_consultation_id IS NULL)"
            ")",
            name="chk_medical_report_source",
        ),
        CheckConstraint(
            "review_status IN (0, 1, 2, 3)",
            name="chk_medical_report_review_status",
        ),
        CheckConstraint(
            "("
            "(review_status = 0 AND review_started_at IS NULL "
            "AND reviewed_at IS NULL AND published_at IS NULL "
            "AND reviewer_comment IS NULL) "
            "OR "
            "(review_status = 1 AND reviewer_doctor_id IS NOT NULL "
            "AND review_started_at IS NOT NULL AND reviewed_at IS NOT NULL) "
            "OR "
            "(review_status = 2 AND reviewer_doctor_id IS NOT NULL "
            "AND review_started_at IS NOT NULL AND reviewed_at IS NOT NULL "
            "AND published_at IS NULL) "
            "OR "
            "(review_status = 3 AND reviewer_doctor_id IS NOT NULL "
            "AND review_started_at IS NOT NULL AND reviewed_at IS NULL "
            "AND published_at IS NULL)"
            ")",
            name="chk_medical_report_review_fields",
        ),
        CheckConstraint(
            "reviewed_at IS NULL OR ("
            "review_started_at IS NOT NULL AND review_started_at <= reviewed_at"
            ")",
            name="chk_medical_report_review_time",
        ),
        CheckConstraint("version >= 1", name="chk_medical_report_version"),
        CheckConstraint(
            "published_at IS NULL OR ("
            "review_status = 1 AND reviewed_at IS NOT NULL "
            "AND published_at >= reviewed_at"
            ")",
            name="chk_medical_report_publish_time",
        ),
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), primary_key=True, autoincrement=True
    )
    report_no: Mapped[str] = mapped_column(String(40), nullable=False)
    report_type: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False)
    patient_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "patient.id",
            name="fk_medical_report_patient",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=False,
    )
    reviewer_doctor_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "doctor.id",
            name="fk_medical_report_reviewer",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
            use_alter=True,
        ),
        nullable=True,
    )
    ai_consultation_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "ai_consultation.id",
            name="fk_medical_report_ai_consultation",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=True,
    )
    mdt_consultation_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "mdt_consultation.id",
            name="fk_medical_report_mdt_consultation",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
            use_alter=True,
        ),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    report_content: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    review_status: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("0")
    )
    reviewer_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_started_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    version: Mapped[int] = mapped_column(
        INTEGER(unsigned=True), nullable=False, server_default=text("1")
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
    preferred_reviewer_doctor_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "doctor.id",
            name="fk_medical_report_preferred_reviewer",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
            use_alter=True,
        ),
        nullable=True,
    )
    recommended_department_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "department.id",
            name="fk_medical_report_recommended_department",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
            use_alter=True,
        ),
        nullable=True,
    )

    patient: Mapped[Patient] = relationship("Patient")
    ai_consultation: Mapped[AIConsultation | None] = relationship("AIConsultation")
