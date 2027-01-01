"""ORM mappings for the existing MDT consultation tables (no DDL)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Computed,
    DateTime,
    FetchedValue,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import BIGINT, DECIMAL, INTEGER, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.doctor import Doctor
from app.models.patient import Patient


class MdtConsultation(Base):
    __tablename__ = "mdt_consultation"
    __table_args__ = (
        UniqueConstraint("consultation_no", name="uk_mdt_consultation_no"),
        Index("idx_mdt_consultation_patient_status", "patient_id", "status"),
        Index("idx_mdt_consultation_status", "status"),
        Index("idx_mdt_consultation_scheduled_at", "scheduled_at"),
        Index("idx_mdt_consultation_archived_by", "archived_by"),
        CheckConstraint(
            "status IN (0, 1, 2, 3)",
            name="chk_mdt_consultation_status",
        ),
        CheckConstraint(
            "patient_participation IN (0, 1, 2, 3, 4, 5, 6)",
            name="chk_mdt_patient_participation",
        ),
        CheckConstraint(
            "stage BETWEEN 1 AND 5",
            name="chk_mdt_consultation_stage",
        ),
        CheckConstraint(
            "ended_at IS NULL OR "
            "(started_at IS NOT NULL AND ended_at >= started_at)",
            name="chk_mdt_consultation_time",
        ),
        CheckConstraint(
            "(archived_at IS NULL AND archived_by IS NULL "
            "AND archived_version IS NULL) OR "
            "(archived_at IS NOT NULL AND archived_by IS NOT NULL "
            "AND archived_version IS NOT NULL)",
            name="chk_mdt_consultation_archive_fields",
        ),
        CheckConstraint(
            "archived_at IS NULL OR "
            "(status = 2 AND stage = 5 AND archived_version >= 1)",
            name="chk_mdt_consultation_archive_state",
        ),
        CheckConstraint(
            "(fee_type = 0 AND fee_amount = 0) OR "
            "(fee_type = 1 AND fee_amount > 0)",
            name="chk_mdt_consultation_fee_type_amount",
        ),
        CheckConstraint(
            "(fee_confirmed_at IS NULL AND fee_confirmed_amount IS NULL) OR "
            "(fee_confirmed_at IS NOT NULL AND fee_confirmed_amount IS NOT NULL "
            "AND fee_confirmed_amount = fee_amount AND "
            "((fee_type = 0 AND fee_amount = 0 AND fee_confirmed_amount = 0) OR "
            "(fee_type = 1 AND fee_amount > 0 AND fee_confirmed_amount > 0)))",
            name="chk_mdt_consultation_fee_confirmed",
        ),
        CheckConstraint(
            "fee_revision >= 0",
            name="chk_mdt_consultation_fee_revision",
        ),
        CheckConstraint(
            "(patient_participation = 3 AND patient_decline_reason IS NOT NULL) OR "
            "(patient_participation <> 3 AND patient_decline_reason IS NULL)",
            name="chk_mdt_consultation_patient_decline",
        ),
        CheckConstraint(
            "collaboration_status IN (0, 1, 2, 3, 4, 5)",
            name="chk_mdt_consultation_collaboration_status",
        ),
        CheckConstraint(
            "ai_step BETWEEN 0 AND 6",
            name="chk_mdt_consultation_ai_step",
        ),
        CheckConstraint(
            "ai_round >= 0",
            name="chk_mdt_consultation_ai_round",
        ),
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), primary_key=True, autoincrement=True
    )
    consultation_no: Mapped[str] = mapped_column(String(32), nullable=False)
    patient_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "patient.id",
            name="fk_mdt_consultation_patient",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=False,
    )
    topic: Mapped[str] = mapped_column(String(200), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("0")
    )
    stage: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("1")
    )
    patient_participation: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("0")
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    archived_by: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "doctor.id",
            name="fk_mdt_consultation_archived_by",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=True,
    )
    archived_version: Mapped[int | None] = mapped_column(
        INTEGER(unsigned=True), nullable=True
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
    fee_type: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("0")
    )
    fee_amount: Mapped[Decimal] = mapped_column(
        DECIMAL(10, 2), nullable=False, server_default=text("0.00")
    )
    fee_confirmed_amount: Mapped[Decimal | None] = mapped_column(
        DECIMAL(10, 2), nullable=True
    )
    fee_confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    fee_revision: Mapped[int] = mapped_column(
        INTEGER(unsigned=True), nullable=False, server_default=text("0")
    )
    invite_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    chief_complaint: Mapped[str | None] = mapped_column(Text, nullable=True)
    patient_decline_reason: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )
    collaboration_status: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("0")
    )
    ai_step: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("0")
    )
    ai_round: Mapped[int] = mapped_column(
        INTEGER(unsigned=True), nullable=False, server_default=text("0")
    )

    patient: Mapped[Patient] = relationship("Patient")
    doctors: Mapped[list["MdtConsultationDoctor"]] = relationship(
        "MdtConsultationDoctor",
        back_populates="consultation",
    )


class MdtConsultationDoctor(Base):
    __tablename__ = "mdt_consultation_doctor"
    __table_args__ = (
        UniqueConstraint(
            "consultation_id",
            "doctor_id",
            name="uk_mdt_doctor_consultation_doctor",
        ),
        UniqueConstraint(
            "initiator_consultation_id",
            name="uk_mdt_doctor_initiator",
        ),
        Index("idx_mdt_doctor_participation", "doctor_id", "participation_status"),
        CheckConstraint(
            "role_type IN (1, 2)",
            name="chk_mdt_doctor_role_type",
        ),
        CheckConstraint(
            "participation_status IN (0, 1, 2, 3, 4, 5)",
            name="chk_mdt_doctor_participation",
        ),
        CheckConstraint(
            "(role_type = 1 AND participation_status IN (1, 3, 4, 5)) OR "
            "(role_type = 2 AND participation_status IN (0, 1, 2, 3, 4, 5))",
            name="chk_mdt_doctor_role_participation",
        ),
        CheckConstraint(
            "(participation_status = 2 AND decline_reason IS NOT NULL) OR "
            "(participation_status <> 2 AND decline_reason IS NULL)",
            name="chk_mdt_doctor_decline_reason",
        ),
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), primary_key=True, autoincrement=True
    )
    consultation_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "mdt_consultation.id",
            name="fk_mdt_doctor_consultation",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=False,
    )
    doctor_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "doctor.id",
            name="fk_mdt_doctor_doctor",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=False,
    )
    role_type: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("2")
    )
    participation_status: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("0")
    )
    invited_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    joined_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    initiator_consultation_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        Computed(
            "CASE WHEN role_type = 1 THEN consultation_id ELSE NULL END",
            persisted=True,
        ),
        nullable=True,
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
    decline_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)

    consultation: Mapped[MdtConsultation] = relationship(
        "MdtConsultation",
        back_populates="doctors",
    )
    doctor: Mapped[Doctor] = relationship("Doctor")


class MdtConsultationMessage(Base):
    __tablename__ = "mdt_consultation_message"
    __table_args__ = (
        UniqueConstraint(
            "consultation_id",
            "sequence_no",
            name="uk_mdt_message_consultation_sequence",
        ),
        Index(
            "idx_mdt_message_consultation_visibility",
            "consultation_id",
            "visibility_type",
            "review_status",
        ),
        Index("idx_mdt_message_doctor_id", "doctor_id"),
        Index("idx_mdt_message_patient_id", "patient_id"),
        CheckConstraint(
            "sender_type IN (1, 2, 3, 4, 5)",
            name="chk_mdt_message_sender_type",
        ),
        CheckConstraint(
            "message_category IN (1, 2)",
            name="chk_mdt_message_category",
        ),
        CheckConstraint(
            "visibility_type IN (1, 2)",
            name="chk_mdt_message_visibility",
        ),
        CheckConstraint(
            "review_status IN (0, 1, 2, 3)",
            name="chk_mdt_message_review_status",
        ),
        CheckConstraint(
            "content_type IN (1, 2, 3, 4)",
            name="chk_mdt_message_content_type",
        ),
        CheckConstraint(
            "sequence_no >= 1",
            name="chk_mdt_message_sequence_no",
        ),
        CheckConstraint(
            "(sender_type = 1 AND doctor_id IS NOT NULL AND patient_id IS NULL) OR "
            "(sender_type = 2 AND patient_id IS NOT NULL AND doctor_id IS NULL) OR "
            "(sender_type IN (3, 4, 5) AND doctor_id IS NULL AND patient_id IS NULL)",
            name="chk_mdt_message_sender_identity",
        ),
        CheckConstraint(
            "(sender_type IN (3, 4) AND agent_name IS NOT NULL "
            "AND TRIM(agent_name) <> '') OR "
            "(sender_type IN (1, 2, 5) AND agent_name IS NULL)",
            name="chk_mdt_message_agent_name",
        ),
        CheckConstraint(
            "message_category = 1 OR "
            "(message_category = 2 AND sender_type = 2 AND visibility_type = 1)",
            name="chk_mdt_message_patient_supplement",
        ),
        CheckConstraint(
            "sender_type <> 2 OR visibility_type = 1",
            name="chk_mdt_message_patient_visibility",
        ),
        CheckConstraint(
            "(sender_type = 5 AND content_type = 4) OR "
            "(sender_type <> 5 AND content_type <> 4)",
            name="chk_mdt_message_system_content",
        ),
        CheckConstraint(
            "(sender_type IN (3, 4) AND visibility_type = 2 "
            "AND review_status = 0) OR "
            "(sender_type IN (3, 4) AND visibility_type = 1 "
            "AND review_status IN (1, 2, 3)) OR "
            "(sender_type IN (1, 2, 5) AND review_status = 0)",
            name="chk_mdt_message_review_combination",
        ),
        CheckConstraint(
            "content_origin IN (1, 2, 3)",
            name="chk_mdt_message_content_origin",
        ),
        CheckConstraint(
            "(content_origin IN (2, 3) AND content_type = 1 "
            "AND raw_content IS NOT NULL "
            "AND CHAR_LENGTH(TRIM(raw_content)) > 0) OR "
            "(content_origin = 1 AND raw_content IS NULL)",
            name="chk_mdt_message_content_origin_raw",
        ),
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), primary_key=True, autoincrement=True
    )
    consultation_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "mdt_consultation.id",
            name="fk_mdt_message_consultation",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=False,
    )
    sender_type: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False
    )
    doctor_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "doctor.id",
            name="fk_mdt_message_doctor",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=True,
    )
    patient_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "patient.id",
            name="fk_mdt_message_patient",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=True,
    )
    agent_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    message_category: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("1")
    )
    visibility_type: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("1")
    )
    review_status: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("0")
    )
    content_type: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("1")
    )
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    sequence_no: Mapped[int] = mapped_column(
        INTEGER(unsigned=True), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )
    content_origin: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("1")
    )
    raw_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )


class MdtStageSummary(Base):
    __tablename__ = "mdt_stage_summary"
    __table_args__ = (
        UniqueConstraint(
            "consultation_id",
            "version",
            name="uk_mdt_stage_summary_consultation_version",
        ),
        Index("idx_mdt_stage_summary_confirmed_by", "confirmed_by"),
        CheckConstraint("version >= 1", name="chk_mdt_stage_summary_version"),
        CheckConstraint("status IN (0, 1)", name="chk_mdt_stage_summary_status"),
        CheckConstraint(
            "(status = 0 AND confirmed_by IS NULL AND confirmed_at IS NULL) OR "
            "(status = 1 AND confirmed_by IS NOT NULL AND confirmed_at IS NOT NULL)",
            name="chk_mdt_stage_summary_confirmed",
        ),
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), primary_key=True, autoincrement=True
    )
    consultation_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "mdt_consultation.id",
            name="fk_mdt_stage_summary_consultation",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=False,
    )
    version: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False)
    status: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("0")
    )
    content: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    confirmed_by: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "doctor.id",
            name="fk_mdt_stage_summary_confirmed_by",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=True,
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )


class MdtFinalOpinion(Base):
    __tablename__ = "mdt_final_opinion"
    __table_args__ = (
        UniqueConstraint(
            "consultation_id",
            "version",
            name="uk_mdt_final_opinion_consultation_version",
        ),
        Index("idx_mdt_final_opinion_reviewed_by", "reviewed_by"),
        Index("idx_mdt_final_opinion_confirmed_by", "confirmed_by"),
        CheckConstraint("version >= 1", name="chk_mdt_final_opinion_version"),
        CheckConstraint("status IN (0, 1, 2)", name="chk_mdt_final_opinion_status"),
        CheckConstraint(
            "(status = 0 AND review_content IS NULL AND reviewed_by IS NULL "
            "AND reviewed_at IS NULL AND confirmed_by IS NULL "
            "AND confirmed_at IS NULL) OR "
            "(status = 1 AND review_content IS NOT NULL AND reviewed_by IS NOT NULL "
            "AND reviewed_at IS NOT NULL AND confirmed_by IS NULL "
            "AND confirmed_at IS NULL) OR "
            "(status = 2 AND review_content IS NOT NULL AND reviewed_by IS NOT NULL "
            "AND reviewed_at IS NOT NULL AND confirmed_by IS NOT NULL "
            "AND confirmed_at IS NOT NULL)",
            name="chk_mdt_final_opinion_fields",
        ),
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), primary_key=True, autoincrement=True
    )
    consultation_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "mdt_consultation.id",
            name="fk_mdt_final_opinion_consultation",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=False,
    )
    version: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False)
    status: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("0")
    )
    content: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    review_content: Mapped[dict[str, Any] | None] = mapped_column(
        JSON, nullable=True
    )
    reviewed_by: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "doctor.id",
            name="fk_mdt_final_opinion_reviewed_by",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    confirmed_by: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "doctor.id",
            name="fk_mdt_final_opinion_confirmed_by",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=True,
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )
