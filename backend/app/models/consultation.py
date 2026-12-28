"""ORM mappings for the existing AI consultation tables (no DDL)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    FetchedValue,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import BIGINT, INTEGER, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.patient import Patient


class AIConsultation(Base):
    __tablename__ = "ai_consultation"
    __table_args__ = (
        UniqueConstraint("consultation_no", name="uk_ai_consultation_no"),
        Index("idx_ai_consultation_patient_started", "patient_id", "started_at"),
        Index("idx_ai_consultation_status", "status"),
        CheckConstraint("status IN (0, 1, 2)", name="chk_ai_consultation_status"),
        CheckConstraint(
            "ended_at IS NULL OR ended_at >= started_at",
            name="chk_ai_consultation_time",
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
            name="fk_ai_consultation_patient",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    chief_complaint: Mapped[str | None] = mapped_column(Text, nullable=True)
    state_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON, nullable=True
    )
    skill_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    risk_advice: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("0")
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
        server_onupdate=FetchedValue(),
    )

    patient: Mapped[Patient] = relationship("Patient")
    messages: Mapped[list["AIConsultationMessage"]] = relationship(
        "AIConsultationMessage",
        back_populates="consultation",
    )


class AIConsultationMessage(Base):
    __tablename__ = "ai_consultation_message"
    __table_args__ = (
        UniqueConstraint(
            "consultation_id",
            "sequence_no",
            name="uk_ai_message_consultation_sequence",
        ),
        UniqueConstraint(
            "consultation_id",
            "client_message_id",
            name="uk_ai_message_client",
        ),
        Index(
            "idx_ai_message_consultation_created",
            "consultation_id",
            "created_at",
        ),
        CheckConstraint(
            "sender_type IN (1, 2, 3, 4)",
            name="chk_ai_message_sender_type",
        ),
        CheckConstraint(
            "content_type IN (1, 2, 3)",
            name="chk_ai_message_content_type",
        ),
        CheckConstraint("sequence_no >= 1", name="chk_ai_message_sequence_no"),
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), primary_key=True, autoincrement=True
    )
    consultation_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "ai_consultation.id",
            name="fk_ai_message_consultation",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=False,
    )
    sender_type: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False)
    agent_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    content_type: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("1")
    )
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    sequence_no: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False)
    client_message_id: Mapped[str | None] = mapped_column(
        String(36), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )

    consultation: Mapped[AIConsultation] = relationship(
        "AIConsultation",
        back_populates="messages",
    )
