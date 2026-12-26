"""SQLAlchemy declarative base.

The existing MySQL schema is owned by database/sql and database/migrations.
Application code must not call Base.metadata.create_all().
"""

from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for ORM models mapped to the existing medbuddy tables."""
