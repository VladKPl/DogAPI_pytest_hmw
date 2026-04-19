import asyncio
import logging
import os
from collections.abc import AsyncGenerator
from collections.abc import Generator

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from sqlmodel import SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession

from app.database import get_session
from app.main import app


logger = logging.getLogger(__name__)
load_dotenv()

DEFAULT_TEST_DB_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://postgres@127.0.0.1:5432/project1_test",
)
DOG_API_URL = os.getenv("DOG_API_URL", "https://dog.ceo/api")


def _mask_url(url: str) -> str:
    try:
        return make_url(url).render_as_string(hide_password=True)
    except Exception:
        return url


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--db-url",
        action="store",
        default=DEFAULT_TEST_DB_URL,
        help="Test DB URL. Can be overridden from CLI for different environments.",
    )
    parser.addoption(
        "--dog-api-url",
        action="store",
        default=DOG_API_URL,
        help="Dog API base URL. Can be overridden from CLI.",
    )


def _run_async(coro) -> None:
    asyncio.run(coro)


async def _clear_all_tables(db_url: str) -> None:
    engine = create_async_engine(db_url, echo=False, poolclass=NullPool)
    async with engine.begin() as connection:
        for table in reversed(SQLModel.metadata.sorted_tables):
            await connection.execute(table.delete())
    await engine.dispose()


def _validate_db_url(db_url: str) -> None:
    url = make_url(db_url)
    if not url.drivername.startswith("postgresql"):
        raise RuntimeError(
            "Only PostgreSQL is supported for tests. "
            f"Current URL: {_mask_url(db_url)}"
        )
    if not url.database:
        raise RuntimeError("PostgreSQL URL must contain database name")
    if not url.password:
        raise RuntimeError(
            "PostgreSQL password is missing in test DSN. "
            "Set TEST_DATABASE_URL (or --db-url) with password, for example: "
            "postgresql+asyncpg://postgres:<password>@127.0.0.1:5432/project1_test"
        )


@pytest.fixture(scope="session")
def db_url(pytestconfig: pytest.Config) -> str:
    value = pytestconfig.getoption("--db-url")
    logger.info("Using test DB url: %s", _mask_url(value))
    return value


@pytest.fixture(scope="session")
def dog_api_url(pytestconfig: pytest.Config) -> str:
    value = str(pytestconfig.getoption("--dog-api-url")).rstrip("/")
    logger.info("Using dog api url: %s", value)
    return value


@pytest.fixture(scope="session")
def db_engine(db_url: str):
    _validate_db_url(db_url)

    bootstrap_engine = create_async_engine(db_url, echo=False, poolclass=NullPool)

    async def _prepare() -> None:
        async with bootstrap_engine.begin() as connection:
            await connection.run_sync(SQLModel.metadata.create_all)

    _run_async(_prepare())
    _run_async(bootstrap_engine.dispose())

    engine = create_async_engine(db_url, echo=False, poolclass=NullPool)
    logger.info("Test DB schema is ready")

    yield engine

    _run_async(engine.dispose())
    logger.info("Test DB engine disposed")


@pytest.fixture(scope="session")
def session_factory(db_engine):
    return async_sessionmaker(bind=db_engine, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture(scope="function")
async def db_session(session_factory) -> AsyncGenerator[AsyncSession, None]:
    async with session_factory() as session:
        yield session


@pytest.fixture(scope="function")
def client(session_factory) -> Generator[TestClient, None, None]:
    async def override_get_session() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    if exitstatus == 0:
        logger.info("Pytest session finished successfully. Keep test data untouched.")
        return

    db_url_value = session.config.getoption("--db-url")
    logger.warning("Pytest session failed (exitstatus=%s). Cleaning up tables...", exitstatus)
    try:
        _run_async(_clear_all_tables(db_url_value))
        logger.warning("Tables were cleaned after failed session")
    except Exception as exc:  
        logger.warning("Failed to clean tables after failed pytest session: %s", exc)
