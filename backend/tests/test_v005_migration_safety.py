"""V005 migration guard, state, and forward-recovery tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from task5_support import TEST_DATABASE_NAME

MIGRATIONS = Path(__file__).resolve().parents[2] / "database" / "migrations"


def _script(name: str) -> str:
    return (MIGRATIONS / name).read_text(encoding="utf-8")


def _split_plain(sql: str) -> list[str]:
    return [part.strip() for part in sql.split(";") if part.strip()]


def _split_delimiter(sql: str) -> list[str]:
    statements: list[str] = []
    delimiter = ";"
    buffer: list[str] = []
    for line in sql.splitlines():
        stripped = line.strip()
        if stripped.upper().startswith("DELIMITER "):
            delimiter = stripped.split(None, 1)[1]
            continue
        buffer.append(line)
        if stripped.endswith(delimiter):
            statement = "\n".join(buffer).strip()
            if statement:
                if statement.endswith(delimiter):
                    statement = statement[: -len(delimiter)].rstrip()
                statements.append(statement)
            buffer = []
    tail = "\n".join(buffer).strip()
    if tail:
        statements.append(tail)
    return statements


def _is_comment_only(statement: str) -> bool:
    return not any(
        line.strip() and not line.strip().startswith("--")
        for line in statement.splitlines()
    )


def _execute_script(
    engine,
    name: str,
    *,
    uses_delimiter: bool = False,
    expected_database: str = TEST_DATABASE_NAME,
) -> list[dict]:
    sql = _script(name)
    statements = (
        _split_delimiter(sql) if uses_delimiter else _split_plain(sql)
    )
    rows: list[dict] = []
    with engine.connect() as connection:
        connection = connection.execution_options(isolation_level="AUTOCOMMIT")
        actual = connection.execute(text("SELECT DATABASE()")).scalar_one()
        assert actual == TEST_DATABASE_NAME
        connection.execute(
            text(f"SET @v005_expected_database = '{expected_database}'")
        )
        for statement in statements:
            if _is_comment_only(statement):
                continue
            result = connection.execute(text(statement))
            if result.returns_rows:
                columns = list(result.keys())
                rows.extend(dict(zip(columns, row)) for row in result.all())
    return rows


def _state(engine) -> tuple[dict, dict[str, str]]:
    rows = _execute_script(engine, "V005_state.sql")
    summary = next(row for row in rows if "migration_state" in row)
    phases = {
        row["phase"]: row["status"]
        for row in rows
        if "phase" in row and "status" in row
    }
    return summary, phases


def _verify_failures(engine) -> list[dict]:
    rows = _execute_script(engine, "V005_verify.sql")
    return [
        row
        for row in rows
        if "result" in row and row["result"] != "PASS"
    ]


def _scalar(engine, sql: str, **parameters):
    with engine.connect() as connection:
        connection = connection.execution_options(isolation_level="AUTOCOMMIT")
        assert connection.execute(text("SELECT DATABASE()")).scalar_one() == TEST_DATABASE_NAME
        return connection.execute(text(sql), parameters).scalar_one()


def _execute_ddl(engine, statements: list[str]) -> None:
    with engine.connect() as connection:
        connection = connection.execution_options(isolation_level="AUTOCOMMIT")
        assert connection.execute(text("SELECT DATABASE()")).scalar_one() == TEST_DATABASE_NAME
        for statement in statements:
            connection.execute(text(statement))


def _reset_v005_new_objects_and_recover(engine) -> None:
    """Return the test schema to the complete V005 state."""

    with engine.connect() as connection:
        connection = connection.execution_options(isolation_level="AUTOCOMMIT")
        assert connection.execute(text("SELECT DATABASE()")).scalar_one() == TEST_DATABASE_NAME

        if connection.execute(
            text(
                "SELECT COUNT(*) FROM information_schema.table_constraints "
                "WHERE table_schema = DATABASE() "
                "AND table_name = 'payment_order' "
                "AND constraint_name = 'chk_payment_order_source_link'"
            )
        ).scalar_one():
            connection.execute(
                text(
                    "ALTER TABLE `payment_order` "
                    "DROP CHECK `chk_payment_order_source_link`"
                )
            )
        if connection.execute(
            text(
                "SELECT COUNT(*) FROM information_schema.table_constraints "
                "WHERE table_schema = DATABASE() "
                "AND table_name = 'payment_order' "
                "AND constraint_name = 'fk_payment_order_mdt_consultation' "
                "AND constraint_type = 'FOREIGN KEY'"
            )
        ).scalar_one():
            connection.execute(
                text(
                    "ALTER TABLE `payment_order` "
                    "DROP FOREIGN KEY `fk_payment_order_mdt_consultation`"
                )
            )
        for index_name in (
            "uk_payment_order_active_mdt",
            "idx_payment_order_mdt_status",
        ):
            if connection.execute(
                text(
                    "SELECT COUNT(*) FROM information_schema.statistics "
                    "WHERE table_schema = DATABASE() "
                    "AND table_name = 'payment_order' "
                    "AND index_name = :index_name"
                ),
                {"index_name": index_name},
            ).scalar_one():
                connection.execute(
                    text(
                        f"ALTER TABLE `payment_order` DROP INDEX `{index_name}`"
                    )
                )
        if connection.execute(
            text(
                "SELECT COUNT(*) FROM information_schema.columns "
                "WHERE table_schema = DATABASE() "
                "AND table_name = 'payment_order' "
                "AND column_name = 'active_mdt_consultation_id'"
            )
        ).scalar_one():
            connection.execute(
                text(
                    "ALTER TABLE `payment_order` "
                    "DROP COLUMN `active_mdt_consultation_id`"
                )
            )

    _execute_script(engine, "V005_recover.sql", uses_delimiter=True)
    summary, _ = _state(engine)
    assert summary["migration_state"] == "COMPLETE_V005"


def _expect_recovery_abort(engine) -> None:
    with pytest.raises(SQLAlchemyError):
        _execute_script(engine, "V005_recover.sql", uses_delimiter=True)


def test_v005_state_and_verify_reports_complete_test_schema(
    test_database_engine,
) -> None:
    summary, phases = _state(test_database_engine)

    assert summary["migration_state"] == "COMPLETE_V005"
    assert set(phases) == {
        "phase_1_columns",
        "phase_2_backfill",
        "phase_3_generated_column",
        "phase_4_indexes",
        "phase_5_foreign_key",
        "phase_6_check",
        "phase_7_data_integrity",
    }
    assert set(phases.values()) == {"PASS"}
    assert _verify_failures(test_database_engine) == []


def test_v005_recovery_is_idempotent_on_complete_test_schema(
    test_database_engine,
) -> None:
    recovery_rows = _execute_script(
        test_database_engine,
        "V005_recover.sql",
        uses_delimiter=True,
    )
    assert any("completed" in str(row.get("status", "")) for row in recovery_rows)

    summary, _ = _state(test_database_engine)
    assert summary["migration_state"] == "COMPLETE_V005"
    assert _verify_failures(test_database_engine) == []


def test_v005_partial_state_is_detected_and_recovered(test_database_engine) -> None:
    summary, _ = _state(test_database_engine)
    if summary["migration_state"] != "COMPLETE_V005":
        pytest.skip("test database is not in the complete V005 state")

    with test_database_engine.connect() as connection:
        connection = connection.execution_options(isolation_level="AUTOCOMMIT")
        assert connection.execute(text("SELECT DATABASE()")).scalar_one() == TEST_DATABASE_NAME
        payment_rows = connection.execute(
            text("SELECT COUNT(*) FROM payment_order")
        ).scalar_one()
        if payment_rows:
            pytest.skip("partial-state simulation requires empty payment_order")

    try:
        with test_database_engine.connect() as connection:
            connection = connection.execution_options(
                isolation_level="AUTOCOMMIT"
            )
            connection.execute(
                text(
                    "ALTER TABLE `payment_order` "
                    "DROP CHECK `chk_payment_order_source_link`"
                )
            )
            connection.execute(
                text(
                    "ALTER TABLE `payment_order` "
                    "DROP FOREIGN KEY `fk_payment_order_mdt_consultation`"
                )
            )
            connection.execute(
                text(
                    "ALTER TABLE `payment_order` "
                    "DROP INDEX `uk_payment_order_active_mdt`"
                )
            )
            connection.execute(
                text(
                    "ALTER TABLE `payment_order` "
                    "DROP INDEX `idx_payment_order_mdt_status`"
                )
            )
            connection.execute(
                text(
                    "ALTER TABLE `payment_order` "
                    "DROP COLUMN `active_mdt_consultation_id`"
                )
            )

        summary, phases = _state(test_database_engine)
        assert summary["migration_state"] == "PARTIAL_V005"
        for phase in (
            "phase_3_generated_column",
            "phase_4_indexes",
            "phase_5_foreign_key",
            "phase_6_check",
        ):
            assert phases[phase] == "PENDING"

        _execute_script(
            test_database_engine,
            "V005_recover.sql",
            uses_delimiter=True,
        )
        summary, _ = _state(test_database_engine)
        assert summary["migration_state"] == "COMPLETE_V005"
        assert _verify_failures(test_database_engine) == []
    finally:
        summary, _ = _state(test_database_engine)
        if summary["migration_state"] != "COMPLETE_V005":
            _execute_script(
                test_database_engine,
                "V005_recover.sql",
                uses_delimiter=True,
            )


def test_v005_database_guard_rejects_other_expected_database(
    test_database_engine,
) -> None:
    rows = _execute_script(
        test_database_engine,
        "V005_state.sql",
        expected_database="wrong_database",
    )
    guard = next(
        row
        for row in rows
        if row.get("check_item") == "database_target"
    )
    assert guard["result"] == "FAIL"

    with pytest.raises(SQLAlchemyError):
        _execute_script(
            test_database_engine,
            "V005_recover.sql",
            uses_delimiter=True,
            expected_database="wrong_database",
        )

    summary, _ = _state(test_database_engine)
    assert summary["migration_state"] == "COMPLETE_V005"


def test_v005_definition_mismatches_are_detected_and_recovery_aborts(
    test_database_engine,
) -> None:
    summary, _ = _state(test_database_engine)
    if summary["migration_state"] != "COMPLETE_V005":
        pytest.skip("test database is not in the complete V005 state")
    if _scalar(test_database_engine, "SELECT COUNT(*) FROM payment_order"):
        pytest.skip("definition-mismatch simulation requires empty payment_order")

    engine = test_database_engine
    try:
        # Same name but not unique.
        _execute_ddl(
            engine,
            [
                "ALTER TABLE `payment_order` "
                "DROP INDEX `uk_payment_order_active_mdt`",
                "ALTER TABLE `payment_order` "
                "ADD INDEX `uk_payment_order_active_mdt` "
                "(`active_mdt_consultation_id`)",
            ],
        )
        summary, phases = _state(engine)
        assert summary["migration_state"] == "DEFINITION_ERROR_V005"
        assert int(summary["definition_error"]) == 1
        assert phases["phase_4_indexes"] == "FAIL"
        _expect_recovery_abort(engine)
        assert _scalar(
            engine,
            "SELECT COUNT(*) FROM information_schema.statistics "
            "WHERE table_schema = DATABASE() "
            "AND table_name = 'payment_order' "
            "AND index_name = 'uk_payment_order_active_mdt' "
            "AND non_unique = 1",
        ) == 1
        _reset_v005_new_objects_and_recover(engine)

        # Same name but a normal column instead of a generated column.
        _execute_ddl(
            engine,
            [
                "ALTER TABLE `payment_order` "
                "DROP INDEX `uk_payment_order_active_mdt`",
                "ALTER TABLE `payment_order` "
                "DROP COLUMN `active_mdt_consultation_id`",
                "ALTER TABLE `payment_order` "
                "ADD COLUMN `active_mdt_consultation_id` BIGINT UNSIGNED NULL",
            ],
        )
        summary, phases = _state(engine)
        assert summary["migration_state"] == "DEFINITION_ERROR_V005"
        assert int(summary["definition_error"]) == 1
        assert phases["phase_3_generated_column"] == "FAIL"
        _expect_recovery_abort(engine)
        assert _scalar(
            engine,
            "SELECT COUNT(*) FROM information_schema.columns "
            "WHERE table_schema = DATABASE() "
            "AND table_name = 'payment_order' "
            "AND column_name = 'active_mdt_consultation_id' "
            "AND extra <> 'STORED GENERATED'",
        ) == 1
        _reset_v005_new_objects_and_recover(engine)

        # Same name but a foreign key to the wrong table.
        _execute_ddl(
            engine,
            [
                "ALTER TABLE `payment_order` "
                "DROP FOREIGN KEY `fk_payment_order_mdt_consultation`",
                "ALTER TABLE `payment_order` "
                "ADD CONSTRAINT `fk_payment_order_mdt_consultation` "
                "FOREIGN KEY (`mdt_consultation_id`) "
                "REFERENCES `medical_report` (`id`) "
                "ON DELETE RESTRICT ON UPDATE RESTRICT",
            ],
        )
        summary, phases = _state(engine)
        assert summary["migration_state"] == "DEFINITION_ERROR_V005"
        assert int(summary["definition_error"]) == 1
        assert phases["phase_5_foreign_key"] == "FAIL"
        _expect_recovery_abort(engine)
        assert _scalar(
            engine,
            "SELECT COUNT(*) FROM information_schema.key_column_usage AS k "
            "INNER JOIN information_schema.referential_constraints AS r "
            "  ON r.constraint_schema = k.constraint_schema "
            " AND r.constraint_name = k.constraint_name "
            " AND r.table_name = k.table_name "
            "WHERE k.table_schema = DATABASE() "
            "AND k.table_name = 'payment_order' "
            "AND k.constraint_name = 'fk_payment_order_mdt_consultation' "
            "AND k.referenced_table_name = 'medical_report'",
        ) == 1
        _reset_v005_new_objects_and_recover(engine)

        # Same name but a different CHECK expression.
        _execute_ddl(
            engine,
            [
                "ALTER TABLE `payment_order` "
                "DROP CHECK `chk_payment_order_source_link`",
                "ALTER TABLE `payment_order` "
                "ADD CONSTRAINT `chk_payment_order_source_link` "
                "CHECK (`amount` >= 0)",
            ],
        )
        summary, phases = _state(engine)
        assert summary["migration_state"] == "DEFINITION_ERROR_V005"
        assert int(summary["definition_error"]) == 1
        assert phases["phase_6_check"] == "FAIL"
        _expect_recovery_abort(engine)
        assert _scalar(
            engine,
            "SELECT COUNT(*) FROM information_schema.check_constraints AS cc "
            "INNER JOIN information_schema.table_constraints AS tc "
            "  ON tc.constraint_schema = cc.constraint_schema "
            " AND tc.constraint_name = cc.constraint_name "
            "WHERE tc.table_schema = DATABASE() "
            "AND tc.table_name = 'payment_order' "
            "AND tc.constraint_name = 'chk_payment_order_source_link' "
            "AND cc.check_clause LIKE '%`amount` >= 0%'",
        ) == 1
    finally:
        _reset_v005_new_objects_and_recover(engine)


def test_v005_verify_covers_old_ai_payment_constraints(
    test_database_engine,
) -> None:
    rows = _execute_script(test_database_engine, "V005_verify.sql")
    items = {
        row["check_item"]
        for row in rows
        if "check_item" in row
    }

    assert {
        "old_ai_active_report_index",
        "old_ai_report_foreign_key",
        "old_ai_generated_column_definition",
        "old_ai_payment_order_uniques",
        "old_check_payment_order_status",
        "old_check_payment_order_amount",
        "old_check_payment_order_price_source",
        "old_check_payment_order_times",
        "old_check_payment_order_time_order",
    } <= items
    assert not [
        row
        for row in rows
        if "result" in row and row["result"] != "PASS"
    ]


def test_v005_scripts_are_phase_aware_and_check_real_definitions() -> None:
    main_sql = (MIGRATIONS / "V005_mdt_fee_payment.sql").read_text(
        encoding="utf-8"
    )
    state_sql = (MIGRATIONS / "V005_state.sql").read_text(encoding="utf-8")
    recover_sql = (MIGRATIONS / "V005_recover.sql").read_text(encoding="utf-8")
    verify_sql = (MIGRATIONS / "V005_verify.sql").read_text(encoding="utf-8")
    precheck_sql = (MIGRATIONS / "V005_precheck.sql").read_text(
        encoding="utf-8"
    )

    for phase in (
        "phase_1_columns",
        "phase_2_backfill",
        "phase_3_generated_column",
        "phase_4_indexes",
        "phase_5_foreign_key",
        "phase_6_check",
        "phase_7_data_integrity",
    ):
        assert phase in state_sql
    for migration_state in (
        "CLEAN_PRE_V005",
        "CLEAN_WITH_DATA_ERRORS",
        "DEFINITION_ERROR_V005",
        "PARTIAL_V005",
        "COMPLETE_V005",
        "COMPLETE_WITH_DATA_ERRORS",
    ):
        assert migration_state in state_sql

    for object_name in (
        "report_id",
        "mdt_consultation_id",
        "active_mdt_consultation_id",
        "uk_payment_order_active_mdt",
        "idx_payment_order_mdt_status",
        "fk_payment_order_mdt_consultation",
        "chk_payment_order_source_link",
    ):
        assert object_name in recover_sql
    assert "SIGNAL SQLSTATE" in recover_sql
    assert "po.price_source = 1" in recover_sql
    assert "po.price_source = 2" in recover_sql
    assert "v_report_type_ok" in recover_sql
    assert "v_mdt_ok" in recover_sql
    assert "v_active_ok" in recover_sql
    assert "v_unique_ok" in recover_sql
    assert "v_index_ok" in recover_sql
    assert "v_fk_ok" in recover_sql
    assert "v_check_ok" in recover_sql
    assert "definition mismatch" in recover_sql
    assert "@v005_definition_error" in state_sql
    assert "DEFINITION_ERROR_V005" in state_sql

    assert "price_source = 1" in precheck_sql
    assert "mr.report_type = 2" in precheck_sql
    assert "V005_recover.sql" in precheck_sql

    for required in (
        "generation_expression",
        "referenced_table_name",
        "check_clause",
        "uk_payment_order_active_report",
        "fk_payment_order_report",
        "chk_payment_order_status",
        "chk_payment_order_amount",
        "chk_payment_order_price_source",
        "chk_payment_order_times",
        "chk_payment_order_time_order",
        "uk_payment_order_no",
        "uk_payment_order_trade_no",
        "ai_price_source_on_mdt_report",
        "mdt_report_orders_remaining",
    ):
        assert required in verify_sql

    assert "USE `medbuddy`;" not in main_sql
    assert "_medbuddy_v005_guard" in main_sql
    assert "V005_recover.sql" in main_sql
    for script in (state_sql, recover_sql, verify_sql, precheck_sql):
        assert "DATABASE()" in script
        assert "USE `medbuddy`;" not in script
        assert "@v005_expected_database" in script
