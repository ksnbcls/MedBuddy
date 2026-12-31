"""Read-only schema inspection tests for the medbuddy_test database."""

from __future__ import annotations

from sqlalchemy import inspect, text

EXPECTED_TABLES = {
    "account",
    "account_role",
    "ai_consultation",
    "ai_consultation_message",
    "attachment_upload_item",
    "attachment_upload_session",
    "audit_log",
    "department",
    "doctor",
    "doctor_affiliation",
    "doctor_patient_relation",
    "file_resource",
    "mdt_consultation",
    "mdt_consultation_doctor",
    "mdt_consultation_message",
    "mdt_final_opinion",
    "mdt_stage_summary",
    "medical_report",
    "message_notification",
    "organization",
    "patient",
    "patient_case",
    "patient_health_profile",
    "payment_order",
    "permission",
    "report_review_task",
    "role",
    "role_permission",
    "system_setting",
}

CORE_COLUMNS = {
    "account": {
        "id": ("BIGINT", False),
        "account_no": ("VARCHAR(32)", False),
        "username": ("VARCHAR(64)", False),
        "phone": ("VARCHAR(20)", True),
        "email": ("VARCHAR(128)", True),
        "password_hash": ("VARCHAR(255)", False),
        "display_name": ("VARCHAR(64)", False),
        "status": ("TINYINT", False),
        "last_login_at": ("DATETIME", True),
        "created_at": ("DATETIME", False),
        "updated_at": ("DATETIME", False),
    },
    "patient": {
        "id": ("BIGINT", False),
        "account_id": ("BIGINT", False),
        "patient_no": ("VARCHAR(32)", False),
        "real_name": ("VARCHAR(64)", False),
        "gender": ("VARCHAR(16)", False),
        "birth_date": ("DATE", True),
        "phone": ("VARCHAR(20)", True),
        "address": ("VARCHAR(255)", True),
        "blood_type": ("VARCHAR(8)", True),
        "height_cm": ("DECIMAL(5, 2)", True),
        "weight_kg": ("DECIMAL(5, 2)", True),
        "created_at": ("DATETIME", False),
        "updated_at": ("DATETIME", False),
    },
    "ai_consultation": {
        "id": ("BIGINT", False),
        "consultation_no": ("VARCHAR(32)", False),
        "patient_id": ("BIGINT", False),
        "title": ("VARCHAR(200)", False),
        "chief_complaint": ("TEXT", True),
        "state_json": ("JSON", True),
        "skill_id": ("VARCHAR(80)", True),
        "risk_advice": ("TEXT", True),
        "status": ("TINYINT", False),
        "started_at": ("DATETIME", False),
        "ended_at": ("DATETIME", True),
        "created_at": ("DATETIME", False),
        "updated_at": ("DATETIME", False),
    },
    "ai_consultation_message": {
        "id": ("BIGINT", False),
        "consultation_id": ("BIGINT", False),
        "sender_type": ("TINYINT", False),
        "agent_name": ("VARCHAR(100)", True),
        "content_type": ("TINYINT", False),
        "content": ("TEXT", True),
        "sequence_no": ("INTEGER", False),
        "client_message_id": ("VARCHAR(36)", True),
        "created_at": ("DATETIME", False),
    },
}

EXPECTED_FOREIGN_KEYS = {
    "patient": [
        (
            "fk_patient_account",
            ("account_id",),
            "account",
            ("id",),
            "RESTRICT",
            "RESTRICT",
        )
    ],
    "ai_consultation": [
        (
            "fk_ai_consultation_patient",
            ("patient_id",),
            "patient",
            ("id",),
            "RESTRICT",
            "RESTRICT",
        )
    ],
    "ai_consultation_message": [
        (
            "fk_ai_message_consultation",
            ("consultation_id",),
            "ai_consultation",
            ("id",),
            "RESTRICT",
            "RESTRICT",
        )
    ],
}

EXPECTED_UNIQUE_CONSTRAINTS = {
    "account": {
        ("uk_account_account_no", ("account_no",)),
        ("uk_account_username", ("username",)),
        ("uk_account_phone", ("phone",)),
        ("uk_account_email", ("email",)),
    },
    "patient": {
        ("uk_patient_account_id", ("account_id",)),
        ("uk_patient_patient_no", ("patient_no",)),
    },
    "ai_consultation": {
        ("uk_ai_consultation_no", ("consultation_no",)),
    },
    "ai_consultation_message": {
        (
            "uk_ai_message_consultation_sequence",
            ("consultation_id", "sequence_no"),
        ),
        (
            "uk_ai_message_client",
            ("consultation_id", "client_message_id"),
        ),
    },
}

