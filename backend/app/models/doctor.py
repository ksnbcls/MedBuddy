"""ORM mapping for the existing doctor table (no DDL)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    FetchedValue,
    ForeignKey,
    Index,
    JSON,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import BIGINT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.account import Account


class Doctor(Base):
    __tablename__ = "doctor"
    __table_args__ = (
        UniqueConstraint("account_id", name="uk_doctor_account_id"),
        UniqueConstraint("doctor_no", name="uk_doctor_doctor_no"),
        Index("idx_doctor_phone", "phone"),
        Index("idx_doctor_real_name", "real_name"),
        Index("idx_doctor_status", "status"),
        CheckConstraint(
            "gender IN ('male', 'female', 'unknown')",
            name="chk_doctor_gender",
        ),
        CheckConstraint("status IN (0, 1)", name="chk_doctor_status"),
        CheckConstraint(
            "years_experience <= 80",
            name="chk_doctor_years_experience",
        ),
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), primary_key=True, autoincrement=True
    )
    account_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "account.id",
            name="fk_doctor_account",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=False,
    )
    doctor_no: Mapped[str] = mapped_column(String(32), nullable=False)
    real_name: Mapped[str] = mapped_column(String(64), nullable=False)
    gender: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'unknown'")
    )
    title: Mapped[str | None] = mapped_column(String(50), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    email: Mapped[str | None] = mapped_column(String(128), nullable=True)
    bio: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    specialties: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    years_experience: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("0")
    )
    status: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("1")
    )
    joined_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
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
