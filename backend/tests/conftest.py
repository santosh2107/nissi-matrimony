"""Shared fixtures.

Tests run against a real Postgres and Redis but never the development data:
the database is a separate `<name>_test`, dropped and recreated each run, and
Redis uses its own logical database. The environment is switched here, before
any test module imports the app, because the app reads its settings on import.
"""

import atexit
import os
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import nullcontext
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import Settings

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_REDIS_DB = 15

_configured = Settings()
_dev_url = make_url(_configured.database_url)
_test_url = _dev_url.set(database=f"{_dev_url.database}_test")

os.environ["APP_ENV"] = "test"
os.environ["MEDIA_ROOT"] = tempfile.mkdtemp(prefix="nissi-test-media-")
atexit.register(shutil.rmtree, os.environ["MEDIA_ROOT"], ignore_errors=True)
os.environ["DATABASE_URL"] = _test_url.render_as_string(hide_password=False)
os.environ["REDIS_URL"] = f"{_configured.redis_url.rsplit('/', 1)[0]}/{TEST_REDIS_DB}"


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    return config


@pytest.fixture(scope="session", autouse=True)
def test_database(alembic_config: Config) -> None:
    """Build the test database from nothing, using only the migrations."""
    admin_engine = create_engine(_dev_url, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{_test_url.database}" WITH (FORCE)'))
        connection.execute(text(f'CREATE DATABASE "{_test_url.database}"'))
    admin_engine.dispose()

    command.upgrade(alembic_config, "head")


@pytest.fixture
def db_session(test_database: None) -> Iterator[Session]:
    """A session whose work, including commits, is rolled back after the test."""
    from app.db.session import engine
    from app.modules.notifications import handlers

    original = handlers.open_session
    with engine.connect() as connection:
        transaction = connection.begin()
        session = Session(bind=connection, join_transaction_mode="create_savepoint")
        # Event handlers write notices in the test's own transaction.
        handlers.open_session = lambda: nullcontext(session)
        try:
            yield session
        finally:
            handlers.open_session = original
            session.close()
            transaction.rollback()


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    """API client sharing `db_session`, so requests see the test's own data."""
    from app.cache.redis import get_redis_pool, get_sync_redis
    from app.db.session import get_db
    from app.main import app

    app.dependency_overrides[get_db] = lambda: db_session
    # Pooled async Redis connections belong to one event loop, and each client
    # runs its own, so every test starts with a fresh pool.
    get_redis_pool.cache_clear()
    get_sync_redis().flushdb()  # Rate limits; this is the test-only database.
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
