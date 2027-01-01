"""ORM metadata and mapping validation against the medbuddy_test MySQL schema."""

from __future__ import annotations

from sqlalchemy import CheckConstraint
from sqlalchemy import inspect as sa_inspect
from sqlalchemy import inspect as db_inspect
from sqlalchemy.orm import configure_mappers

from app.db.base import Base
from app.models import (
    Account,
    AIConsultation,
    AIConsultationMessage,
    Doctor,
    MedicalReport,
    MdtConsultation,
    MdtConsultationDoctor,
    MdtConsultationMessage,
    MdtFinalOpinion,
    MdtStageSummary,
    Patient,
    PatientCase,
    PatientHealthProfile,
    PaymentOrder,
    ReportReviewTask,
)

MODELS = (
    Account,
    Doctor,
    Patient,
    PatientHealthProfile,
    PatientCase,
    AIConsultation,
    AIConsultationMessage,
    MedicalReport,
    ReportReviewTask,
    PaymentOrder,
    MdtConsultation,
    MdtConsultationDoctor,
    MdtConsultationMessage,
    MdtStageSummary,
    MdtFinalOpinion,
)
MAPPED_TABLES = {
    "account",
    "doctor",
    "patient",
    "patient_health_profile",
    "patient_case",
    "ai_consultation",
    "ai_consultation_message",
    "medical_report",
    "report_review_task",
    "payment_order",
    "mdt_consultation",
    "mdt_consultation_doctor",
    "mdt_consultation_message",
    "mdt_stage_summary",
    "mdt_final_opinion",
}


def test_expected_tables_are_mapped() -> None:
    configure_mappers()

    assert set(Base.metadata.tables) == MAPPED_TABLES


def test_orm_columns_match_database_columns(test_database_engine) -> None:
    inspector = db_inspect(test_database_engine)

    for model in MODELS:
        mapper = sa_inspect(model)
        db_columns = {
            column["name"]: column
            for column in inspector.get_columns(mapper.local_table.name)
        }
        orm_columns = {column.name: column for column in mapper.columns}

        assert set(orm_columns) == set(db_columns)
        assert [column.name for column in mapper.primary_key] == ["id"]
        for name, orm_column in orm_columns.items():
            database_column = db_columns[name]
            assert orm_column.nullable == database_column["nullable"]
            assert str(orm_column.type) == str(database_column["type"]).split(
                " COLLATE ", 1
            )[0]


def test_v003_runtime_columns_and_idempotency_key_match_database(
    test_database_engine,
) -> None:
    inspector = db_inspect(test_database_engine)
    consultation_db = {
        column["name"]: column
        for column in inspector.get_columns("ai_consultation")
    }
    message_db = {
        column["name"]: column
        for column in inspector.get_columns("ai_consultation_message")
    }
    consultation_orm = {
        column.name: column
        for column in sa_inspect(AIConsultation).columns
    }
    message_orm = {
        column.name: column
        for column in sa_inspect(AIConsultationMessage).columns
    }

    expected_consultation_columns = {
        "state_json": ("JSON", True),
        "skill_id": ("VARCHAR(80)", True),
        "risk_advice": ("TEXT", True),
    }
    for name, expected in expected_consultation_columns.items():
        expected_type, expected_nullable = expected
        assert str(consultation_orm[name].type) == expected_type
        assert consultation_orm[name].nullable is expected_nullable
        assert (
            str(consultation_db[name]["type"]).split(" COLLATE ", 1)[0]
            == expected_type
        )
        assert consultation_db[name]["nullable"] is expected_nullable

    assert str(message_orm["client_message_id"].type) == "VARCHAR(36)"
    assert message_orm["client_message_id"].nullable is True
    assert (
        str(message_db["client_message_id"]["type"]).split(" COLLATE ", 1)[0]
        == "VARCHAR(36)"
    )
    assert message_db["client_message_id"]["nullable"] is True

    message_uniques = {
        constraint["name"]: tuple(constraint["column_names"])
        for constraint in inspector.get_unique_constraints(
            "ai_consultation_message"
        )
    }
    assert message_uniques["uk_ai_message_client"] == (
        "consultation_id",
        "client_message_id",
    )
    assert any(
        constraint.name == "uk_ai_message_client"
        for constraint in AIConsultationMessage.__table__.constraints
        if constraint.__class__.__name__ == "UniqueConstraint"
    )


