"""ORM mapping for the existing payment_order table (no DDL)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    Computed,
    DateTime,
    FetchedValue,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import BIGINT, DECIMAL, TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PaymentOrder(Base):
    __tablename__ = "payment_order"
    __table_args__ = (
        UniqueConstraint("order_no", name="uk_payment_order_no"),
        UniqueConstraint(
            "active_report_id",
            name="uk_payment_order_active_report",
        ),
        UniqueConstraint(
            "payment_trade_no",
            name="uk_payment_order_trade_no",
        ),
        UniqueConstraint(
            "active_mdt_consultation_id",
            name="uk_payment_order_active_mdt",
        ),
        Index("idx_payment_order_report_status", "report_id", "status"),
        Index(
            "idx_payment_order_mdt_status",
            "mdt_consultation_id",
            "status",
        ),
        Index("idx_payment_order_status_created", "status", "created_at"),
        Index("idx_payment_order_paid_at", "paid_at"),
        CheckConstraint("status IN (0, 1, 2, 3)", name="chk_payment_order_status"),
        CheckConstraint("amount > 0", name="chk_payment_order_amount"),
        CheckConstraint(
            "price_source IN (1, 2)",
            name="chk_payment_order_price_source",
        ),
        CheckConstraint(
            "(status = 0 AND paid_at IS NULL AND closed_at IS NULL "
            "AND refunded_at IS NULL) OR "
            "(status = 1 AND paid_at IS NOT NULL AND closed_at IS NULL "
            "AND refunded_at IS NULL) OR "
            "(status = 2 AND paid_at IS NULL AND closed_at IS NOT NULL "
            "AND refunded_at IS NULL) OR "
            "(status = 3 AND paid_at IS NOT NULL AND closed_at IS NULL "
            "AND refunded_at IS NOT NULL)",
            name="chk_payment_order_times",
        ),
        CheckConstraint(
            "paid_at IS NULL OR refunded_at IS NULL OR paid_at <= refunded_at",
            name="chk_payment_order_time_order",
        ),
        CheckConstraint(
            "(price_source = 1 AND report_id IS NOT NULL "
            "AND mdt_consultation_id IS NULL) OR "
            "(price_source = 2 AND report_id IS NULL "
            "AND mdt_consultation_id IS NOT NULL)",
            name="chk_payment_order_source_link",
        ),
    )

    id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), primary_key=True, autoincrement=True
    )
    order_no: Mapped[str] = mapped_column(String(40), nullable=False)
    report_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "medical_report.id",
            name="fk_payment_order_report",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=True,
    )
    mdt_consultation_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        ForeignKey(
            "mdt_consultation.id",
            name="fk_payment_order_mdt_consultation",
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
        nullable=True,
    )
    amount: Mapped[Decimal] = mapped_column(DECIMAL(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(
        CHAR(3), nullable=False, server_default=text("'CNY'")
    )
    status: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("0")
    )
    price_source: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False
    )
    payment_channel: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )
    payment_trade_no: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
        server_onupdate=FetchedValue(),
    )
    active_report_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        Computed(
            "CASE WHEN status IN (0, 1) THEN report_id ELSE NULL END",
            persisted=True,
        ),
        nullable=True,
    )
    active_mdt_consultation_id: Mapped[int | None] = mapped_column(
        BIGINT(unsigned=True),
        Computed(
            "CASE WHEN status IN (0, 1) AND mdt_consultation_id IS NOT NULL "
            "THEN mdt_consultation_id ELSE NULL END",
            persisted=True,
        ),
        nullable=True,
    )