EXPECTED_CHECK_CONSTRAINTS = {
    "account": set(),
    "patient": {
        "chk_patient_gender",
        "chk_patient_blood_type",
        "chk_patient_height_cm",
        "chk_patient_weight_kg",
    },
    "ai_consultation": {
        "chk_ai_consultation_status",
        "chk_ai_consultation_time",
    },
    "ai_consultation_message": {
        "chk_ai_message_sender_type",
        "chk_ai_message_content_type",
        "chk_ai_message_sequence_no",
    },
}

EXPECTED_INDEXES = {
    "account": {
        ("idx_account_status", ("status",)),
        ("idx_account_created_at", ("created_at",)),
    },
    "patient": {
        ("idx_patient_real_name", ("real_name",)),
        ("idx_patient_phone", ("phone",)),
    },
    "ai_consultation": {
        ("idx_ai_consultation_patient_started", ("patient_id", "started_at")),
        ("idx_ai_consultation_status", ("status",)),
    },
    "ai_consultation_message": {
        (
            "idx_ai_message_consultation_created",
            ("consultation_id", "created_at"),
        ),
    },
}


def test_select_one_works(test_database_engine) -> None:
    with test_database_engine.connect() as connection:
        assert connection.execute(text("SELECT 1")).scalar_one() == 1


def test_existing_database_has_expected_29_tables(
    test_database_engine,
) -> None:
    tables = set(inspect(test_database_engine).get_table_names())

    assert len(tables) == 29
    assert tables == EXPECTED_TABLES


def test_core_table_columns_and_types(test_database_engine) -> None:
    inspector = inspect(test_database_engine)

    for table_name, expected_columns in CORE_COLUMNS.items():
        actual_columns = inspector.get_columns(table_name)
        actual = {
            column["name"]: (
                str(column["type"]).split(" COLLATE ", 1)[0],
                column["nullable"],
            )
            for column in actual_columns
        }

        assert actual == expected_columns


def test_core_table_primary_keys(test_database_engine) -> None:
    inspector = inspect(test_database_engine)

    for table_name in CORE_COLUMNS:
        primary_key = inspector.get_pk_constraint(table_name)
        assert primary_key["constrained_columns"] == ["id"]


def test_core_table_foreign_keys(test_database_engine) -> None:
    inspector = inspect(test_database_engine)

    for table_name in CORE_COLUMNS:
        actual = {
            (
                foreign_key["name"],
                tuple(foreign_key["constrained_columns"]),
                foreign_key["referred_table"],
                tuple(foreign_key["referred_columns"]),
                foreign_key["options"].get("ondelete"),
                foreign_key["options"].get("onupdate"),
            )
            for foreign_key in inspector.get_foreign_keys(table_name)
        }
        expected = set(EXPECTED_FOREIGN_KEYS.get(table_name, []))

        assert actual == expected


def test_core_table_unique_constraints(test_database_engine) -> None:
    inspector = inspect(test_database_engine)

    for table_name in CORE_COLUMNS:
        actual = {
            (constraint["name"], tuple(constraint["column_names"]))
            for constraint in inspector.get_unique_constraints(table_name)
        }

        assert actual == EXPECTED_UNIQUE_CONSTRAINTS[table_name]


def test_core_table_check_constraints(test_database_engine) -> None:
    inspector = inspect(test_database_engine)

    for table_name in CORE_COLUMNS:
        actual = {
            constraint["name"] for constraint in inspector.get_check_constraints(table_name)
        }

        assert actual == EXPECTED_CHECK_CONSTRAINTS[table_name]


def test_core_table_non_unique_indexes(test_database_engine) -> None:
    inspector = inspect(test_database_engine)

    for table_name in CORE_COLUMNS:
        actual = {
            (index["name"], tuple(index["column_names"]))
            for index in inspector.get_indexes(table_name)
            if not index["unique"]
        }

        assert actual == EXPECTED_INDEXES[table_name]