def test_orm_foreign_keys_match_database(test_database_engine) -> None:
    inspector = db_inspect(test_database_engine)

    for model in MODELS:
        table = model.__table__
        database_foreign_keys = {
            (
                foreign_key["name"],
                tuple(foreign_key["constrained_columns"]),
                foreign_key["referred_table"],
                tuple(foreign_key["referred_columns"]),
                foreign_key["options"].get("ondelete"),
                foreign_key["options"].get("onupdate"),
            )
            for foreign_key in inspector.get_foreign_keys(table.name)
        }
        orm_foreign_keys = set()
        for foreign_key in table.foreign_keys:
            target_table, target_column = foreign_key.target_fullname.split(".", 1)
            orm_foreign_keys.add(
                (
                    foreign_key.name,
                    (foreign_key.parent.name,),
                    target_table,
                    (target_column,),
                    foreign_key.ondelete,
                    foreign_key.onupdate,
                )
            )

        assert orm_foreign_keys == database_foreign_keys


def test_orm_unique_constraints_match_database(test_database_engine) -> None:
    inspector = db_inspect(test_database_engine)

    for model in MODELS:
        table = model.__table__
        database_uniques = {
            (constraint["name"], tuple(constraint["column_names"]))
            for constraint in inspector.get_unique_constraints(table.name)
        }
        orm_uniques = {
            (constraint.name, tuple(column.name for column in constraint.columns))
            for constraint in table.constraints
            if constraint.__class__.__name__ == "UniqueConstraint"
        }

        assert orm_uniques == database_uniques


def test_orm_check_constraints_match_database(test_database_engine) -> None:
    inspector = db_inspect(test_database_engine)

    for model in MODELS:
        table = model.__table__
        database_checks = {
            constraint["name"]
            for constraint in inspector.get_check_constraints(table.name)
        }
        orm_checks = {
            constraint.name
            for constraint in table.constraints
            if isinstance(constraint, CheckConstraint)
        }

        assert orm_checks == database_checks


def test_orm_non_unique_indexes_match_database(test_database_engine) -> None:
    inspector = db_inspect(test_database_engine)

    for model in MODELS:
        table = model.__table__
        database_indexes = {
            (index["name"], tuple(index["column_names"]))
            for index in inspector.get_indexes(table.name)
            if not index["unique"]
        }
        orm_indexes = {
            (index.name, tuple(column.name for column in index.columns))
            for index in table.indexes
            if not index.unique
        }

        assert orm_indexes == database_indexes


def test_relationships_are_configured() -> None:
    configure_mappers()

    patient_relationships = {
        relationship.key for relationship in sa_inspect(Patient).relationships
    }
    assert {"account", "health_profile", "cases"} <= patient_relationships

    report_relationships = {
        relationship.key for relationship in sa_inspect(MedicalReport).relationships
    }
    assert {"patient", "ai_consultation"} <= report_relationships

    mdt_consultation_relationships = {
        relationship.key
        for relationship in sa_inspect(MdtConsultation).relationships
    }
    assert {"patient", "doctors"} <= mdt_consultation_relationships

    mdt_doctor_relationships = {
        relationship.key
        for relationship in sa_inspect(MdtConsultationDoctor).relationships
    }
    assert {"consultation", "doctor"} <= mdt_doctor_relationships


def test_metadata_sorting_does_not_require_unmapped_reference_tables() -> None:
    configure_mappers()

    assert {table.name for table in Base.metadata.sorted_tables} == MAPPED_TABLES
