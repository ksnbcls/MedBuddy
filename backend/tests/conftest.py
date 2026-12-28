"""Shared pytest fixtures."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.api.dependencies import get_token_service
from app.core.config import get_settings
from app.core.security import TokenService
from app.db.session import get_db
from app.main import app
from task5_support import TEST_DATABASE_NAME, TEST_TOKEN_SECRET


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


_settings = get_settings()
_test_engine = create_engine(
    _settings.database_url.set(database=TEST_DATABASE_NAME),
    pool_pre_ping=True,
    pool_recycle=_settings.db_pool_recycle,
    pool_size=_settings.db_pool_size,
    max_overflow=_settings.db_max_overflow,
    pool_timeout=_settings.db_pool_timeout,
)
TestSessionLocal = sessionmaker(
    bind=_test_engine,
    class_=Session,
    autoflush=False,
    expire_on_commit=False,
)


def _assert_test_database(connection) -> None:
    actual = connection.execute(text("SELECT DATABASE()")).scalar_one()
    configured = str(_test_engine.url.database)
    if (
        actual != TEST_DATABASE_NAME
        or configured != TEST_DATABASE_NAME
        or actual == "medbuddy"
        or configured == "medbuddy"
    ):
        raise RuntimeError(
            f"Refusing write tests: expected {TEST_DATABASE_NAME}, "
            f"configured={configured}, actual={actual}"
        )


@pytest.fixture(scope="session")
def test_database_engine():
    """Read-only engine used by ORM/schema alignment tests against medbuddy_test."""

    with _test_engine.connect() as connection:
        _assert_test_database(connection)
    return _test_engine


def _truncate_test_database() -> None:
    with _test_engine.connect() as raw_connection:
        connection = raw_connection.execution_options(isolation_level="AUTOCOMMIT")
        _assert_test_database(connection)
        table_names = [
            row[0]
            for row in connection.execute(
                text(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = :database_name "
                    "AND table_type = 'BASE TABLE'"
                ),
                {"database_name": TEST_DATABASE_NAME},
            ).all()
        ]
        connection.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        try:
            for table_name in table_names:
                safe_name = table_name.replace("`", "")
                if not safe_name.replace("_", "").isalnum():
                    raise RuntimeError("Unsafe test table name")
                connection.execute(text(f"TRUNCATE TABLE `{safe_name}`"))
        finally:
            connection.execute(text("SET FOREIGN_KEY_CHECKS = 1"))


@pytest.fixture()
def task5_database() -> Iterator[None]:
    with _test_engine.connect() as connection:
        _assert_test_database(connection)
    _truncate_test_database()
    yield
    _truncate_test_database()


@pytest.fixture()
def task5_session(task5_database) -> Iterator[Session]:
    session = TestSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def task5_session_factory(task5_database):
    return TestSessionLocal


@pytest.fixture()
def task5_token_service() -> TokenService:
    return TokenService(
        TEST_TOKEN_SECRET,
        ttl_seconds=3600,
    )


@pytest.fixture()
def task5_client(
    task5_database,
    task5_token_service: TokenService,
) -> Iterator[TestClient]:
    def test_get_db() -> Iterator[Session]:
        session = TestSessionLocal()
        try:
            yield session
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    previous_overrides = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = test_get_db
    app.dependency_overrides[get_token_service] = lambda: task5_token_service
    try:
        with TestClient(app, raise_server_exceptions=False) as test_client:
            yield test_client
    finally:
        app.dependency_overrides = previous_overrides
